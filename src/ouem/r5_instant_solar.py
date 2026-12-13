"""Run the bounded R5-A CPU solar trial from the saved R3 Komae pair."""

import argparse
from datetime import datetime, timedelta, timezone
import hashlib
from importlib import metadata
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from pyproj import Transformer

from ouem.b1_conditions import B1_OPTIONS, DNI
from ouem.r1_base_city import sha, snapshot, write
from ouem.r1_base_city_audit import frames
from ouem.r2_canopy_trial import assert_pair, identify, require, write_gis
from ouem.r2_cpu_evaluation import TOL, check_runtime, matched_observers, read_back, statistics
from ouem.runtime import memory_bytes


DHI = 150.
JST = timezone(timedelta(hours=9), "JST")
TIMES = {f"{hour:02}00": datetime(2026, 8, 1, hour, tzinfo=JST) for hour in (9, 12, 15)}
SCENARIOS = ("current", "no_canopy")
METRICS = ("direct", "diffuse", "global")
SVF = dict(ray_sampling="grid", N_azimuth=120, N_elevation=20,
           elevation_min_degrees=0, elevation_max_degrees=90)
SHAPE = (120, 120, 13)
BOUNDS = [-22612, -39932, -22492, -39812]
OBSERVERS = 7511


def map_name(metric, time, scenario):
    return f"{metric}_{scenario}" if metric == "diffuse" else f"{metric}_{time}_{scenario}"


QUANTITIES = {map_name(metric, time, scenario): "W/m²" for time in TIMES for metric in METRICS
              for scenario in (*SCENARIOS, "reduction")}


def saved_pair(pair, *, report_sha=None):
    from voxcity.io import load_h5

    report_path = pair/"report.json"
    inputs = {"report.json": identify(report_path, report_sha), "readback.json": identify(pair/"readback.json")}
    report = json.loads(report_path.read_text(encoding="utf-8"))
    bounds, shape = report["bounds_6677"], tuple(report["model_shape"])
    west, south, east, north = bounds
    observers = report["statistics"]["full_model"]["observers"]
    if report_sha is None:  # Original R5-A/B/C examples.
        require(bounds == BOUNDS and shape == SHAPE and observers == OBSERVERS,
                "Expected the original R3 Komae 120 m scene")
    require(len(shape) == 3 and all(type(n) is int and n > 0 for n in shape)
            and shape[:2] == (north-south, east-west) and type(observers) is int
            and 0 < observers <= shape[0]*shape[1], "Invalid saved R3 bounds, shape or observer count")
    require({"current.h5", "no_canopy.h5", "diagnostics.npz"} <= report["outputs"].keys(),
            "Saved R3 report lacks the scenario or diagnostic SHA")
    for name, identity in report["outputs"].items():
        inputs[name] = identify(pair/name, identity["sha256"])
    models = {scenario: load_h5(pair/f"{scenario}.h5") for scenario in SCENARIOS}
    with np.load(pair/"diagnostics.npz") as data:
        keys = ("lon", "lat", "easting", "northing", "roi", "observer_index", "observer_valid",
                "observer_class", "observer_lon", "observer_lat", "observer_z")
        geometry = {key: data[key] for key in keys}
    observer = check_pair(models, geometry, report["scenario_snapshots"], model_shape=shape, observer_count=observers)
    require(((west < geometry["easting"]) & (geometry["easting"] < east)
             & (south < geometry["northing"]) & (geometry["northing"] < north)).all(),
            "Saved real cell centres fall outside declared R3 bounds")
    rows, cols = shape[:2]
    roi = np.zeros((rows, cols), dtype=bool)
    roi[rows//4:rows-rows//4, cols//4:cols-cols//4] = True
    np.testing.assert_array_equal(geometry["roi"], roi, err_msg="Saved central-half mask differs")
    return models, geometry, observer, report["scenario_snapshots"], inputs


def check_pair(models, geometry, expected, *, model_shape=SHAPE, observer_count=OBSERVERS):
    current, absent = (models[scenario] for scenario in SCENARIOS)
    # No-Canopy supplies the reference occupancy of the archived pair.
    assert_pair(absent, current, absent)
    for scenario, model in models.items():
        require(model.voxels.classes.shape == model_shape and model.voxels.meta.meshsize == 1.,
                f"Unexpected saved grid for {scenario}")
        require(json.loads(json.dumps(snapshot(model))) == expected[scenario],
                f"Saved scenario data differs for {scenario}")
        _, xy, _, _ = frames(model)
        for key, axis in zip(("lon", "lat"), xy, strict=True):
            np.testing.assert_array_equal(axis, geometry[key], err_msg=f"{scenario} {key}")
    to_projected = Transformer.from_crs(4326, 6677, always_xy=True)
    xy = to_projected.transform(geometry["lon"], geometry["lat"])
    for key, axis in zip(("easting", "northing"), xy, strict=True):
        np.testing.assert_array_equal(axis, geometry[key], err_msg=key)
    observer = matched_observers(current, absent, geometry, geometry)
    require(int(observer["observer_valid"].sum()) == observer_count,
            f"Expected {observer_count} common valid observers")
    return observer


def model_location(geometry):
    to_lonlat = Transformer.from_crs(6677, 4326, always_xy=True)
    lon, lat = to_lonlat.transform(float(geometry["easting"].mean()), float(geometry["northing"].mean()))
    return dict(lon=lon, lat=lat, method="inverse EPSG:6677 of mean actual cell-centre easting/northing")


def solar_positions(geometry, *, times=TIMES, dni=DNI):
    from voxcity.simulator.solar.temporal import get_solar_positions_astral

    location = model_location(geometry)
    lon, lat = location["lon"], location["lat"]
    positions = get_solar_positions_astral(list(times.values()), lon, lat)
    result = {}
    for label, stamp in times.items():
        azimuth, elevation = map(float, positions.loc[stamp, ["azimuth", "elevation"]])
        require(0 <= azimuth < 360 and 0 < elevation <= 90, f"Invalid Astral position for {label}")
        result[label] = dict(jst=stamp.isoformat(), utc=stamp.astimezone(timezone.utc).isoformat(),
                             azimuth=azimuth, elevation=elevation,
                             beam_limit=float(dni*np.sin(np.deg2rad(elevation))))
    return location, result


def check_map(name, values, valid, upper, *, tolerance=TOL, unit="W/m²"):
    require(values.shape == valid.shape and values.dtype == np.float64
            and np.array_equal(np.isfinite(values), valid) and np.isnan(values[~valid]).all(),
            f"{name}: shape/dtype or finite/NaN mask differs from saved observers")
    require(((values[valid] >= -tolerance) & (values[valid] <= upper + tolerance)).all(),
            f"{name}: irradiance or reduction outside 0..{upper} {unit}")


def combine_maps(components, valid, positions, *, dhi=DHI, metrics=METRICS):
    needed = METRICS if "global" in metrics else metrics
    result = {}
    if "diffuse" in needed:
        for scenario in SCENARIOS:
            diffuse = map_name("diffuse", None, scenario)
            check_map(diffuse, components[diffuse], valid, dhi)
            result[diffuse] = components[diffuse]
    for label, sun in positions.items():
        beam = sun["beam_limit"]
        for scenario in SCENARIOS:
            if "direct" in needed:
                direct = map_name("direct", label, scenario)
                check_map(direct, components[direct], valid, beam)
                result[direct] = components[direct]
            if "global" in needed:
                diffuse = map_name("diffuse", label, scenario)
                total = map_name("global", label, scenario)
                result[total] = result[direct] + result[diffuse]
                check_map(total, result[total], valid, beam + dhi)
        for metric, upper in (("direct", beam), ("global", beam + dhi)):
            if metric not in metrics:
                continue
            reduction = map_name(metric, label, "reduction")
            current, absent = (result[map_name(metric, label, scenario)] for scenario in SCENARIOS)
            result[reduction] = absent - current
            check_map(reduction, result[reduction], valid, upper)
    if "diffuse" in metrics:
        result["diffuse_reduction"] = result["diffuse_no_canopy"] - result["diffuse_current"]
        check_map("diffuse_reduction", result["diffuse_reduction"], valid, dhi)
    return result


def evaluate(models, valid, positions, *, dni=DNI, dhi=DHI, metrics=METRICS):
    from numba import get_num_threads, set_num_threads
    from voxcity.simulator.solar.radiation import (
        get_diffuse_solar_irradiance_map, get_direct_solar_irradiance_map, get_global_solar_irradiance_map,
    )

    timings, components, agreement = {}, {}, {}
    needed = METRICS if "global" in metrics else metrics

    def calculate(label, api, model, *args, **kwargs):
        started = perf_counter()
        result = api(model, *args, **B1_OPTIONS, obj_export=False, **kwargs)
        timings[label] = perf_counter() - started
        return result

    previous = get_num_threads()
    set_num_threads(2)
    try:
        for scenario, model in models.items():
            if "diffuse" in needed:
                diffuse = map_name("diffuse", None, scenario)
                components[diffuse] = calculate(diffuse, get_diffuse_solar_irradiance_map, model, dhi, **SVF)
            if "direct" in needed:
                for label, sun in positions.items():
                    direct = map_name("direct", label, scenario)
                    components[direct] = calculate(direct, get_direct_solar_irradiance_map, model,
                                                   sun["azimuth"], sun["elevation"], dni)
        # Check both component masks before the public total's fallback can hide a mismatch.
        maps = combine_maps(components, valid, positions, dhi=dhi, metrics=metrics)
        if "global" in metrics:
            label = "1200" if "1200" in positions else next(iter(positions))
            sun = positions[label]
            for scenario, model in models.items():
                public = calculate(f"public_global_{label}_{scenario}", get_global_solar_irradiance_map,
                                   model, sun["azimuth"], sun["elevation"], dni, dhi, **SVF)
                check_map(f"public global {scenario}", public, valid, sun["beam_limit"] + dhi)
                total = maps[map_name("global", label, scenario)]
                np.testing.assert_allclose(public, total, atol=TOL, rtol=0, equal_nan=True)
                agreement[scenario] = float(np.max(np.abs(public[valid]-total[valid])))
    finally:
        set_num_threads(previous)
    return maps, timings, agreement


def plot(path, maps, positions):
    from matplotlib import pyplot as plt

    fig, axes = plt.subplots(3, 3, figsize=(10, 9), layout="constrained")
    vmax = max(sun["beam_limit"] for sun in positions.values()) + DHI
    cmap = plt.get_cmap("magma").with_extremes(bad="#d8d8d8")
    for (label, sun), row in zip(positions.items(), axes, strict=True):
        for scenario, title, ax in zip((*SCENARIOS, "reduction"),
                                       ("Current", "No-Canopy", "Reduction"), row, strict=True):
            image = ax.imshow(maps[map_name("global", label, scenario)], origin="lower",
                              cmap=cmap, vmin=0, vmax=vmax)
            ax.set_title(f"{sun['jst'][11:16]} JST · {title}")
            ax.set_xlabel("Eastward column (1 m)")
            ax.set_ylabel("Northward row (1 m)")
    fig.colorbar(image, ax=axes, shrink=.75, label="Global horizontal irradiance (W/m²)")
    fig.savefig(path, dpi=150)
    plt.close(fig)


def checked_runtime(source_audit):
    runtime = check_runtime(source_audit)
    audited = json.loads(source_audit.read_text(encoding="utf-8"))["candidate"]["voxcity"]
    source_hashes = json.dumps(audited["files"], sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    verified = runtime["voxcity"]
    require(audited["commit"] == verified["commit"] and audited["source_count"] == verified["checked_source_files"]
            and hashlib.sha256(source_hashes.encode("utf-8")).hexdigest() == verified["source_content_sha256"],
            "VoxCity sources differ from the fixed #259 audit")
    verified["matches_source_audit"] = True
    runtime["packages"].update({name: metadata.version(name) for name in ("astral", "pandas")})
    return runtime


def run(pair, source_audit, out):
    import matplotlib

    matplotlib.use("Agg")
    require(not out.exists(), "Use a new R5-A output directory")
    started = perf_counter()
    runtime = checked_runtime(source_audit)
    models, geometry, observer, expected, inputs = saved_pair(pair)
    inputs["upstream_source_audit"] = identify(source_audit)
    location, positions = solar_positions(geometry)
    prepared = perf_counter() - started
    maps, timings, agreement = evaluate(models, observer["observer_valid"], positions)
    check_pair(models, geometry, expected)

    saving = perf_counter()
    out.mkdir(parents=True, exist_ok=False)
    np.savez_compressed(out/"diagnostics.npz", **(geometry | observer | maps))
    errors = {name: write_gis(out/f"{name}.tif", maps[name], geometry["easting"], geometry["northing"],
                              quantity=quantity) for name, quantity in QUANTITIES.items()}
    plot(out/"evaluation.png", maps, positions)
    for identity in inputs.values():
        identify(Path(identity["path"]), identity["sha256"])
    write(out/"report.json", dict(
        inputs=inputs, runtime=runtime, location=location, positions=positions, bounds_6677=BOUNDS, model_shape=SHAPE,
        settings=dict(dni_w_m2=DNI, dhi_w_m2=DHI, **B1_OPTIONS, svf=SVF, numba_threads=2, abs_tol_w_m2=TOL),
        statistics=statistics(maps, observer, geometry["roi"], roi_name="central_half"),
        public_global_1200_max_abs_error_w_m2=agreement,
        timings_seconds=dict(input_checks=prepared, **timings, save_and_recheck=perf_counter()-saving),
        wall_seconds=perf_counter()-started, peak_working_set_bytes=memory_bytes(peak=True),
        display_affine_max_error_m=errors,
        codes={name: sha(Path(__file__).with_name(name)) for name in
               ("r5_instant_solar.py", "b1_conditions.py", "b2_metrics.py", "r2_cpu_evaluation.py",
                "r2_canopy_trial.py", "r1_base_city.py", "r1_base_city_audit.py", "runtime.py")},
        outputs={path.name: identify(path) for path in sorted(out.iterdir())},
        scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED"))


def read(out):
    started = perf_counter()
    report = json.loads((out/"report.json").read_text(encoding="utf-8"))
    for identity in report["inputs"].values():
        identify(Path(identity["path"]), identity["sha256"])
    pair = Path(report["inputs"]["report.json"]["path"]).parent
    _, geometry, observer, _, _ = saved_pair(pair)
    location, positions = solar_positions(geometry)
    require(location == report["location"] and positions == report["positions"], "Solar position record differs")
    with np.load(out/"diagnostics.npz") as arrays:
        for key, expected in (geometry | observer).items():
            np.testing.assert_array_equal(arrays[key], expected, err_msg=key)
        maps = combine_maps(arrays, observer["observer_valid"], positions)
        for key, expected in maps.items():
            np.testing.assert_array_equal(arrays[key], expected, err_msg=key)
    read_back(out, quantities=QUANTITIES)
    print(json.dumps(dict(wall_seconds=perf_counter()-started, peak_working_set_bytes=memory_bytes(peak=True))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_cmd = commands.add_parser("run")
    run_cmd.add_argument("pair", type=Path)
    run_cmd.add_argument("source_audit", type=Path)
    run_cmd.add_argument("out", type=Path)
    commands.add_parser("read").add_argument("out", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        run(args.pair, args.source_audit, args.out)
    else:
        read(args.out)


if __name__ == "__main__":
    main()
