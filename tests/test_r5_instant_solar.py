import numpy as np
import pytest

from ouem.b1_conditions import DNI
from ouem.b2_metrics import observers
from ouem.r5_instant_solar import DHI, QUANTITIES, TIMES, combine_maps, evaluate


def test_public_cpu_irradiance_on_open_ground_building_and_tree():
    from voxcity.models import GridMetadata, VoxCity, VoxelGrid

    meta = GridMetadata("EPSG:6677", (0., 0., 7., 7.), 1.)
    ground = np.zeros((7, 7, 8), dtype=np.int16)
    ground[:, :, 0] = 1
    ground[0, 0, 1:6] = -3  # Roof excluded by the first-transition rule.
    ground[2, 2, 4] = -3  # Valid observer below an opaque overhang.
    with_tree = ground.copy()
    with_tree[4, 4, 4] = -2
    models = {name: VoxCity(VoxelGrid(classes, meta), None, None, None, None)
              for name, classes in (("current", with_tree), ("no_canopy", ground))}
    _, valid, _ = observers(ground)
    sun = {label: dict(azimuth=180., elevation=90., beam_limit=DNI) for label in TIMES}
    before = [model.voxels.classes.copy() for model in models.values()]

    maps, timings, agreement = evaluate(models, valid, sun)

    assert set(maps) == set(QUANTITIES) and len(maps) == 21
    assert agreement == {"current": 0., "no_canopy": 0.}
    assert len([label for label in timings if label.startswith("diffuse_")]) == 2
    for model, original in zip(models.values(), before, strict=True):
        np.testing.assert_array_equal(model.voxels.classes, original)
    assert maps["direct_1200_current"][6, 0] == DNI
    assert maps["direct_1200_current"][2, 2] == 0.
    assert 0. < maps["diffuse_current"][2, 2] < DHI
    assert maps["direct_1200_current"][4, 4] == pytest.approx(DNI*np.exp(-.6), abs=1e-9, rel=0)
    assert 0. < maps["diffuse_current"][4, 4] < maps["diffuse_no_canopy"][4, 4]
    assert np.isnan(maps["global_1200_current"][0, 0])
    for label in TIMES:
        np.testing.assert_array_equal(maps[f"global_{label}_reduction"],
                                      maps[f"global_{label}_no_canopy"]-maps[f"global_{label}_current"])


def test_unobstructed_horizontal_components_add_to_dni_plus_dhi_at_zenith():
    from voxcity.models import GridMetadata, VoxCity, VoxelGrid

    classes = np.zeros((3, 3, 5), dtype=np.int16)
    classes[:, :, 0] = 1
    meta = GridMetadata("EPSG:6677", (0., 0., 3., 3.), 1.)
    model = VoxCity(VoxelGrid(classes, meta), None, None, None, None)
    sun = {"1200": dict(azimuth=180., elevation=90., beam_limit=DNI)}
    maps, _, _ = evaluate(dict(current=model, no_canopy=model), np.ones((3, 3), dtype=bool), sun)
    np.testing.assert_array_equal(maps["direct_1200_current"], DNI)
    np.testing.assert_array_equal(maps["diffuse_current"], DHI)
    np.testing.assert_array_equal(maps["global_1200_current"], DNI + DHI)


@pytest.mark.parametrize(("key", "column", "value", "error"), [
    ("direct_1200_current", 0, np.nan, "finite/NaN mask"),
    ("diffuse_current", 1, 0., "finite/NaN mask"),
    ("diffuse_current", 1, np.inf, "finite/NaN mask"),
    ("direct_1200_current", 0, -.01, "outside"),
    ("diffuse_no_canopy", 0, 10., "diffuse_reduction"),
])
def test_numeric_checks_reject_mask_and_physical_mismatches(key, column, value, error):
    valid = np.array([[True, False]])
    components = dict(direct_1200_current=np.array([[0., np.nan]]),
                      direct_1200_no_canopy=np.array([[40., np.nan]]),
                      diffuse_current=np.array([[50., np.nan]]),
                      diffuse_no_canopy=np.array([[150., np.nan]]))
    components[key][0, column] = value
    with pytest.raises(ValueError, match=error):
        combine_maps(components, valid, {"1200": {"beam_limit": DNI}})
    np.testing.assert_array_equal(components[key][0, column], value)
