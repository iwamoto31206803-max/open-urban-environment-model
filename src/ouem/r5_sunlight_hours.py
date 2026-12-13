"""Evaluate R5-C DSH and PSH from the CPU direct API on the saved Komae pair."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from ouem.b1_conditions import B1_OPTIONS
from ouem.r1_base_city import sha, write
from ouem.r2_canopy_trial import identify, require, write_gis
from ouem.r2_cpu_evaluation import read_back, statistics
from ouem.r5_instant_solar import JST, SCENARIOS, check_map, check_pair, checked_runtime, model_location, saved_pair
from ouem.r5_tmyx import PERIOD_DAYS, hour_positions, read_weather, select_weather
from ouem.runtime import memory_bytes


MODES = ("dsh", "psh")
PSH_DNI = 120.
QUANTITIES = {f"{mode}_{scenario}": "h" for mode in MODES for scenario in (*SCENARIOS, "reduction")}


def select_hours(weather, sun):
    times = weather.index.tz_localize(JST).tz_convert("UTC")
    require(sun.index.equals(times), "EPW timestamps differ from the solar position timestamps")
    require(np.isfinite(sun[["azimuth", "elevation"]].to_numpy()).all()
            and sun["azimuth"].between(0., 360., inclusive="left").all()
            and sun["elevation"].between(-90., 90.).all(), "Invalid solar angles")
    dni = weather["DNI"].to_numpy()
    require(np.isfinite(dni).all() and (dni >= 0.).all(), "Invalid hourly DNI")
    dsh = sun["elevation"] > 0.
    return sun.assign(dni=dni, dsh=dsh, psh=dsh & (dni >= PSH_DNI))


def available_hours(schedule):
    return {mode: int(schedule[mode].sum()) for mode in MODES}


def schedule_evidence(schedule):
    return dict(records=[dict(local_jst=time.tz_convert(JST).isoformat(), utc=time.isoformat(),
                              dni_wh_m2=row.dni, azimuth_deg=row.azimuth, elevation_deg=row.elevation,
                              dsh=bool(row.dsh), psh=bool(row.psh)) for time, row in schedule.iterrows()],
                eligible_utc={mode: [time.isoformat() for time in schedule.index[schedule[mode]]] for mode in MODES})


def accumulate(model, schedule, valid, *, modes=MODES):
    from voxcity.simulator.solar.radiation import get_direct_solar_irradiance_map

    counts = {mode: np.zeros(valid.shape, dtype=np.int32) for mode in modes}
    calls = 0
    require(not (schedule["psh"] & ~schedule["dsh"]).any(), "PSH includes a time outside DSH")
    selected = "dsh" if "dsh" in modes else "psh"
    for hour in schedule[schedule[selected]].itertuples():
        direct = get_direct_solar_irradiance_map(model, hour.azimuth, hour.elevation, 1., **B1_OPTIONS)
        limit = float(np.sin(np.deg2rad(hour.elevation)))
        check_map(f"unit-DNI direct {hour.Index}", direct, valid, limit)
        require((direct[valid] >= 0.).all(), f"Negative unit-DNI direct irradiance at {hour.Index}")
        sunlit = direct > 0.
        for mode in modes:
            if getattr(hour, mode):
                counts[mode] += sunlit
        calls += 1
    return {mode: np.where(valid, count, np.nan) for mode, count in counts.items()}, calls


def daily_reference(model, weather, sun, valid, *, modes=MODES):
    """Independent, explicit daily list of positive direct maps for the two modes."""
    from voxcity.simulator.solar.radiation import get_direct_solar_irradiance_map

    masks = {mode: [] for mode in modes}
    for dni, (azimuth, elevation) in zip(weather["DNI"], sun[["azimuth", "elevation"]].to_numpy(), strict=True):
        if elevation <= 0. or ("dsh" not in modes and dni < PSH_DNI):
            continue
        direct = get_direct_solar_irradiance_map(model, azimuth, elevation, 1., **B1_OPTIONS)
        positive = direct > 0.
        if "dsh" in modes:
            masks["dsh"].append(positive)
        if "psh" in modes and dni >= PSH_DNI:
            masks["psh"].append(positive)
    return {mode: np.where(valid, np.count_nonzero(steps, axis=0) if steps else 0, np.nan)
            for mode, steps in masks.items()}


def products(scenarios, valid, limits, *, modes=MODES):
    maps = {}
    for mode in modes:
        current, absent = (scenarios[scenario][mode] for scenario in SCENARIOS)
        for scenario, values in zip((*SCENARIOS, "reduction"), (current, absent, absent-current), strict=True):
            name = f"{mode}_{scenario}"
            check_map(name, values, valid, limits[mode], tolerance=0., unit="h")
            require(np.equal(values[valid], np.rint(values[valid])).all(), f"Fractional sunlight hours in {name}")
            maps[name] = values
    if "dsh" in modes and "psh" in modes:
        for scenario in (*SCENARIOS, "reduction"):
            require((maps[f"psh_{scenario}"][valid] <= maps[f"dsh_{scenario}"][valid]).all(),
                    f"PSH exceeds DSH for {scenario}")
    return maps


def evaluate(models, weather, sun, schedule, valid, *, verify_day, modes=MODES):
    from numba import get_num_threads, set_num_threads

    limits = available_hours(schedule)
    counts, timings = {}, {}
    previous = get_num_threads()
    set_num_threads(2)
    try:
        for scenario, model in models.items():
            started = perf_counter()
            counts[scenario], calls = accumulate(model, schedule, valid, modes=modes)
            require(calls == max(limits[mode] for mode in modes), f"Unexpected direct API call count for {scenario}")
            timings[scenario] = dict(direct_calls=calls, checked_hourly_maps=calls, seconds=perf_counter()-started)
            if verify_day:
                started = perf_counter()
                expected = daily_reference(model, weather, sun, valid, modes=modes)
                for mode in modes:
                    np.testing.assert_array_equal(counts[scenario][mode], expected[mode], err_msg=f"{scenario} {mode}")
                timings[scenario].update(reference_seconds=perf_counter()-started, reference_max_abs_error_h=0.)
    finally:
        set_num_threads(previous)
    return products(counts, valid, limits, modes=modes), timings


def check_month(day, month, valid):
    for name in day:
        require((day[name][valid] <= month[name][valid]).all(), f"Day exceeds month for {name}")


def plot(path, maps, limits):
    from matplotlib import pyplot as plt

    fig, axes = plt.subplots(2, 3, figsize=(10, 7), layout="constrained")
    cmap = plt.get_cmap("magma").with_extremes(bad="#d8d8d8")
    for mode, row in zip(MODES, axes, strict=True):
        for scenario, label, ax in zip((*SCENARIOS, "reduction"), ("Current", "No-Canopy", "Reduction"), row, strict=True):
            image = ax.imshow(maps[f"{mode}_{scenario}"], origin="lower", vmin=0., vmax=limits[mode] or 1.,
                              cmap=cmap, interpolation="nearest")
            ax.set(title=f"{mode.upper()} · {label}", xlabel="Eastward column (1 m)", ylabel="Northward row (1 m)")
        fig.colorbar(image, ax=row, label="Hours")
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run(pair, source_audit, receipt, out):
    import matplotlib

    matplotlib.use("Agg")
    require(not out.exists(), "Use a new R5-C output directory")
    started = perf_counter()
    runtime = checked_runtime(source_audit)
    models, geometry, observer, expected, inputs = saved_pair(pair)
    valid = observer["observer_valid"]
    location = model_location(geometry)
    frame, weather, weather_inputs = read_weather(receipt)
    tz = weather["station"]["tz"]
    inputs.update(weather_inputs, source_audit=identify(source_audit))
    prepared = perf_counter()-started
    codes = {name: sha(Path(__file__).with_name(name)) for name in
             ("r5_sunlight_hours.py", "r5_tmyx.py", "r5_instant_solar.py", "b1_conditions.py", "b2_metrics.py",
              "r1_base_city.py", "r1_base_city_audit.py", "r2_cpu_evaluation.py", "r2_canopy_trial.py", "runtime.py")}

    out.mkdir(parents=True, exist_ok=False)
    for period, days in PERIOD_DAYS.items():
        started = perf_counter()
        selected = select_weather(frame, days)
        sun = hour_positions(selected, location, tz)
        schedule = select_hours(selected, sun)
        limits = available_hours(schedule)
        maps, timings = evaluate(models, selected, sun, schedule, valid, verify_day=period == "day")
        if period == "day":
            day = maps
        else:
            check_month(day, maps, valid)
        check_pair(models, geometry, expected)

        folder = out/period
        folder.mkdir()
        write(folder/"schedule.json", schedule_evidence(schedule))
        np.savez_compressed(folder/"diagnostics.npz", **(geometry | observer | maps))
        errors = {name: write_gis(folder/f"{name}.tif", maps[name], geometry["easting"], geometry["northing"],
                                  quantity=units) for name, units in QUANTITIES.items()}
        plot(folder/"evaluation.png", maps, limits)
        for identity in inputs.values():
            identify(Path(identity["path"]), identity["sha256"])
        write(folder/"report.json", dict(
            period=period, records=len(schedule), available_hours=limits, inputs=inputs, codes=codes, runtime=runtime,
            location=location, weather=weather, api=timings,
            conditions=B1_OPTIONS | dict(time_step_hours=1., tz=tz, numba_threads=2, unit_dni=1., psh_dni=PSH_DNI,
                                         minimum_solar_elevation_exclusive=0., use_sky_patches=False),
            statistics=statistics(maps, observer, geometry["roi"], roi_name="central_half"),
            display_affine_max_error_m=errors, input_checks_seconds=prepared,
            wall_seconds=perf_counter()-started, peak_working_set_bytes=memory_bytes(peak=True),
            outputs={path.name: identify(path) for path in sorted(folder.iterdir())},
            scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED"))
        print(f"{period}: {len(schedule)} records, DSH {limits['dsh']} h, PSH {limits['psh']} h", flush=True)


def read(out):
    started = perf_counter()
    for period, days in PERIOD_DAYS.items():
        folder = out/period
        report = json.loads((folder/"report.json").read_text(encoding="utf-8"))
        require(report["period"] == period and report["records"] == days*24, "Output period differs")
        for identity in report["inputs"].values():
            identify(Path(identity["path"]), identity["sha256"])
        pair = Path(report["inputs"]["report.json"]["path"]).parent
        _, geometry, observer, _, _ = saved_pair(pair)
        valid = observer["observer_valid"]
        frame, weather, _ = read_weather(Path(report["inputs"]["weather_receipt"]["path"]))
        location = model_location(geometry)
        selected = select_weather(frame, days)
        sun = hour_positions(selected, location, weather["station"]["tz"])
        schedule = select_hours(selected, sun)
        limits = available_hours(schedule)
        evidence = json.loads((folder/"schedule.json").read_text(encoding="utf-8"))
        require(evidence == schedule_evidence(schedule) and limits == report["available_hours"], "Saved schedule differs")
        with np.load(folder/"diagnostics.npz") as arrays:
            for key, expected in (geometry | observer).items():
                np.testing.assert_array_equal(arrays[key], expected, err_msg=key)
            scenarios = {scenario: {mode: arrays[f"{mode}_{scenario}"] for mode in MODES} for scenario in SCENARIOS}
            maps = products(scenarios, valid, limits)
            for key, expected in maps.items():
                np.testing.assert_array_equal(arrays[key], expected, err_msg=key)
        if period == "day":
            day = maps
        else:
            check_month(day, maps, valid)
        read_back(folder, quantities=QUANTITIES)
    print(json.dumps(dict(wall_seconds=perf_counter()-started, peak_working_set_bytes=memory_bytes(peak=True))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_cmd = commands.add_parser("run")
    for name in ("pair", "source_audit", "receipt", "out"):
        run_cmd.add_argument(name, type=Path)
    commands.add_parser("read").add_argument("out", type=Path)
    args = parser.parse_args()
    if args.command == "run":
        run(args.pair, args.source_audit, args.receipt, args.out)
    else:
        read(args.out)


if __name__ == "__main__":
    main()
