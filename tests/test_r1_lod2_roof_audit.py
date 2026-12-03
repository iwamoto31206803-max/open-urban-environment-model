import numpy as np
import pytest

from ouem.r1_lod2_roof_audit import roof_cell_peak, surface_extrema


def test_step_can_change_the_cell_peak_without_changing_its_centre_roof():
    low = [[0, 0, 10], [2, 0, 10], [0, 2, 10]]
    high = [[.6, 0, 14], [2, 0, 14], [.6, 2, 14]]
    vertical = [[0, 0, 19], [0, 0, 21], [0, 2, 21]]
    triangles = np.array([low, high, vertical])
    _, upper = surface_extrema(triangles, np.array([[.5, 5.]]), np.array([[.5, .5]]))
    assert upper[0, 0] == 10
    assert np.isnan(upper[0, 1])
    assert roof_cell_peak(triangles, .5, .5, 1.) == pytest.approx(14)
    assert roof_cell_peak(triangles, .5, .5, .1) == pytest.approx(10)
    assert roof_cell_peak(triangles, 5., .5, 1.) is None


def test_roof_extrema_pick_height_on_the_clipped_face_and_keep_lower_surface():
    lower = [[0, 0, 1], [4, 0, 1], [0, 4, 1]]
    roof = [[0, 0, 5], [4, 0, 9], [0, 4, 13]]
    triangles = np.array([lower, roof])
    a, b = surface_extrema(triangles, np.array([[1.]]), np.array([[1.]]))
    np.testing.assert_array_equal(a, [[1.]])
    np.testing.assert_array_equal(b, [[8.]])
    assert roof_cell_peak(triangles, 1., 1., 1.) == pytest.approx(9.5)
