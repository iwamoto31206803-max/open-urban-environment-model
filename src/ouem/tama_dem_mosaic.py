"""Build a fully supported experimental Tokyo Tama 0.5 m Terrain candidate."""

import argparse
import json
from pathlib import Path
import re
import time

import numpy as np
import rasterio
from rasterio.windows import Window

from ouem.acquire.tokyo_tama_dem import URL, VERTICAL_NAME, VERTICAL_SOURCE, LICENSE, TERMS
from ouem.consumers.source_h_standard import Watch
from ouem.height_envelope import GridSpec
from ouem.native.building.source_h_geometry import require
from ouem.native.terrain import inspect_dem, sha256_file
from ouem.real_komae_source_h import write
from ouem.standardize.terrain import STANDARD_NODATA

PROFILE = "ouem-tama-same-source-terrain-candidate/v0.1"
RESOLUTION = .5


class MosaicGrid(GridSpec):
    """Bound the aligned Float32 Terrain and UInt16 lookup allocations separately."""

    _MAX_CELLS = 20_000_000


def grid_index(offset):
    index = offset / RESOLUTION
    require(np.isfinite(index) and index == round(index), "mosaic.alignment", "tile phase differs from crop")
    return int(index)


def collect(watch, receipt_path, receipt_sha, tiles, grid):
    """Copy aligned source windows, assigning one tile code to every cell."""
    receipt = watch.capture("receipt", receipt_path, receipt_sha, json_data=True)
    require(isinstance(receipt, list) and all(isinstance(row, dict) for row in receipt),
            "mosaic.receipt", "expected a list of per-tile acquisition records")
    require(tiles and len(set(tiles)) == len(tiles) and len(tiles) <= np.iinfo(np.uint16).max,
            "mosaic.tiles", "explicit, unique tiles required")
    terrain = np.full((grid.height, grid.width), STANDARD_NODATA, dtype="float32")
    owners = np.zeros(terrain.shape, dtype="uint16")
    records = []
    for code, tile in enumerate(sorted(tiles), 1):
        require(re.fullmatch(r"09LD[0-9]{4}", tile) is not None, "mosaic.tiles", "invalid Tama tile ID")
        matches = [row for row in receipt if row.get("tile") == tile]
        require(len(matches) == 1, tile, "missing or duplicate acquisition record")
        entry = matches[0]
        require(entry["url"] == URL.replace("09LD3451", tile)
                and Path(entry["path"]).name == tile+".tif", tile, "source release or tile path differs")
        path = watch.capture(tile, entry["path"], entry["sha256"], entry["bytes"])
        metadata = inspect_dem(path)
        require(metadata["horizontal_crs"] == "EPSG:6677" and metadata["pixel_size"] == [.5, .5]
                and metadata["dtype"] == "float32", tile, "expected EPSG:6677, 0.5m Float32 north-up DEM")
        x0, _, _, y1 = metadata["extent"]
        left, top = grid_index(x0-grid.bounds[0]), grid_index(grid.bounds[3]-y1)
        x_start, y_start = max(0, left), max(0, top)
        x_end, y_end = min(grid.width, left+metadata["width"]), min(grid.height, top+metadata["height"])
        require(x_start < x_end and y_start < y_end, tile, "tile has no positive-area support in the crop")
        window = Window(x_start-left, y_start-top, x_end-x_start, y_end-y_start)
        destination = np.s_[y_start:y_end, x_start:x_end]
        overlap = int(np.count_nonzero(owners[destination]))
        require(overlap == 0, tile, f"positive-area overlap: {overlap} source cells")
        with rasterio.open(path) as src:
            require(src.driver == "GTiff" and src.scales == (1.,) and src.offsets == (0.,)
                    and src.units[0] in (None, "m", "metre", "meter"), tile, "unsupported source scale/offset/unit")
            block = src.read(1, window=window, masked=True)
        invalid = np.ma.getmaskarray(block) | ~np.isfinite(block.data) | (block.data == STANDARD_NODATA)
        require(not invalid.any(), tile, f"invalid required Terrain support: {int(invalid.sum())} cells")
        terrain[destination] = block.data
        owners[destination] = code
        records.append(dict(tile=tile, code=code, acquisition=entry, source=metadata,
            source_window=list(window.flatten()), destination_window=[x_start, y_start, x_end-x_start, y_end-y_start],
            valid_cells=int(block.size)))
    gaps = int(np.count_nonzero(owners == 0))
    require(gaps == 0, "mosaic.coverage", f"uncovered crop: {gaps} source cells")
    return terrain, owners, records


def write_raster(path, grid, array, nodata, tags):
    with rasterio.open(path, "w", driver="GTiff", crs=grid.epsg,
                       width=grid.width, height=grid.height, count=1, transform=grid.transform,
                       dtype=array.dtype, nodata=nodata, compress="deflate") as dst:
        dst.write(array, 1)
        dst.update_tags(OUEM_SCOPE=PROFILE, **tags)
        if array.dtype == np.dtype("float32"):
            dst.set_band_unit(1, "m")
    with rasterio.open(path) as src:
        saved = src.read(1)
        if array.dtype == np.dtype("float32"):
            same_values = np.array_equal(saved.view("uint32"), array.view("uint32"))
        else:
            same_values = np.array_equal(saved, array)
        require(src.crs.to_epsg() == grid.epsg and src.transform == grid.transform and src.shape == array.shape
                and src.dtypes == (str(array.dtype),) and src.nodata == nodata and same_values
                and (src.read_masks(1) == 255).all()
                and all(src.tags().get(key) == value for key, value in tags.items()),
                path.name, "raster values, mask, grid or tags differ on readback")
    return dict(sha256=sha256_file(path), size_bytes=path.stat().st_size, dtype=str(array.dtype), nodata=nodata)


def run(root, receipt, receipt_sha, tiles, bounds, output):
    start = time.perf_counter()
    watch = Watch(root)
    grid = MosaicGrid(tuple(bounds), resolution=RESOLUTION)
    out = Path(output).resolve()
    out.mkdir()
    try:
        with rasterio.Env(GDAL_PAM_ENABLED="NO"):
            dem, owners, records = collect(watch, receipt, receipt_sha, tiles, grid)
            terrain = write_raster(out/"terrain_candidate.tif", grid, dem, STANDARD_NODATA,
                                   dict(VERTICAL_REFERENCE_STATUS="source-declared", VERTICAL_REFERENCE=VERTICAL_NAME))
            lookup = write_raster(out/"terrain_source_tile.tif", grid, owners, 0, dict(QUANTITY="tile code; see manifest"))
        watch.unchanged()
        report = dict(profile=PROFILE, status="COMPLETED", formal_acceptance="NOT_VERIFIED",
            terrain_integration_ready=False, scientific_validation="NOT_VERIFIED", grid=grid.metadata(),
            vertical_reference=dict(status="source-declared", name=VERTICAL_NAME, source=VERTICAL_SOURCE),
            acquisition=dict(provider="Tokyo Metropolitan Government", dataset="Tokyo Digital Twin Tama 0.5 m ground grid / 2023 distribution",
                             license=LICENSE, terms=TERMS), inputs=watch.identities, tiles=records,
            qa=dict(cells=dem.size, valid=dem.size, gap_cells=0, overlap_cells=0, invalid_cells=0,
                    valid_zero=int(np.count_nonzero(dem == 0)), range_m=[float(dem.min()), float(dem.max())], readback="PASS"),
            copy_policy="native pixels only; no resampling, filling or precedence; mask retained; output NoData -9999",
            implementation_sha256=sha256_file(Path(__file__)),
            outputs={"terrain_candidate.tif": terrain, "terrain_source_tile.tif": lookup},
            elapsed_seconds=time.perf_counter()-start)
        pending = out/"manifest.pending.json"
        write(pending, report)
        pending.rename(out/"manifest.json")
        return report
    except Exception as exc:
        write(out/"failure.json", dict(profile=PROFILE, status="BLOCKED", error=str(exc)))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--receipt", required=True, help="receipt path relative to root")
    parser.add_argument("--receipt-sha", required=True)
    parser.add_argument("--tile", dest="tiles", action="append", required=True)
    parser.add_argument("--bounds", required=True, nargs=4, type=float)
    parser.add_argument("--output", required=True, type=Path)
    print(json.dumps(run(**vars(parser.parse_args()))["qa"]))


if __name__ == "__main__":
    main()
