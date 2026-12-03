import gzip

import numpy as np
import pytest

from ouem.r1_base_city import array_identity, clip_tin, source_tin


def triangle(lon_offset=0):
    return f"""<gml:Triangle>
<gml:exterior><gml:LinearRing><gml:posList>0 {lon_offset} 10 0 {lon_offset+1} 12 1 {lon_offset} 14 0 {lon_offset} 10</gml:posList></gml:LinearRing></gml:exterior>
</gml:Triangle>
""".encode()


def test_bounded_tin_retains_exact_triangle_and_checks_real_coverage(tmp_path):
    header = b'<gml:TriangulatedSurface xmlns:gml="http://www.opengis.net/gml">\n'
    end = b'</gml:TriangulatedSurface>\n'
    raw = header + triangle() + triangle(4) + end
    source, crop = tmp_path / "member.gz", tmp_path / "crop.gml"
    source.write_bytes(gzip.compress(raw))
    stats = clip_tin(source, crop, [0, 0, 1, 1])
    assert stats["total_triangles"] == 2
    assert stats["retained_triangles"] == 1
    assert stats["decompressed_bytes"] == len(raw)
    assert crop.read_bytes() == header + triangle() + end
    z, conflict = source_tin(crop, np.array([[0.25]]), np.array([[0.5]]))
    np.testing.assert_equal(z, [[12.5]])
    assert conflict == 0
    with pytest.raises(ValueError, match="omits 1"):
        source_tin(crop, np.array([[0.8]]), np.array([[0.8]]))


def test_array_identity_tracks_axis_order_and_dtype():
    values = np.arange(4, dtype=np.int16).reshape(2, 2)
    assert array_identity(values) != array_identity(values[::-1])
    assert array_identity(values) != array_identity(values.astype(np.int32))
