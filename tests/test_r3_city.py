import json
from pathlib import Path
import subprocess
import sys

import pytest

from ouem.r3_city import SETTINGS_BASE, inputs_for_placement, load_base, load_config


@pytest.mark.parametrize(("scene", "size"), [("kunitachi", 96), ("komae", 120)])
def test_examples_use_the_same_configuration_shape(scene, size):
    config, (x0, y0, x1, y1) = load_config(Path("config/r3")/f"{scene}.json")
    assert x1 - x0 == y1 - y0 == size
    assert config["chm_tile"].endswith(".tif")
    assert len(config["image_dates_sha256"]) == 64


@pytest.mark.parametrize("bounds", [[1, 0, 0, 9], [0, 0, 5.5, 9], [0, 0, 9], [0, 0, 9, float("inf")]])
def test_invalid_1m_bounds_fail_before_loading_inputs(tmp_path, bounds):
    config = tmp_path/"scene.json"
    config.write_text(json.dumps({"bounds_6677": bounds}))
    with pytest.raises(ValueError, match="EPSG:6677 bounds"):
        load_config(config)


def test_base_cannot_be_reused_for_a_different_aoi(tmp_path):
    bounds = [0, 0, 8, 10]
    manifest = tmp_path/"manifest.json"
    manifest.write_text(json.dumps(dict(analysis_bounds_6677=bounds, south_up=True, settings=SETTINGS_BASE)))
    with pytest.raises(ValueError, match="AOI or orientation"):
        load_base(tmp_path, [4, 0, 12, 10])


def test_failed_acquisition_is_not_a_canopy_input(tmp_path):
    receipt = tmp_path/"failed.json"
    receipt.write_text(json.dumps({"status": "FAILED"}))
    with pytest.raises(ValueError, match="completed single-tile"):
        inputs_for_placement({"chm_receipt": str(receipt)}, None, {})


def test_fresh_r3_process_does_not_import_legacy_runners():
    repo = Path(__file__).resolve().parents[1]
    probe = """
import sys
sys.path.insert(0, 'src')
from ouem import r3_city
legacy = {'ouem.komae_integration', 'ouem.real_komae_solar', 'ouem.real_komae_voxel',
          'ouem.b2_gvi', 'ouem.gis_visualization'}
unexpected = legacy.intersection(sys.modules)
assert not unexpected, sorted(unexpected)
"""
    subprocess.run([sys.executable, "-B", "-c", probe], cwd=repo, check=True)
