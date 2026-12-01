"""Exact-artifact review preparation for a fully covered Tama mosaic."""

from pathlib import Path
import re
import shutil

import rasterio

from ouem.consumers.source_h_standard import Watch
from ouem.native.building.source_h_geometry import require
from ouem.native.terrain import inspect_dem, sha256_file
from ouem.real_komae_source_h import write
from ouem.tama_dem_mosaic import PROFILE, STANDARD_NODATA, VERTICAL_NAME, VERTICAL_SOURCE

SCHEMA = "ouem-derived-tama-standard-terrain/v0.1"


def prepare(root, mosaic_locator, mosaic_sha, output):
    """Bind original receipts and approved mosaic candidate without relabelling RAW."""
    watch = Watch(root)
    mosaic = watch.capture("mosaic", mosaic_locator, mosaic_sha, json_data=True)
    require(mosaic["profile"] == PROFILE and mosaic["status"] == "COMPLETED"
            and mosaic["formal_acceptance"] == "NOT_VERIFIED", "derived", "completed candidate profile required")
    qa, grid, vertical = (mosaic[k] for k in ("qa", "grid", "vertical_reference"))
    require(vertical == dict(status="source-declared", name=VERTICAL_NAME, source=VERTICAL_SOURCE)
            and qa["readback"] == "PASS" and qa["valid"] == qa["cells"] == grid["width"]*grid["height"]
            and all(qa[k] == 0 for k in ("gap_cells", "overlap_cells", "invalid_cells")),
            "derived", "candidate QA or vertical declaration differs")
    tiles = {r["tile"]: r for r in mosaic["tiles"]}
    require(tiles and len(tiles) == len(mosaic["tiles"]) and set(mosaic["inputs"]) == {"receipt", *tiles}
            and sum(r["valid_cells"] for r in tiles.values()) == qa["valid"], "derived", "source inventory differs")
    refs = mosaic["inputs"]
    receipt = watch.capture("receipt", refs["receipt"]["path"], refs["receipt"]["sha256"],
                            refs["receipt"]["size_bytes"], json_data=True)
    for key, tile in tiles.items():
        original = [r for r in receipt if r["tile"] == key]
        ref = refs[key]
        require(original == [tile["acquisition"]] and all(tile["acquisition"][k] == ref[k] for k in ("path", "sha256"))
                and ref["size_bytes"] == tile["acquisition"]["bytes"], key, "receipt and mosaic sources differ")
        watch.capture(key, ref["path"], ref["sha256"], ref["size_bytes"])
    parent = Path(mosaic_locator).parent
    for name in ("terrain_candidate.tif", "terrain_source_tile.tif"):
        ref = mosaic["outputs"][name]
        watch.capture(name, (parent/name).as_posix(), ref["sha256"], ref["size_bytes"])
    candidate = watch.resolve((parent/"terrain_candidate.tif").as_posix())
    data = inspect_dem(candidate)
    require((data["horizontal_crs"], data["dtype"], data["source_nodata"], data["pixel_size"])
            == ("EPSG:6677", "float32", STANDARD_NODATA, [.5, .5])
            and data["transform"] == grid["transform"] and data["extent"] == grid["bounds"]
            and data["valid_cells"] == qa["valid"] and data["nodata_cells"] == 0,
            "derived", "nonconforming mosaic raster")
    with rasterio.open(candidate) as src:
        require(src.tags().get("VERTICAL_REFERENCE_STATUS") == vertical["status"]
                and src.tags().get("VERTICAL_REFERENCE") == vertical["name"]
                and src.scales == (1.,) and src.offsets == (0.,) and src.units == ("m",), "derived", "invalid terrain tags")
    out = Path(output)
    out.mkdir()
    standard = out/"terrain_standard.tif"
    shutil.copyfile(candidate, standard)
    digest = sha256_file(standard)
    require(digest == mosaic["outputs"]["terrain_candidate.tif"]["sha256"], "derived", "Standard bytes differ from validated mosaic")
    watch.unchanged()
    report = dict(schema=SCHEMA, origin="derived_mosaic", candidate_manifest_sha256=mosaic_sha,
        standard=dict(sha256=digest, crs="EPSG:6677", resolution=[.5,.5], dtype="float32", nodata=STANDARD_NODATA),
        vertical_reference=vertical, validation=dict(grid_preserved=True, elevations_preserved=True, mask_preserved=True),
        derived_inputs=watch.identities, science="NOT_VERIFIED")
    write(out/"terrain_standard.tif.manifest.json", report)
    return report


def check_acceptance(record, manifest_path, acceptance):
    """A legacy acceptance for the same TIFF bytes cannot authorize this profile."""
    digest = sha256_file(Path(manifest_path))
    def field(label, value):
        return re.search(r"\|\s*"+re.escape(label)+r"\s*\|\s*`"+re.escape(value)+r"`\s*\|", acceptance)

    require(record.get("origin") == "derived_mosaic" and record["validation"].get("mask_preserved") is True
            and field("Derived profile", SCHEMA) and field("Derived manifest SHA-256", digest)
            and field("Mosaic manifest SHA-256", record["candidate_manifest_sha256"]),
            "derived acceptance", "exact derived profile and both manifests must be accepted")
