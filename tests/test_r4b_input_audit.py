import pytest
from shapely import box

from integration.run_r4b_input_audit import distinct_buildings, overlaps


@pytest.mark.parametrize(("other_lod", "other_digest", "same"), [(1, "a", True), (2, "b", False)])
def test_repeated_ids_keep_member_and_geometry_evidence(other_lod, other_digest, same):
    repeated, _ = distinct_buildings([("a", "one", 1, "a"), ("b", "one", other_lod, other_digest)])
    assert repeated == {"one": {"members": ["a", "b"], "same_lod_and_geometry": same}}


def test_exact_geometry_is_flagged_even_under_different_ids():
    repeated, shapes = distinct_buildings([("a", "one", 1, "same"), ("b", "two", 2, "same")])
    assert repeated == {}
    assert shapes == [[("a", "one", 1), ("b", "two", 2)]]


def test_overlap_diagnostic_requires_cross_member_xy_area_and_positive_z():
    candidates = [
        (dict(member="a", id="one", height_m=[0, 3]), box(0, 0, 2, 2)),
        (dict(member="b", id="two", height_m=[2, 4]), box(1, 0, 3, 2)),
        (dict(member="c", id="high", height_m=[4, 5]), box(1, 0, 3, 2)),
        (dict(member="d", id="edge", height_m=[0, 3]), box(-1, 0, 0, 2)),
    ]
    assert overlaps(candidates) == [dict(ids=["one", "two"], members=["a", "b"], dz_m=1,
                                         hull_overlap_m2=2, smaller_hull_fraction=0.5)]
