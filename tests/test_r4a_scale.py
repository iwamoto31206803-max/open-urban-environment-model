import pytest

from integration.run_r4a_scale import DISK_RESERVE, GIB, RESERVE, SECONDS, stop_reason, study_bounds


@pytest.mark.parametrize(("limit", "reason"), [
    ({"available_bytes": RESERVE - 1}, "physical RAM reserve"),
    ({"commit_limit_bytes": 20 * GIB + RESERVE - 1}, "system commit reserve"),
    ({"disk_free_bytes": DISK_RESERVE - 1}, "disk reserve"),
    ({"private_bytes": 4 * GIB + 1}, "experiment private commit budget"),
    ({"elapsed": SECONDS}, "30 minute stage limit"),
    ({}, None),
])
def test_resource_stop(limit, reason):
    values = dict(available_bytes=RESERVE, commit_bytes=20 * GIB, commit_limit_bytes=20 * GIB + RESERVE,
                  disk_free_bytes=DISK_RESERVE, private_bytes=4 * GIB, elapsed=SECONDS - 1) | limit
    private = values.pop("private_bytes")
    elapsed = values.pop("elapsed")
    assert stop_reason(values, private, 4 * GIB, elapsed) == reason


def test_centred_bounds():
    assert study_bounds(96) == [-34329, -33717, -34233, -33621]
    assert study_bounds(48) == [-34305, -33693, -34257, -33645]
