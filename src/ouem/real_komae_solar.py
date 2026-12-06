"""Source-H canopy placement and fixed-sun helpers for retained workflows and QA."""
import math
from types import SimpleNamespace

import numpy as np

from ouem.b1_conditions import AZIMUTH, B1_OPTIONS, DNI, ELEVATION
from ouem.height_envelope import sample_raster
from ouem.native.building.source_h_geometry import require
from ouem.real_komae_source_h import distribution
from ouem.real_komae_voxel import audit_voxels, effective_ground

BASE_REPORT_SHA = '9af5854c6838ecf14af09e0315ca09c77756af5a962f4f473d4eb4a7ffe6eb64'
ENVELOPE_SHA = '6121cbf732f8ece9553013be2483203f08faf9a8d364136a919c184b46738d68'


if __name__ == '__main__':
    raise SystemExit("The Generation 1 Solar runner has retired. See historical replay in README.md.")


def sample_canopy(paths, x, y):
    """Reuse nearest sampler with saved engine centres, never a projected grid."""
    grid = SimpleNamespace(height=x.shape[0], width=x.shape[1], epsg=6677, centres=lambda: (x, y))
    samples = [sample_raster(p, grid) for p in paths]
    for sample in samples:
        require(sample.metadata['crs'] == 'EPSG:6677', 'Canopy.CRS', 'explicit EPSG:6677 required')
    top, bottom, state = (s.values for s in samples)
    missing = np.logical_or.reduce([s.missing for s in samples])
    outside = np.logical_or.reduce([s.outside for s in samples])
    finite = np.isfinite(top) & np.isfinite(bottom) & np.isfinite(state)
    valid = ~missing & ~outside & finite & (state == 1)
    require(not np.any(valid & (bottom > top)), 'Canopy.order', 'valid bottom exceeds top')
    candidate = valid & (top > bottom)
    return dict(top=top, bottom=bottom, state=state, missing=missing, outside=outside,
                valid=valid, candidate=candidate)


def integrate_canopy(base, a, segments, sampled, d0, *, numba, terrain_only=False):
    """Public API placement on a shared Z domain; base positions/origin stay fixed."""
    from voxcity.generator.voxelizer import Voxelizer, NUMBA_AVAILABLE
    require(numba == NUMBA_AVAILABLE, 'Canopy.kernel', 'rounding mode differs from installed API')
    require(base.ndim == 3 and base.dtype.kind in 'iu' and base.shape[:2] == segments.shape,
            'Canopy.shape', 'integer 3D base and matching segment grid required')
    ground = a['effective_ground_H']
    require(all(np.asarray(v).shape == base.shape[:2] for v in
            (ground, a['building_ids'], a['building_heights'], a['terrain_H'], a['effective_dem'],
             a['ground_indices'], sampled['top'], sampled['bottom'], sampled['candidate'], sampled['valid'])),
            'Canopy.shape', 'all canopy/ground grids must match base XY')
    require(a['building_ids'].dtype.kind in 'iu' and np.all(a['building_ids'] >= 0)
            and np.isfinite(a['building_heights']).all() and np.all(a['building_heights'] >= 0),
            'Canopy.building', 'finite nonnegative heights and integer IDs required')
    require(np.isfinite(d0) and np.isfinite(ground).all(), 'Canopy.ground', 'finite H required')
    conditioned, fresh_d0 = effective_ground(a['building_ids'], a['terrain_H'])
    require(d0 == fresh_d0 and np.array_equal(ground, conditioned)
            and np.allclose(ground-d0, a['effective_dem'], atol=1e-10, rtol=0),
            'Canopy.ground', 'D0/effective ground changed')
    if terrain_only:
        require(np.all(a['building_heights'] == 0), 'Canopy.building',
                'terrain-only integration requires zero building heights')
    _, fresh_indices = audit_voxels(base, a['building_ids'], a['terrain_H'], segments,
                                    a['effective_dem'], d0, numba=numba, terrain_only=terrain_only)
    require(np.array_equal(fresh_indices, a['ground_indices']), 'Canopy.ground', 'ground indices changed')
    candidate = sampled['candidate']
    require(candidate.dtype == bool and sampled['valid'].dtype == bool
            and np.isfinite(sampled['top'][sampled['valid']]).all()
            and np.isfinite(sampled['bottom'][sampled['valid']]).all()
            and not np.any(sampled['valid'] & (sampled['bottom'] > sampled['top']))
            and np.array_equal(candidate, sampled['valid'] & (sampled['top'] > sampled['bottom'])),
            'Canopy.input', 'finite valid ordered envelope and exact candidate mask required')
    below = candidate & (sampled['bottom'] < ground)
    active = candidate & ~below
    high = np.where(active, sampled['top']-ground, 0.)
    low = np.where(active, sampled['bottom']-ground, 0.)
    require(np.all((0 <= low) & (low <= high)), 'Canopy.relative', 'unsupported relative interval')
    dtype = np.float32 if numba else np.float64
    with np.errstate(over='ignore'):
        require(np.isfinite(high.astype(dtype)).all() and np.isfinite(low.astype(dtype)).all(),
                'Canopy.relative', 'interval cannot be represented by installed kernel')
    intervals = []
    expanded, vanished = 0, 0
    for i, j in np.argwhere(active):
        g = int(a['ground_indices'][i, j])
        lo, hi = (int(float(dtype(v))+.5) for v in (low[i,j], high[i,j]))
        if lo == hi and lo > 0: lo -= 1; expanded += 1
        if hi <= lo: vanished += 1; continue
        intervals.append((i, j, g+lo, g+hi))
    tree_end = max((end for _,_,_,end in intervals), default=0)
    observers = a['ground_indices'][a['building_ids'] == 0]+1
    observer_size = int(observers.max())+1 if observers.size else 0
    nz = max(base.shape[2], tree_end, observer_size)
    require(nz <= np.iinfo(np.intp).max//(base.shape[0]*base.shape[1]*base.dtype.itemsize),
            'Canopy.Z', 'shared array exceeds addressable capacity')
    generated = Voxelizer(1., 'Standard').generate_combined(
        a['building_heights'].copy(), segments.copy(), a['building_ids'].copy(),
        np.ones(ground.shape, dtype=int), a['terrain_H'].copy(), high, low, print_class_info=False)
    allocated = list(generated.shape)
    require(generated.shape[:2] == base.shape[:2] and generated.shape[2] >= tree_end,
            'Canopy.Z', 'public allocation cannot contain required TREE intervals; no repair of clipped output')
    require(not np.any(generated[:, :, nz:] != 0), 'Canopy.Z', 'unexpected occupied voxel outside shared domain; no clipping')
    if generated.shape[2] < nz:
        generated = np.pad(generated, ((0,0),(0,0),(0,nz-generated.shape[2])))
    current = generated[:, :, :nz].copy()
    tree = current == -2
    no_canopy = current.copy(); no_canopy[tree] = 0
    reference = np.pad(base, ((0,0),(0,0),(0,nz-base.shape[2])))
    require(np.array_equal(no_canopy, reference), 'case_pair', 'non-TREE voxels differ from base plus upper air')
    expected = np.zeros(current.shape, dtype=bool)
    removed_building = 0
    top_error, bottom_error = [], []
    for i, j, start, end in intervals:
        require(0 <= start < end <= nz, 'Canopy.Z', 'tree interval exceeds shared grid')
        expected[i,j,start:end] = True
        removed_building += int(np.count_nonzero(reference[i,j,start:end] == -3))
        bottom_error.append(d0+start-sampled['bottom'][i,j])
        top_error.append(d0+end-sampled['top'][i,j])
    expected[reference == -3] = False
    require(np.array_equal(expected, tree), 'TREE.scalar_qa', 'public TREE placement differs from scalar interval oracle')
    require(not np.any(tree & (reference != 0)), 'TREE.overlap', 'TREE inside Building/ground/surface')
    require(tree.any(), 'TREE', 'no candidate produced TREE voxels')
    return current, no_canopy, tree, high, low, dict(
        status='PASS', candidate_columns=int(candidate.sum()), zero_depth_valid_columns=int((sampled['valid'] & ~candidate).sum()),
        below_effective_ground_excluded_columns=int(below.sum()), active_columns=int(active.sum()),
        tree_columns=int(tree.any(axis=2).sum()), tree_voxels=int(tree.sum()),
        building_priority_removed_tree_voxels=removed_building, thin_crown_expanded_columns=expanded,
        zero_after_rounding_columns=vanished, public_api_allocated_shape=allocated, saved_shape=list(current.shape),
        bottom_edge_minus_envelope_H_m=distribution(bottom_error), top_edge_minus_envelope_H_m=distribution(top_error),
        building_and_ground_unchanged=True, no_canopy_equals_base_plus_upper_air=True,
        vertical_domain=dict(policy='max(base_Z, nonempty_TREE_end, nonbuilding_observer_index+1)',
            base_shape=list(base.shape), shared_shape=list(current.shape), D0_H_m=d0,
            required_TREE_end_index=tree_end, required_observer_layers=observer_size,
            added_upper_air_layers=nz-base.shape[2], base_prefix_equal=True),
        method='Public generate_combined; shared upper Z from actual placement rules; base plus upper air, no occupied clipping or H offset.',
        presence_rule='state1 AND unmasked/inside/finite AND top>bottom; positive estimated crown depth, not verified tree presence; exclude below-effective-ground intervals without adjusting H')


def integrate_common_canopy(base, a, segments, presence, top, bottom, valid, d0, *,
                            profile, provenance, numba, terrain_only=False):
    """Place complete Meta canopy inputs already aligned to the base engine centres.

    Presence uses the mapped Envelope fields. Top and bottom are compatible
    absolute elevations in metres. The caller owns alignment and provenance
    verification. The return value follows integrate_canopy.
    """
    require(profile == "meta_estimated_canopy_hag"
            and isinstance(provenance, str) and provenance.strip(),
            "Canopy.common", "reviewed Meta profile and source reference required")
    shape = base.shape[:2]
    masks = [presence[name] for name in
             ("present", "absent", "unknown", "assessed_domain", "source_support")]
    require(all(isinstance(mask, np.ndarray) and mask.shape == shape and mask.dtype == bool
                for mask in (*masks, valid)),
            "Canopy.common", "Boolean masks must match the engine XY grid")
    present, absent, unknown, assessed, supported = masks
    require(not unknown.any() and assessed.all() and supported.all()
            and np.all(present ^ absent) and valid.all(),
            "Canopy.common", "complete assessed domain and valid heights required")
    require(all(isinstance(z, np.ndarray) and z.shape == shape and z.dtype.kind in "iuf"
                for z in (top, bottom)),
            "Canopy.common", "numeric top and bottom must match the engine XY grid")
    candidate = top > bottom
    require(not np.any(absent & candidate), "Canopy.common",
            "positive-depth Envelope conflicts with modelled absence")
    sampled = dict(top=top, bottom=bottom, valid=valid, candidate=candidate & present)
    return integrate_canopy(base, a, segments, sampled, d0, numba=numba, terrain_only=terrain_only)


def shared_grid(grid, tree_qa):
    domain = tree_qa['vertical_domain']
    require(grid['shape'] == domain['base_shape'] and grid['D0_effective_H_m'] == domain['D0_H_m'],
            'grid.Z', 'base shape/origin differs from integration')
    return dict(grid, shape=domain['shared_shape'], vertical_domain=domain)


def direct_solar_at_saved_grid(vox, a, grid, high, low, *, azimuth=AZIMUTH, elevation=ELEVATION, dni=DNI):
    """One B1 public-API calculation, also reusable by saved-model experiments."""
    from voxcity.models import VoxCity, VoxelGrid, GridMetadata, BuildingGrid, LandCoverGrid, DemGrid, CanopyGrid
    from voxcity.simulator.solar.radiation import get_direct_solar_irradiance_map

    rectangle = grid['rectangle_vertices_lonlat']
    bounds = (min(p[0] for p in rectangle), min(p[1] for p in rectangle), max(p[0] for p in rectangle), max(p[1] for p in rectangle))
    meta = GridMetadata('EPSG:4326', bounds, 1.)
    present = bool(np.any(vox == -2))
    scene = VoxCity(VoxelGrid(vox, meta), BuildingGrid(a['building_heights'], a['building_segments'], a['building_ids'], meta),
                    LandCoverGrid(np.ones(vox.shape[:2], dtype=int), meta), DemGrid(a['effective_dem'], meta),
                    CanopyGrid(high if present else np.zeros(vox.shape[:2]), meta,
                               bottom=low if present else np.zeros(vox.shape[:2])), extras={'rotation_angle':grid['axis0_true_azimuth_deg']})
    before = vox.copy()
    result = get_direct_solar_irradiance_map(scene, azimuth, elevation, dni, **B1_OPTIONS)
    require(np.array_equal(vox, before), 'solar.inputs', 'API changed voxel input')
    valid = a['building_ids'] == 0
    require(np.array_equal(np.isfinite(result), valid), 'solar.mask', 'unexpected observer mask')
    return np.where(valid, result, np.nan)


def solar_pair(current, no_canopy, a, grid, high, low, *, maximum_source_H=None):
    from voxcity.models import VoxCity, VoxelGrid, GridMetadata, BuildingGrid, LandCoverGrid, DemGrid, CanopyGrid
    from voxcity.utils.orientation import direction_to_axis_vector
    ids = a['building_ids']; valid = ids == 0
    origin_k = a['ground_indices']+1  # int(1.5 / 1m) added to first walkable transition
    require(current.ndim == 3 and current.shape == no_canopy.shape and current.shape[:2] == ids.shape
            and ('shape' not in grid or list(current.shape) == grid['shape']), 'solar.grid', 'different case/metadata shapes')
    require(np.array_equal(np.where(current == -2, 0, current), no_canopy), 'solar.pair', 'non-TREE voxels differ')
    require(np.all((origin_k[valid] >= 0) & (origin_k[valid] < current.shape[2])),
            'solar.observer', 'original observer outside shared Z domain')
    rotation = grid['axis0_true_azimuth_deg']
    rectangle = grid['rectangle_vertices_lonlat']
    bounds = (min(p[0] for p in rectangle), min(p[1] for p in rectangle), max(p[0] for p in rectangle), max(p[1] for p in rectangle))
    meta = GridMetadata('EPSG:4326', bounds, 1.)
    def calculate(vox, *, offset=(0,0)):
        sl = np.s_[offset[0]:offset[0]+vox.shape[0], offset[1]:offset[1]+vox.shape[1]]
        subset = {key:a[key][sl] for key in ('building_heights','building_segments','building_ids','effective_dem')}
        return direct_solar_at_saved_grid(vox, subset, grid, high[sl], low[sl], azimuth=AZIMUTH, elevation=ELEVATION, dni=DNI)
    now, absent = calculate(current), calculate(no_canopy)
    terrain_only = no_canopy.copy(); terrain_only[terrain_only == -3] = 0
    # Diagnostic only: same original non-building observers, retained conditioned
    # ground. Public API now also returns finite roof-removed columns; mask them.
    def terrain_control():
        from voxcity.simulator.solar.radiation import get_direct_solar_irradiance_map
        empty = np.empty(ids.shape, object)
        for ij in np.ndindex(ids.shape): empty[ij] = []
        scene = VoxCity(VoxelGrid(terrain_only, meta), BuildingGrid(np.zeros(ids.shape), empty, np.zeros_like(ids), meta),
                        LandCoverGrid(np.ones(ids.shape, dtype=int), meta), DemGrid(a['effective_dem'], meta),
                        CanopyGrid(np.zeros(ids.shape), meta), extras={'rotation_angle':rotation})
        result = get_direct_solar_irradiance_map(scene, AZIMUTH, ELEVATION, DNI, **B1_OPTIONS)
        require(np.isfinite(result[valid]).all(), 'control.mask', 'missing original observers')
        return np.where(valid, result, np.nan)
    terrain_solar = terrain_control()
    reduction = absent-now; building_reduction = terrain_solar-absent
    tolerance = 1e-9
    baseline = DNI*math.sin(math.radians(ELEVATION))
    require(np.all(reduction[valid] >= -tolerance) and np.all(building_reduction[valid] >= -tolerance),
            'solar.sign', 'irradiance increased under added occluders')
    require(np.all((now[valid] >= 0) & (terrain_solar[valid] <= baseline+tolerance)), 'solar.range', 'irradiance outside physical range')
    roi = a['roi_mask']; observed = roi & valid
    require(observed.any() and np.any(reduction[observed] > tolerance), 'solar.ROI', 'no canopy reduction on shared ROI observers')
    def statistics(mask):
        return dict(observers=int(mask.sum()), current=distribution(now[mask]), no_canopy=distribution(absent[mask]),
                    mean_current_W_m2=float(now[mask].mean()), mean_no_canopy_W_m2=float(absent[mask].mean()),
                    mean_reduction_W_m2=float(reduction[mask].mean()), reduction=distribution(reduction[mask]),
                    reduction_cells=int((reduction[mask] > tolerance).sum()),
                    building_shadow_cells=int((building_reduction[mask] > tolerance).sum()),
                    canopy_reduction_in_building_shadow_cells=int(((reduction[mask]>tolerance) & (building_reduction[mask]>tolerance)).sum()))
    ii, jj = np.where(roi)
    slices = np.s_[ii.min():ii.max()+1, jj.min():jj.max()+1]
    require(np.all(roi[slices]), 'ROI', 'crop diagnostic requires rectangular centre mask')
    crop_now = calculate(current[slices].copy(), offset=(int(ii.min()), int(jj.min())))
    crop_absent = calculate(no_canopy[slices].copy(), offset=(int(ii.min()), int(jj.min())))
    local_valid = valid[slices]
    halo_delta = crop_now-now[slices]
    require(np.all(halo_delta[local_valid] >= -tolerance), 'halo', 'removing outside ROI occluders reduced irradiance')
    direction = np.asarray(direction_to_axis_vector(AZIMUTH, ELEVATION, rotation))
    angle = math.radians(AZIMUTH-rotation); elevation = math.radians(ELEVATION)
    independent = [math.cos(elevation)*math.cos(angle), math.cos(elevation)*math.sin(angle), math.sin(elevation)]
    require(np.allclose(direction, independent, atol=1e-12, rtol=0), 'sun.direction', 'rotation/sign mismatch')
    unit = direction[:2]/np.linalg.norm(direction[:2])
    min_border_distance = float('inf')
    for axis, component in enumerate(unit):
        indices = np.indices(ids.shape)[axis][observed]+.5
        distance = (ids.shape[axis]-indices)/component if component > 0 else indices/-component
        min_border_distance = min(min_border_distance, float(distance.min()))
    occupied = np.argwhere((current == -2) | (current == -3))
    highest_edge = grid['D0_effective_H_m']+int(occupied[:,2].max())+1
    lowest_observer = grid['D0_effective_H_m']+float(origin_k[observed].min())+.5
    conservative_edge = max(highest_edge, maximum_source_H+2. if maximum_source_H is not None else highest_edge)
    reach = max(0., conservative_edge-lowest_observer)/math.tan(elevation)
    context = grid.get('halo_m', 32.)
    categories = np.zeros(ids.shape, dtype='uint8')
    categories[building_reduction > tolerance] = 1
    categories[reduction > tolerance] = 2
    categories[(building_reduction > tolerance) & (reduction > tolerance)] = 3
    categories[~valid] = 4
    return dict(solar_current=now, solar_no_canopy=absent, solar_difference=reduction,
                solar_terrain_control=terrain_solar, building_solar_reduction=building_reduction,
                shadow_categories=categories, observer_valid=valid, observer_index_k=origin_k,
                cropped_current=crop_now, cropped_no_canopy=crop_absent), dict(
        status='PASS', api='get_direct_solar_irradiance_map', actual_api_calls=5,
        sun=dict(azimuth_deg=AZIMUTH, elevation_deg=ELEVATION, DNI_W_m2=DNI, rotation_deg=rotation,
                 direction_uv_up=direction.tolist(), flat_horizontal_W_m2=baseline, artificial_fixed_condition=True),
        optics=dict(tree_k=B1_OPTIONS['tree_k'], tree_lad=B1_OPTIONS['tree_lad'],
                    note='Uncalibrated homogeneous extinction/LAD assumptions'),
        observer=dict(requested_height_m=B1_OPTIONS['view_point_height'], kernel_index='ground_indices+int(1.5)=g+1',
                      nominal_H='D0_effective+g+1.5; identical in both cases; not measured 1.5m above source ground',
                      common_columns=int(valid.sum()), excluded_building_columns=int((~valid).sum()),
                      roofs=B1_OPTIONS['include_building_roofs']),
        ROI=statistics(observed), outside_ROI=statistics(valid & ~roi),
        halo=dict(highest_known_occluder_edge_H=highest_edge, lowest_ROI_observer_H=lowest_observer,
                  full_AOI_maximum_source_H=maximum_source_H, conservative_edge_bound_H=conservative_edge,
                  source_edge_rounding_allowance_m=2.,
                  horizontal_reach_m=reach, isotropic_32m_bound_sufficient=bool(reach+2 <= 32),
                  context_buffer_m=context, isotropic_context_bound_sufficient=bool(reach+2 <= context),
                  minimum_sunward_exit_distance_m=min_border_distance,
                  directional_known_height_bound_sufficient=bool(reach+2 <= min_border_distance), margin_m=2.,
                  crop_ROI_increase_cells=int((halo_delta[local_valid] > tolerance).sum()),
                  crop_ROI_max_increase_W_m2=float(halo_delta[local_valid].max()),
                  general_external_occluder_sufficiency='UNVERIFIED: objects outside source domain may be taller; no expanded-domain convergence run'),
        technical_calculation='COMPLETED', canopy_effect_detected=bool(np.any(reduction[observed] > tolerance)),
        invariants=dict(common_grid_D0_building_ground_observers_ROI='PASS', non_TREE_voxels_equal='PASS',
                        irradiance_increase_cells=int((reduction[valid] < -tolerance).sum()), tolerance_W_m2=tolerance))
