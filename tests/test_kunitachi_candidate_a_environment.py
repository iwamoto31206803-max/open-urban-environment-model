import hashlib
import json

import numpy as np
from pyproj import Geod, Transformer
import pytest
import rasterio

from ouem import candidate_b_solar as solar
from ouem import kunitachi_candidate_a_environment as stage
from ouem.kunitachi_candidate_a import exposed_building_sides


def test_stage_settings_validate_actual_solar_limit():
    mask = np.array([[True, False]])
    values = np.array([[800*np.sin(np.deg2rad(35.)), np.nan]])
    _, qa = solar.validate_solar(values, values, mask, settings=stage.SUN)
    assert qa["flat_horizontal_W_m2"] == pytest.approx(458.861149)
    too_high = np.array([[500., np.nan]])
    with pytest.raises(ValueError, match="above-unobstructed"):
        solar.validate_solar(too_high, too_high, mask, settings=stage.SUN)
    assert solar.SETTINGS["elevation_deg"] == 45.


def test_southeast_exit_respects_array_axes_and_spacing():
    valid = np.ones((100, 120), bool)
    roi = np.zeros_like(valid)
    roi[10, 40] = roi[75, 20] = True
    grid = dict(axis0_true_azimuth_deg=0., adjusted_horizontal_mesh_m=[1., 1.], shape=[100, 120, 47])
    support, distance, result = stage.directional_support(grid, valid, roi)
    assert distance[10, 40] == pytest.approx(10.5*np.sqrt(2))
    assert distance[75, 20] == pytest.approx(75.5*np.sqrt(2))
    assert not support[10, 40] and support[75, 20] and result["outside_support"] == 1


def test_actual_rotated_affine_and_metric_tags(tmp_path):
    origin = np.array([139.4, 35.7])
    u, v = np.array([-.000001, .00001]), np.array([.000012, .000002])
    i, j = np.indices((2, 3))
    lon, lat = (origin + (i+.5)[..., None]*u + (j+.5)[..., None]*v).transpose(2, 0, 1)
    x, y = Transformer.from_crs(4326, 6677, always_xy=True).transform(lon, lat)
    azimuth = Geod(ellps="WGS84").inv(*origin, *(origin+2*u))[0]
    grid = dict(origin_lonlat=origin, u_step_lonlat=u, v_step_lonlat=v,
                rectangle_vertices_lonlat=[origin, origin+2*u], axis0_true_azimuth_deg=azimuth)
    arrays = dict(centre_lon=lon, centre_lat=lat, centre_x=x, centre_y=y)
    transform = stage.actual_affine(grid, arrays)
    path = tmp_path/"b1.tif"
    values = np.array([[0., np.nan, 1.], [2., 3., 4.]])
    stage.b2.raster(path, values, transform, metric="B1 Current", units="W/m2")
    with rasterio.open(path) as src:
        assert src.xy(0, 2) == pytest.approx((lon[1, 2], lat[1, 2]))
        assert src.read(1)[1, 0] == 0. and src.read_masks(1)[1, 0] == 255
        assert src.read_masks(1)[1, 1] == 0
        assert src.tags()["units"] == "W/m2"
    arrays["centre_lon"] = lon[::-1]
    with pytest.raises(ValueError, match="differ from affine"):
        stage.actual_affine(grid, arrays)


def test_wrong_saved_manifest_hash_stops_before_other_files(tmp_path):
    (tmp_path/"manifest.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        stage.bind(tmp_path)


def test_candidate_c_uses_its_own_pin_and_reports_sunward_support(tmp_path):
    (tmp_path/"manifest.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        stage.bind(tmp_path, stage.CANDIDATE_C)
    assert stage.CANDIDATE_A.pins["manifest.json"] != stage.CANDIDATE_C.pins["manifest.json"]
    grid = dict(axis0_true_azimuth_deg=0., adjusted_horizontal_mesh_m=[1., 1.], shape=[575, 543, 53])
    valid = np.ones((575, 543), bool)
    roi = np.zeros_like(valid)
    roi[:3,:2] = True
    roi[200, 200] = True
    valid[0, 0] = False
    support, distance, qa = stage.directional_support(grid, valid, roi)
    assert (qa["roi_cells"], qa["considered"], qa["supported"], qa["outside_support"]) == (7, 6, 1, 5)
    assert support[200, 200] and np.isnan(distance[0, 0])


def test_saved_scene_binding_captures_segments_and_gis_with_independent_pins(tmp_path):
    d0 = 72.5
    bounds = (-3, -2, 0, 0)
    ids = np.array([[0, 1]])
    voxels = np.array([[[1, -2, 0], [1, -3, 0]]], dtype=np.int8)
    fields = dict.fromkeys(("relative_top", "relative_bottom", "building_heights", "ground_indices", "terrain_H",
                            "effective_ground_H", "effective_dem", "centre_x", "centre_y", "centre_lon", "centre_lat",
                            "roi_mask"), np.zeros_like(ids))
    np.savez(tmp_path/"model.npz", current=voxels, no_canopy=np.where(voxels == -2, 0, voxels),
             tree=voxels == -2, building_ids=ids, **fields)
    segments = tmp_path/"building_segments.json"
    segments.write_text(json.dumps(dict(shape=[1, 2], cells=[dict(i=0, j=1, owner_id=1, segments=[[0., 1.]])])),
                        encoding="utf-8")
    (tmp_path/"scene_points.gpkg").write_bytes(b"synthetic identity only")
    pins = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in tmp_path.iterdir()}
    manifest = tmp_path/"manifest.json"
    manifest.write_text(json.dumps(dict(schema=stage.CANDIDATE_C.schema, status="COMPLETED", outputs=pins,
        grid=dict(shape=[1, 2, 3], rectangle_crs="EPSG:4326", projected_reference_crs="EPSG:6677",
                  layout="uv_m/SOUTH_UP", projected_domain_bounds=bounds, projected_evaluation_ROI_bounds=bounds,
                  nominal_voxel_size_m=1., D0_effective_H_m=d0))), encoding="utf-8")
    pins[manifest.name] = hashlib.sha256(manifest.read_bytes()).hexdigest()
    scene = stage.Scene("synthetic", stage.CANDIDATE_C.schema, bounds, bounds, bounds, voxels.shape, d0, pins)
    watch, _, _, restored = stage.bind(tmp_path, scene)
    assert set(watch.identities) == {"manifest", "model", "segments", "scene_points"}
    assert restored["building_segments"][0, 1] == [[0., 1.]]
    segments.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        stage.bind(tmp_path, scene)


def test_owner_ground_diagnostic_distinguishes_conditioning_from_fault():
    raw = np.array([[70., 82., 77., 81.]])
    effective = np.array([[76., 76., 77., 81.]])
    ids = np.array([[1, 1, 0, 0]])
    u, v = np.indices(ids.shape)
    model = dict(terrain_H=raw, effective_ground_H=effective, building_ids=ids,
                 centre_x=v+.5, centre_y=u+.5, roi_mask=np.array([[True, False, True, False]]))
    result = stage.diagnose_ground(model)
    assert result["status"] == "PASS"
    band = result["absolute_threshold_m"]["5"]
    assert (band["cells"], band["target"], band["negative"], band["positive"], band["owners"]) == (2, 1, 1, 1, {"1": 2})
    assert result["extrema"]["minimum"]["xy"] == [1.5, .5]
    effective[0, 2] += 1
    assert stage.diagnose_ground(model)["status"] == "BLOCKED"


def test_exposed_sides_omit_interior_and_keep_wall_voxels():
    voxels = np.full((3, 3, 3), -3, dtype=np.int8)
    assert set(zip(*exposed_building_sides(voxels))) == {
        (i, j, k) for i in range(3) for j in range(3) for k in range(3) if (i, j) != (1, 1)}
    voxels[0, 1, 0] = 0
    cells = set(zip(*exposed_building_sides(voxels)))
    assert (1, 1, 0) in cells and (0, 1, 0) not in cells
