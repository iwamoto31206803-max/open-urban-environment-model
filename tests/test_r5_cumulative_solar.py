import numpy as np
import pandas as pd
import pytest

from ouem.b2_metrics import observers
from ouem.r5_cumulative_solar import evaluate, products
from ouem.r5_tmyx import hour_positions, radiation_rows, select_weather


@pytest.mark.parametrize("value", ["9999", "-1", "nan", "inf", ""])
def test_raw_epw_rejects_missing_and_invalid_solar(value):
    fields = ["2018", "8", "1", "1", "30", *(["0"]*30)]
    fields[14] = value
    with pytest.raises(ValueError):
        radiation_rows([fields])


def test_raw_hour_24_maps_to_23_without_applying_minute():
    fields = ["2018", "8", "1", "24", "30", *(["0"]*30)]
    fields[14:16] = ["700", "140"]
    raw, minutes = radiation_rows([fields])
    assert raw.index[0] == pd.Timestamp("2018-08-01 23:00")
    assert raw.iloc[0].tolist() == [700., 140.] and minutes == [30]


def test_calendar_preselection_and_leap_year_doy():
    august = pd.date_range("2020-08-01", periods=744, freq="h")
    index = pd.DatetimeIndex([pd.Timestamp("2019-01-01"), *august, pd.Timestamp("2021-09-01")])
    frame = pd.DataFrame(dict(DNI=0., DHI=1.), index=index)
    assert select_weather(frame, 1).index.equals(august[:24])
    assert select_weather(frame, 31).index.equals(august)
    with pytest.raises(ValueError, match="744"):
        select_weather(frame.drop(august[22]), 31)
    mixed = frame.copy()
    mixed.index = pd.DatetimeIndex([*index[:-2], pd.Timestamp("2019-08-31 23:00"), index[-1]])
    with pytest.raises(ValueError, match="unbroken hourly series"):
        select_weather(mixed, 31)
    switched = frame.copy()
    switched.index = pd.DatetimeIndex([*index[:2], august[1].replace(year=2019), *index[3:]])
    with pytest.raises(ValueError, match="DOY window"):
        select_weather(switched, 31)


def test_public_cumulative_api_integrates_one_hour_units_and_keeps_dark_diffuse():
    from voxcity.models import GridMetadata, VoxCity, VoxelGrid

    classes = np.zeros((3, 3, 6), dtype=np.int16)
    classes[:, :, 0] = 1
    model = VoxCity(VoxelGrid(classes, GridMetadata("EPSG:6677", (0., 0., 3., 3.), 1.)), None, None, None, None)
    weather = pd.DataFrame(dict(DNI=0., DHI=0.), index=pd.date_range("2018-08-01", periods=24, freq="h"))
    weather.iloc[12] = [800., 150.]
    weather.iloc[19] = [0., 6.]
    location = dict(lon=139.5843, lat=35.6404)
    sun = hour_positions(weather, location, 9.)
    assert sun.iloc[19]["elevation"] < 0.
    valid = np.ones((3, 3), dtype=bool)
    result, evidence = evaluate(model, weather, sun, location, 9., valid, verify_sum=True)
    expected = (800.*np.sin(np.deg2rad(sun.iloc[12]["elevation"])) + 156.)/1000.
    np.testing.assert_allclose(result, expected, rtol=0., atol=1e-12)
    assert evidence["selected_hours"] == evidence["direct_masks_checked"] == 24
    assert evidence["max_night_diffuse_wh_m2"] == 6.
    weather.iloc[19, 0] = 1.
    with pytest.raises(ValueError, match="HOLD: positive DNI"):
        evaluate(model, weather, sun, location, 9., valid, verify_sum=False)


def test_public_cumulative_api_keeps_roof_nodata_and_distinguishes_buildings_and_tree():
    from voxcity.models import GridMetadata, VoxCity, VoxelGrid

    ground = np.zeros((7, 7, 8), dtype=np.int16)
    ground[:, :, 0] = 1
    ground[0, 0, 1:6] = -3
    ground[2, 2, 4] = -3
    with_tree = ground.copy()
    with_tree[4:6, 4:6, 4] = -2
    _, valid, _ = observers(ground)
    meta = GridMetadata("EPSG:6677", (0., 0., 7., 7.), 1.)
    location = dict(lon=139.5843, lat=35.6404)
    weather = pd.DataFrame(dict(DNI=[800.], DHI=[0.]), index=pd.DatetimeIndex(["2018-08-01 12:00"]))
    sun = hour_positions(weather, location, 9.)
    results = []
    for classes in (with_tree, ground):
        model = VoxCity(VoxelGrid(classes, meta), None, None, None, None)
        result, _ = evaluate(model, weather, sun, location, 9., valid, verify_sum=True)
        results.append(result)
        assert np.isnan(result[0, 0])
        assert result[2, 2] == 0.
    current, control = results
    assert 0. < current[4, 4] < control[4, 4]


def test_reduction_rate_is_defined_only_at_valid_positive_control():
    valid = np.array([[True, True, True, False]])
    current = np.array([[1., 0., 1e-15, np.nan]])
    control = np.array([[2., 0., 4e-15, np.nan]])
    maps = products(current, control, valid, upper=2., tolerance=1e-12)
    np.testing.assert_allclose(maps["reduction"], [[1., 0., 3e-15, np.nan]], equal_nan=True)
    np.testing.assert_allclose(maps["reduction_rate"], [[50., np.nan, 75., np.nan]], equal_nan=True)
