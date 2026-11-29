"""Synthetic terrain-only integration using the public VoxCity CPU API."""

import numpy as np
import pytest

from ouem import height_envelope as env
from ouem.canopy_height_candidate import effective_hag, map_envelope_fields, meta_presence_fields
from ouem.native.building.source_h_geometry import GeometryValidationError
from ouem.real_komae_solar import integrate_common_canopy, sample_canopy
from ouem.real_komae_voxel import audit_voxels, build_terrain_only_base


def test_terrain_only_public_tree_pair(tmp_path):
    from numba import get_num_threads, set_num_threads

    grid = env.GridSpec((-35032, -33782, -35026, -33781))
    ground_h = np.array([[10., 10., 11.5, 10., 12., 10.]], dtype=np.float32)
    hag = np.array([[0., 2.5, .1, 1.4, 8.1, 3.]], dtype=np.float32)
    terrain = tmp_path / "terrain.tif"
    env.write_verified(terrain, ground_h, grid, -9999., "synthetic")
    def sample(values):
        return env.Samples(values, np.zeros(values.shape, bool), np.zeros(values.shape, bool), {})
    chm = sample(hag)
    top, bottom, state, _ = env.calculate(grid, chm, sample(ground_h), env.ConstantCR(.60))
    # Emulate a mapped positive interval whose bottom is below the engine DEM.
    bottom[0, 5] = 9.5
    paths = [tmp_path / name for name in ("top.tif", "bottom.tif", "state.tif")]
    for path, array, nodata in zip(paths, (top, bottom, state), (-9999., -9999., None)):
        env.write_verified(path, array, grid, nodata, "synthetic")

    original_threads = get_num_threads()
    set_num_threads(min(2, original_threads))
    try:
        base, arrays, segments, d0, numba, base_qa = build_terrain_only_base(terrain, grid.bounds)
        x, y = arrays["centre_x"], arrays["centre_y"]
        presence = map_envelope_fields(grid, meta_presence_fields(chm, effective_hag(chm)),
                                       x, y, centre_epsg=6677)
        canopy = sample_canopy(paths, x, y)
        assert d0 == 10.
        np.testing.assert_array_equal(arrays["terrain_H"], ground_h)
        np.testing.assert_array_equal(arrays["effective_ground_H"], ground_h)
        assert not arrays["building_ids"].any() and not arrays["building_heights"].any()
        assert len({id(s) for s in segments.flat}) == 6 and all(not s for s in segments.flat)
        assert base_qa["roof_upper_edge_minus_segment_envelope"] is None
        assert base_qa["roof_qa_not_applicable_reason"]
        np.testing.assert_array_equal(arrays["ground_indices"], [[1, 1, 3, 1, 3, 1]])
        np.testing.assert_array_equal(presence["absent"], [[True, False, False, False, False, False]])
        assert not presence["unknown"].any()

        def integrate(model=presence, valid=canopy["valid"]):
            return integrate_common_canopy(
                base, arrays, segments, model, canopy["top"], canopy["bottom"], valid, d0,
                profile="meta_estimated_canopy_hag", provenance="synthetic fixture",
                numba=numba, terrain_only=True,
            )

        original = base.copy()
        current, control, tree, _, _, qa = integrate()
        np.testing.assert_array_equal(base, original)
        expected_base = np.zeros((1, 6, 11), dtype=base.dtype)
        expected_base[:, :, 0] = 1
        expected_base[0, [2, 4], :2] = -1
        expected_base[0, [2, 4], 2] = 1
        expected_tree = np.zeros_like(expected_base, dtype=bool)
        expected_tree[0, 1, 2:4] = True  # 1 and 2.5 m endpoints round to 1 and 3.
        expected_tree[0, 3, 1:2] = True  # Equal positive indices expand down one layer.
        expected_tree[0, 4, 6:11] = True
        np.testing.assert_array_equal(control, expected_base)
        np.testing.assert_array_equal(tree, expected_tree)
        np.testing.assert_array_equal(current, np.where(expected_tree, -2, expected_base))
        assert qa["thin_crown_expanded_columns"] == 1
        assert qa["zero_after_rounding_columns"] == 1
        assert qa["below_effective_ground_excluded_columns"] == 1
        assert qa["vertical_domain"]["required_TREE_end_index"] == 11
        assert qa["vertical_domain"]["added_upper_air_layers"] > 0
        assert qa["public_api_allocated_shape"][2] == 12  # One unused upper AIR layer.
        with pytest.raises(GeometryValidationError, match="roof"):
            audit_voxels(base, arrays["building_ids"], arrays["terrain_H"], segments,
                         arrays["effective_dem"], d0, numba=numba)

        for field, column, value, error in (
            ("unknown", 0, True, "complete assessed domain"),
            ("source_support", 0, False, "complete assessed domain"),
            ("valid", 0, False, "complete assessed domain"),
            ("absent", 1, True, "positive-depth Envelope conflicts"),
        ):
            if field == "valid":
                bad_valid = canopy["valid"].copy()
                bad_valid[0, column] = value
                with pytest.raises(GeometryValidationError, match=error):
                    integrate(valid=bad_valid)
            else:
                bad = {k: v.copy() for k, v in presence.items()}
                bad[field][0, column] = value
                if field == "absent":
                    bad["present"][0, column] = False
                with pytest.raises(GeometryValidationError, match=error):
                    integrate(bad)

        def audit(voxels, ids=arrays["building_ids"]):
            return audit_voxels(voxels, ids, arrays["terrain_H"], segments,
                                arrays["effective_dem"], d0, numba=numba, terrain_only=True)

        corrupt = base.copy()
        corrupt[0, 0, 1] = -3
        with pytest.raises(GeometryValidationError, match="scalar_qa"):
            audit(corrupt)
        corrupt = base.copy()
        corrupt[0, 0, 0] = -1
        with pytest.raises(GeometryValidationError, match="scalar_qa"):
            audit(corrupt)
        with pytest.raises(GeometryValidationError, match="zero building IDs"):
            audit(base, np.ones_like(arrays["building_ids"]))
        segments[0, 0].append((0., 1.))
        with pytest.raises(GeometryValidationError, match="ID/segment"):
            audit(base)
    finally:
        set_num_threads(original_threads)
