"""Run the reviewed, building-free Kunitachi TREE pilot on saved inputs."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import rasterio

from ouem import height_envelope as env
from ouem.canopy_height_candidate import effective_hag, map_envelope_fields, meta_presence_fields
from ouem.komae_integration import voxcity_provenance
from ouem.native.building.source_h_geometry import GeometryValidationError, require
from ouem.real_komae_solar import integrate_common_canopy, sample_canopy
from ouem.real_komae_voxel import build_terrain_only_base


BOUNDS = (-35032, -33782, -34968, -33718)
ENVELOPE = Path("data/work/kunitachi-height-envelope-64m-adbab2002b72415488aea00c4b8897ce")
MANIFEST_SHA = "225b08771af223152151f8b39c27a006f295cf214a46aeb6f5d90f64aab1437d"
FINGERPRINT = "0a41606c0e5bae713cc81d9bb0cabd4c5c1257caf0ab26af81e50572429023fc"
DEM_SHA = "e361663312a7d2c72308ba6a97bbf67411b7d0fffdefa871301684821147c124"
PROFILE = "meta_estimated_canopy_hag"
TIFFS = ("canopy_top_z.tif", "canopy_bottom_z.tif", "height_envelope_state.tif")
SOURCE_KEYS = ("chm", "acquisition_record", "chm_evidence", "terrain", "terrain_manifest",
               "terrain_acceptance")
STABLE_KEYS = ("schema", "scope", "inputs", "source_semantics", "grid_spec", "sampling",
               "cr_model", "state_encoding", "float_nodata", "qa", "source_rasters", "outputs")


def bound_inputs(root):
    manifest_path = root / ENVELOPE / "height_envelope_manifest.json"
    require(env.sha256(manifest_path) == MANIFEST_SHA, "Envelope", "manifest SHA mismatch")
    manifest = env.read_json(manifest_path)
    require((manifest["status"], manifest["schema"], manifest["scope"]) ==
            ("COMPLETED", "ouem-height-envelope-poc/v0.1",
             "EXPERIMENTAL_PARTIAL_NOT_STANDARD_CANOPY_ACCEPTANCE"),
            "Envelope", "unexpected status/schema/scope")
    stable = {key: manifest[key] for key in STABLE_KEYS}
    fingerprint = hashlib.sha256(json.dumps(stable, sort_keys=True, allow_nan=False).encode()).hexdigest()
    require(fingerprint == manifest["reproducibility_sha256"] == FINGERPRINT,
            "Envelope", "fingerprint mismatch")
    records = manifest["input_files"]
    require(set(records) == set(manifest["inputs"]) ==
            {*SOURCE_KEYS, "study_area", "evidence_snapshot"}, "Envelope", "unexpected input inventory")
    paths = {key: Path(record["path"]).resolve(strict=True) for key, record in records.items()}
    for key, path in paths.items():
        require(path.is_relative_to(root) and path.is_file(), "Envelope", f"input outside data root: {key}")
        record = records[key]
        require(path.stat().st_size == record["bytes"] and
                env.sha256(path) == record["sha256"] == manifest["inputs"][key],
                "Envelope", f"input identity mismatch: {key}")
    require(manifest["inputs"]["terrain"] == DEM_SHA, "Terrain", "unexpected accepted DEM SHA")
    semantics = env.validate_sources(*(paths[key] for key in SOURCE_KEYS))
    snapshot = semantics.pop("snapshot")
    require(Path(snapshot["path"]).resolve() == paths["evidence_snapshot"] and
            semantics == manifest["source_semantics"], "Envelope", "source evidence differs")
    grid = env.GridSpec.from_study_area(paths["study_area"])
    require(grid.bounds == BOUNDS and grid.epsg == 6677 and grid.resolution == 1.0 and
            manifest["grid_spec"] == json.loads(json.dumps(grid.metadata())) and
            manifest["sampling"] == {"chm": "nearest", "dem": "nearest"} and
            manifest["cr_model"] == env.ConstantCR(.60).specification(),
            "Envelope", "unexpected grid, sampling or CR")
    require(set(manifest["outputs"]) == set(TIFFS), "Envelope", "unexpected raster inventory")
    rasters = [manifest_path.parent / name for name in TIFFS]
    for idx, path in enumerate(rasters):
        entry = manifest["outputs"][path.name]
        require(path.resolve().is_relative_to(root) and
                entry == {"filename": path.name, "sha256": env.sha256(path), "bytes": path.stat().st_size},
                "Envelope", f"output identity mismatch: {path.name}")
        with rasterio.open(path) as ds:
            state = idx == 2
            require(ds.crs.to_epsg() == 6677 and ds.shape == (grid.height, grid.width)
                    and ds.count == 1 and ds.transform == grid.transform
                    and ds.dtypes == (("uint8",) if state else ("float32",))
                    and ds.nodata == (None if state else -9999.),
                    "Envelope", f"raster metadata differs: {path.name}")
    return grid, paths, rasters, manifest_path, manifest


def run(data_root, output):
    root = Path(data_root).resolve(strict=True)
    output = Path(output).absolute()
    require(not output.exists() and not output.is_symlink() and output.parent.is_dir(), "Output", "use a new directory under an existing parent")
    with rasterio.Env(GDAL_PAM_ENABLED="NO"):
        grid, paths, rasters, source_manifest, manifest = bound_inputs(root)
        require(not any(output.resolve().is_relative_to(p.parent) or p.is_relative_to(output.resolve())
                        for p in (*paths.values(), *rasters)), "Output", "output overlaps the input artifacts")
        engine = voxcity_provenance()
        require(engine["verified"], "VoxCity", engine.get("reason", "pinned installation not verified"))
        base, ground, segments, d0, numba, base_qa = build_terrain_only_base(paths["terrain"], grid.bounds)
        x, y = ground["centre_x"], ground["centre_y"]
        require(x.shape == y.shape == base.shape[:2] and x.ndim == 2 and
                np.all(np.diff(y, axis=0) > 0) and np.all(np.diff(x, axis=1) > 0),
                "Grid", "unexpected actual u/v centre orientation")
        chm = env.sample_raster(paths["chm"], grid)
        presence = map_envelope_fields(grid, meta_presence_fields(chm, effective_hag(chm)),
                                       x, y, centre_epsg=6677)
        aligned = sample_canopy(rasters, x, y)
        current, control, tree, high, low, tree_qa = integrate_common_canopy(
            base, ground, segments, presence, aligned["top"], aligned["bottom"], aligned["valid"], d0,
            profile=PROFILE, provenance=MANIFEST_SHA, numba=numba, terrain_only=True)

        placed = tree.any(axis=2)
        present, absent = presence["present"], presence["absent"]
        require(not placed[absent].any() and not (placed & ~present).any(),
                "TREE", "placement contradicts modelled presence")
        unplaced = int((present & ~placed).sum())
        collapsed = int((present & ~aligned["candidate"]).sum())
        below = tree_qa["below_effective_ground_excluded_columns"]
        rounded = tree_qa["zero_after_rounding_columns"]
        unresolved = unplaced - collapsed - below - rounded
        require(unresolved == 0, "TREE", "part of the model-positive unplaced count is unexplained")

        arrays = {key: ground[key] for key in ("centre_x", "centre_y", "centre_lon", "centre_lat",
                                              "terrain_H", "effective_ground_H", "ground_indices")}
        arrays.update(base=base, current=current, no_canopy=control, tree=tree, **presence,
                      top=aligned["top"], bottom=aligned["bottom"], state=aligned["state"],
                      valid=aligned["valid"], relative_top=high, relative_bottom=low)
        # Recheck saved sources before making any published result visible.
        bound_inputs(root)
        output.mkdir(exist_ok=False)
        bundle = output / "voxels.npz"
        with bundle.open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        with np.load(bundle, allow_pickle=False) as saved:
            require(set(saved.files) == set(arrays), "Output", "array inventory changed on readback")
            for key, expected in arrays.items():
                actual = saved[key]
                require(actual.dtype == expected.dtype and np.array_equal(actual, expected),
                        "Output", f"array differs on readback: {key}")
        report = {
            "status": "COMPLETED", "scope": "EXPERIMENTAL_TERRAIN_ONLY_TREE",
            "scientific_validation": "NOT_VERIFIED", "formal_acceptance": "NOT_VERIFIED",
            "terrain_integration_ready": False,
            "grid": {"layout": "uv_m/SOUTH_UP", "centre_crs": "EPSG:6677",
                     "lonlat_crs": "EPSG:4326", "bounds": grid.bounds, "nominal_m": 1.0,
                     "shape": list(current.shape), "D0_H_m": d0},
            "classes": {"AIR": 0, "SURFACE_BARELAND": 1, "GROUND": -1, "TREE": -2, "BUILDING": -3},
            "inputs": {"envelope_manifest": env.file_record(source_manifest),
                       "envelope_fingerprint": FINGERPRINT, "pinned_sources": manifest["inputs"],
                       "envelope_rasters": manifest["outputs"], "source_semantics": manifest["source_semantics"]},
            "implementation": {"envelope": env.implementation_identity(),
                               "modules": {p.name: env.sha256(p) for p in (
                                   Path(__file__), Path(build_terrain_only_base.__code__.co_filename),
                                   Path(integrate_common_canopy.__code__.co_filename),
                                   Path(meta_presence_fields.__code__.co_filename))}},
            "engine": {**engine, "numba_available": numba},
            "qa": {"base": base_qa, "tree": tree_qa, "profile": PROFILE,
                   "present": int(present.sum()), "absent": int(absent.sum()),
                   "unknown": int(presence["unknown"].sum()), "mapped_height_valid": int(aligned["valid"].sum()),
                   "model_positive_unplaced": {"collapsed": collapsed, "below_ground": below,
                                               "rounding": rounded, "unresolved": unresolved}},
            "outputs": {"voxels.npz": {"sha256": env.sha256(bundle), "bytes": bundle.stat().st_size}},
            "arrays": {key: {"shape": array.shape, "dtype": str(array.dtype),
                             "sha256": hashlib.sha256(array.tobytes(order="C")).hexdigest()}
                       for key, array in arrays.items()},
            "repeat_run_reproducibility": "NOT_VERIFIED",
        }
        # Write the completion marker last and exclusively. Failure leaves the NPZ for diagnosis.
        payload = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
        with (output / "manifest.json").open("x", encoding="utf-8") as stream:
            stream.write(payload)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        run(args.data_root, args.output)
    except (OSError, ValueError, TypeError, KeyError, GeometryValidationError) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1
    print(f"COMPLETED: {args.output / 'manifest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
