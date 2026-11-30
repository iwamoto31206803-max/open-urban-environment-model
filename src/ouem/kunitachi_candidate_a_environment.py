"""Finite-domain CPU B1/B2 evaluation of the saved Kunitachi Candidate A scene."""

import argparse
import json
from pathlib import Path
import subprocess
import time

from affine import Affine
import numpy as np
from pyproj import Geod, Transformer

from ouem import b2_gvi as b2, candidate_b_solar as solar
from ouem.candidate_b_canopy_run import restore_segments
from ouem.consumers.source_h_standard import Watch
from ouem.komae_integration import voxcity_provenance
from ouem.kunitachi_candidate_a import DOMAIN, TARGET
from ouem.native.building.source_h_geometry import require
from ouem.real_komae_solar import AZIMUTH, DNI, ELEVATION
from ouem.real_komae_source_h import digest, write

ROI = (-35076, -33504, -34964, -33392)
SHAPE = (285, 297, 47)
D0 = 73.51899719238281
PINS = {
    "manifest.json": "a1d323e664f342c780725f4d45230def33f8f7c9970ad34050638eda39a6a0fa",
    "model.npz": "ddb95a1ee58e988e5ea58c73b84faf3655abc1999eee1335477ef5a6736c2df3",
    "building_segments.json": "380fb8725b00f42c088c6ddf29de4e465e493a07d3509eb1577f2d761414eabf",
}
SUN = dict(solar.SETTINGS, azimuth_true_deg=AZIMUTH, elevation_deg=ELEVATION, dni_W_m2=DNI)


def within(x, y, bounds):
    west, south, east, north = bounds
    return (x >= west) & (x < east) & (y >= south) & (y < north)


def actual_affine(grid, arrays):
    """Verify every saved pixel centre before applying the engine's UV affine."""
    lon, lat = arrays["centre_lon"], arrays["centre_lat"]
    origin, u, v = (np.asarray(grid[key]) for key in ("origin_lonlat", "u_step_lonlat", "v_step_lonlat"))
    start = origin + lon.shape[0] * u
    affine = Affine(v[0], -u[0], start[0], v[1], -u[1], start[1])
    i, j = np.indices(lon.shape)
    mapped = affine * (j+.5, lon.shape[0]-i-.5)
    require(np.allclose(mapped, (lon, lat), rtol=0, atol=1e-11), "axis", "geographic centres differ from affine")
    xy = Transformer.from_crs(4326, 6677, always_xy=True).transform(lon, lat)
    require(np.allclose(xy, (arrays["centre_x"], arrays["centre_y"]), rtol=0, atol=1e-7),
            "axis", "projected centres differ")
    rectangle = grid["rectangle_vertices_lonlat"]
    azimuth = Geod(ellps="WGS84").inv(*rectangle[0], *rectangle[1])[0]
    require(np.allclose(origin, rectangle[0], rtol=0, atol=1e-11) and u[1] > 0 and v[0] > 0
            and np.isclose(azimuth, grid["axis0_true_azimuth_deg"], rtol=0, atol=1e-9),
            "axis", "saved rotation or hand of the grid differs")
    return affine


def bind(root):
    watch = Watch(root)
    manifest = watch.capture("manifest", "manifest.json", PINS["manifest.json"], json_data=True)
    require(manifest["schema"] == "ouem-kunitachi-candidate-a/v0.1" and manifest["status"] == "COMPLETED",
            "Candidate A", "completed integrated manifest required")
    for name in ("model.npz", "building_segments.json"):
        require(manifest["outputs"][name] == PINS[name], name, "saved identity differs")
    path = watch.capture("model", "model.npz", PINS["model.npz"])
    saved_segments = watch.capture("segments", "building_segments.json", PINS["building_segments.json"], json_data=True)
    with np.load(path, allow_pickle=False) as model:
        arrays = {key: model[key] for key in (
            "current", "no_canopy", "tree", "relative_top", "relative_bottom", "building_ids", "building_heights",
            "ground_indices", "terrain_H", "effective_ground_H", "effective_dem", "centre_x", "centre_y",
            "centre_lon", "centre_lat", "roi_mask")}
    grid = manifest["grid"]
    require(tuple(grid["shape"]) == arrays["current"].shape == SHAPE and grid["rectangle_crs"] == "EPSG:4326"
            and grid["projected_reference_crs"] == "EPSG:6677" and grid["layout"] == "uv_m/SOUTH_UP"
            and tuple(grid["projected_domain_bounds"]) == DOMAIN and tuple(grid["projected_evaluation_ROI_bounds"]) == TARGET
            and grid["nominal_voxel_size_m"] == 1. and grid["D0_effective_H_m"] == D0, "grid", "unexpected saved scene")
    require(arrays["tree"].dtype == bool and np.array_equal(arrays["tree"], arrays["current"] == -2),
            "TREE", "saved tree mask differs")
    ids = arrays["building_ids"]
    require(saved_segments["shape"] == list(ids.shape) == list(SHAPE[:2]), "segments", "incorrect grid shape")
    rows = [[[] for _ in range(ids.shape[1])] for _ in range(ids.shape[0])]
    for row in saved_segments["cells"]:
        i, j = row["i"], row["j"]
        require(type(i) is type(j) is int and 0 <= i < ids.shape[0] and 0 <= j < ids.shape[1]
                and not rows[i][j] and ids[i, j] == row["owner_id"] > 0 and bool(row["segments"]),
                "segments", "invalid, duplicate or mismatched saved owner cell")
        rows[i][j] = row["segments"]
    fields = {key: arrays[key] for key in ("building_ids", "building_heights", "effective_dem")}
    fields["building_segments"] = restore_segments(rows, ids.shape, ids)
    return watch, grid, arrays, fields


def directional_support(grid, valid, roi):
    from voxcity.utils.orientation import direction_to_axis_vector

    direction = direction_to_axis_vector(AZIMUTH, ELEVATION, grid["axis0_true_azimuth_deg"])
    unit = direction[:2]/np.linalg.norm(direction[:2])
    mesh = np.asarray(grid["adjusted_horizontal_mesh_m"])
    require(mesh.shape == (2,) and np.isfinite(mesh).all() and (mesh > 0).all(), "sun", "invalid horizontal spacing")
    scale = float(np.linalg.norm(unit * mesh))
    exit_m = np.full(valid.shape, np.inf)
    for axis, (positions, component) in enumerate(zip(np.indices(valid.shape), unit, strict=True)):
        if component != 0:
            edge_cells = valid.shape[axis]-positions-.5 if component > 0 else positions+.5
            exit_m = np.minimum(exit_m, edge_cells / abs(component) * scale)
    needed = grid["shape"][2] / np.tan(np.deg2rad(ELEVATION)) * max(1., scale)
    considered = roi & valid
    require(considered.any(), "sun", "no valid report observers")
    supported = considered & (exit_m >= needed)
    return supported, np.where(valid, exit_m, np.nan), dict(
        ray_direction=direction.tolist(), required_m=float(needed), minimum_roi_exit_m=float(exit_m[considered].min()),
        considered=int(considered.sum()), outside_support=int((considered & ~supported).sum()),
        scope="finite saved voxel box only; exterior and omitted occluders unverified")


def summary(values, region, valid, origin, *, threshold=0.):
    use = region & valid
    result = dict(cells=int(region.sum()), excluded=int((region & ~valid).sum()))
    for label, mask in (("all", use), ("AIR", use & (origin == 0)), ("TREE", use & (origin == -2))):
        sample = values[mask]
        result[label] = dict(observers=int(sample.size), distribution=b2.distribution(sample),
            mean=float(sample.mean()) if sample.size else None, positive=int((sample > threshold).sum()),
            near_zero=int((np.abs(sample) <= threshold).sum()))
    return result


def export(out, fields, affine):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    roi = fields["report_roi"]
    metrics = {
        "b1_current": ("B1 Current", "W/m2"), "b1_no_canopy": ("B1 No-Canopy", "W/m2"),
        "b1_reduction": ("B1 No-Canopy − Current", "W/m2"),
        "b2_current": ("B2 Current: weighted first-TREE", "dimensionless"),
    }
    for key, (description, units) in metrics.items():
        if key in fields:
            b2.raster(out/(key+".tif"), fields[key], affine, metric=description, units=units)
    for key in ("observer_valid", "report_roi", "b1_directional_support", "observer_origin_display"):
        label = "0 excluded; 1 AIR; 2 TREE" if key == "observer_origin_display" else key
        b2.raster(out/(key+".tif"), fields[key], affine, metric=label, units="category")
    fig, axes = plt.subplots(2, 2, figsize=(11, 9), constrained_layout=True)
    for (key, (title, units)), ax in zip(metrics.items(), axes.flat, strict=True):
        if key in fields:
            vmax = 1. if key == "b2_current" else SUN["dni_W_m2"]*np.sin(np.deg2rad(ELEVATION))
            cmap = plt.get_cmap("YlGn" if key == "b2_current" else "magma").with_extremes(bad="#d2d4d6")
            im = ax.imshow(fields[key], origin="lower", interpolation="nearest", vmin=0, vmax=vmax, cmap=cmap)
            ax.contour(roi, levels=[.5], colors="cyan", linewidths=.85)
            fig.colorbar(im, ax=ax, label=units, shrink=.8)
        ax.set(title=title, xlabel="Engine v (eastward)", ylabel="Engine u (northward)")
    fig.suptitle("Kunitachi Candidate A | finite saved domain\nCyan: report ROI · Gray: excluded observer")
    fig.savefig(out/"environment.png", dpi=145)
    plt.close(fig)


def run(source, output):
    started = time.perf_counter()
    watch, grid, model, fields = bind(source)
    engine = voxcity_provenance()
    require(engine["verified"], "VoxCity", "pinned installation required")
    affine = actual_affine(grid, model)
    x, y = model["centre_x"], model["centre_y"]
    roi = within(x, y, ROI)
    require(np.array_equal(model["roi_mask"], within(x, y, TARGET)) and roi.any()
            and (model["roi_mask"] | ~roi).all() and within(x, y, DOMAIN).all(), "ROI", "saved extent mapping differs")
    current, control = model["current"], model["no_canopy"]
    observer = solar.common_observers(current, control, fields["building_ids"], np.stack((x,y), axis=-1), D0)
    valid, origin = observer["observer_valid"], observer["origin_class_current"]
    require(np.array_equal(observer["surface_index"]+1, model["ground_indices"])
            and np.allclose(model["effective_ground_H"]-D0, model["effective_dem"], rtol=0, atol=1e-10),
            "observer", "saved ground indices or D0 differ")
    support, distance, boundary = directional_support(grid, valid, roi)
    z = observer["observer_xyz"][..., 2]
    arrays = dict(observer, report_roi=roi, target_aoi=model["roi_mask"], b1_directional_support=support,
                  b1_exit_distance_m=distance, observer_origin_display=np.where(valid, np.where(origin == -2, 2, 1), 0).astype("uint8"),
                  observer_above_raw_m=z-model["terrain_H"], observer_above_effective_m=z-model["effective_ground_H"])
    out = Path(output).resolve()
    require(not out.is_relative_to(watch.root), "output", "use a fresh directory outside saved inputs")
    out.mkdir()
    results = {}
    domain = np.ones(valid.shape, bool)
    stage = time.perf_counter()
    try:
        vals, qa = solar.calculate_observed_pair(current, control, fields, grid, model["relative_top"],
                                                  model["relative_bottom"], valid, settings=SUN)
        tol = SUN["irradiance_tolerance_W_m2"]
        bare = vals["no_canopy"][valid]
        require(((bare <= tol) | (np.abs(bare-qa["flat_horizontal_W_m2"]) <= tol)).all(),
                "B1", "TREE-free result differs from opaque-or-unobstructed control")
        arrays.update({"b1_"+key: val for key, val in vals.items()})
        results["B1"] = dict(status="COMPLETED", settings=SUN, qa=qa, support=boundary,
            stats={name: {key: summary(val, region, valid, origin, threshold=tol) for key,val in vals.items()}
                   for name,region in (("domain", domain), ("roi", roi & (~valid | support)))},
            wall_seconds=time.perf_counter()-stage, working_set_end_bytes=b2.memory_bytes())
    except (ValueError, RuntimeError, OSError) as exc:
        results["B1"] = dict(status="BLOCKED", error=str(exc), support=boundary)
    try:
        values, timing = b2.calculate(current, grid, threads=2)
        b2.check_result(values, valid)
        arrays.update(b2_current=values, b2_no_canopy_theoretical=np.where(valid, 0., np.nan))
        results["B2"] = dict(status="COMPLETED", settings=dict(b2.SETTINGS, num_threads=2), timing=timing,
            no_canopy="theoretical zero at valid observers; no API call",
            stats={"domain": summary(values, domain, valid, origin), "roi": summary(values, roi, valid, origin)})
    except (ValueError, RuntimeError, OSError) as exc:
        results["B2"] = dict(status="BLOCKED", error=str(exc))
    stage = time.perf_counter()
    with (out/"environment.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)
    with np.load(out/"environment.npz", allow_pickle=False) as saved:
        require(set(saved.files) == set(arrays) and all(saved[k].dtype == v.dtype
                and np.array_equal(saved[k], v, equal_nan=True) for k,v in arrays.items()), "output", "NPZ readback differs")
    export(out, arrays, affine)
    watch.unchanged()
    repo = Path(__file__).resolve().parents[2]
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()
    complete = all(r["status"] == "COMPLETED" for r in results.values())
    report = dict(status="COMPLETED" if complete else "BLOCKED", profile="finite-domain-only", grid=grid,
        report_roi=list(ROI), report_cells=int(roi.sum()), geotiff_affine=list(affine)[:6], metrics=results,
        observations={name: {key: summary(arrays[key], region, valid, origin)
            for key in ("observer_above_raw_m", "observer_above_effective_m")}
            for name,region in (("domain", domain), ("roi", roi))}, inputs=watch.identities, engine=engine,
        git_head=revision, code_sha256={Path(p).name: digest(p) for p in (__file__, b2.__file__, solar.__file__,
                     solar.direct_solar_at_saved_grid.__code__.co_filename)},
        outputs={path.name: digest(path) for path in out.iterdir()}, export_seconds=time.perf_counter()-stage,
        elapsed_seconds=time.perf_counter()-started, terrain_integration_ready=False,
        scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED")
    write(out/"manifest.pending.json", report)
    (out/"manifest.pending.json").rename(out/"manifest.json")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = run(args.source, args.output)
    print(json.dumps({"status": result["status"], "metrics": {k:v["status"] for k,v in result["metrics"].items()}}))
    return 0 if result["status"] == "COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
