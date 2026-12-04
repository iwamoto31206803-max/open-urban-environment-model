import numpy as np
import pytest

from ouem.r2_cpu_evaluation import statistics, validate_maps


@pytest.fixture
def pair():
    valid = np.array([[True, True], [True, False]])
    maps = dict(b1_current=np.array([[0., 50.], [110., np.nan]]),
                b1_no_canopy=np.array([[0., 100.], [110., np.nan]]),
                b2_current=np.array([[0., .25], [.1, np.nan]]),
                b2_no_canopy=np.array([[0., 0.], [0., np.nan]]))
    return maps, valid


def test_numeric_qa_keeps_valid_zero_distinct_from_nan_and_roi(pair):
    maps, valid = pair
    maps["b1_reduction"] = validate_maps(maps, valid)
    np.testing.assert_array_equal(maps["b1_reduction"], [[0., 50.], [0., np.nan]])
    observer = dict(observer_valid=valid, observer_class=np.array([[0, -2], [0, 127]]))
    qa = statistics(maps, observer, np.array([[False, True], [False, True]]))
    assert qa["full_model"]["metrics"]["b2_no_canopy"]["zero"] == 3
    assert qa["central_48m"]["observers"] == qa["central_48m"]["excluded"] == 1
    assert qa["central_48m"]["tree_origin"] == 1
    assert qa["central_48m"]["metrics"]["b1_reduction"]["mean"] == 50


@pytest.mark.parametrize(("key", "cell", "value", "error"), [
    ("b1_current", (1, 1), 0., "finite/NaN mask"),
    ("b1_current", (0, 1), 101., "reduction is negative"),
    ("b1_no_canopy", (0, 1), 600., "outside physical range"),
    ("b2_no_canopy", (0, 1), .01, "must be valid zero"),
])
def test_numeric_gate_refuses_anomalies_without_clamp(pair, key, cell, value, error):
    maps, valid = pair
    maps[key][cell] = value
    with pytest.raises(ValueError, match=error):
        validate_maps(maps, valid)
    assert maps[key][cell] == value
