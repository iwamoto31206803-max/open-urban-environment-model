import numpy as np
import pandas as pd
import pytest

from ouem.b2_metrics import observers
from ouem.r5_instant_solar import JST
from ouem.r5_sunlight_hours import accumulate, available_hours, evaluate, products, select_hours


def weather_and_sun(elevations, dni):
    hours = pd.date_range("2018-08-01", periods=len(dni), freq="h")
    weather = pd.DataFrame({"DNI": dni, "DHI": 900.}, index=hours)
    sun = pd.DataFrame({"azimuth": 180., "elevation": elevations}, index=hours.tz_localize(JST).tz_convert("UTC"))
    return weather, sun


def test_positive_value_and_weather_thresholds_share_one_direct_call_per_dsh_hour(monkeypatch):
    from voxcity.simulator.solar import radiation

    weather, sun = weather_and_sun([-5., 0., 10., 12., 30.], [900., 900., 119.99, 120., 120.01])
    schedule = select_hours(weather, sun)
    assert schedule["dsh"].tolist() == [False, False, True, True, True]
    assert schedule["psh"].tolist() == [False, False, False, True, True]
    assert available_hours(schedule) == {"dsh": 3, "psh": 2}
    calls = []

    def direct(city, azimuth, elevation, dni, **options):
        calls.append((elevation, dni))
        assert options["tree_k"] == .6 and options["tree_lad"] == 1.
        assert options["view_point_height"] == 1.5 and not options["include_building_roofs"]
        return np.array([[np.nextafter(0., 1.), 0., np.nan]])

    monkeypatch.setattr(radiation, "get_direct_solar_irradiance_map", direct)
    valid = np.array([[True, True, False]])
    result, count = accumulate(None, schedule, valid)
    assert count == 3 and calls == [(10., 1.), (12., 1.), (30., 1.)]
    np.testing.assert_array_equal(result["dsh"], [[3., 0., np.nan]])
    np.testing.assert_array_equal(result["psh"], [[2., 0., np.nan]])


def test_no_selected_hours_keeps_observer_mask(monkeypatch):
    from voxcity.simulator.solar import radiation

    def unexpected(*args, **kwargs):
        pytest.fail("No direct call is needed without eligible hours")

    monkeypatch.setattr(radiation, "get_direct_solar_irradiance_map", unexpected)
    weather, sun = weather_and_sun([-4., 0.], [500., 500.])
    result, calls = accumulate(None, select_hours(weather, sun), np.array([[True, False]]))
    assert calls == 0
    for values in result.values():
        np.testing.assert_array_equal(values, [[0., np.nan]])


@pytest.mark.parametrize(("direct", "error"), [([[np.nan, np.nan]], "finite/NaN mask"),
                                               ([[-1e-15, np.nan]], "Negative unit-DNI")])
def test_unexpected_hourly_maps_are_rejected(monkeypatch, direct, error):
    from voxcity.simulator.solar import radiation

    monkeypatch.setattr(radiation, "get_direct_solar_irradiance_map", lambda *args, **kwargs: np.array(direct))
    weather, sun = weather_and_sun([30.], [800.])
    with pytest.raises(ValueError, match=error):
        accumulate(None, select_hours(weather, sun), np.array([[True, False]]))


def test_real_direct_api_counts_partial_tree_transmission_but_keeps_existing_cutoff():
    from voxcity.models import GridMetadata, VoxCity, VoxelGrid
    from voxcity.simulator.solar.radiation import get_direct_solar_irradiance_map

    ground = np.zeros((8, 8, 14), dtype=np.int16)
    ground[:, :, 0] = 1
    ground[0, 0, 1:12] = -3  # Excluded roof.
    ground[2, 2, 4] = -3  # Opaque element above a valid observer.
    trees = ground.copy()
    trees[4, 4, 4] = -2
    trees[5, 5, 3:10] = -2
    trees[6, 6, 3:11] = -2
    meta = GridMetadata("EPSG:6677", (0., 0., 8., 8.), 1.)
    models = {name: VoxCity(VoxelGrid(classes, meta), None, None, None, None)
              for name, classes in (("current", trees), ("no_canopy", ground))}
    _, valid, _ = observers(ground)
    weather, sun = weather_and_sun([90., 90., 90.], [119.99, 120., 121.])
    maps, audit = evaluate(models, weather, sun, select_hours(weather, sun), valid, verify_day=True)
    beam = get_direct_solar_irradiance_map(models["current"], 180., 90., 1.)
    assert beam[4, 4] == pytest.approx(np.exp(-.6))
    assert beam[5, 5] == pytest.approx(np.exp(-.6*7))
    assert beam[6, 6] == 0.

    assert maps["dsh_current"][7, 7] == 3.
    assert maps["psh_current"][4, 4] == maps["psh_current"][5, 5] == 2.
    assert maps["dsh_current"][2, 2] == maps["psh_current"][2, 2] == 0.
    assert np.isnan(maps["dsh_current"][0, 0])
    assert maps["dsh_reduction"][6, 6] == 3. and maps["psh_reduction"][6, 6] == 2.
    assert all(item["direct_calls"] == 3 and item["reference_max_abs_error_h"] == 0. for item in audit.values())


@pytest.mark.parametrize(("dsh_current", "psh_absent", "error"), [(1.5, 1., "Fractional"),
                                                                 (2., 2., "PSH exceeds DSH for reduction"),
                                                                 (3., 1., "dsh_reduction")])
def test_hour_products_enforce_bounds_and_nesting(dsh_current, psh_absent, error):
    counts = dict(current={"dsh": np.array([[dsh_current]]), "psh": np.array([[1.]])},
                  no_canopy={"dsh": np.array([[2.]]), "psh": np.array([[psh_absent]])})
    with pytest.raises(ValueError, match=error):
        products(counts, np.array([[True]]), {"dsh": 3, "psh": 2})
