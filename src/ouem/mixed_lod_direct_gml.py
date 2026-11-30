"""Select an individually acquired PLATEAU CityGML member for experimental preparation."""

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from pyproj import Transformer

from ouem import mixed_lod_selector as raw
from ouem.native.building.source_h_geometry import require

PROFILE = "experimental-raw-individual-plateau-citygml2-lod2-else-lod1-source-h/v0.1"


def select(gml, receipt, *, dataset_root, release, bounds):
    """Bind a saved per-file acquisition receipt and reuse whole-member validation."""
    raw._validate_selection(release, bounds)
    gml = Path(gml).resolve(strict=True)
    receipt = Path(receipt).resolve(strict=True)
    relative = gml.relative_to(Path(dataset_root).resolve(strict=True)).as_posix()
    require(gml.suffix == ".gml", "Direct GML", "individual .gml required")
    payload = receipt.read_bytes()
    entries = json.loads(payload)
    require(isinstance(entries, list) and all(isinstance(r, dict) for r in entries),
            "Receipt", "expected acquisition receipt list")
    matches = [r for r in entries if r.get("path") == relative]
    require(len(matches) == 1, "Receipt", "expected one record for the input relative path")
    entry = matches[0]
    url = urlsplit(entry.get("url", ""))
    source_path = PurePosixPath(url.path)
    require(url.scheme == "https" and url.hostname == "assets.cms.plateau.reearth.io"
            and source_path.parts[-4:] == (release, "udx", "bldg", gml.name),
            "Receipt", "PLATEAU distribution URL, release or member mismatch")
    require(all(isinstance(entry.get(key), str) and entry[key].strip()
                for key in ("started_at", "finished_at")), "Receipt", "missing acquisition times")
    size = gml.stat().st_size
    require(type(entry.get("bytes")) is int and entry["bytes"] == size
            and raw.digest(gml) == entry.get("sha256"), "Receipt", "GML size or SHA-256 mismatch")
    member = f"udx/bldg/{gml.name}"
    project = Transformer.from_crs(6668, 6677, always_xy=True)
    identity, records, geometries = raw._read_member(
        lambda: gml.open("rb"), member, size, bounds, project, set())
    require(identity["sha256"] == entry["sha256"], "Direct GML", "GML changed during selection")
    source = dict(kind="individual-gml", gml_path=str(gml), release=release,
                  members=[identity], receipt_path=str(receipt),
                  receipt_sha256=hashlib.sha256(payload).hexdigest(), acquisition=entry)
    manifest = raw._selection_manifest(source, bounds, records)
    manifest.update(profile=PROFILE, direct_entry_sha256=raw.digest(__file__))
    _verify(manifest)
    return manifest, geometries


def _verify(manifest):
    source = manifest["source"]
    require(raw.digest(source["gml_path"]) == source["members"][0]["sha256"]
            and raw.digest(source["receipt_path"]) == source["receipt_sha256"],
            "Direct GML", "GML or receipt changed during preparation", "INPUT_CHANGED")


def run(gml, receipt, *, dataset_root, release, bounds, output_dir):
    return raw._publish(output_dir, lambda: select(
        gml, receipt, dataset_root=dataset_root, release=release, bounds=bounds), _verify)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for flag in ("gml", "receipt", "dataset-root", "output-dir"):
        parser.add_argument("--" + flag, required=True, type=Path)
    parser.add_argument("--release", required=True)
    parser.add_argument("--bounds", required=True, type=float, nargs=4)
    args = parser.parse_args()
    try:
        result = run(args.gml, args.receipt, dataset_root=args.dataset_root,
                     release=args.release, bounds=args.bounds, output_dir=args.output_dir)
    except (OSError, ValueError) as exc:
        parser.exit(2, f"Direct GML selector FAILED: {exc}\n")
    print(json.dumps(result["counts"], sort_keys=True))


if __name__ == "__main__":
    main()
