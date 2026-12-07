import pytest

from integration.run_r4b3_kunitachi import copy_input
from ouem.r1_base_city import sha


def test_stage_copy_preserves_exact_bytes_and_will_not_replace_existing_output(tmp_path):
    source = tmp_path/"source.gml"
    target = tmp_path/"udx"/"dem"/"staged.gml"
    source.write_bytes(b"<gml>\r\n  original bytes\r\n</gml>")
    expected = sha(source)
    assert copy_input(source, target, expected) == expected
    assert target.read_bytes() == source.read_bytes()
    with pytest.raises(FileExistsError):
        copy_input(source, target, expected)
    assert sha(target) == expected


def test_stage_copy_rejects_a_changed_source_before_writing(tmp_path):
    source = tmp_path/"source.gml"
    target = tmp_path/"stage"/"target.gml"
    source.write_bytes(b"pinned")
    expected = sha(source)
    source.write_bytes(b"edited")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        copy_input(source, target, expected)
    assert not target.parent.exists()
