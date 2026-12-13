"""Run selected Generation 2 CPU evaluations on an audited saved R3 pair."""

import argparse
from datetime import date, datetime, time
import json
import math
from pathlib import Path
import re
from time import perf_counter

import numpy as np

from ouem import r2_cpu_evaluation as fixed, r5_cumulative_solar as cumulative
from ouem import r5_instant_solar as instant, r5_sunlight_hours as sunlight
from ouem.b1_conditions import B1, B1_OPTIONS
from ouem.b2_metrics import METRIC, SETTINGS
from ouem.r1_base_city import sha, write
from ouem.r2_canopy_trial import identify, require, write_gis
from ouem.r5_tmyx import hour_positions, period_dates, period_evidence, read_weather, select_period
from ouem.runtime import memory_bytes


FIXED = ("b1", "b2")
INSTANT = tuple(f"instant_{metric}" for metric in instant.METRICS)
WEATHER = ("cumulative", *sunlight.MODES)
METRICS = (*FIXED, *INSTANT, *WEATHER)
SCENARIOS = instant.SCENARIOS


def digest(value):
    require(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value), "Expected a lower-case SHA-256 digest")
    return value


def load_config(path):
    raw = json.loads(path.read_text(encoding="utf-8"))
    require(isinstance(raw, dict), "Expected a JSON object for the evaluation configuration")
    metrics = raw.get("metrics")
    require(isinstance(metrics, list) and metrics and all(value in METRICS for value in metrics)
            and len(set(metrics)) == len(metrics), "Choose a nonempty list of distinct supported metrics")

    def local(value):
        require(isinstance(value, str) and bool(value), "Expected a path relative to the configuration or an absolute path")
        return (path.parent/value).resolve()

    def irradiance(settings, key):
        value = settings.get(key)
        require(type(value) in (int, float) and 0 <= value < math.inf, f"{key} must be finite and nonnegative")
        return float(value)

    config = dict(metrics=tuple(metrics), pair=local(raw["saved_pair"]),
                  report_sha=digest(raw["saved_report_sha256"]), source_audit=local(raw["source_audit"]))
    if set(metrics).intersection(INSTANT):
        settings = raw["instant"]
        day = date.fromisoformat(settings["date"])
        require(day.isoformat() == settings["date"], "Instant date must be YYYY-MM-DD")
        stamps = settings["times_jst"]
        require(isinstance(stamps, list) and stamps
                and all(isinstance(stamp, str) and re.fullmatch(r"[0-9]{2}:[0-9]{2}", stamp) for stamp in stamps)
                and len(set(stamps)) == len(stamps), "Use distinct HH:MM JST times on the configured date")
        times = {stamp.replace(":", ""): datetime.combine(day, time.fromisoformat(stamp), instant.JST) for stamp in stamps}
        config["instant"] = dict(times=times,
            dni=irradiance(settings, "dni_w_m2") if {"instant_direct", "instant_global"}.intersection(metrics) else 0.,
            dhi=irradiance(settings, "dhi_w_m2") if {"instant_diffuse", "instant_global"}.intersection(metrics) else 0.)
    if set(metrics).intersection(WEATHER):
        settings = raw["weather"]
        periods = settings["periods"]
        require(isinstance(periods, dict) and bool(periods), "Weather metrics need named periods")
        for name, period in periods.items():
            require(re.fullmatch(r"[a-z][a-z0-9_-]*", name), f"Invalid period name: {name}")
            period_dates(period["start"], period["end"])
        config["weather"] = dict(receipt=local(settings["receipt"]),
                                 receipt_sha=digest(settings["receipt_sha256"]), periods=periods)
    return config


def plan(config, geometry):
    metrics = config["metrics"]
    jobs, inputs = {}, {}
    weather = None
    location = instant.model_location(geometry)
    fixed_metrics = tuple(name for name in FIXED if name in metrics)
    if fixed_metrics:
        keys = {"b1": ("b1_current", "b1_no_canopy", "b1_reduction"), "b2": ("b2_current", "b2_no_canopy")}
        quantities = {key: fixed.QUANTITIES[key] for name in fixed_metrics for key in keys[name]}
        conditions = {"b1": B1, "b2": SETTINGS | {"hit_values": list(SETTINGS["hit_values"]), "metric": METRIC}}
        jobs["fixed"] = dict(kind="fixed", metrics=fixed_metrics, quantities=quantities,
                             conditions={key: conditions[key] for key in fixed_metrics})
    if "instant" in config:
        settings = config["instant"]
        _, positions = instant.solar_positions(geometry, times=settings["times"], dni=settings["dni"])
        chosen = tuple(name for name in instant.METRICS if f"instant_{name}" in metrics)
        quantities = {instant.map_name(name, label, scenario): "W/m²" for label in positions for name in chosen
                      for scenario in (*SCENARIOS, "reduction")}
        conditions = B1_OPTIONS | dict(positions=positions)
        if {"direct", "global"}.intersection(chosen):
            conditions["dni_w_m2"] = settings["dni"]
        if {"diffuse", "global"}.intersection(chosen):
            conditions.update(dhi_w_m2=settings["dhi"], svf=instant.SVF)
        jobs["instant"] = dict(kind="instant", metrics=chosen, quantities=quantities,
                               positions=positions, dni=settings["dni"], dhi=settings["dhi"], conditions=conditions)
    if "weather" in config:
        settings = config["weather"]
        identify(settings["receipt"], settings["receipt_sha"])
        frame, weather, inputs = read_weather(settings["receipt"])
        tz = weather["station"]["tz"]
        modes = tuple(mode for mode in sunlight.MODES if mode in metrics)
        for name, period in settings["periods"].items():
            selected = select_period(frame, period["start"], period["end"])
            sun = hour_positions(selected, location, tz)
            evidence = period_evidence(selected, sun)
            require(evidence["positive_night_dni_hours"] == 0, f"HOLD: positive DNI below horizon in {name}")
            conditions = B1_OPTIONS | dict(time_step_hours=1., use_sky_patches=False, tz=tz)
            common = dict(location=location, tz=tz, weather=selected, sun=sun, period=evidence)
            if "cumulative" in metrics:
                jobs[f"cumulative/{name}"] = dict(common, kind="cumulative", metrics=("cumulative",),
                    quantities=cumulative.QUANTITIES, conditions=conditions | dict(svf=instant.SVF, dni_scaling=1., dhi_scaling=1.))
            if modes:
                quantities = {key: unit for key, unit in sunlight.QUANTITIES.items() if key.split("_")[0] in modes}
                schedule = sunlight.select_hours(selected, sun)
                jobs[f"sunlight/{name}"] = dict(common, kind="sunlight", metrics=modes, quantities=quantities,
                    schedule=schedule, conditions=conditions | dict(unit_dni=1., psh_dni=sunlight.PSH_DNI,
                                                                  minimum_solar_elevation_exclusive=0.))
    return jobs, location, weather, inputs


def cumulative_maps(maps, valid, job):
    upper = job["period"]["unobstructed_wh_m2"]/cumulative.WH_PER_KWH
    tolerance = len(job["weather"])*fixed.TOL/cumulative.WH_PER_KWH
    return cumulative.products(maps["current"], maps["no_canopy"], valid, upper, tolerance)


def evaluate(job, models, valid):
    kind, metrics = job["kind"], job["metrics"]
    if kind == "fixed":
        maps, timings = fixed.evaluate(models["current"], models["no_canopy"], valid, metrics=metrics)
        return maps, dict(timings_seconds=timings)
    if kind == "instant":
        maps, timings, agreement = instant.evaluate(models, valid, job["positions"], dni=job["dni"],
                                                    dhi=job["dhi"], metrics=metrics)
        return maps, dict(timings_seconds=timings, public_global_max_abs_error_w_m2=agreement)
    weather, sun = job["weather"], job["sun"]
    verify_day = len(weather) == 24
    if kind == "cumulative":
        maps, timings = {}, {}
        for scenario, model in models.items():
            maps[scenario], timings[scenario] = cumulative.evaluate(
                model, weather, sun, job["location"], job["tz"], valid, verify_sum=verify_day)
        return cumulative_maps(maps, valid, job), timings
    return sunlight.evaluate(models, weather, sun, job["schedule"], valid, verify_day=verify_day, modes=metrics)


def check_maps(job, arrays, valid):
    kind, metrics = job["kind"], job["metrics"]
    if kind == "fixed":
        reduction = fixed.validate_maps(arrays, valid, metrics)
        expected = {} if reduction is None else {"b1_reduction": reduction}
    elif kind == "instant":
        expected = instant.combine_maps(arrays, valid, job["positions"], dhi=job["dhi"], metrics=metrics)
    elif kind == "cumulative":
        expected = cumulative_maps(arrays, valid, job)
    else:
        scenarios = {name: {mode: arrays[f"{mode}_{name}"] for mode in metrics} for name in SCENARIOS}
        expected = sunlight.products(scenarios, valid, sunlight.available_hours(job["schedule"]), modes=metrics)
    for name, values in expected.items():
        np.testing.assert_array_equal(arrays[name], values, err_msg=name)


def check_nested_periods(jobs, results, valid):
    for name, job in jobs.items():
        if "period" not in job:
            continue
        part = job["weather"].index
        for other, larger in jobs.items():
            if larger["kind"] != job["kind"] or len(larger["weather"]) <= len(part):
                continue
            whole = larger["weather"].index
            if part[0] < whole[0] or part[-1] > whole[-1]:
                continue
            if job["kind"] == "cumulative":
                tolerance = len(whole)*fixed.TOL/cumulative.WH_PER_KWH
                cumulative.check_month(results[name], results[other], valid, tolerance)
            else:
                sunlight.check_month(results[name], results[other], valid)


def save_section(folder, job, maps, geometry, observer, evidence, elapsed):
    folder.mkdir(parents=True)
    np.savez_compressed(folder/"diagnostics.npz", **(geometry | observer | maps))
    if "schedule" in job:
        write(folder/"schedule.json", sunlight.schedule_evidence(job["schedule"]))
    quantities = job["quantities"]
    errors = {key: write_gis(folder/f"{key}.tif", maps[key], geometry["easting"], geometry["northing"], quantity=unit)
              for key, unit in quantities.items()}
    report = dict(metrics=job["metrics"], quantities=quantities, conditions=job["conditions"],
                  period=job.get("period"), api=evidence, evaluation_seconds=elapsed,
                  statistics=fixed.statistics({key: maps[key] for key in quantities}, observer, geometry["roi"],
                                              roi_name="central_half"), display_affine_max_error_m=errors,
                  outputs={path.name: identify(path) for path in sorted(folder.iterdir())})
    if "schedule" in job:
        report["available_hours"] = sunlight.available_hours(job["schedule"])
    write(folder/"report.json", report)
    return identify(folder/"report.json")


def run(config_path, out):
    import matplotlib

    matplotlib.use("Agg")
    require(not out.exists(), "Use a new evaluation output directory")
    started = perf_counter()
    config_identity = identify(config_path)
    config = load_config(config_path)
    runtime = instant.checked_runtime(config["source_audit"])
    models, geometry, observer, snapshots, inputs = instant.saved_pair(config["pair"], report_sha=config["report_sha"])
    valid = observer["observer_valid"]
    jobs, location, weather, weather_inputs = plan(config, geometry)
    inputs.update(weather_inputs, configuration=config_identity, source_audit=identify(config["source_audit"]))
    shape = models["current"].voxels.classes.shape
    prepared = perf_counter()-started
    results, sections = {}, {}
    out.mkdir(parents=True, exist_ok=False)
    for name, job in jobs.items():
        before = perf_counter()
        maps, evidence = evaluate(job, models, valid)
        elapsed = perf_counter()-before
        instant.check_pair(models, geometry, snapshots, model_shape=shape, observer_count=int(valid.sum()))
        results[name] = maps
        sections[name] = save_section(out/name, job, maps, geometry, observer, evidence, elapsed)
    check_nested_periods(jobs, results, valid)
    for identity in inputs.values():
        identify(Path(identity["path"]), identity["sha256"])
    codes = {name: sha(Path(__file__).with_name(name)) for name in
             ("environment_evaluation.py", "r5_instant_solar.py", "r5_tmyx.py", "r5_sunlight_hours.py",
              "r5_cumulative_solar.py", "b1_conditions.py", "b2_metrics.py", "r2_cpu_evaluation.py",
              "r1_base_city.py", "r1_base_city_audit.py", "r2_canopy_trial.py", "runtime.py")}
    write(out/"report.json", dict(inputs=inputs, codes=codes, runtime=runtime, metrics=config["metrics"],
        model_shape=shape, observers=int(valid.sum()), location=location, weather=weather,
        numba_threads=2, sections=sections, input_checks_seconds=prepared, wall_seconds=perf_counter()-started,
        peak_working_set_bytes=memory_bytes(peak=True), scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED"))


def read(out):
    started = perf_counter()
    report = json.loads((out/"report.json").read_text(encoding="utf-8"))
    for identity in report["inputs"].values():
        identify(Path(identity["path"]), identity["sha256"])
    config = load_config(Path(report["inputs"]["configuration"]["path"]))
    _, geometry, observer, _, _ = instant.saved_pair(config["pair"], report_sha=config["report_sha"])
    valid = observer["observer_valid"]
    jobs, location, weather, _ = plan(config, geometry)
    require(jobs.keys() == report["sections"].keys() and location == report["location"]
            and weather == report["weather"], "Evaluation plan differs from the saved results")
    proof, results = {}, {}
    for name, job in jobs.items():
        folder = out/name
        identify(folder/"report.json", report["sections"][name]["sha256"])
        section = json.loads((folder/"report.json").read_text(encoding="utf-8"))
        require(section["quantities"] == job["quantities"] and section["conditions"] == job["conditions"]
                and section["period"] == job.get("period"), f"Saved conditions differ for {name}")
        if "schedule" in job:
            schedule = json.loads((folder/"schedule.json").read_text(encoding="utf-8"))
            require(schedule == sunlight.schedule_evidence(job["schedule"]), f"Saved schedule differs for {name}")
        with np.load(folder/"diagnostics.npz") as arrays:
            for key, expected in (geometry | observer).items():
                np.testing.assert_array_equal(arrays[key], expected, err_msg=key)
            check_maps(job, arrays, valid)
            results[name] = {key: arrays[key] for key in job["quantities"]}
        proof[name] = fixed.read_back(folder, quantities=job["quantities"], write_result=False)
    check_nested_periods(jobs, results, valid)
    evidence = dict(sections=proof, observers=int(valid.sum()), all_input_hashes_verified=True)
    path = out/"readback.json"
    if path.exists():
        require(json.loads(path.read_text(encoding="utf-8")) == evidence, "Prior readback result differs")
    else:
        write(path, evidence)
    print(json.dumps(dict(wall_seconds=perf_counter()-started, peak_working_set_bytes=memory_bytes(peak=True))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run_cmd = commands.add_parser("run")
    run_cmd.add_argument("config", type=Path)
    run_cmd.add_argument("out", type=Path)
    commands.add_parser("read").add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "run":
            run(args.config, args.out)
        else:
            read(args.out)
    except (ValueError, KeyError, TypeError, OSError, AssertionError) as exc:
        parser.exit(1, f"Evaluation stopped: {exc}\n")


if __name__ == "__main__":
    main()
