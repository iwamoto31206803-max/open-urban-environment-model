"""Run the R5-B CPU cumulative trial from the saved R3 Komae pair and Chofu TMYx."""

import argparse
import json
from pathlib import Path
from time import perf_counter
from unittest.mock import patch

import numpy as np
from pyproj import Geod

from ouem.b1_conditions import B1_OPTIONS
from ouem.r1_base_city import sha, write
from ouem.r2_canopy_trial import identify, require, write_gis
from ouem.r2_cpu_evaluation import TOL, read_back, statistics
from ouem.r5_instant_solar import SCENARIOS, SVF, check_map, check_pair, checked_runtime, model_location, saved_pair
from ouem.r5_tmyx import PERIOD_DAYS, hour_positions, period_evidence, read_weather, select_weather
from ouem.runtime import memory_bytes


QUANTITIES = {"current": "kWh/m²", "no_canopy": "kWh/m²", "reduction": "kWh/m²", "reduction_rate": "%"}
WH_PER_KWH = 1000.


def evaluate(model, weather, sun, location, tz, valid, *, verify_sum):
    from numba import get_num_threads, set_num_threads
    from voxcity.simulator.solar import temporal

    audit = period_evidence(weather, sun)
    require(audit["positive_night_dni_hours"] == 0, "HOLD: positive DNI at nonpositive solar elevation")
    expected = sun[["azimuth", "elevation"]].to_numpy()
    dni, dhi = (weather[key].to_numpy() for key in ("DNI", "DHI"))
    upper = dni*np.sin(np.deg2rad(expected[:, 1]))
    solar_api = temporal.get_solar_positions_astral
    direct_api = temporal.get_direct_solar_irradiance_map
    diffuse_api = temporal.get_diffuse_solar_irradiance_map
    checked_hours = selected_hours = 0
    diffuse_checks = []
    options = B1_OPTIONS | SVF | {"obj_export": False}

    # Observe the pinned API's calls and validate its raw component maps before NaN aggregation.
    def check_selection(times, lon, lat):
        nonlocal selected_hours
        require(selected_hours == 0 and times.equals(sun.index), "VoxCity selected different timestamps")
        require((lon, lat) == (location["lon"], location["lat"]), "VoxCity used a different solar location")
        result = solar_api(times, lon, lat)
        np.testing.assert_array_equal(result[["azimuth", "elevation"]].to_numpy(), expected)
        selected_hours = len(times)
        return result

    def check_hour(scene, azimuth, elevation, direct_normal_irradiance, **kwargs):
        nonlocal checked_hours
        hour = checked_hours
        require(hour < len(weather), "VoxCity evaluated extra hours")
        np.testing.assert_array_equal([azimuth, elevation, direct_normal_irradiance], [*expected[hour], dni[hour]])
        values = direct_api(scene, azimuth, elevation, direct_normal_irradiance, **kwargs)
        check_map(f"direct {weather.index[hour]}", values, valid, upper[hour])
        if dni[hour] == 0:
            require((values[valid] == 0).all(), "Zero DNI produced nonzero direct irradiance")
        checked_hours += 1
        return values

    def check_svf(scene, diffuse_irradiance, **kwargs):
        require(diffuse_irradiance == 1., "VoxCity did not request unit diffuse irradiance")
        values = diffuse_api(scene, diffuse_irradiance, **kwargs)
        check_map("unit diffuse (SVF)", values, valid, 1., unit="dimensionless")
        # Multiplication uses the same audited finite SVF and nonnegative DHI for every hour.
        diffuse_checks.append(float(values[valid].max()) * audit["night_dhi_wh_m2"])
        return values

    start, end = (weather.index[i].strftime("%m-%d %H:%M:%S") for i in (0, -1))
    previous_threads = get_num_threads()
    tolerance_wh = TOL*len(weather)
    started = perf_counter()
    try:
        with (patch.object(temporal, "get_solar_positions_astral", check_selection),
              patch.object(temporal, "get_direct_solar_irradiance_map", check_hour),
              patch.object(temporal, "get_diffuse_solar_irradiance_map", check_svf)):
            result = temporal.get_cumulative_global_solar_irradiance(
                model, weather, location["lon"], location["lat"], tz,
                direct_normal_irradiance_scaling=1., diffuse_irradiance_scaling=1.,
                start_time=start, end_time=end, use_sky_patches=False, time_step_hours=1.,
                numba_num_threads=2, **options)
        require(selected_hours == checked_hours == len(weather) and len(diffuse_checks) == 1,
                "VoxCity selection or component call counts differ")
        check_map("cumulative global", result, valid, audit["unobstructed_wh_m2"],
                  tolerance=tolerance_wh, unit="Wh/m²")
        cumulative_seconds = perf_counter()-started
        evidence = dict(api_seconds=cumulative_seconds, selected_hours=selected_hours,
                        direct_masks_checked=checked_hours, unit_diffuse_maps_checked=1,
                        max_night_diffuse_wh_m2=diffuse_checks[0])
        if verify_sum:
            started = perf_counter()
            svf = diffuse_api(model, 1., **options)
            check_map("reference unit diffuse", svf, valid, 1., unit="dimensionless")
            reference = np.zeros(valid.shape)
            for (azimuth, elevation), beam, sky, limit in zip(expected, dni, dhi, upper, strict=True):
                direct = direct_api(model, azimuth, elevation, beam, **options)
                diffuse = svf*sky
                check_map("reference direct", direct, valid, limit)
                check_map("reference diffuse", diffuse, valid, sky)
                reference += direct+diffuse
            np.testing.assert_allclose(result, reference, rtol=0, atol=tolerance_wh, equal_nan=True)
            evidence.update(reference_seconds=perf_counter()-started,
                            reference_max_abs_error_wh_m2=float(np.max(np.abs(result[valid]-reference[valid]))))
    finally:
        set_num_threads(previous_threads)
    return result/WH_PER_KWH, evidence


def products(current, no_canopy, valid, upper, tolerance):
    reduction = no_canopy-current
    for name, values in (("current", current), ("no_canopy", no_canopy), ("reduction", reduction)):
        check_map(name, values, valid, upper, unit="kWh/m²", tolerance=tolerance)
    require((no_canopy[valid] >= 0).all(), "A negative control value cannot define a reduction rate")
    defined = valid & (no_canopy > 0.)
    rate = np.full(valid.shape, np.nan)
    np.divide(reduction, no_canopy, out=rate, where=defined)
    rate *= 100.
    # The percent bound reflects the same energy tolerance divided by each actual control.
    check_map("reduction rate", rate, defined, 100., unit="%",
              tolerance=100.*(tolerance/no_canopy[defined]))
    return dict(current=current, no_canopy=no_canopy, reduction=reduction, reduction_rate=rate)


def check_month(day, month, valid, tolerance):
    for name in ("current", "no_canopy", "reduction"):
        require((day[name][valid] <= month[name][valid]+tolerance).all(), f"Day exceeds month for {name}")


def plot(path, maps):
    from matplotlib import pyplot as plt

    fig, axes = plt.subplots(2, 2, figsize=(8, 7), layout="constrained")
    for name, title, ax in zip(QUANTITIES, ("Current", "No-Canopy", "Reduction", "Reduction rate"),
                               axes.flat, strict=True):
        cap = 100. if name == "reduction_rate" else float(np.nanmax(maps["no_canopy"]))
        image = ax.imshow(maps[name], origin="lower", vmin=0., vmax=cap,
                          cmap=plt.get_cmap("magma").with_extremes(bad="#d8d8d8"), interpolation="nearest")
        ax.set(title=title, xlabel="Eastward column (1 m)", ylabel="Northward row (1 m)")
        fig.colorbar(image, ax=ax, label=QUANTITIES[name])
    fig.savefig(path, dpi=150)
    plt.close(fig)


def run(pair, source_audit, receipt, out):
    import matplotlib

    matplotlib.use("Agg")
    started = perf_counter()
    require(not out.exists(), "Use a new R5-B output directory")
    runtime = checked_runtime(source_audit)
    models, geometry, observer, expected, inputs = saved_pair(pair)
    location = model_location(geometry)
    valid = observer["observer_valid"]
    frame, weather, weather_inputs = read_weather(receipt)
    station = weather["station"]
    tz = station["tz"]
    _, _, distance = Geod(ellps="WGS84").inv(station["lon"], station["lat"], location["lon"], location["lat"])
    inputs.update(weather_inputs, source_audit=identify(source_audit))

    august = frame[frame.index.month == 8]
    august_sun = hour_positions(august, location, tz)
    out.mkdir(parents=True, exist_ok=False)
    write(out/"weather.json", dict(weather, solar_location=location, location_distance_m=distance,
                                   hourly=dict(local=[time.isoformat() for time in august.index],
                                               utc=[time.isoformat() for time in august_sun.index],
                                               dni_wh_m2=august["DNI"].tolist(), dhi_wh_m2=august["DHI"].tolist(),
                                               azimuth_deg=august_sun["azimuth"].tolist(),
                                               elevation_deg=august_sun["elevation"].tolist())))
    inputs["weather_audit"] = identify(out/"weather.json")
    prepared_seconds = perf_counter()-started
    codes = {name: sha(Path(__file__).with_name(name)) for name in
             ("r5_cumulative_solar.py", "r5_tmyx.py", "r5_instant_solar.py", "b1_conditions.py", "b2_metrics.py",
              "r1_base_city.py", "r1_base_city_audit.py", "r2_cpu_evaluation.py", "r2_canopy_trial.py", "runtime.py")}
    for period, days in PERIOD_DAYS.items():
        started = perf_counter()
        selected = select_weather(frame, days)
        sun = hour_positions(selected, location, tz)
        audit = period_evidence(selected, sun)
        maps, api = {}, {}
        for scenario, model in models.items():
            maps[scenario], api[scenario] = evaluate(model, selected, sun, location, tz, valid,
                                                      verify_sum=period == "day")
        upper = audit["unobstructed_wh_m2"]/WH_PER_KWH
        tolerance = len(selected)*TOL/WH_PER_KWH
        maps = products(maps["current"], maps["no_canopy"], valid, upper, tolerance)
        if period == "day":
            day = maps
        else:
            check_month(day, maps, valid, tolerance)
        check_pair(models, geometry, expected)
        folder = out/period
        folder.mkdir()
        np.savez_compressed(folder/"diagnostics.npz", **(geometry | observer | maps))
        errors = {name: write_gis(folder/f"{name}.tif", maps[name], geometry["easting"], geometry["northing"],
                                  quantity=unit) for name, unit in QUANTITIES.items()}
        plot(folder/"evaluation.png", maps)
        for identity in inputs.values():
            identify(Path(identity["path"]), identity["sha256"])
        summary = statistics(maps, observer, geometry["roi"], roi_name="central_half")
        for stat in summary.values():
            metrics = stat["metrics"]
            baseline = metrics["no_canopy"]["mean"]
            stat["ratio_of_mean_kwh_percent"] = 100.*metrics["reduction"]["mean"]/baseline if baseline else None
            stat["undefined_rate_zero_control"] = metrics["no_canopy"]["zero"]
        positive = maps["no_canopy"][maps["no_canopy"] > 0.]
        small = positive[positive <= tolerance]
        write(folder/"report.json", dict(
            period=period, inputs=inputs, codes=codes, runtime=runtime, weather=audit, api=api,
            conditions=B1_OPTIONS | dict(svf=SVF, use_sky_patches=False, tz=tz, numba_threads=2,
                                         dni_scaling=1., dhi_scaling=1., timestep_hours=1.),
            statistics=summary, positive_control_min_kwh_m2=float(positive.min()) if positive.size else None,
            positive_control_at_or_below_tolerance=dict(count=int(small.size),
                range_kwh_m2=[float(small.min()), float(small.max())] if small.size else None),
            abs_tol_kwh_m2=tolerance, display_affine_max_error_m=errors, input_checks_seconds=prepared_seconds,
            wall_seconds=perf_counter()-started, peak_working_set_bytes=memory_bytes(peak=True),
            outputs={path.name: identify(path) for path in sorted(folder.iterdir())},
            scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED"))
        print(f"{period}: {len(selected)} records, all scenario and output checks passed", flush=True)


def read(out):
    started = perf_counter()
    for period, days in PERIOD_DAYS.items():
        folder = out/period
        report = json.loads((folder/"report.json").read_text(encoding="utf-8"))
        require(report["period"] == period and report["weather"]["records"] == days*24, "Output period differs")
        for identity in report["inputs"].values():
            identify(Path(identity["path"]), identity["sha256"])
        pair = Path(report["inputs"]["report.json"]["path"]).parent
        _, geometry, observer, _, _ = saved_pair(pair)
        valid = observer["observer_valid"]
        upper = report["weather"]["unobstructed_wh_m2"]/WH_PER_KWH
        tolerance = days*24*TOL/WH_PER_KWH
        with np.load(folder/"diagnostics.npz") as arrays:
            for key, expected in (geometry | observer).items():
                np.testing.assert_array_equal(arrays[key], expected, err_msg=key)
            maps = products(arrays["current"], arrays["no_canopy"], valid, upper, tolerance)
            for key, expected in maps.items():
                np.testing.assert_array_equal(arrays[key], expected, err_msg=key)
        if period == "day":
            day = maps
        else:
            check_month(day, maps, valid, tolerance)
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
