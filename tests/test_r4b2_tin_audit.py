import numpy as np
import pytest
from shapely import box

from integration.run_r4b2_tin_audit import centre_statistics, face_keys, seam_overlay, verified_triangles, verify_source, vertex_overlap
from ouem import r1_base_city as r1


def face(xy, elevation=10.):
    return np.array([[[lat, lon, elevation] for lon, lat in xy]])


def test_multisource_centres_keep_gaps_and_conflicts():
    sample_a = face([(139, 35), (140, 35), (139, 36)])
    sample_b = face([(139, 35), (140, 35), (140, 36)], elevation=11.)
    lon, lat = np.array([[139.1, 139.7, 139.9, 140.2]]), np.array([[35.5, 35.2, 35.5, 35.5]])
    stats, support, count, delta = centre_statistics({"a": sample_a, "b": sample_b}, lon, lat)
    np.testing.assert_array_equal(support["a"], [[True, True, False, False]])
    np.testing.assert_array_equal(support["b"], [[False, True, True, False]])
    np.testing.assert_array_equal(count, [[1, 2, 1, 0]])
    assert stats["conflict_count"] == 1
    assert delta[0, 1] == 1.
    assert not np.isfinite(delta[0, 3])


def test_seam_checks_contact_even_without_positive_overlap():
    a = face([(139, 35), (140, 35), (139, 36)])
    b = face([(140, 36), (139, 36), (140, 35)], elevation=10.25)
    stats = seam_overlay(a, b, box(138, 34, 141, 37))
    assert stats["area_overlap"]["pairs"] == 0
    assert stats["contacts"]["conflicting_pairs"] == 1
    assert stats["contacts"]["max_z_difference_m"] == 0.25
    assert vertex_overlap(a, b)["upstream_rounded_xy"]["conflicts"] == 2


def test_identical_face_order_does_not_change_identity():
    a = face([(139, 35), (140, 35), (139, 36)])
    assert np.array_equal(face_keys(a), face_keys(a[:, [2, 1, 0]]))
    assert seam_overlay(a, a[:, [2, 1, 0]], box(138, 34, 141, 37))["exact_face_pairs"] == 1


def test_distinct_triangles_can_overlap_with_matching_heights():
    a = face([(139, 35), (140, 35), (139, 36)])
    b = face([(139, 35), (140, 35), (140, 36)])
    stats = seam_overlay(a, b, box(138, 34, 141, 37))
    assert stats["exact_face_pairs"] == 0
    assert stats["area_overlap"]["pairs"] == 1
    assert stats["area_overlap"]["conflicting_pairs"] == 0


def test_receipt_rejects_modified_original_even_with_same_size(tmp_path):
    original = tmp_path/"533943_dem_6697_op.gml.gz"
    original.write_bytes(b"original")
    receipt = dict(municipality="13206", year=2025, specification="5.0",
                   source_member="udx/dem/533943_dem_6697_op.gml", path=str(original),
                   received_bytes=original.stat().st_size, sha256=r1.sha(original))
    assert verify_source("13206", receipt) == original
    original.write_bytes(b"modified")
    with pytest.raises(ValueError, match="original disagrees"):
        verify_source("13206", receipt)


def test_unrecorded_same_mesh_file_is_rejected(tmp_path):
    dem = tmp_path/"dataset/udx/dem"
    dem.mkdir(parents=True)
    (dem/"533943_dem_6697_op_extra.gml").touch()
    r1.write(tmp_path/"terrain-receipt.json", dict(staged={}, sources={}, bounds_6677=[]))
    with pytest.raises(ValueError, match="staged TIN set differs"):
        verified_triangles(tmp_path)
