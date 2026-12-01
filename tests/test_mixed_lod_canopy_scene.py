import geopandas as gpd
import numpy as np

from ouem.kunitachi_candidate_a import export_scene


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
