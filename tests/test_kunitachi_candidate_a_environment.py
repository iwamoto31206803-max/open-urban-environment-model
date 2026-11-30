import numpy as np
from pyproj import Geod, Transformer
import pytest
import rasterio

from ouem import candidate_b_solar as solar
from ouem import kunitachi_candidate_a_environment as stage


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
