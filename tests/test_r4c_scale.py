import numpy as np
import pytest

from integration.run_r4a_scale import GIB, RESERVE, DISK_RESERVE, monitor, stop_reason
from integration.run_r4c_scale import fitting_windows


def test_windows_avoid_unsupported_centres():
    mask = np.ones((4, 4), dtype=bool)
    mask[0, 0] = False
    y, x = fitting_windows(mask, 3)
    assert list(zip(y, x, strict=True)) == [(0, 1), (1, 0), (1, 1)]


def test_extended_run_deadline_retains_system_reserves():
    system = dict(available_bytes=RESERVE, commit_bytes=0, commit_limit_bytes=RESERVE, disk_free_bytes=DISK_RESERVE)
    assert stop_reason(system, 0, 6*GIB, 1800, max_seconds=3600) is None
    assert stop_reason(system, 0, 6*GIB, 3600, max_seconds=3600) == "60 minute stage limit"
    system["available_bytes"] -= 1
    assert stop_reason(system, 0, 6*GIB, 1800, max_seconds=3600) == "physical RAM reserve"


@pytest.mark.parametrize(("stage", "limit"), [("base", 3600), ("prepare", 3600), ("run", 3601)])
def test_non_run_or_unbounded_extension_cannot_launch(stage, limit):
    with pytest.raises(ValueError, match="Only run"):
        monitor(None, 6*GIB, [stage], max_seconds=limit)
