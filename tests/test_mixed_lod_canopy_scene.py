import json

import geopandas as gpd
import numpy as np
from pyproj import Geod, Transformer
import pytest
import rasterio

from ouem.candidate_b_canopy_run import restore_sparse_segments
from ouem.kunitachi_candidate_a import export_scene, export_scene_rasters, write_sparse_segments


def test_sparse_segment_round_trip_rejects_duplicate_or_missing_owner(tmp_path):
    ids = np.array([[0, 7], [21, 0]])
    cells = [dict(i=0, j=1, owner_id=7, segments=[[0., 2.], [0., 1.]]),
             dict(i=1, j=0, owner_id=21, segments=[[0., 4.]])]
    result = restore_sparse_segments(cells, ids)
    assert result.tolist() == [[[], [[0., 2.], [0., 1.]]], [[[0., 4.]], []]]
    path = tmp_path/"segments.json"
    write_sparse_segments(path, cells, ids.shape)
    assert json.loads(path.read_text()) == dict(shape=[2,2], cells=cells)
    with pytest.raises(ValueError, match="duplicate"):
        restore_sparse_segments([cells[0], cells[0]], ids)
    with pytest.raises(ValueError, match="coverage differs"):
        restore_sparse_segments(cells[:1], ids)


def test_scene_gis_uses_actual_centres_and_absolute_voxel_centre_h(tmp_path):
    model = np.array([[[1, -3], [1, -2]]], dtype=np.int8)
    arrays = dict(current=model, centre_x=np.array([[-35257.499, -35256.499]]),
                  centre_y=np.array([[-33768.501, -33768.502]]),
                  roi_mask=np.array([[True, False]]), building_ids=np.array([[1, 0]]))
    scene = dict(D0_effective_H_m=72.25, projected_domain_bounds=(-35258, -33769, -35256, -33768))

    export_scene(tmp_path, arrays, scene, title="Mixed-LoD canopy scene")

    gpkg = tmp_path / "scene_points.gpkg"
    building = gpd.read_file(gpkg, layer="building").iloc[0]
    tree = gpd.read_file(gpkg, layer="tree").iloc[0]
    assert tuple(building.geometry.coords)[0] == (-35257.499, -33768.501, 73.75)
    assert tuple(tree.geometry.coords)[0] == (-35256.499, -33768.502, 73.75)
    assert (building.owner, tree.owner, building.in_target, tree.in_target) == (1, 0, 1, 0)
    assert (tmp_path / "scene_preview.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_raster_only_export_keeps_actual_axes_and_does_not_make_pointz(tmp_path):
    i,j = np.indices((2,2))
    origin, u, v = np.array([139.445,35.695]), np.array([-.000001,.00001]), np.array([.00001,.000001])
    lon,lat = (origin+(i+.5)[...,None]*u+(j+.5)[...,None]*v).transpose(2,0,1)
    x,y = Transformer.from_crs(4326,6677,always_xy=True).transform(lon,lat)
    current = np.array([[[1,-3],[1,-2]],[[1,0],[1,0]]],dtype=np.int8)
    azimuth = Geod(ellps="WGS84").inv(*origin, *(origin+2*u))[0]
    arrays = dict(centre_x=x,centre_y=y,centre_lon=lon,centre_lat=lat,current=current,tree=current==-2,
                  terrain_H=np.full((2,2),72.25),effective_ground_H=np.full((2,2),72.25),
                  building_ids=np.array([[1,0],[0,0]]),roi_mask=np.ones((2,2),dtype=bool))
    scene = dict(D0_effective_H_m=72.25,projected_domain_bounds=(x.min()-1,y.min()-1,x.max()+1,y.max()+1),
                 origin_lonlat=origin,u_step_lonlat=u,v_step_lonlat=v,
                 rectangle_vertices_lonlat=[origin,origin+2*u],axis0_true_azimuth_deg=azimuth)
    export_scene_rasters(tmp_path,arrays,scene)
    assert not (tmp_path/"scene_points.gpkg").exists()
    with rasterio.open(tmp_path/"tree_columns.tif") as raster:
        assert raster.xy(1,1) == pytest.approx((lon[0,1],lat[0,1]), abs=1e-11)
        assert raster.read(1).tolist() == [[0,0],[0,1]]
