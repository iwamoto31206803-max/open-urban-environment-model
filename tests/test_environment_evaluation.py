import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ouem import environment_evaluation as env
from ouem.r5_tmyx import select_period


def configuration(tmp_path, metrics, **extra):
    path = tmp_path/"evaluation.json"
    path.write_text(json.dumps(dict(saved_pair="saved", saved_report_sha256="a"*64,
                                    source_audit="audit.json", metrics=metrics, **extra)), encoding="utf-8")
    return path


def unexpected(*args, **kwargs):
    pytest.fail("An unselected evaluation or input was called")


def test_single_b1_plan_ignores_unused_epw_and_b2(tmp_path, monkeypatch):
    from voxcity.simulator.solar import radiation
    from voxcity.simulator.visibility import view

    monkeypatch.setattr(env, "read_weather", unexpected)
    monkeypatch.setattr(view, "get_view_index", unexpected)
    config = env.load_config(configuration(tmp_path, ["b1"], weather={"receipt": "unavailable"}))
    geometry = dict(easting=np.array([[-22552.]]), northing=np.array([[-39872.]]))
    jobs, _, weather, inputs = env.plan(config, geometry)
    assert tuple(jobs) == ("fixed",) and weather is None and inputs == {}
    assert config["pair"] == tmp_path/"saved"
    calls = []

    def direct(model, **conditions):
        calls.append(conditions)
        return np.array([[float(model.voxels.classes.item())]])

    monkeypatch.setattr(radiation, "get_direct_solar_irradiance_map", direct)
    models = {key: SimpleNamespace(voxels=SimpleNamespace(classes=np.array([[value]])))
              for key, value in (("current", 1), ("no_canopy", 2))}
    valid = np.ones((1, 1), dtype=bool)
    maps, _ = env.evaluate(jobs["fixed"], models, valid)
    assert list(maps) == list(jobs["fixed"]["quantities"]) == ["b1_current", "b1_no_canopy", "b1_reduction"]
    assert calls == [env.B1, env.B1]
    env.check_maps(jobs["fixed"], maps, valid)


def test_multiple_selections_use_configured_time_and_skip_diffuse(tmp_path, monkeypatch):
    from voxcity.simulator.solar import radiation

    monkeypatch.setattr(env, "read_weather", unexpected)
    monkeypatch.setattr(radiation, "get_diffuse_solar_irradiance_map", unexpected)
    monkeypatch.setattr(radiation, "get_global_solar_irradiance_map", unexpected)
    config = env.load_config(configuration(tmp_path, ["b2", "instant_direct"],
        instant=dict(date="2026-08-02", times_jst=["10:15"], dni_w_m2=640)))
    geometry = dict(easting=np.array([[-22552.]]), northing=np.array([[-39872.]]))
    jobs, _, _, _ = env.plan(config, geometry)
    assert tuple(jobs) == ("fixed", "instant") and jobs["fixed"]["metrics"] == ("b2",)
    job = jobs["instant"]
    assert job["positions"]["1015"]["jst"] == "2026-08-02T10:15:00+09:00"

    def direct(model, azimuth, elevation, dni, **options):
        assert dni == 640
        return np.array([[0.]])

    monkeypatch.setattr(radiation, "get_direct_solar_irradiance_map", direct)
    valid = np.ones((1, 1), dtype=bool)
    maps, _ = env.evaluate(job, dict(current=None, no_canopy=None), valid)
    assert set(maps) == {"direct_1015_current", "direct_1015_no_canopy", "direct_1015_reduction"}
    env.check_maps(job, maps, valid)


def test_psh_alone_calls_only_psh_hours(monkeypatch):
    from voxcity.simulator.solar import radiation

    times = pd.date_range("2018-08-02 11:00", periods=3, freq="h")
    weather = pd.DataFrame(dict(DNI=[119., 120., 200.]), index=times)
    sun = pd.DataFrame(dict(azimuth=[160., 180., 200.], elevation=[30., 50., 40.]),
                       index=times.tz_localize(env.instant.JST).tz_convert("UTC"))
    schedule = env.sunlight.select_hours(weather, sun)
    calls = []

    def direct(model, azimuth, elevation, dni, **options):
        calls.append(azimuth)
        return np.array([[1e-5]])

    monkeypatch.setattr(radiation, "get_direct_solar_irradiance_map", direct)
    result, count = env.sunlight.accumulate(None, schedule, np.ones((1, 1), dtype=bool), modes=("psh",))
    assert calls == [180., 200.] and count == 2
    assert result.keys() == {"psh"} and result["psh"].item() == 2.


def test_period_uses_configured_days_and_refuses_mixed_source_year():
    times = pd.date_range("2018-08-01", periods=72, freq="h")
    frame = pd.DataFrame(dict(DNI=0., DHI=0.), index=times)
    assert select_period(frame, "08-02", "08-03").index.equals(times[24:])
    frame.index = pd.DatetimeIndex([*times[:48], *times[48:].map(lambda stamp: stamp.replace(year=2019))])
    with pytest.raises(ValueError, match="one source year"):
        select_period(frame, "08-02", "08-03")


@pytest.mark.parametrize(("metrics", "settings", "error"), [
    (["b1", "b1"], {}, "distinct supported"),
    (["unknown"], {}, "supported metrics"),
    (["instant_direct"], {"instant": {"date": "2026-08-01", "times_jst": ["09:00"], "dni_w_m2": -1}}, "nonnegative"),
    (["dsh"], {"weather": {"periods": {"bad": {"start": "08-12", "end": "08-01"}}}}, "ordered MM-DD"),
])
def test_rejects_unsupported_configuration(tmp_path, metrics, settings, error):
    with pytest.raises(ValueError, match=error):
        env.load_config(configuration(tmp_path, metrics, **settings))


def test_refuses_saved_report_mismatch_before_model_loading(tmp_path):
    (tmp_path/"report.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        env.instant.saved_pair(tmp_path, report_sha="0"*64)
