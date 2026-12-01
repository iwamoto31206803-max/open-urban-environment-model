import json

import pytest

from ouem import derived_tama_terrain as derived
from ouem import tama_dem_mosaic as mosaic
from test_tama_dem_mosaic import inputs


def test_derived_review_reuses_bytes_and_binds_acceptance(tmp_path):
    options = inputs(tmp_path)
    mosaic.run(**options)
    candidate = tmp_path/"out/manifest.json"
    sha = derived.sha256_file(candidate)
    output = tmp_path/"derived"
    record = derived.prepare(tmp_path, "out/manifest.json", sha, output)
    manifest = output/"terrain_standard.tif.manifest.json"
    assert record["origin"] == "derived_mosaic"
    assert (output/"terrain_standard.tif").read_bytes() == (tmp_path/"out/terrain_candidate.tif").read_bytes()
    with pytest.raises(ValueError, match="both manifests"):
        derived.check_acceptance(record, manifest, "| Status | **ACCEPTED** |")
    acceptance = (f"| Derived profile | `{derived.SCHEMA}` |\n"
                  f"| Mosaic manifest SHA-256 | `{sha}` |\n"
                  f"| Derived manifest SHA-256 | `{derived.sha256_file(manifest)}` |\n")
    derived.check_acceptance(record, manifest, acceptance)
    manifest.write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ValueError, match="both manifests"):
        derived.check_acceptance(record, manifest, acceptance)


def test_derived_review_rejects_changed_lookup(tmp_path):
    opts = inputs(tmp_path)
    mosaic.run(**opts)
    candidate = tmp_path/"out/manifest.json"
    with (tmp_path/"out/terrain_source_tile.tif").open("ab") as stream:
        stream.write(b"changed")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        derived.prepare(tmp_path, "out/manifest.json", derived.sha256_file(candidate), tmp_path/"derived")
    assert not (tmp_path/"derived").exists()
