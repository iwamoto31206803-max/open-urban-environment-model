"""Audit the approved hourly Chofu TMYx and select a continuous period."""

import csv
from datetime import datetime
import json
from zipfile import ZipFile

import numpy as np
import pandas as pd

from ouem.r2_canopy_trial import identify, require


PERIOD_DAYS = {"day": 1, "month": 31}


def radiation_rows(rows):
    """Parse only the raw fields needed by the experiment, in source order."""
    dates, minutes, energy = [], [], []
    for line, row in enumerate(rows, start=9):
        require(len(row) == 35, f"EPW line {line}: expected 35 fields")
        year, month, day, hour, minute = map(int, row[:5])
        require(1 <= hour <= 24 and 1 <= minute <= 60, f"EPW line {line}: invalid Hour/Minute")
        dni, dhi = map(float, row[14:16])
        require(0 <= dni < 9999 and 0 <= dhi < 9999, f"EPW line {line}: missing or invalid DNI/DHI")
        dates.append(datetime(year, month, day, hour-1))
        minutes.append(minute)
        energy.append((dni, dhi))
    return pd.DataFrame(energy, index=pd.DatetimeIndex(dates, name="time"), columns=["DNI", "DHI"]), minutes


def read_weather(receipt_path):
    from voxcity.utils.weather.epw import read_epw_for_solar_simulation

    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    archive_name, epw_name = (receipt[key]["file"] for key in ("archive", "epw"))
    require(all(name and name not in (".", "..") and "/" not in name and "\\" not in name and ":" not in name
                for name in (archive_name, epw_name)), "Weather receipt must name local files beside it")
    archive, epw = (receipt_path.parent/name for name in (archive_name, epw_name))
    inputs = {"weather_receipt": identify(receipt_path), "weather_zip": identify(archive, receipt["archive"]["sha256"]),
              "weather_epw": identify(epw, receipt["epw"]["sha256"])}
    with ZipFile(archive) as source:
        require(source.namelist().count(epw.name) == 1 and source.read(epw.name) == epw.read_bytes(),
                "Saved EPW differs from the exact ZIP member")
    with epw.open(encoding="utf-8", newline="") as stream:
        reader = csv.reader(stream)
        headers = [next(reader) for _ in range(8)]
        raw, minutes = radiation_rows(reader)

    location = headers[0]
    require(location[:6] == ["LOCATION", "Chofu.AP", "TK", "JPN", "SRC-TMYx", "476830"], "Unexpected EPW station")
    lat, lon, tz, elevation_m = map(float, location[6:10])
    require(np.isfinite([lat, lon, tz, elevation_m]).all() and tz == 9., "Invalid Chofu EPW location or timezone")
    period = [field.replace(" ", "") for field in headers[7]]
    require(period[:3] == ["DATAPERIODS", "1", "1"] and period[-2:] == ["1/1", "12/31"],
            "Expected one hourly Jan–Dec EPW data period")
    require(headers[4] == ["HOLIDAYS/DAYLIGHT SAVINGS", "No", "0", "0", "0"],
            "Expected a non-leap typical calendar with no daylight-saving offsets")
    require(len(set(minutes)) == 1, "EPW Minute differs across hourly records")
    calendar = pd.date_range("2001-01-01", "2001-12-31 23:00", freq="h")
    require(list(raw.index.strftime("%m-%d %H")) == list(calendar.strftime("%m-%d %H")),
            "Raw typical calendar has missing, duplicate or out-of-order hours")
    parsed, *site = read_epw_for_solar_simulation(epw)
    require(site == [lon, lat, tz, elevation_m], "VoxCity EPW metadata differs from raw LOCATION")
    pd.testing.assert_frame_equal(parsed, raw.sort_index(), check_exact=True)
    years_by_month = {str(month): sorted({int(year) for year in raw.index.year[raw.index.month == month]})
                      for month in range(1, 13)}
    evidence = dict(source=receipt, station=dict(name=location[1], wmo=location[5], lon=lon, lat=lat, tz=tz,
                                               elevation_m=elevation_m), comments=headers[5:7], data_periods=headers[7],
                    daylight_saving=headers[4], records=len(raw), years_by_month=years_by_month,
                    raw_minute=minutes[0], voxcity_reader_matches_raw=True)
    return parsed, evidence, inputs


def select_weather(frame, days):
    return select_period(frame, "08-01", f"08-{days:02d}")


def period_dates(start, end):
    """Complete days in the non-leap typical calendar, with no year wrap."""
    first, last = (datetime.strptime(f"2001-{value}", "%Y-%m-%d") for value in (start, end))
    require(first.strftime("%m-%d") == start and last.strftime("%m-%d") == end and first <= last,
            "Weather period needs ordered MM-DD dates in the non-leap typical calendar")
    return first, last


def select_period(frame, start, end):
    """Select by source month/day and verify the pinned API's inclusive DOY window."""
    first_day, last_day = period_dates(start, end)
    code = frame.index.month*100 + frame.index.day
    selected = frame[(code >= first_day.month*100 + first_day.day) & (code <= last_day.month*100 + last_day.day)]
    hours = ((last_day-first_day).days+1)*24
    require(len(selected) == hours, f"Expected {hours} hourly records for {start} through {end}")
    first = selected.index[0]
    expected = pd.date_range(first_day.replace(year=first.year), last_day.replace(year=first.year, hour=23), freq="h")
    require(len(expected) == hours, "A source leap day would interrupt the typical-calendar period")
    start_doy, end_doy = expected[0].dayofyear, expected[-1].dayofyear
    selected_doy_hour = (selected.index.dayofyear-1)*24 + selected.index.hour+1
    accepted = selected[(selected_doy_hour >= (start_doy-1)*24+1) & (selected_doy_hour <= end_doy*24)]
    require(accepted.index.equals(selected.index), "Pinned VoxCity DOY window changes the selected records")
    require(selected.index.equals(expected), "Selected timestamps are not an unbroken hourly series in one source year")
    return selected


def hour_positions(weather, location, tz):
    from datetime import timedelta, timezone
    from voxcity.simulator.solar.temporal import get_solar_positions_astral

    times = weather.index.tz_localize(timezone(timedelta(hours=tz))).tz_convert("UTC")
    sun = get_solar_positions_astral(times, location["lon"], location["lat"])
    require(np.isfinite(sun.to_numpy()).all(), "Invalid Astral angles")
    return sun


def period_evidence(weather, sun):
    night = sun["elevation"].to_numpy() <= 0
    dni, dhi = weather["DNI"].to_numpy(), weather["DHI"].to_numpy()
    direct_limit = dni*np.sin(np.deg2rad(sun["elevation"].to_numpy()))
    return dict(records=len(weather), first_local=weather.index[0].isoformat(), last_local=weather.index[-1].isoformat(),
                dni_wh_m2=float(dni.sum()), dhi_wh_m2=float(dhi.sum()), nonpositive_elevation_hours=int(night.sum()),
                positive_night_dni_hours=int((night & (dni > 0)).sum()),
                positive_night_dhi_hours=int((night & (dhi > 0)).sum()), night_dhi_wh_m2=float(dhi[night].sum()),
                unobstructed_wh_m2=float((direct_limit+dhi).sum()))
