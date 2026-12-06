from copy import deepcopy
from types import SimpleNamespace

import numpy as np
import pytest

from ouem.b1_conditions import B1
from ouem.r2_canopy_trial import (
    ABSENT, PRESENT, UNKNOWN, assert_pair, boundary_diagnostic, classify, compare_placement, observer_diagnostic,
)
from ouem.r2_cpu_evaluation import B1 as evaluation_conditions
from voxcity.io import load_h5, save_h5
from voxcity.models import BuildingGrid, CanopyGrid, DemGrid, GridMetadata, LandCoverGrid, VoxCity, VoxelGrid
from voxcity.utils.orientation import direction_to_axis_vector


def sample(values, *, missing=None, outside=None):
    values = np.asarray(values, dtype=float)
    return SimpleNamespace(values=values,
                           missing=np.zeros_like(values, dtype=bool) if missing is None else missing,
                           outside=np.zeros_like(values, dtype=bool) if outside is None else outside)


def test_horizontal_and_absolute_validity_are_independent():
    chm = sample([[4, 0, -1, np.inf, 6, 8]], missing=np.array([[0, 0, 0, 0, 1, 0]], dtype=bool),
                 outside=np.array([[0, 0, 0, 0, 0, 1]], dtype=bool))
    envelope = classify(chm, np.array([[np.nan, 10, 10, 10, 10, 10]]))
    np.testing.assert_array_equal(envelope["horizontal"], [[PRESENT, ABSENT, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN]])
    np.testing.assert_array_equal(envelope["hag_valid"], [[True, True, False, False, False, False]])
    np.testing.assert_array_equal(envelope["absolute_valid"], [[False, True, False, False, False, False]])
    assert envelope["hag_bottom"][0, 0] == pytest.approx(1.6)
    assert np.isnan(envelope["tin_z_top"][0, 0])
    assert envelope["tin_z_top"][0, 1] == 10


def city_fixture():
    meta = GridMetadata("EPSG:4326", (0., 0., 1., 1.), 1.)
    grid = np.zeros((1, 4, 5), dtype="int16")
    grid[:, :, 0] = -1
    grid[:, :, 1] = 13
    grid[0, 1, 1:4] = -3
    zero = np.zeros(grid.shape[:2])
    intervals = np.empty(zero.shape, dtype=object)
    intervals.fill(())
    return VoxCity(VoxelGrid(grid, meta), BuildingGrid(zero, intervals, zero.astype(int), meta),
                   LandCoverGrid(np.full(zero.shape, 13), meta), DemGrid(zero+10.3, meta),
                   CanopyGrid(zero.copy(), meta),
                   dict(voxel_min_z=9., mesh_vegetation_mask=zero.astype(bool),
                        rectangle_vertices=[[0., 0.], [0., 1.], [1., 1.], [1., 0.]]))


def test_shared_air_extension_collision_and_observer_invariance(tmp_path):
    save_h5(tmp_path / "base.h5", city_fixture())
    original = load_h5(tmp_path / "base.h5")
    envelope = classify(sample([[6, 3, .4, 0.]]), original.dem.elevation)
    before = original.voxels.classes.copy()

    def upstream_contract(scene, hag_top, hag_bottom):
        np.testing.assert_array_equal(hag_top, [[6., 3., .4, 0.]])
        np.testing.assert_allclose(hag_bottom, [[2.4, 1.2, .16, 0.]])
        assert scene.voxels.classes.shape == (1, 4, 8)
        scene.voxels.classes[0, 0, 4:8] = -2
        scene.tree_canopy.top = hag_top
        scene.tree_canopy.bottom = hag_bottom

    current, absent, stats, _, tin_air = compare_placement(original, envelope, upstream_contract)
    np.testing.assert_array_equal(original.voxels.classes, before)
    assert stats["shared_layers"] == 8
    assert stats["hag_voxels_past_original"] == 3
    assert stats["hag_building_conflicts"] == 2
    assert stats["positive_without_tree"] == 2
    assert stats["quantized_empty"] == 1
    assert_pair(original, current, absent)
    save_h5(tmp_path / "current.h5", current)
    save_h5(tmp_path / "no_canopy.h5", absent)
    assert_pair(original, load_h5(tmp_path / "current.h5"), load_h5(tmp_path / "no_canopy.h5"))
    coordinates = np.zeros((1, 4))
    summary, arrays = observer_diagnostic(current, absent, tin_air, coordinates, coordinates, 9.)
    assert summary["valid"] == 3
    np.testing.assert_array_equal(arrays["observer_index"], [[3, -1, 3, 3]])
    np.testing.assert_array_equal(arrays["observer_z"], [[12.5, np.nan, 12.5, 12.5]])

    altered = deepcopy(current)
    altered.voxels.classes[0, 0, 1] = -1
    with pytest.raises(ValueError, match="Non-TREE occupancy changed"):
        assert_pair(original, altered, absent)


def test_unknown_cells_block_before_in_place_api():
    original = city_fixture()
    envelope = classify(sample([[6, -1, 1, 0]]), original.dem.elevation)

    def must_not_run(*args):
        pytest.fail("Unknown CHM reached the upstream overlay")

    with pytest.raises(ValueError, match="Unknown CHM"):
        compare_placement(original, envelope, must_not_run)


def test_known_zero_scene_needs_no_tree_or_air_extension():
    original = city_fixture()
    envelope = classify(sample([[0, 0, 0, 0]]), original.dem.elevation)

    def upstream_contract(scene, top, bottom):
        np.testing.assert_array_equal(top, scene.tree_canopy.top)
        np.testing.assert_array_equal(bottom, np.zeros_like(top))

    current, absent, stats, _, tin_air = compare_placement(original, envelope, upstream_contract)
    np.testing.assert_array_equal(current.voxels.classes, absent.voxels.classes)
    assert stats["shared_layers"] == original.voxels.classes.shape[2]
    assert stats["required_hag_layers"] == stats["diagnostic_tin_layers"] == 0
    assert not tin_air.any()


def test_boundary_uses_the_fixed_b1_evaluation_direction(monkeypatch):
    original = city_fixture()
    original.extras["rotation_angle"] = 11.
    envelope = classify(sample([[0, 0, 0, 0]]), original.dem.elevation)
    observer_valid = np.array([[True, False, False, False]])
    arrays = dict(observer_valid=observer_valid, observer_z=np.where(observer_valid, 12.5, np.nan),
                  ground_or_fallback_z=original.dem.elevation)
    assert evaluation_conditions is B1
    assert (B1["azimuth_degrees_ori"], B1["elevation_degrees"]) == (135., 35.)
    monkeypatch.setitem(evaluation_conditions, "azimuth_degrees_ori", 123.)
    monkeypatch.setitem(evaluation_conditions, "elevation_degrees", 29.)
    summary, _ = boundary_diagnostic(original, arrays, envelope)
    np.testing.assert_array_equal(summary["b1_grid_axis_direction"], direction_to_axis_vector(123., 29., 11.))
