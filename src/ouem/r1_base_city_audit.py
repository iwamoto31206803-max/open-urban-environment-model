"""Read-only supplemental checks for the bounded R1 saved model."""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from pyproj import Transformer
import shapely

from ouem.r1_base_city import array_identity, sha, source_tin, span, write


def south_up_centres(shape, min_x, max_y, cellsize):
    rows, cols = shape
    return np.meshgrid(min_x + (np.arange(cols) + .5) * cellsize,
                       max_y - (rows - np.arange(rows) - .5) * cellsize)


def frames(city):
    from voxcitygml.grid_utils import compute_grid_params
    from voxcitygml.voxelizer3d import frame_extent

    extras = city.extras
    rect = extras["rectangle_vertices"]
    size = city.voxels.meta.meshsize
    gp2 = compute_grid_params(rect, size)
    affine = tuple(np.flipud(a) for a in gp2.cell_centres())
    transformer, min_x, _, _, max_y = frame_extent(rect, extras["center_lon"], extras["center_lat"])
    local = south_up_centres(city.voxels.classes.shape[:2], min_x, max_y, size)
    return affine, transformer.inverse(*local), transformer, local


def occupancy_counts(projected, occupied, matched, initial, competing_cell, centre_overlap):
    occupied_in_projection = projected & occupied
    return {
        "centres": int(projected.sum()),
        "with_building": int(occupied_in_projection.sum()),
        "without_building": int((projected & ~occupied).sum()),
        "building_and_matching_2d_id": int((occupied_in_projection & matched).sum()),
        "building_and_other_or_missing_2d_id": int((occupied_in_projection & ~matched).sum()),
        "building_and_propagated_2d_id": int((occupied_in_projection & (initial == 0)).sum()),
        "building_and_matching_propagated_2d_id": int((occupied_in_projection & (initial == 0) & matched).sum()),
        "centres_with_other_projection": int((projected & centre_overlap).sum()),
        "building_and_other_projection_touches_cell": int((occupied_in_projection & competing_cell).sum()),
    }


def projected_mesh(mesh, transform=None):
    lat, lon = mesh.vertices[:, :2].T
    coords = (lon, lat) if transform is None else transform(lon, lat)
    faces = shapely.polygons(np.column_stack(coords)[mesh.faces])
    return shapely.union_all(faces[shapely.area(faces) > 0])


def building_cases(dataset, manifest, city, affine, transform, local):
    from voxcitygml.buildings.processor import fill_building_id_gaps, meshes_to_building_grids
    from voxcitygml.citygml.parser import parse_citygml_directory

    extras = city.extras
    collection = parse_citygml_directory(
        str(dataset), rectangle_vertices=extras["buffered_rectangle"], feature_types=["building"],
        building_lod=manifest["settings"]["building_lod"], n_workers=1, use_parse_cache=False)
    dem = city.dem.elevation
    voxels = city.voxels.classes
    _, _, before = meshes_to_building_grids(
        collection.buildings, [], extras["rectangle_vertices"], city.voxels.meta.meshsize, np.flipud(dem))
    before = np.flipud(before)
    ids = city.buildings.ids
    # Nearest-ID ties depend on array orientation. Run in the upstream north-up frame.
    filled = np.flipud(fill_building_id_gaps(np.flipud(before), np.flipud(voxels)))
    if not np.array_equal(filled, ids):
        raise ValueError("Reconstructed building ID raster differs from stored result")
    occupied = np.any(voxels == -3, axis=2)
    dx, dy = local
    half = city.voxels.meta.meshsize / 2
    footprints = [projected_mesh(m, transform.transform) for m in collection.buildings]
    actual_cells = shapely.box(dx-half, dy-half, dx+half, dy+half)
    before_points = shapely.points(*transform.transform(*affine))
    physical_points = shapely.points(dx, dy)
    cases = {}
    for saved in manifest["profile_cases"]:
        sid = saved["source_id"]
        i = next(i for i, m in enumerate(collection.buildings) if m.feature_id == sid)
        other = shapely.union_all(footprints[:i]+footprints[i+1:])
        touching = shapely.intersects(other, actual_cells)
        point_sets = {"raster_2d": before_points, "voxel_3d": physical_points}
        masks = {key: shapely.covers(footprints[i], points) for key, points in point_sets.items()}
        cases[sid] = {key: occupancy_counts(mask, occupied, ids == i+1, before,
                    touching, shapely.covers(other, point_sets[key])) for key, mask in masks.items()}
        cases[sid]["projection_membership_changes"] = int(np.count_nonzero(masks["raster_2d"] != masks["voxel_3d"]))
    return dict(total_building_columns=int(occupied.sum()),
                propagated_2d_id_columns=int((occupied & (before == 0) & (ids > 0)).sum()),
                parsed_buildings=len(collection.buildings), cases=cases)


def delta_distribution(delta):
    absolute = np.abs(delta)
    return dict(count=int(delta.size), signed_min_median_max=span(delta),
                abs_median_p95=np.quantile(absolute, [.5, .95]).tolist(),
                abs_over_025=int((absolute > .25).sum()), abs_over_05=int((absolute > .5).sum()),
                above_1=int((delta > 1).sum()), below_minus_1=int((delta < -1).sum()))


def audit(saved, repeated, dataset, out):
    from voxcity.io import load_h5

    manifest = json.loads((saved/"manifest.json").read_text(encoding="utf-8"))
    files = {saved/name: manifest["outputs"][name] for name in ("model.h5", "grid_diagnostics.npz")}
    files[repeated/"model.h5"] = files[saved/"model.h5"]
    files.update({dataset/path: digest for path, digest in manifest["staged"].items()})
    if any(sha(p) != digest for p, digest in files.items()):
        raise ValueError("Saved model, diagnostics or dataset identity differs")
    city = load_h5(saved/"model.h5")
    affine, physical, transform, local = frames(city)
    repeat_2d, repeat_3d, _, _ = frames(load_h5(repeated/"model.h5"))
    for rebuilt, repeat in zip((*affine, *physical), (*repeat_2d, *repeat_3d), strict=True):
        np.testing.assert_array_equal(rebuilt, repeat)
    dem = city.dem.elevation
    id_check = building_cases(dataset, manifest, city, affine, transform, local)
    tin_path = next((dataset/"udx"/"dem").glob("*.gml"))
    original_3d, conflict_3d = source_tin(tin_path, *physical)

    to_xy = Transformer.from_crs(6668, 6677, always_xy=True)
    x2, y2 = to_xy.transform(*affine)
    x3, y3 = to_xy.transform(*physical)
    distance = np.hypot(x3-x2, y3-y2)
    voxels = city.voxels.classes
    with np.load(saved/"grid_diagnostics.npz", allow_pickle=False) as grid:
        for key, value in dict(x=x2, y=y2, lon=affine[0], lat=affine[1], interpolated_dem_H=dem,
                               building_id=city.buildings.ids).items():
            np.testing.assert_array_equal(grid[key], value)
        original_2d, surface = grid["original_tin_H"], grid["ground_surface_H"]
    building = np.any(voxels == -3, axis=2)
    ground_delta = surface-dem
    z0, size = city.extras["voxel_min_z"], city.voxels.meta.meshsize
    ground = np.max(np.where((voxels == -1) | (voxels > 0), np.arange(voxels.shape[2]), -1), axis=2)
    if (ground < 0).any():
        raise ValueError("Stored model lacks a ground surface")
    actual_top_index = ground + 1
    np.testing.assert_array_equal(z0+actual_top_index*size, surface)
    dem_top_index = np.ceil(np.round((dem-z0)/size, 9)).astype(int)
    excess = actual_top_index-dem_top_index
    elevated = ~building & (ground_delta > 1.)
    elevated_examples = [dict(row_col=[int(r), int(c)], xy_6677=[float(x3[r, c]), float(y3[r, c])],
         original_tin_2d_H=float(original_2d[r, c]), original_tin_3d_H=float(original_3d[r, c]),
         dem_H=float(dem[r, c]), ground_top_H=float(surface[r, c]),
         above_dem_containing_top_layers=int(excess[r, c]))
         for r, c in np.argwhere(elevated)]
    by_column = {"building": building, "no_building": ~building}
    write(out, dict(
        implementation_sha256=sha(__file__),
        input_sha256={p.name: digest for p, digest in files.items() if p.parent != repeated},
        frame_comparison=dict(shape=list(x3.shape), axes="south-up, east, up", registration_crs=6677,
             centre_2d_xy=[array_identity(a) for a in (x2, y2)], centre_3d_xy=[array_identity(a) for a in (x3,y3)],
             south_west_2d=[float(x2[0,0]),float(y2[0,0])], south_west_3d=[float(x3[0,0]),float(y3[0,0])],
             east_3d_step=[float(x3[0,1]-x3[0,0]),float(y3[0,1]-y3[0,0])],
             north_3d_step=[float(x3[1,0]-x3[0,0]),float(y3[1,0]-y3[0,0])],
             euclidean_m=span(distance), p95_m=float(np.quantile(distance, .95)),
             max_abs_easting_m=float(np.max(np.abs(x3-x2))), max_abs_northing_m=float(np.max(np.abs(y3-y2))),
             identical_between_saved_runs=True, original_tin_supported_2d=int(original_2d.size),
             original_tin_supported_3d=int(original_3d.size),
             original_tin_height_shift=delta_distribution(original_3d-original_2d)),
        building_id_diagnostic=id_check,
        original_triangle_conflict_max_2d=manifest["original_triangle_conflict_max"],
        original_triangle_conflict_max_3d=conflict_3d,
        dem_minus_tin_2d_all=delta_distribution(dem-original_2d),
        dem_minus_tin_3d_same_indices_all=delta_distribution(dem-original_3d),
        column_groups={key: dict(dem_minus_tin_2d=delta_distribution((dem-original_2d)[mask]),
                      ground_minus_dem=delta_distribution(ground_delta[mask]),
                      ground_top_layers_minus_dem_containing_top=dict(Counter(excess[mask].tolist())))
                      for key, mask in by_column.items()},
        no_building_ground_over_1m=elevated_examples))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("saved", "repeated", "dataset", "out"):
        parser.add_argument(name, type=Path)
    audit(**vars(parser.parse_args()))
