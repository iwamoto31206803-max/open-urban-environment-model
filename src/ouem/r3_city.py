"""Build or reuse a bounded 1 m Base City and run fixed CPU B1/B2."""

import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from pyproj import Transformer

from ouem.b1_conditions import B1
from ouem.b2_metrics import METRIC, SETTINGS
from ouem.r1_base_city import DEFAULT_VOXEL_RAM_MB, rectangle, run as build_base, sha, snapshot, source_tin, write
from ouem.r1_base_city_audit import frames
from ouem.r2_canopy_trial import (
    CR, PRESENT, RELEASE, TREE, assert_pair, boundary_diagnostic, classify, compare_placement,
    identify, require, source_sample, verify_footprint, write_gis,
)
from ouem.r2_cpu_evaluation import (
    QUANTITIES, check_runtime, evaluate, matched_observers, photo_dates, plot_evaluation,
    read_back as read_gis, statistics, validate_maps,
)
from ouem.runtime import memory_bytes

GIS = QUANTITIES | {"roi": "central half of each model axis"}
SETTINGS_BASE = dict(meshsize=1., dem_source="CityGML Terrain", land_cover_source="CityGML",
                     canopy_height_source="Static", static_tree_height=0., use_3d_voxelizer=True,
                     building_lod=None, flatten_water_dem=False, include_bridges=False,
                     buffer_meters=20., voxelization_mode="inclusive")


def load_config(path):
    config = json.loads(path.read_text(encoding="utf-8"))
    bounds = np.asarray(config["bounds_6677"], dtype=float)
    require(bounds.shape == (4,) and np.isfinite(bounds).all() and (bounds[2:] > bounds[:2]).all()
            and np.equal((bounds[2:] - bounds[:2]) % 1, 0).all(),
            "EPSG:6677 bounds must have positive integral 1 m dimensions")
    voxel_ram_limit(config)
    return config, bounds.tolist()


def voxel_ram_limit(config):
    """Read the experiment's finite int16 allocation limit in MiB."""
    value = config.get("max_voxel_ram_mb", DEFAULT_VOXEL_RAM_MB)
    require(type(value) in (int, float) and DEFAULT_VOXEL_RAM_MB <= value <= 1024,
            "max_voxel_ram_mb must be a finite number from 256 to 1024 MiB")
    return float(value)


def load_base(run, bounds, *, max_voxel_ram_mb=DEFAULT_VOXEL_RAM_MB):
    from voxcity.io import load_h5

    path = run / "manifest.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    require(manifest["analysis_bounds_6677"] == bounds and manifest["south_up"],
            "Saved Base City AOI or orientation differs from the scene configuration")
    require(all(manifest["settings"].get(key) == value for key, value in SETTINGS_BASE.items()),
            "Saved Base City settings are outside the fixed R3 path")
    require(manifest["settings"].get("max_voxel_ram_mb", DEFAULT_VOXEL_RAM_MB) == max_voxel_ram_mb,
            "Saved Base City allocation limit differs from the scene configuration")
    model = run / "model.h5"
    inputs = dict(base_manifest=identify(path), base_model=identify(model, manifest["outputs"]["model.h5"]))
    base = load_h5(model)
    xmin, ymin, xmax, ymax = bounds
    classes = base.voxels.classes
    require(list(classes.shape) == manifest["shape"] and str(classes.dtype) == manifest["dtype"]
            and classes.shape[:2] == (ymax-ymin, xmax-xmin) and base.voxels.meta.meshsize == 1.
            and not (classes == TREE).any(), "Saved Base City grid or occupancy differs")
    require(base.extras["voxel_min_z"] == manifest["z0"], "Saved Base City vertical origin differs")
    require(base.extras.get("max_voxel_ram_mb", DEFAULT_VOXEL_RAM_MB) == max_voxel_ram_mb,
            "Saved Base City allocation limit differs from the HDF5 metadata")
    np.testing.assert_array_equal(base.extras["rectangle_vertices"], rectangle(bounds))
    return base, manifest, inputs


def inputs_for_placement(config, base, staged):
    receipt_path = Path(config["chm_receipt"])
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    require(receipt["status"] == "COMPLETED" and receipt["source"]["provider_release"] == RELEASE
            and len(receipt["tiles"]) == 1, "A completed single-tile Meta CHMv2 receipt is required")
    tile, = receipt["tiles"]
    chm, dates = Path(config["chm_tile"]), Path(config["image_dates"])
    require(chm.stem == tile["quadkey"], "CHMv2 tile identifier differs from the receipt")
    dataset = Path(config["dataset"])
    tin_members = [name for name in staged if name.startswith("udx/dem/")]
    require(len(tin_members) == 1, "This path requires a single staged PLATEAU TIN member")
    tin_file = dataset/tin_members[0]
    inputs = dict(chm_receipt=identify(receipt_path), chm=identify(chm, tile["sha256"]),
                  image_dates=identify(dates, config["image_dates_sha256"]),
                  staged_tin=identify(tin_file, staged[tin_members[0]]),
                  staged_receipt=identify(dataset/"inputs.json"))
    staged_receipt = json.loads((dataset/"inputs.json").read_text(encoding="utf-8"))
    require(staged_receipt["staged"] == staged, "Staged input identities differ from the saved Base City")
    _, (lon, lat), frame, local = frames(base)
    footprint = verify_footprint(chm, frame, local)
    tin, conflict = source_tin(tin_file, lon, lat)
    require(conflict <= 1e-6, f"Ambiguous original TIN elevation: {conflict} m")
    spatial = classify(source_sample(chm, lon, lat), tin)
    require(spatial["absolute_valid"].all(), "Unknown CHMv2 or unsupported terrain blocks evaluation")
    easting, northing = Transformer.from_crs(4326, 6677, always_xy=True).transform(lon, lat)
    spatial.update(lon=lon, lat=lat, easting=easting, northing=northing)
    source = dict(chm_release=RELEASE, tile=tile["quadkey"], chm_url=tile["url"],
                  date_url=receipt["source"]["prefix"] + f"/metadata/{tile['quadkey']}.geojson",
                  image_date_counts=photo_dates(dates, lon, lat), footprint=footprint,
                  source_tin_overlap_spread_m=conflict)
    return spatial, inputs, source


def base_stage(config, bounds, source_audit, out):
    runtime = check_runtime(source_audit)
    limit = voxel_ram_limit(config)
    build_base(Path(config["dataset"]), out, bounds=bounds, source_ids=(), max_voxel_ram_mb=limit)
    load_base(out, bounds, max_voxel_ram_mb=limit)
    write(out/"runtime.json", runtime)


def occupied_tree_edges(tree, z0):
    """Return the lower and upper TREE edges without a 3D index array."""
    occupied = tree.any(axis=2)
    lower = tree.argmax(axis=2)
    upper = tree.shape[2] - tree[:, :, ::-1].argmax(axis=2)
    return np.where(occupied, z0 + lower, np.nan), np.where(occupied, z0 + upper, np.nan)


def run(config_path, config, bounds, source_audit, base_dir, out):
    import matplotlib
    matplotlib.use("Agg")
    from voxcity.io import save_h5
    from voxcitygml import reapply_canopy

    started = perf_counter()
    runtime = check_runtime(source_audit)
    limit = voxel_ram_limit(config)
    base, manifest, inputs = load_base(base_dir, bounds, max_voxel_ram_mb=limit)
    spatial, source_inputs, provenance = inputs_for_placement(config, base, manifest["staged"])
    inputs.update(source_inputs, config=identify(config_path), upstream_audit=identify(source_audit))
    current, absent, placement, grids, tin_diagnostic = compare_placement(base, spatial, reapply_canopy)
    del base, tin_diagnostic
    observer = matched_observers(current, absent, spatial)
    boundary, support = boundary_diagnostic(current, grids | observer, spatial)
    roi = support["roi"]
    require((observer["observer_valid"] & roi).any(), "There are no common observers in the central ROI")
    z0 = current.extras["voxel_min_z"]
    tree_bottom, tree_top = occupied_tree_edges(current.voxels.classes == TREE, z0)
    present = spatial["horizontal"] == PRESENT
    geometry = dict(tree=grids["tree_columns"],
                    placement_z_top=np.where(present, grids["ground_or_fallback_z"] + spatial["hag_top"], np.nan),
                    placement_z_bottom=np.where(present, grids["ground_or_fallback_z"] + spatial["hag_bottom"], np.nan),
                    occupied_tree_z_bottom=tree_bottom, occupied_tree_z_top=tree_top)
    prepared = perf_counter() - started
    out.mkdir(parents=True, exist_ok=False)
    maps, timings = evaluate(current, absent, observer["observer_valid"])
    all_arrays = spatial | grids | geometry | observer | support | maps
    np.savez_compressed(out/"diagnostics.npz", **all_arrays)
    gis_errors = {name: write_gis(out/f"{name}.tif", all_arrays[name], spatial["easting"], spatial["northing"],
                                 quantity=quantity) for name, quantity in GIS.items()}
    plot_evaluation(out, maps, geometry, observer, roi, grids["building"])
    for name, scene in (("current", current), ("no_canopy", absent)):
        save_h5(out/f"{name}.h5", scene)
    for identity in inputs.values():
        identify(Path(identity["path"]), identity["sha256"])
    sections = {name: snapshot(scene) for name, scene in (("current", current), ("no_canopy", absent))}
    write(out/"report.json", dict(
        inputs=inputs, source=provenance, staged_plateau=manifest["staged"], runtime=runtime,
        bounds_6677=bounds, read_buffer_m=manifest["settings"]["buffer_meters"], model_shape=list(current.voxels.classes.shape),
        max_voxel_ram_mb=limit,
        voxel_min_z=z0, cr=CR, placement=placement, scenario_snapshots=sections, boundary=boundary,
        conditions=dict(b1=B1, b2=SETTINGS, b2_metric=METRIC, numba_threads=2),
        statistics=statistics(maps, observer, roi, roi_name="central_half"),
        timings_seconds=dict(input_and_placement=prepared, **timings), wall_seconds=perf_counter()-started,
        peak_working_set_bytes=memory_bytes(peak=True), display_affine_max_error_m=gis_errors,
        codes={name: sha(Path(__file__).with_name(name)) for name in
               ("r3_city.py", "r1_base_city.py", "r1_base_city_audit.py", "r2_canopy_trial.py",
                "r2_cpu_evaluation.py", "b1_conditions.py", "b2_metrics.py", "height_envelope.py",
                "runtime.py", "runtime_evidence.py")},
        outputs={path.name: identify(path) for path in sorted(out.iterdir())},
        scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED"))


def read(out):
    from voxcity.io import load_h5

    report = json.loads((out/"report.json").read_text(encoding="utf-8"))
    source = report["inputs"]["base_model"]
    identify(Path(source["path"]), source["sha256"])
    base = load_h5(Path(source["path"]))
    current, absent = (load_h5(out/f"{name}.h5") for name in ("current", "no_canopy"))
    assert_pair(base, current, absent)
    with np.load(out/"diagnostics.npz") as arrays:
        for name, scene in (("current", current), ("no_canopy", absent)):
            actual = json.loads(json.dumps(snapshot(scene)))
            require(actual == report["scenario_snapshots"][name], f"HDF5 readback differs: {name}")
            _, (lon, lat), _, _ = frames(scene)
            np.testing.assert_array_equal(lon, arrays["lon"])
            np.testing.assert_array_equal(lat, arrays["lat"])
        matched_observers(current, absent, arrays, arrays)
        maps = {key: arrays[key] for key in GIS if key.startswith(("b1_", "b2_"))
                and key not in ("b1_clears_known_top", "b2_box_side_fraction")}
        reduction = validate_maps(maps, arrays["observer_valid"])
        np.testing.assert_array_equal(reduction, maps["b1_reduction"])
    read_gis(out, quantities=GIS)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, args in (("base", ("config", "source_audit", "out")),
                       ("run", ("config", "source_audit", "base", "out")), ("read", ("out",))):
        entry = commands.add_parser(name)
        for arg in args:
            entry.add_argument(arg, type=Path)
    args = parser.parse_args()
    if args.command == "read":
        read(args.out)
        return

    def reject_network(event, _):
        if event in {"socket.connect", "socket.getaddrinfo"}:
            raise RuntimeError("R3 uses staged local inputs")
    sys.addaudithook(reject_network)

    config, bounds = load_config(args.config)
    if args.command == "base":
        base_stage(config, bounds, args.source_audit, args.out)
    else:
        run(args.config, config, bounds, args.source_audit, args.base, args.out)


if __name__ == "__main__":
    main()
