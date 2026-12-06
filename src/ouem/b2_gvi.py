"""Saved B1 inspection and CPU B2/GIS helpers for retained experiments."""
import hashlib
import os
import threading
import time

import numpy as np
import rasterio

from ouem.b2_metrics import METRIC, SETTINGS, check_result, distribution, observers
from ouem.consumers.source_h_standard import Watch, strict_json
from ouem.gis_visualization import inspect_run
from ouem.native.building.source_h_geometry import require
from ouem.runtime import memory_bytes


if __name__ == '__main__':
    raise SystemExit("The Generation 1 B2 benchmark/run entry has retired. See historical replay in README.md.")


def roi_window(roi):
    require(roi.dtype == bool and roi.ndim == 2 and roi.any(), 'B2.ROI', 'nonempty boolean mask required')
    i, j = np.where(roi)
    bounds = [int(i.min()), int(i.max())+1, int(j.min()), int(j.max())+1]
    u0, u1, v0, v1 = bounds
    require(roi[u0:u1, v0:v1].all() and int(roi.sum()) == (u1-u0)*(v1-v0),
            'B2.ROI', 'rectangular saved ROI required; do not invent a new crop')
    return bounds


def load_run(root):
    watch, config, grid, affine, _ = inspect_run(root)
    # Protect every existing run file, not just directly consumed arrays.
    inventory = sorted(p.relative_to(watch.root).as_posix() for p in watch.root.rglob('*') if p.is_file())
    for name in inventory:
        watch.capture('inventory:'+name, name)
    reports = {stage: strict_json((watch.root/stage/'report.json').read_bytes()) for stage in ('voxel', 'solar')}
    for stage, report in reports.items():
        for name, ref in report['outputs'].items():
            watch.capture('output:'+stage+'/'+name, stage+'/'+name, ref['sha256'], ref['size_bytes'])
    upstream = Watch((watch.root/config['artifact_root']).resolve())
    for name, ref in dict(config['inputs'], study_area=config['study_area']).items():
        upstream.capture(name, ref['path'], ref['sha256'])

    def array(stage, name):
        # capture above verifies output size/hash; mmap prevents file writes.
        return np.load(watch.resolve(stage+'/'+name+'.npy'), allow_pickle=False, mmap_mode='r')
    current = array('solar', 'current_voxels')
    require(current.dtype == np.int8 and list(current.shape) == grid['shape'],
            'B2.voxels', 'Current dtype/shape differs from saved grid')
    codes, counts = np.unique(current, return_counts=True)
    require(set(map(int, codes)) <= {-3, -2, -1, 0, 1}, 'B2.classes', 'unsupported/NoData voxel class')
    require(np.array_equal(current == -2, array('solar', 'tree_mask')), 'B2.TREE', 'saved TREE mask mismatch')
    require(np.array_equal(np.where(current == -2, 0, current), array('solar', 'no_canopy_voxels')),
            'B2.Current', 'non-TREE occupancy differs from saved control')
    index, valid, origin_class = observers(current)
    require(np.array_equal(valid, array('solar', 'observer_valid')) and
            np.array_equal(index[valid], array('solar', 'observer_index_k')[valid]),
            'B2.observer', 'independent GVI observers differ from saved B1')
    for name in ('terrain_H', 'effective_ground_H', 'effective_dem'):
        require(np.isfinite(array('voxel', name)).all(), 'B2.ground', 'missing ground; no fill')
    roi = array('voxel', 'roi_mask')
    bounds = roi_window(roi)
    missing, outside = (array('solar', name) for name in ('canopy_missing', 'canopy_outside'))
    preflight = dict(shape_uvz=list(current.shape), dtype=str(current.dtype),
        classes={str(int(k)):int(v) for k, v in zip(codes, counts)},
        class_meanings={'-3':'Building', '-2':'TREE', '-1':'subsurface', '0':'AIR', '1':'Bareland surface'},
        domain_cells=int(valid.size), valid_observers=int(valid.sum()),
        invalid_observers=int((~valid).sum()), observers_in_TREE=int((origin_class[valid] == -2).sum()),
        selected_observer_index_range=[int(index[valid].min()), int(index[valid].max())],
        observer_centre_H_range_m=[float(grid['D0_effective_H_m']+index[valid].min()+.5),
                                   float(grid['D0_effective_H_m']+index[valid].max()+.5)],
        roi_uv_bounds_exclusive=bounds, evaluation_cells=int(roi.sum()),
        evaluation_shape_uv=[bounds[1]-bounds[0], bounds[3]-bounds[2]],
        canopy_missing_cells=int(missing.sum()), canopy_outside_cells=int(outside.sum()),
        source_NoData_policy='Ground must be finite; canopy missing/outside retained as source uncertainty, not absence proof',
        provenance_scope='Completed B1 reports/receipt, all delivered output hashes and frozen config input identities; no fresh Consumer/rebuild')
    watch.unchanged()
    upstream.unchanged()
    return dict(root=watch.root, watch=watch, upstream=upstream, inventory=inventory,
                config=config, grid=grid, affine=affine, current=current, roi=roi,
                index=index, valid=valid, origin_class=origin_class, preflight=preflight)


def unchanged(saved):
    inventory = sorted(p.relative_to(saved['root']).as_posix() for p in saved['root'].rglob('*') if p.is_file())
    require(inventory == saved['inventory'], 'B2.immutability', 'run file inventory changed')
    saved['watch'].unchanged()
    saved['upstream'].unchanged()


def calculate(voxels, grid, threads=2):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from numba import get_num_threads, set_num_threads
    from voxcity.models import VoxCity, VoxelGrid, GridMetadata
    from voxcity.simulator.visibility.view import get_view_index
    require(type(threads) is int and 1 <= threads <= 8, 'B2.threads', '1..8 CPU threads required')
    previous = get_num_threads()
    set_num_threads(threads)
    before = set(plt.get_fignums())
    digest = hashlib.sha256(voxels.tobytes()).hexdigest()
    rectangle = grid['rectangle_vertices_lonlat']
    meta = GridMetadata('EPSG:4326', (min(p[0] for p in rectangle), min(p[1] for p in rectangle),
                                   max(p[0] for p in rectangle), max(p[1] for p in rectangle)), 1.)
    scene = VoxCity(VoxelGrid(voxels, meta), None, None, None, None)
    samples = [memory_bytes()]
    stop = threading.Event()
    def monitor():
        while not stop.wait(.1):
            samples.append(memory_bytes())
    monitor_thread = threading.Thread(target=monitor, daemon=True)
    monitor_thread.start()
    started, cpu = time.perf_counter(), time.process_time()
    try:
        result = get_view_index(scene, **SETTINGS, num_threads=threads)
        elapsed, cpu_seconds = time.perf_counter()-started, time.process_time()-cpu
    finally:
        stop.set()
        monitor_thread.join()
        samples.append(memory_bytes())
        for number in set(plt.get_fignums())-before:
            plt.close(number)
        set_num_threads(previous)
    require(set(plt.get_fignums()) == before, 'B2.figures', 'new API figures remain')
    require(hashlib.sha256(voxels.tobytes()).hexdigest() == digest, 'B2.input', 'API modified Current')
    timing = dict(wall_seconds=elapsed, process_cpu_seconds=cpu_seconds,
                  mean_cpu_cores=cpu_seconds/elapsed, logical_cpu_count=os.cpu_count(), numba_threads=threads,
                  working_set_start_bytes=samples[0], sampled_peak_working_set_bytes=max(samples),
                  working_set_end_bytes=samples[-1], memory_sample_interval_seconds=.1,
                  scope='Public API including JIT/cache loading, map and Agg plot/show; imports excluded')
    return result, timing


def raster(path, values, affine, *, metric=METRIC, units='dimensionless'):
    data = values[::-1, :].astype('uint8') if values.dtype == bool else values[::-1, :]
    nodata = np.nan if data.dtype.kind == 'f' else None
    with rasterio.open(path, 'w', driver='GTiff', count=1, crs=4326, transform=affine,
                       height=data.shape[0], width=data.shape[1], dtype=data.dtype,
                       nodata=nodata, compress='deflate') as ds:
        ds.write(data, 1)
        ds.update_tags(metric=metric, units=units, uv_to_raster='row=nu-1-u; col=v')
    with rasterio.open(path) as ds:
        require(ds.crs.to_epsg() == 4326 and ds.transform == affine and ds.shape == data.shape and
                np.array_equal(ds.read(1), data, equal_nan=True)
                and ds.tags().get('metric') == metric and ds.tags().get('units') == units,
                'B2.TIFF', 'CRS/affine/shape/values/metadata mismatch')
        valid = ~np.isnan(data) if data.dtype.kind == 'f' else np.ones(data.shape, dtype=bool)
        require(np.array_equal(ds.read_masks(1) > 0, valid), 'B2.TIFF.mask', 'NoData/zero mask mismatch')


def provenance(saved):
    return dict(run_root=str(saved['root']), files=saved['watch'].identities,
                config_input_root=str(saved['upstream'].root), config_inputs=saved['upstream'].identities)
