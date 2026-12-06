"""Shared CPU B2 conditions and observer and result checks."""

import numpy as np

from ouem.native.building.source_h_geometry import require


METRIC = 'CPU weighted first-TREE view index'
SETTINGS = dict(fast_path=False, mode=None, hit_values=(-2,), inclusion_mode=True,
                tree_k=0.5, tree_lad=1.0, view_point_height=1.5,
                N_azimuth=120, N_elevation=20, elevation_min_degrees=-30,
                elevation_max_degrees=30, ray_sampling='grid',
                include_building_roofs=False, obj_export=False)


def distribution(values):
    values = np.asarray(values)
    values = values[np.isfinite(values)]
    if not values.size:
        return dict(count=0)
    return dict(count=int(values.size), zero=int((values == 0).sum()),
                positive=int((values > 0).sum()), mean=float(values.mean()),
                **dict(zip(('min', 'p05', 'median', 'p95', 'max'),
                           map(float, np.percentile(values, [0, 5, 50, 95, 100])))))


def observers(voxels, height=1.5, mesh=1.):
    """Independent surface/observer diagnostic; no ray tracing or engine helper."""
    shape = voxels.shape[:2]
    index = np.full(shape, -1, dtype=np.int64)
    selected = np.zeros(shape, dtype=bool)
    valid = np.zeros(shape, dtype=bool)
    for z in range(1, voxels.shape[2]):
        above, below = voxels[:, :, z], voxels[:, :, z-1]
        transition = (~selected & np.isin(above, (0, -2)) & ~np.isin(below, (0, -2)))
        selected |= transition
        allowed = transition & (below >= 0) & ~np.isin(below, (7, 8, 9))
        index[allowed] = z + int(height / mesh)
        valid |= allowed
    capacity = valid & ((index < 0) | (index >= voxels.shape[2]))
    require(not capacity.any(), 'B2.observer.capacity', 'selected observer outside Z; no finite-zero repair')
    origin_class = np.full(shape, 127, dtype=np.int8)
    i, j = np.where(valid)
    origin_class[i, j] = voxels[i, j, index[i, j]]
    require(np.isin(origin_class[valid], (0, -2)).all(), 'B2.observer.class', 'observer in opaque voxel')
    return index, valid, origin_class


def check_result(values, valid):
    require(values.shape == valid.shape and values.dtype == np.float64, 'B2.result', 'wrong map shape/dtype')
    require(np.array_equal(np.isfinite(values), valid) and np.isnan(values[~valid]).all(),
            'B2.mask', 'unexpected API finite/NaN mask; no replacement')
    require(np.all((values[valid] >= 0) & (values[valid] <= 1)), 'B2.range', 'outside dimensionless 0..1')
