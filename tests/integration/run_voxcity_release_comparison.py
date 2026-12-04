"""Compare two fixed VoxCity installs with saved R1/R2 data and synthetic CPU maps."""

import argparse
import importlib.util
from importlib import metadata
import json
from pathlib import Path
import platform
import sys

import numpy as np

from ouem.adapters.voxcity import VOXCITY_COMMIT, VOXCITY_VERSION
from ouem.b2_gvi import SETTINGS, observers
from ouem.r1_base_city import array_identity, sha, snapshot, write
from ouem.r1_base_city_audit import frames
from ouem.real_komae_solar import AZIMUTH, DNI, ELEVATION
from ouem.runtime_evidence import STANDARD_VOXCITY_COMMIT, STANDARD_VOXCITY_VERSION


def same_array(a, b, name):
    if a.shape != b.shape or a.dtype != b.dtype:
        raise ValueError(f"{name}: array shape or dtype changed")
    if np.array_equal(a, b, equal_nan=True):
        return
    quantitative = np.isfinite(a) & np.isfinite(b)
    delta = np.abs(a[quantitative].astype(float) - b[quantitative])
    different = delta[delta != 0]
    raise ValueError(f"{name}: {int((np.isfinite(a) != np.isfinite(b)).sum())} mask changes, "
                     f"{different.size} finite differences, "
                     f"abs difference p50/p95/max "
                     f"{np.percentile(different, [50, 95, 100]).tolist() if different.size else []}")


def model_identity(city):
    details = snapshot(city)
    affine_xy, actual_xy, _, local_xy = frames(city)
    details["centres"] = {name: [array_identity(axis) for axis in coords] for name, coords in
                          (("component_lonlat", affine_xy), ("voxel_lonlat", actual_xy), ("voxel_local", local_xy))}
    details["extras_arrays"] = {key: array_identity(value) for key, value in city.extras.items()
                                if isinstance(value, np.ndarray)}
    details["extras_scalars"] = {key: value for key, value in city.extras.items()
                                 if isinstance(value, (str, int, float, bool, tuple, list, dict))}
    details["extras_keys"] = sorted(city.extras)
    # HDF5 metadata restores list representations for geometric bounds.
    return json.loads(json.dumps(details, allow_nan=False))


def same_identity(a, b, label):
    changed = [name for name in sorted(a.keys() | b.keys()) if a.get(name) != b.get(name)]
    if changed:
        raise ValueError(f"{label}: identity differences in {changed}")


def synthetic_maps():
    from matplotlib import pyplot as plt
    from voxcity.models import GridMetadata, VoxCity, VoxelGrid
    from voxcity.simulator.solar.radiation import get_direct_solar_irradiance_map
    from voxcity.simulator.visibility.view import get_view_index

    base = np.zeros((16, 18, 10), dtype="int16")
    base[..., :2] = [-1, 1]
    base[4:7, 9:11, 2:8] = -3
    base[0, 0, 1] = 7
    current = base.copy()
    current[8:11, 7:10, 3:7] = -2
    rectangle = [[139.0, 35.0], [139.0, 35.00016], [139.0002, 35.00016], [139.0002, 35.0]]
    meta = GridMetadata("EPSG:4326", (139.0, 35.0, 139.0002, 35.00016), 1.)
    maps = {}
    for name, voxels in (("current", current), ("no_canopy", base)):
        scene = VoxCity(VoxelGrid(voxels, meta), None, None, None, None,
                        {"rectangle_vertices": rectangle, "rotation_angle": 0.})
        index, valid, classes = observers(voxels)
        maps[f"{name}_observer_index"] = index
        maps[f"{name}_observer_class"] = classes
        maps[f"{name}_observer_valid"] = valid
        maps[f"{name}_b1"] = get_direct_solar_irradiance_map(
            scene, AZIMUTH, ELEVATION, DNI, tree_k=.6, tree_lad=1., view_point_height=1.5,
            include_building_roofs=False, show_plot=False,
        )
        try:
            maps[f"{name}_b2"] = get_view_index(scene, **SETTINGS)
        finally:
            plt.close("all")
        for metric, limit in (("b1", DNI*np.sin(np.deg2rad(ELEVATION))), ("b2", 1.)):
            values = maps[f"{name}_{metric}"]
            np.testing.assert_array_equal(np.isfinite(values), valid)
            assert np.isnan(values[~valid]).all() and (values[valid] >= 0).all() and (values[valid] <= limit).all()
    for key in ("observer_index", "observer_valid"):
        np.testing.assert_array_equal(maps[f"current_{key}"], maps[f"no_canopy_{key}"])
    valid = maps["current_observer_valid"]
    origins = maps["current_observer_class"]
    reduction = maps["no_canopy_b1"][valid] - maps["current_b1"][valid]
    assert (reduction >= 0).all() and (reduction > 0).any() and (maps["no_canopy_b1"][valid] == 0).any()
    assert (maps["no_canopy_b2"][valid] == 0).all() and (maps["current_b2"][origins == -2] > 0).all()
    assert (origins == -2).any() and (~valid).any()
    return maps


def capture(work, r2_code, rebuilt, out):
    from voxcity.io import load_h5, save_h5
    from voxcitygml import reapply_canopy

    spec = importlib.util.spec_from_file_location("frozen_r2_trial", r2_code)
    trial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trial)
    r2 = work / "r2-257-kunitachi-c"
    paths = dict(kunitachi=work/"r1-253/run-b/model.h5", komae=work/"r1-255/run-a/model.h5",
                 rebuilt=rebuilt/"model.h5", current=r2/"current.h5", no_canopy=r2/"no_canopy.h5")
    out.mkdir()
    scenes = {name: load_h5(path) for name, path in paths.items()}
    identities = {name: model_identity(city) for name, city in scenes.items()}
    same_identity(identities["kunitachi"], identities["rebuilt"], "R1 rebuilt vs saved")
    with np.load(work/"r1-253/run-b/grid_diagnostics.npz") as saved, np.load(rebuilt/"grid_diagnostics.npz") as new:
        assert saved.files == new.files
        for key in saved.files:
            same_array(saved[key], new[key], f"R1 diagnostic {key}")
    with np.load(r2/"diagnostics.npz") as saved:
        spatial = {key: saved[key] for key in ("horizontal", "absolute_valid", "hag_top", "hag_bottom",
                                              "tin", "tin_z_top", "tin_z_bottom")}
        present = spatial["horizontal"] == trial.PRESENT
        np.testing.assert_array_equal(spatial["hag_bottom"], spatial["hag_top"]*(1-trial.CR))
        assert present.any() and spatial["absolute_valid"].all()
        current, no_canopy, stats, _, tin_air = trial.compare_placement(scenes["kunitachi"], spatial, reapply_canopy)
        z0 = scenes["kunitachi"].extras["voxel_min_z"]
        observer_qa, observation = trial.observer_diagnostic(current, no_canopy, tin_air,
                                                             saved["lon"], saved["lat"], z0)
        for key, value in observation.items():
            same_array(saved[key], value, key)
    for name, model in (("current", current), ("no_canopy", no_canopy)):
        # Read back the regenerated scenarios as part of the new-process check.
        # In-memory canopy aliases may share storage. Model identity compares content.
        same_identity(identities[name], model_identity(model), f"R2 reapply {name} vs saved")
        scenes[name] = model
    for name, city in scenes.items():
        save_h5(out/f"{name}.h5", city)
    maps = synthetic_maps()
    np.savez_compressed(out/"synthetic.npz", **maps)
    write(out/"run.json", dict(
        identities=identities, placement=stats, observers=observer_qa,
        source_shas={name: sha(path) for name, path in paths.items()},
        r2_diagnostics_sha=sha(r2/"diagnostics.npz"), r2_module_sha=sha(r2_code),
        hdf5_shas={name: sha(out/f"{name}.h5") for name in scenes},
        python=platform.python_version(), host=platform.node(), executable=str(Path(sys.executable)),
        packages={name: metadata.version(name) for name in
                  ("voxcity", "voxcitygml", "numpy", "numba", "scipy", "h5py", "rasterio", "geopandas", "timezonefinder")},
        origins={name: json.loads(metadata.distribution(name).read_text("direct_url.json"))
                 for name in ("voxcity", "voxcitygml")},
        reapply_sha=sha(reapply_canopy.__code__.co_filename),
    ))


def read(out):
    from voxcity.io import load_h5

    run = json.loads((out/"run.json").read_text())
    for name, expected in run["identities"].items():
        path = out/f"{name}.h5"
        assert sha(path) == run["hdf5_shas"][name]
        same_identity(expected, model_identity(load_h5(path)), f"new-process readback of {name}")
    write(out/"readback.json", dict(verified=sorted(run["identities"]), hdf5_shas=run["hdf5_shas"]))


def compare(baseline, candidate):
    a, b = (json.loads((root/"run.json").read_text()) for root in (baseline, candidate))
    for record, version, commit in ((a, VOXCITY_VERSION, VOXCITY_COMMIT),
                                    (b, STANDARD_VOXCITY_VERSION, STANDARD_VOXCITY_COMMIT)):
        assert record["packages"]["voxcity"] == version
        assert record["origins"]["voxcity"]["vcs_info"]["commit_id"] == commit
    assert {k: v for k, v in a["packages"].items() if k != "voxcity"} == {
        k: v for k, v in b["packages"].items() if k != "voxcity"
    }
    for root in (baseline, candidate):
        readback = json.loads((root/"readback.json").read_text())
        assert readback["verified"] == sorted(a["identities"])
    for key in ("identities", "placement", "observers", "python", "reapply_sha", "r2_diagnostics_sha", "r2_module_sha"):
        if a[key] != b[key]:
            raise ValueError(f"1.7.0 vs 1.9.0 differs in {key}")
    with np.load(baseline/"synthetic.npz") as old, np.load(candidate/"synthetic.npz") as new:
        assert old.files == new.files
        for key in old.files:
            same_array(old[key], new[key], f"synthetic {key}")
        for name in ("current_b1", "no_canopy_b1", "current_b2", "no_canopy_b2"):
            values = new[name]
            print(name, "NaN", int(np.isnan(values).sum()), "finite-zero", int((values == 0).sum()),
                  "finite range", float(np.nanmin(values)), float(np.nanmax(values)), "max version delta", 0.)
    print("HDF5 bytes match by scene:", {k: v == b["hdf5_shas"][k] for k, v in a["hdf5_shas"].items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for command, params in (("capture", ("work", "r2_code", "rebuilt", "out")),
                            ("read", ("out",)), ("compare", ("baseline", "candidate"))):
        child = commands.add_parser(command)
        for param in params:
            child.add_argument(param, type=Path)
    params = vars(parser.parse_args())
    command = params.pop("command")
    {"capture": capture, "read": read, "compare": compare}[command](**params)


if __name__ == "__main__":
    main()
