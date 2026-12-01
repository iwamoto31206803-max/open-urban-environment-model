import json

import numpy as np
import pytest
import rasterio
from affine import Affine

from ouem import tama_dem_mosaic as mosaic
from ouem.height_envelope import EnvelopeBlocked, GridSpec


def test_mosaic_grid_bounds_its_own_native_allocations():
    grid = mosaic.MosaicGrid((0., 0., 2200., 2200.), resolution=.5)
    assert (grid.width, grid.height) == (4400, 4400)
    assert GridSpec((0., 0., 2200., 2200.)).width == 2200
    with pytest.raises(EnvelopeBlocked, match="16 million"):
        GridSpec(grid.bounds, resolution=.5)
    with pytest.raises(EnvelopeBlocked, match="20 million"):
        mosaic.MosaicGrid((0., 0., 2300., 2300.), resolution=.5)


def inputs(root, *, east_x=1., bad=False):
    records = []
    for tile, x, values in (
        ("09LD1101", 0., [[0., 2.], [3., 4.]]),
        ("09LD1102", east_x, [[5., -9999. if bad else 6.], [7., 8.]]),
    ):
        path = root/(tile+".tif")
        with rasterio.open(path, "w", driver="GTiff", crs=6677, count=1, width=2, height=2,
                           dtype="float32", nodata=-9999., transform=Affine(.5, 0, x, 0, -.5, 1)) as ds:
            ds.write(np.array(values, dtype="float32"), 1)
        records.append(dict(tile=tile, path=path.name, url=mosaic.URL.replace("09LD3451", tile),
                            bytes=path.stat().st_size, sha256=mosaic.sha256_file(path)))
    receipt = root/"receipt.json"
    receipt.write_text(json.dumps(records), encoding="utf-8")
    return dict(root=root, receipt=receipt.name, receipt_sha=mosaic.sha256_file(receipt),
                tiles=[r["tile"] for r in reversed(records)], bounds=(0., 0., 2., 1.), output=root/"out")


def test_copy_crop_preserves_values_zero_and_tile_seam(tmp_path):
    options = inputs(tmp_path)
    options["bounds"] = (0., .5, 1.5, 1.)
    report = mosaic.run(**options)
    assert report["status"] == "COMPLETED" and report["formal_acceptance"] == "NOT_VERIFIED"
    assert report["qa"]["valid_zero"] == 1
    assert [item["tile"] for item in report["tiles"]] == ["09LD1101", "09LD1102"]
    with rasterio.open(options["output"]/"terrain_candidate.tif") as ds:
        assert ds.transform == Affine(.5, 0, 0, 0, -.5, 1)
        assert ds.read(1).tolist() == [[0., 2., 5.]]
        assert ds.read_masks(1).tolist() == [[255, 255, 255]]
    with rasterio.open(options["output"]/"terrain_source_tile.tif") as ds:
        assert ds.read(1).tolist() == [[1, 1, 2]]
    with pytest.raises(FileExistsError):
        mosaic.run(**options)


@pytest.mark.parametrize(("case", "message"), [
    ("phase", "tile phase"), ("overlap", "positive-area overlap"), ("gap", "uncovered crop"),
    ("nodata", "invalid required Terrain support"), ("missing", "missing or duplicate acquisition record"),
    ("changed", "SHA-256 mismatch"),
])
def test_mosaic_rejects_unverified_support(tmp_path, case, message):
    opts = inputs(tmp_path, east_x={"phase": 1.25, "overlap": .5, "gap": 1.5}.get(case, 1.), bad=case == "nodata")
    if case == "missing":
        opts["tiles"].append("09LD1103")
    if case == "changed":
        path = tmp_path/"09LD1102.tif"
        data = path.read_bytes()
        path.write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
    with pytest.raises(ValueError, match=message):
        mosaic.run(**opts)
    assert not (opts["output"]/"manifest.json").exists()
    assert json.loads((opts["output"]/"failure.json").read_bytes())["status"] == "BLOCKED"
