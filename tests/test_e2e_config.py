"""Extent and public-engine geometry checks shared with retained workflows."""
import numpy as np
import pytest

from ouem import e2e_config as config
from ouem import real_komae_voxel as voxel
from ouem import real_komae_solar as solar
from ouem.native.building.source_h_geometry import GeometryValidationError
from test_real_komae_voxel import terrain, box_tree


def test_default_extent_matches_the_retained_voxel_domain():
    assert config.Extent().domain == config.DOMAIN


@pytest.mark.parametrize(("bounds", "buffer"), [
    ((float("nan"), 0, 1, 1), 32),
    ((0, 0, 1, 1), float("inf")),
    ((float("-inf"), 0, 1, 1), 32),
    ((-(10**400), 0, 1, 1), 32),
    ((False, 0, 1, 1), 32),
    ((1, 0, 0, 1), 32),
    ((0, 0, 0, 1), 32),
    ((0, 0, 1, 1), 0),
    ((0, 0, 1, 1), -1),
])
def test_retained_extent_rejects_invalid_values(bounds, buffer):
    with pytest.raises(GeometryValidationError):
        config.Extent(bounds, buffer)


@pytest.mark.parametrize('shift,width,height',[(0,16,8),(16,16,8),(4,20,12)])
def test_translated_non_square_voxel_and_solar(tmp_path, shift, width, height):
    extent=config.Extent((-23320+shift,-40760,-23320+shift+width,-40760+height),12.)
    dem=tmp_path/'dem.tif';bounds=extent.domain
    terrain(dem,np.full((int(bounds[3]-bounds[1]),int(bounds[2]-bounds[0])),10.),bounds)
    features={'authored':(box_tree(-23315+shift,-40756,4,top=24.),None,None)}
    a,meta,_,cells=voxel.execute_model(features,dem,extent=extent)
    assert a['building_ids'].shape[0] != a['building_ids'].shape[1]
    assert a['roi_mask'].sum()==width*height
    assert meta['grid']['projected_evaluation_ROI_bounds']==list(extent.analysis)
    assert meta['qa']['building_id_bijection']=='PASS'
    sampled=dict(top=np.full(a['terrain_H'].shape,17.),bottom=np.full(a['terrain_H'].shape,12.),
                 candidate=np.ones(a['terrain_H'].shape,bool),valid=np.ones(a['terrain_H'].shape,bool))
    from voxcity.generator.voxelizer import NUMBA_AVAILABLE
    current,absent,tree,high,low,_=solar.integrate_canopy(a['voxels'],a,segments_grid(cells,a['building_ids'].shape),
                                                      sampled,meta['grid']['D0_effective_H_m'],numba=NUMBA_AVAILABLE)
    a['building_segments']=segments_grid(cells,a['building_ids'].shape)
    _,stats=solar.solar_pair(current,absent,a,meta['grid'],high,low)
    assert np.array_equal(absent,a['voxels']) and not np.any(tree & (a['voxels']!=0))
    assert stats['canopy_effect_detected'] and stats['technical_calculation']=='COMPLETED'
    assert stats['halo']['context_buffer_m']==12 and 'UNVERIFIED' in stats['halo']['general_external_occluder_sufficiency']


def segments_grid(cells,shape):
    result=np.empty(shape,object)
    for ij in np.ndindex(shape):result[ij]=[]
    for cell in cells:result[cell['i'],cell['j']]=cell['segments']
    return result


def test_zero_effect_is_not_silently_reclassified_as_poc_success():
    from test_real_komae_solar import authored
    base,a,segments,sampled=authored()
    grid=dict(axis0_true_azimuth_deg=0.,rectangle_vertices_lonlat=[[139.,35.],[139.,35.001],[139.001,35.001],[139.001,35.]],D0_effective_H_m=10.)
    a['building_segments']=segments
    with pytest.raises(GeometryValidationError,match='no canopy reduction'):
        solar.solar_pair(base,base.copy(),a,grid,np.zeros(base.shape[:2]),np.zeros(base.shape[:2]))
