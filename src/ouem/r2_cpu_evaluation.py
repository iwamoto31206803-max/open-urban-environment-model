"""Evaluate the saved R2 Kunitachi pair with the adopted CPU engine."""

import argparse
from importlib import metadata
import json
from pathlib import Path
import platform
import sys
from time import perf_counter

import numpy as np
from pyproj import Transformer

from ouem.b1_conditions import B1, DNI, ELEVATION
from ouem.b2_metrics import METRIC, SETTINGS, check_result, distribution, observers
from ouem.r1_base_city import array_identity, sha, write
from ouem.r1_base_city_audit import frames
from ouem.r2_canopy_trial import (
    AIR, CR, PRESENT, TREE, assert_pair, boundary_diagnostic, classify, ground_seat, identify,
    interval_cells, require, source_sample, write_gis,
)
from ouem.runtime import memory_bytes, standard_voxcity_provenance

GML_COMMIT = "19628c033b1cbbbdee80fe781f516672765d1eee"
DATE_SHA = "63300e54088ff2a0d62a498d344b263630922abf51af79f061ed1d8785962baa"
TOL = 1e-9  # Inherited numerical bound from the fixed B1 comparison.
HORIZONTAL_BEAM = DNI * np.sin(np.deg2rad(ELEVATION))
QUANTITIES = dict(b1_current="W/m²", b1_no_canopy="W/m²", b1_reduction="W/m²",
                  b2_current="weighted first-TREE (dimensionless)", b2_no_canopy="weighted first-TREE (dimensionless)",
                  roi="central 48 m reporting mask", tree="TREE column mask", observer_valid="shared observer mask",
                  observer_z="observer centre elevation (m T.P.)", observer_origin="Current origin class (-2 TREE, 0 AIR)",
                  b1_clears_known_top="B1 clears the known height before side exit",
                  b2_box_side_fraction="fraction of directions reaching a side in an empty box")


def check_runtime(source_record):
    voxcity = standard_voxcity_provenance()
    require(voxcity["verified"], str(voxcity))
    gml = metadata.distribution("voxcitygml")
    audited = json.loads(source_record.read_text(encoding="utf-8"))["candidate"]["gml"]
    require(gml.version == "0.3.0" and audited["commit"] == GML_COMMIT, "VoxCityGML version/commit mismatch")
    from voxcitygml import reapply_canopy

    package = Path(gml.locate_file("voxcitygml")).resolve()
    installed = {p.relative_to(package.parent).as_posix(): p for p in package.rglob("*.py")}
    require(set(installed) == audited["files"].keys() and len(installed) == audited["source_count"],
            "VoxCityGML installed sources do not match #259 inventory")
    require(Path(reapply_canopy.__code__.co_filename).resolve() == installed["voxcitygml/reapply.py"],
            "VoxCityGML imported from a different location")
    require(all(sha(path) == audited["files"][name] for name, path in installed.items()),
            "VoxCityGML source differs from the fixed #259 audit")
    return dict(voxcity=voxcity, voxcitygml=dict(version=gml.version, commit=GML_COMMIT,
                sources_checked=len(installed), reapply_sha=audited["files"]["voxcitygml/reapply.py"],
                origin=json.loads(gml.read_text("direct_url.json"))),
                packages={name: metadata.version(name) for name in
                          ("numpy", "numba", "scipy", "timezonefinder", "matplotlib", "rasterio", "h5py", "pyproj", "geopandas")},
                python=sys.version, executable=sys.executable, platform=platform.platform(), host=platform.node())


def photo_dates(path, lon, lat):
    import shapely
    from shapely.geometry import shape

    points = shapely.points(lon.ravel(), lat.ravel())
    coverage = np.zeros(lon.size, dtype=int)
    counts = {}
    for feature in json.loads(path.read_text(encoding="utf-8"))["features"]:
        geometry = shape(feature["geometry"])
        shapely.prepare(geometry)
        hits = shapely.intersects(geometry, points)
        coverage += hits
        if hits.any():
            date = feature["properties"]["acq_date"]
            counts[date] = counts.get(date, 0) + int(hits.sum())
    require((coverage == 1).all(), "Image dates do not uniquely cover the actual voxel centres")
    return counts


def read_pair(base_path, trial, dates, source_record):
    from voxcity.io import load_h5

    trial_path = trial / "report.json"
    report = json.loads(trial_path.read_text(encoding="utf-8"))
    inputs = {name: identify(trial / name, report["outputs"][name]["sha256"])
              for name in ("current.h5", "no_canopy.h5", "diagnostics.npz", "input_report.json")}
    inputs.update(trial_report=identify(trial_path), dates=identify(dates, DATE_SHA),
                  upstream_source_audit=identify(source_record))
    source = json.loads((trial / "input_report.json").read_text(encoding="utf-8"))
    inputs["base"] = identify(base_path, source["inputs"]["base"]["sha256"])
    for name in ("receipt", "chm_tile", "tin"):
        identity = source["inputs"][name]
        inputs[name] = identify(Path(identity["path"]), identity["sha256"])
    receipt = json.loads(Path(inputs["receipt"]["path"]).read_text(encoding="utf-8"))
    chm = Path(inputs["chm_tile"]["path"])
    tile, = receipt["tiles"]
    require(tile["quadkey"] == "1330021122" == chm.stem and tile["sha256"] == inputs["chm_tile"]["sha256"],
            "Date metadata and CHMv2 receipt refer to different tiles")
    base, current, absent = (load_h5(path) for path in (base_path, trial/"current.h5", trial/"no_canopy.h5"))
    assert_pair(base, current, absent)
    require(current.voxels.classes.shape == (96, 96, 21) and current.voxels.meta.meshsize == 1.,
            "Expected the saved 96 m R2 trial with its original Z capacity")
    with np.load(trial/"diagnostics.npz") as ds:
        saved = dict(ds)
    for model in (base, current, absent):
        _, xy, _, _ = frames(model)
        for axis, coordinates in zip(("lon", "lat"), xy, strict=True):
            np.testing.assert_array_equal(coordinates, saved[axis])
    lon, lat = saved["lon"], saved["lat"]
    easting, northing = Transformer.from_crs(4326, 6677, always_xy=True).transform(lon, lat)
    np.testing.assert_array_equal(easting, saved["easting"])
    np.testing.assert_array_equal(northing, saved["northing"])
    spatial = classify(source_sample(chm, lon, lat), saved["tin"])
    require(spatial["absolute_valid"].all(), "Missing CHMv2 height or source TIN in model support")
    for key, values in spatial.items():
        np.testing.assert_array_equal(values, saved[key], err_msg=key)
    for suffix in ("top", "bottom"):
        np.testing.assert_array_equal(getattr(current.tree_canopy, suffix), spatial[f"hag_{suffix}"])
    z0 = current.extras["voxel_min_z"]
    original = base.voxels.classes
    seat, _ = ground_seat(original, base.dem.elevation, z0)
    np.testing.assert_array_equal(z0 + seat, saved["ground_or_fallback_z"])
    present = spatial["horizontal"] == PRESENT
    low = np.where(present, seat + np.rint(spatial["hag_bottom"]), 0).astype(int)
    high = np.where(present, seat + np.rint(spatial["hag_top"]), 0).astype(int)
    require(low.min() >= 0 and np.max((seat+spatial["hag_top"])[present]) <= original.shape[2],
            "Crown exceeds saved vertical capacity")
    np.testing.assert_array_equal(low, saved["hag_start"])
    np.testing.assert_array_equal(high, saved["hag_end"])
    tree = current.voxels.classes == TREE
    np.testing.assert_array_equal(tree, interval_cells(low, high, original.shape[2]) & (original == AIR))
    z = np.arange(original.shape[2])
    actual_low = np.where(tree, z, original.shape[2]).min(axis=2)
    actual_high = np.where(tree, z+1, 0).max(axis=2)
    geometry = dict(lon=lon, lat=lat, easting=easting, northing=northing, **spatial,
                    ground_or_fallback_z=z0+seat, dem=base.dem.elevation,
                    placement_z_bottom=np.where(present, z0+seat+spatial["hag_bottom"], np.nan),
                    placement_z_top=np.where(present, z0+seat+spatial["hag_top"], np.nan),
                    hag_start=low, hag_end=high, tree=tree.any(axis=2),
                    occupied_tree_z_bottom=np.where(actual_high > 0, z0+actual_low, np.nan),
                    occupied_tree_z_top=np.where(actual_high > 0, z0+actual_high, np.nan))
    np.testing.assert_array_equal(geometry["tree"], saved["tree_columns"])
    source_link = dict(tile=tile["quadkey"], chm_source=receipt["source"], url=tile["url"],
                       date_url=receipt["source"]["prefix"] + f"/metadata/{tile['quadkey']}.geojson",
                       image_date_counts=photo_dates(dates, lon, lat), trial_placement=report["placement"])
    return current, absent, geometry, saved, inputs, source_link


def matched_observers(current, absent, geometry, saved=None):
    index, valid, origin = observers(current.voxels.classes)
    other, valid_other, origin_other = observers(absent.voxels.classes)
    np.testing.assert_array_equal(index, other)
    np.testing.assert_array_equal(valid, valid_other)
    require((origin_other[valid] == AIR).all(), "No-Canopy observers must start in AIR")
    z = current.extras["voxel_min_z"] + index + .5
    evidence = dict(observer_index=index, observer_valid=valid, observer_class=origin,
                    observer_lon=np.where(valid, geometry["lon"], np.nan),
                    observer_lat=np.where(valid, geometry["lat"], np.nan), observer_z=np.where(valid, z, np.nan))
    if saved is not None:
        for key, values in evidence.items():
            np.testing.assert_array_equal(values, saved[key], err_msg=key)
    return evidence | {"observer_origin": np.where(valid, origin, np.nan)}


def validate_maps(maps, valid, metrics=("b1", "b2")):
    for scenario in ("current", "no_canopy"):
        if "b1" in metrics:
            values = maps[f"b1_{scenario}"]
            require(values.shape == valid.shape and values.dtype == np.float64
                    and np.array_equal(np.isfinite(values), valid) and np.isnan(values[~valid]).all(),
                    f"B1 {scenario}: actual finite/NaN mask differs from observers")
            require(((values[valid] >= 0) & (values[valid] <= HORIZONTAL_BEAM+TOL)).all(),
                    f"B1 {scenario}: direct irradiance outside physical range")
        if "b2" in metrics:
            check_result(maps[f"b2_{scenario}"], valid)
    if "b2" in metrics:
        require((maps["b2_no_canopy"][valid] == 0).all(), "B2 No-Canopy must be valid zero")
    if "b1" in metrics:
        reduction = maps["b1_no_canopy"] - maps["b1_current"]
        require((reduction[valid] >= -TOL).all(), "B1 reduction is negative beyond the inherited bound")
        return reduction


def evaluate(current, absent, valid, *, metrics=("b1", "b2")):
    from matplotlib import pyplot as plt
    from numba import get_num_threads, set_num_threads
    from voxcity.simulator.solar.radiation import get_direct_solar_irradiance_map
    from voxcity.simulator.visibility.view import get_view_index

    maps, duration = {}, {}
    previous = get_num_threads()
    figures = set(plt.get_fignums())
    set_num_threads(2)
    try:
        for metric, calculate, settings in (("b1", get_direct_solar_irradiance_map, B1),
                                             ("b2", get_view_index, SETTINGS)):
            if metric not in metrics:
                continue
            for scenario, model in (("current", current), ("no_canopy", absent)):
                before = array_identity(model.voxels.classes)
                key = f"{metric}_{scenario}"
                started = perf_counter()
                maps[key] = calculate(model, **settings)
                duration[key] = perf_counter() - started
                require(array_identity(model.voxels.classes) == before, f"{metric} changed saved occupancy in memory")
    finally:
        set_num_threads(previous)
        for number in set(plt.get_fignums()) - figures:
            plt.close(number)
    reduction = validate_maps(maps, valid, metrics)
    if "b1" in metrics:
        maps["b1_reduction"] = reduction
    return maps, duration


def statistics(maps, observer, roi, *, roi_name="central_48m"):
    valid = observer["observer_valid"]
    origins = observer["observer_class"]
    result = {}
    for name, region in (("full_model", np.ones_like(valid)), (roi_name, roi)):
        selected = region & valid
        result[name] = dict(cells=int(region.sum()), observers=int(selected.sum()),
                            excluded=int((region & ~valid).sum()),
                            air_origin=int((selected & (origins == AIR)).sum()),
                            tree_origin=int((selected & (origins == TREE)).sum()),
                            metrics={quantity: distribution(values[selected]) for quantity, values in maps.items()})
    return result


def plot_evaluation(out, maps, geometry, observer, roi, building):
    from matplotlib import pyplot as plt

    fig, panels = plt.subplots(2, 3, figsize=(12, 8), layout="constrained")
    context, *axes = panels.ravel()
    context.imshow(np.where(observer["observer_valid"], 1., np.nan), origin="lower", cmap="Greys", vmin=0, vmax=4)
    context.contourf(geometry["tree"], levels=[.5, 1.5], colors=["#31835a"])
    context.contour(building, levels=[.5], colors="#555555", linewidths=.45)
    context.set_title("Valid observers, TREE and buildings")
    b2_scale = float(np.nanmax(maps["b2_current"])) or 1.
    maps_for_display = (
        ("b1_current", "B1 Current", "magma", HORIZONTAL_BEAM, "W/m²"),
        ("b1_no_canopy", "B1 No-Canopy", "magma", HORIZONTAL_BEAM, "W/m²"),
        ("b1_reduction", "B1 reduction", "inferno", HORIZONTAL_BEAM, "W/m²"),
        ("b2_current", "B2 Current", "YlGn", b2_scale, "Index"),
        ("b2_no_canopy", "B2 No-Canopy", "YlGn", b2_scale, "Index"),
    )
    for panel, (key, title, cmap, upper, label) in zip(axes, maps_for_display, strict=True):
        colours = plt.get_cmap(cmap).with_extremes(bad="#b9b9b9")
        image = panel.imshow(maps[key], origin="lower", cmap=colours, vmin=0, vmax=upper or 1.)
        panel.set_title(title)
        fig.colorbar(image, ax=panel, shrink=.8, label=label)
    for panel in panels.ravel():
        panel.contour(roi, levels=[.5], colors="#4394d2", linewidths=1)
        panel.set_xlabel("Eastward column (1 m)")
        panel.set_ylabel("Northward row (1 m)")
    fig.savefig(out / "evaluation.png", dpi=150)
    plt.close(fig)


def run(base, trial, dates, source_audit, out):
    import matplotlib
    matplotlib.use("Agg")

    started = perf_counter()
    runtime = check_runtime(source_audit)
    current, absent, geometry, saved, inputs, source = read_pair(base, trial, dates, source_audit)
    observer = matched_observers(current, absent, geometry, saved)
    boundary, support = boundary_diagnostic(current, geometry | observer, geometry)
    for key, values in support.items():
        np.testing.assert_array_equal(values, saved[key])
    roi = support["roi"]
    require((observer["observer_valid"] & roi).any(), "No common observers in the primary ROI")
    out.mkdir(parents=True, exist_ok=False)
    maps, duration = evaluate(current, absent, observer["observer_valid"])
    all_arrays = geometry | observer | support | maps
    np.savez_compressed(out/"diagnostics.npz", **all_arrays)
    gis_errors = {name: write_gis(out/f"{name}.tif", all_arrays[name], geometry["easting"],
                                 geometry["northing"], quantity=quantity)
                  for name, quantity in QUANTITIES.items()}
    plot_evaluation(out, maps, geometry, observer, roi, saved["building"])
    for identity in inputs.values():
        identify(Path(identity["path"]), identity["sha256"])
    write(out/"report.json", dict(runtime=runtime, inputs=inputs, source=source, cr=CR,
          shape=list(current.voxels.classes.shape), z0=current.extras["voxel_min_z"],
          flags=dict(scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED"),
          conditions=dict(b1=B1, b2=SETTINGS, b2_metric=METRIC, numba_threads=2,
                          roi_array_window=[24, 72, 24, 72], model_support="finite 96 m model"),
          boundary=boundary, statistics=statistics(maps, observer, roi),
          timings_seconds=duration, wall_seconds=perf_counter()-started,
          peak_working_set_bytes=memory_bytes(peak=True), display_affine_max_error_m=gis_errors,
          code={name: sha(Path(__file__).with_name(name)) for name in
                ("r2_cpu_evaluation.py", "r2_canopy_trial.py", "b2_gvi.py")},
          outputs={path.name: identify(path) for path in sorted(out.iterdir())}))


def read_back(out, *, quantities=QUANTITIES, write_result=True):
    import rasterio

    report = json.loads((out/"report.json").read_text(encoding="utf-8"))
    for name, value in report["outputs"].items():
        identify(out/name, value["sha256"])
    with np.load(out/"diagnostics.npz") as arrays:
        for name, quantity in quantities.items():
            expected = arrays[name][::-1]
            with rasterio.open(out/f"{name}.tif") as ds:
                require(ds.crs.to_epsg() == 6677 and ds.transform.e < 0 and ds.transform.a > 0
                        and ds.tags()["quantity"] == quantity
                        and (ds.nodata is None if expected.dtype.kind != "f" else np.isnan(ds.nodata)),
                        f"GIS metadata mismatch: {name}")
                np.testing.assert_array_equal(ds.read(1), expected)
                np.testing.assert_array_equal(ds.read_masks(1) > 0, np.isfinite(expected))
                row, col = np.indices(expected.shape, dtype=float)
                x, y = ds.transform * (col + .5, row + .5)
                error = np.hypot(x-arrays["easting"][::-1], y-arrays["northing"][::-1]).max()
                require(np.isclose(error, report["display_affine_max_error_m"][name], rtol=0., atol=1e-9),
                        f"GIS centre mismatch: {name}")
    evidence = dict(rasters=list(quantities), crs=6677, all_output_hashes_verified=True)
    if write_result:
        write(out/"readback.json", evidence)
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, args in (("run", ("base", "trial", "dates", "source_audit", "out")), ("read", ("out",))):
        child = commands.add_parser(name)
        for arg in args:
            child.add_argument(arg, type=Path)
    args = vars(parser.parse_args())
    command = args.pop("command")
    (run if command == "run" else read_back)(**args)


if __name__ == "__main__":
    main()
