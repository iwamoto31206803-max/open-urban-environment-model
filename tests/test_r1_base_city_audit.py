import numpy as np

from ouem.r1_base_city_audit import delta_distribution, occupancy_counts, south_up_centres


def test_voxel_centres_use_north_edge_and_nominal_step_in_south_up_order():
    # Non-square, and the 3-D frame need not fill its projected bounding box.
    x, y = south_up_centres((2, 3), min_x=-7.25, max_y=11.75, cellsize=2)
    np.testing.assert_array_equal(x, [[-6.25, -4.25, -2.25], [-6.25, -4.25, -2.25]])
    np.testing.assert_array_equal(y, [[8.75, 8.75, 8.75], [10.75, 10.75, 10.75]])


def test_id_attribution_keeps_occupancy_propagation_and_competition_distinct():
    result = occupancy_counts(
        np.array([True, True, True, True, False]),
        np.array([True, True, True, False, True]),
        np.array([True, False, True, True, False]),
        np.array([1, 2, 0, 1, 0]),
        np.array([True, True, False, False, True]),
        np.array([False, True, False, False, True]),
    )
    assert result == dict(centres=4, with_building=3, without_building=1,
                          building_and_matching_2d_id=2, building_and_other_or_missing_2d_id=1,
                          building_and_propagated_2d_id=1, building_and_matching_propagated_2d_id=1,
                          centres_with_other_projection=1, building_and_other_projection_touches_cell=2)


def test_delta_summary_keeps_signs_and_strict_magnitude_counts():
    result = delta_distribution(np.array([-1.25, -.5, -.25, 0., .25, .5, 1.25]))
    assert result["signed_min_median_max"] == [-1.25, 0., 1.25]
    assert result["abs_median_p95"][0] == .5
    assert result["abs_over_025"] == 4
    assert result["abs_over_05"] == 2
    assert result["above_1"] == result["below_minus_1"] == 1
