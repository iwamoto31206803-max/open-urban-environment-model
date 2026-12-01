"""Build a bounded scene from explicit verified Mixed-LoD members and Envelope."""

import argparse
import json
from pathlib import Path
import time

from ouem import height_envelope as env
from ouem.derived_tama_terrain import SCHEMA as TERRAIN_SCHEMA
from ouem.consumers.source_h_standard import Watch
from ouem.kunitachi_candidate_a import RASTERS, capture, run_bound
from ouem.mixed_lod_members import load_members
from ouem.native.building.source_h_geometry import require


def bind(root, configuration):
    watch = Watch(root)
    settings = capture(watch, "configuration", configuration, None, as_json=True)
    domain, target = tuple(settings["domain"]), tuple(settings["target"])
    ready = watch.capture("readiness", *settings["readiness"], json_data=True)
    require(ready["processing"] == list(domain) and ready["target"] == list(target), "inputs", "readiness extents differ")
    ref, envelope_sha = settings["envelope"]
    envelope = watch.capture("envelope", ref, envelope_sha, json_data=True)
    grid = env.GridSpec(domain)
    require(envelope["status"] == "COMPLETED" and envelope["grid_spec"] == json.loads(json.dumps(grid.metadata()))
            and envelope["cr_model"] == env.ConstantCR(.60).specification()
            and envelope["qa"]["state_counts"]["valid"] == grid.width*grid.height,
            "Envelope", "reviewed CRS, grid, model and complete support required")
    sources = {key: capture(watch, key, item["path"], item["sha256"])
               for key, item in envelope["input_files"].items()}
    require(env.read_json(sources["terrain_manifest"])["schema"] == TERRAIN_SCHEMA,
            "Terrain", "derived Terrain record required")
    rasters = [watch.capture(name, (Path(ref).parent/name).as_posix(), envelope["outputs"][name]["sha256"])
               for name in RASTERS]
    features, ids, identity, members = load_members(watch, settings["member_receipts"], domain, target,
        extend_context=settings.get("extend_context", False))
    require(features.keys() == ready["buildings"].keys()
            and ids == {k for k,r in ready["buildings"].items() if r["target"]}
            and len(ids) == ready["target_all_full"], "Building", "actual member inventory differs from saved readiness")
    return watch, settings, grid, sources, rasters, features, ids, identity, members


def run(root, configuration, output):
    start = time.perf_counter()
    watch, settings, grid, sources, rasters, features, ids, identity, members = bind(root, configuration)
    out = Path(output).resolve()
    require(not any(out in watch.resolve(r["path"]).parents for r in watch.identities.values()),
            "Output", "output may not contain an input artifact")
    return run_bound(watch, grid, sources["terrain"], sources["chm"], rasters, features, ids, settings["envelope"][1], out,
        target=tuple(settings["target"]), schema="ouem-mixed-lod-canopy-scene/v0.1", start=start,
        building_sources=dict(records=identity, members=members), pointz=settings.get("pointz", True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--configuration", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(**vars(args))["counts"]))


if __name__ == "__main__":
    main()
