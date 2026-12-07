"""Windows R4-A supervisor and instrumentation for the existing 1 m CLI."""

import argparse
import ctypes
from ctypes import wintypes
from contextlib import ExitStack
from functools import wraps
import gzip
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
from unittest.mock import patch


GIB = 1024**3
RESERVE = 6 * GIB
DISK_RESERVE = 10 * GIB
SECONDS = 1800
SOURCE = Path("data/work/r1-253")


class Performance(ctypes.Structure):
    _fields_ = (
        [("size", wintypes.DWORD)]
        + [(key, ctypes.c_size_t) for key in (
            "committed", "commit_limit", "commit_peak", "physical", "available", "cache",
            "kernel", "kernel_paged", "kernel_nonpaged", "page_size")]
        + [(key, wintypes.DWORD) for key in ("handles", "processes", "threads")]
    )


def headroom(root):
    info = Performance()
    info.size = ctypes.sizeof(info)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(info), info.size):
        raise ctypes.WinError()
    return dict(physical_bytes=info.physical * info.page_size,
                available_bytes=info.available * info.page_size,
                commit_bytes=info.committed * info.page_size,
                commit_limit_bytes=info.commit_limit * info.page_size,
                disk_free_bytes=shutil.disk_usage(root).free)


def stop_reason(system, private_bytes, budget, elapsed, *, max_seconds=SECONDS):
    if system["available_bytes"] < RESERVE:
        return "physical RAM reserve"
    if system["commit_limit_bytes"] - system["commit_bytes"] < RESERVE:
        return "system commit reserve"
    if system["disk_free_bytes"] < DISK_RESERVE:
        return "disk reserve"
    if private_bytes > budget:
        return "experiment private commit budget"
    if elapsed >= max_seconds:
        return f"{max_seconds/60:g} minute stage limit"
    return None


def monitor(log, budget, args, *, worker_path=__file__, max_seconds=SECONDS):
    if type(max_seconds) is not int or not (
        max_seconds == SECONDS or args[0] == "run" and SECONDS < max_seconds <= 3600
    ):
        raise ValueError("Only run can extend the 30 minute monitor limit, up to 60 minutes")
    import psutil  # Already present in the approved experimental venv.

    initial = headroom(log.parent)
    if stop_reason(initial, 0, budget, 0) or budget > min(
        initial["available_bytes"], initial["commit_limit_bytes"] - initial["commit_bytes"]
    ) - RESERVE:
        raise RuntimeError(f"Insufficient initial headroom for {budget} bytes: {initial}")
    with log.with_suffix(".samples.jsonl").open("x", encoding="utf-8") as samples, log.open("x", encoding="utf-8") as output:
        child = subprocess.Popen([sys.executable, "-u", "-B", worker_path, "worker", *args],
                                 stdout=output, stderr=subprocess.STDOUT)
        root = psutil.Process(child.pid)
        seen = {root.pid: root}
        started = time.monotonic()
        reason = None
        try:
            while child.poll() is None:
                elapsed = time.monotonic() - started
                system = headroom(log.parent)
                processes = []
                for process in list(seen.values()):
                    try:
                        seen.update((p.pid, p) for p in process.children())
                    except psutil.NoSuchProcess:
                        continue
                for process in list(seen.values()):
                    try:
                        mem = process.memory_info()
                        cpu = process.cpu_times()
                        processes.append(dict(pid=process.pid, rss=mem.rss, peak_rss=mem.peak_wset,
                                              private=mem.private, peak_commit=mem.peak_pagefile,
                                              faults=mem.num_page_faults, cpu=cpu.user+cpu.system))
                    except psutil.NoSuchProcess:
                        continue
                private = sum(p["private"] for p in processes)
                reason = stop_reason(system, private, budget, elapsed, max_seconds=max_seconds)
                samples.write(json.dumps(dict(at=time.time(), seconds=elapsed, **system, processes=processes,
                                              reason=reason)) + "\n")
                samples.flush()
                if reason:
                    break
                time.sleep(.5)
        finally:
            alive = [p for p in seen.values() if p.is_running()]
            if child.poll() is None or any(p.pid != child.pid for p in alive):
                for process in reversed(alive):
                    try:
                        process.kill()
                    except psutil.NoSuchProcess:
                        pass
                _, remaining = psutil.wait_procs(alive, timeout=5)
                if remaining:
                    raise RuntimeError(f"Monitor could not stop: {[p.pid for p in remaining]}")
            child.wait()
        summary = dict(status="STOPPED" if reason else "PASS" if child.returncode == 0 else "FAILED",
                       reason=reason, exit_code=child.returncode, seconds=time.monotonic()-started,
                       initial=initial, final=headroom(log.parent), budget_bytes=budget, max_seconds=max_seconds)
        log.with_suffix(".status.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
        print(json.dumps(summary), flush=True)
        return 1 if reason else child.returncode


def timed(name, function):
    @wraps(function)
    def call(*args, **kwargs):
        started, cpu = time.time(), time.process_time()
        print("R4 " + json.dumps(dict(start=name, at=started)), flush=True)
        try:
            return function(*args, **kwargs)
        finally:
            ended = time.time()
            print("R4 " + json.dumps(dict(end=name, at=ended, seconds=ended-started,
                                         cpu_seconds=time.process_time()-cpu)), flush=True)
    return call


def study_bounds(width):
    if width <= 0 or width % 2:
        raise ValueError("Use a positive even width in metres")
    half = width // 2
    return [-34281-half, -33669-half, -34281+half, -33669+half]


def central_roi(paths):
    """Summarize the physical 48 m ROI and check exact cross-model XY support."""
    import numpy as np
    from scipy.spatial import cKDTree

    lower_x, lower_y, upper_x, upper_y = study_bounds(48)
    baseline_xy = None
    for path in paths:
        with np.load(Path(path)/"diagnostics.npz") as data:
            x, y = data["easting"], data["northing"]
            mask = (lower_x <= x) & (x < upper_x) & (lower_y <= y) & (y < upper_y)
            xy = np.column_stack((x[mask], y[mask]))
            summary = dict(path=path, centres=len(xy), xy_min=xy.min(axis=0).tolist(),
                           xy_max=xy.max(axis=0).tolist())
            for name in ("building", "tree", "observer_valid"):
                summary[name] = int(data[name][mask].sum())
            for name in ("tin", "dem", "ground_or_fallback_z", "observer_z",
                         "b1_current", "b1_no_canopy", "b1_reduction", "b2_current", "b2_no_canopy"):
                values = data[name][mask]
                finite = values[np.isfinite(values)]
                summary[name] = dict(finite=len(finite), min=float(finite.min()), max=float(finite.max()),
                                     mean=float(finite.mean())) if len(finite) else dict(finite=0)
        if baseline_xy is None:
            baseline_xy = xy
        else:
            # Nearest-neighbour distances describe registration only. Values are never transferred.
            distance, index = cKDTree(baseline_xy).query(xy)
            summary.update(exact_baseline_xy=int(np.count_nonzero(distance == 0.)),
                           nearest_baseline_unique=len(np.unique(index)),
                           nearest_baseline_distance_m=np.quantile(distance, [0., .5, 1.]).tolist())
        print(json.dumps(summary), flush=True)


def prepare(width, out):
    import numpy as np
    import rasterio
    from pyproj import Transformer
    import shapely
    from voxcitygml.grid_utils import compute_grid_params
    from voxcitygml.landcover.citygml_landcover import get_citygml_land_cover_polygons
    from ouem import r1_base_city as r1, r2_canopy_trial as canopy, r2_cpu_evaluation as cpu

    bounds = study_bounds(width)
    buffered = np.array(r1.rectangle(bounds, pad=20))
    # 53394336 nominal third-mesh extents, where this scenario has one building member.
    west, south, east, north = 139.45, 35 + 41.5/60, 139.4625, 35.7
    if not (((west, south) < buffered) & (buffered < (east, north))).all():
        raise ValueError(f"Buffered footprint crosses the 53394336 building member: {buffered.tolist()}")
    out.mkdir()
    config = json.loads(Path("config/r3/kunitachi.json").read_text(encoding="utf-8"))
    prior = json.loads((SOURCE/"dataset/inputs.json").read_text(encoding="utf-8"))
    building = SOURCE/"dataset/udx/bldg/53394336_bldg_6697_op.gml"
    dem, land = (SOURCE/f"533943_{layer}_6697_op.gml.gz" for layer in ("dem", "luse"))
    originals = {p.name: r1.sha(p) for p in (building, dem, land)}
    if originals != prior["original"]:
        raise ValueError("The R1 source hashes have changed")
    tile, dates = Path(config["chm_tile"]), Path(config["image_dates"])
    receipt = json.loads(Path(config["chm_receipt"]).read_text(encoding="utf-8"))
    canopy.identify(tile, receipt["tiles"][0]["sha256"])
    canopy.identify(dates, config["image_dates_sha256"])
    lon, lat = compute_grid_params(buffered.tolist(), 1.).cell_centres()
    with rasterio.open(tile) as ds:
        x, y = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(*buffered.T)
        col, row = ~ds.transform * (x, y)
        c0, r0 = np.floor([min(col), min(row)]).astype(int)-1
        c1, r1p = np.ceil([max(col), max(row)]).astype(int)+1
        canopy.require(0 <= c0 < c1 <= ds.width and 0 <= r0 < r1p <= ds.height, "CHMv2 buffer outside tile")
        chm = ds.read(1, masked=True, window=rasterio.windows.Window(c0, r0, c1-c0, r1p-r0))
        canopy.require(not np.ma.getmaskarray(chm).any() and (chm.data >= 0).all(), "Unknown buffered CHMv2 pixels")
    date_counts = timed("buffered_image_dates", cpu.photo_dates)(dates, lon, lat)
    dataset = out/"dataset"
    with gzip.open(dem, "rb") as terrain, gzip.open(land, "rb") as luse:
        timed("stage_originals", r1.stage)(building, terrain, luse, (building.name, dem.stem, land.stem),
                                           dataset, bounds, (632445992, 302798028), originals)
    heights, overlap = timed("buffered_tin", r1.source_tin)(dataset/"udx/dem"/dem.stem, lon, lat)
    canopy.require(overlap <= 1e-6, "Buffered original TIN overlap differs")
    polygons = timed("buffered_luse", get_citygml_land_cover_polygons)(str(dataset), buffered.tolist())
    coverage = shapely.union_all([polygon for _, polygon in polygons])
    shapely.prepare(coverage)
    uncovered = int(np.count_nonzero(~shapely.covers(coverage, shapely.points(lon, lat))))
    config.update(bounds_6677=bounds, dataset=str(dataset))
    r1.write(out/"eligibility.json", dict(buffer_corners=buffered.tolist(), buffered_centres=int(lon.size),
             tin_range_m=[float(heights.min()), float(heights.max())], tin_overlap_m=overlap, dates=date_counts,
             chm_window=[int(i) for i in (r0, c0, r1p, c1)], chm_pixels=int(chm.size),
             luse_polygons=len(polygons), luse_uncovered_centres=uncovered))
    canopy.require(uncovered == 0, f"Land-use coverage missing at {uncovered} buffered centres")
    r1.write(out/"scene.json", config)


def worker(args):
    from ouem import r1_base_city as r1, r2_cpu_evaluation as cpu, r3_city as r3

    def local_only(event, _):
        if event in {"socket.connect", "socket.getaddrinfo"}:
            raise RuntimeError("R4-A uses staged local sources")

    sys.addaudithook(local_only)
    if args[0] == "prepare":
        timed("prepare", prepare)(int(args[1]), Path(args[2]))
        return
    import voxcity.io
    import voxcitygml
    from voxcity.simulator.solar import radiation
    from voxcity.simulator.visibility import view

    with ExitStack() as scope:
        def wrap(module, names):
            for name in names:
                scope.enter_context(patch.object(module, name, timed(name, getattr(module, name))))

        wrap(r3, ("check_runtime", "load_base", "source_tin", "verify_footprint", "source_sample",
                  "photo_dates", "compare_placement", "matched_observers", "boundary_diagnostic",
                  "evaluate", "write_gis", "plot_evaluation", "read_gis", "snapshot"))
        wrap(r1, ("source_tin", "snapshot"))
        wrap(voxcitygml, ("generate_voxcity",))
        wrap(voxcity.io, ("save_h5", "load_h5"))
        wrap(r3.np, ("savez_compressed",))
        wrap(radiation, ("get_direct_solar_irradiance_map",))
        wrap(view, ("get_view_index",))
        sys.argv = [r3.__file__, *args]
        timed(args[0], r3.main)()


if __name__ == "__main__":
    if sys.argv[1:2] == ["worker"]:
        worker(sys.argv[2:])
    elif sys.argv[1:2] == ["central-roi"]:
        central_roi(sys.argv[2:])
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("log", type=Path)
        parser.add_argument("budget_gib", type=float)
        parser.add_argument("command", nargs=argparse.REMAINDER)
        options = parser.parse_args()
        sys.exit(monitor(options.log, int(options.budget_gib*GIB), options.command))
