"""Exercise the real caller with a synthetic saved Envelope bundle."""

import hashlib
import json

import numpy as np
import pytest

from ouem import height_envelope as env, kunitachi_terrain_tree as runner
from test_height_envelope import inputs  # Reuse the existing synthetic source bindings.


def test_saved_envelope_to_npz(tmp_path, inputs, monkeypatch, standard_voxcity_runtime):
    standard_voxcity_runtime(runner)
    from numba import get_num_threads, set_num_threads

    grid = env.GridSpec.from_study_area(inputs["study_area"])
    model = env.ConstantCR(.60)
    chm = env.sample_raster(inputs["chm"], grid)
    dem = env.sample_raster(inputs["terrain"], grid)
    top, bottom, state, qa = env.calculate(grid, chm, dem, model)
    semantics = env.validate_sources(*(inputs[key] for key in runner.SOURCE_KEYS))
    records = {name: env.file_record(path) for name, path in inputs.items()}
    records["evidence_snapshot"] = semantics.pop("snapshot")
    source = tmp_path / "synthetic_envelope"
    source.mkdir()
    outputs = {
        name: env.write_verified(source / name, values, grid, nodata,
                                 semantics["vertical_reference"]["name"])
        for name, values, nodata in zip(runner.TIFFS, (top, bottom, state), (-9999., -9999., None))
    }
    stable = {
        "schema": "ouem-height-envelope-poc/v0.1",
        "scope": "EXPERIMENTAL_PARTIAL_NOT_STANDARD_CANOPY_ACCEPTANCE",
        "inputs": {name: record["sha256"] for name, record in records.items()},
        "source_semantics": semantics, "grid_spec": grid.metadata(),
        "sampling": {"dem": "nearest", "chm": "nearest"}, "cr_model": model.specification(),
        "state_encoding": {"valid": 1}, "float_nodata": -9999., "qa": qa,
        "source_rasters": {"chm": chm.metadata, "dem": dem.metadata},
        "outputs": outputs,
    }
    fingerprint = hashlib.sha256(json.dumps(stable, sort_keys=True).encode()).hexdigest()
    manifest = source / "height_envelope_manifest.json"
    manifest.write_text(json.dumps(dict(stable, status="COMPLETED", input_files=records,
                                        reproducibility_sha256=fingerprint)), encoding="utf-8")
    monkeypatch.setattr(runner, "ENVELOPE", source.relative_to(tmp_path))
    monkeypatch.setattr(runner, "BOUNDS", grid.bounds)
    monkeypatch.setattr(runner, "MANIFEST_SHA", env.sha256(manifest))
    monkeypatch.setattr(runner, "FINGERPRINT", fingerprint)
    monkeypatch.setattr(runner, "DEM_SHA", stable["inputs"]["terrain"])

    # The staged source files are placed in their own data root. Save alongside
    # that root so the run never writes inside a referenced input directory.
    destination = tmp_path.parent / (tmp_path.name + "-tree-output")
    argv = ["--data-root", str(tmp_path), "--output", str(destination)]
    old_threads = get_num_threads()
    set_num_threads(min(2, old_threads))
    try:
        assert runner.main(argv) == 0
        report = env.read_json(destination / "manifest.json")
        bundle = destination / "voxels.npz"
        assert report["status"] == "COMPLETED" and report["repeat_run_reproducibility"] == "NOT_VERIFIED"
        assert report["outputs"]["voxels.npz"]["sha256"] == env.sha256(bundle)
        with np.load(bundle, allow_pickle=False) as result:
            assert set(result.files) == set(report["arrays"])
            assert result["centre_x"].shape == result["absent"].shape == (2, 4)
            assert not result["tree"][result["absent"]].any()
            np.testing.assert_array_equal(np.where(result["tree"], 0, result["current"]), result["no_canopy"])
        assert runner.main(argv) == 1
        assert env.sha256(bundle) == report["outputs"]["voxels.npz"]["sha256"]
        other = destination.with_name(destination.name + "-blocked")
        blocked = ["--data-root", str(tmp_path), "--output", str(other)]
        # A validly hashed but unsupported mapped domain must stop before output.
        original_mapper = runner.map_envelope_fields

        def unsupported(*args, **kwargs):
            fields = original_mapper(*args, **kwargs)
            fields["unknown"][0, 0] = True
            return fields

        with monkeypatch.context() as patch:
            patch.setattr(runner, "map_envelope_fields", unsupported)
            assert runner.main(blocked) == 1
        assert not other.exists()
        inputs["chm"].write_bytes(b"changed fixture")
        assert runner.main(blocked) == 1 and not other.exists()
    finally:
        set_num_threads(old_threads)
