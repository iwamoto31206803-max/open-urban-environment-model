"""Compare the saved R1 LoD2 occupation with the retained P1 surface geometry."""
import argparse
import json
from pathlib import Path

import numpy as np
import shapely

from ouem.p1_lod2_f import project
from ouem.p1_lod2_smc import triangle_keys
from ouem.r1_base_city import sha, span, write
from ouem.r1_base_city_audit import frames


def surface_extrema(triangles, x, y):
    """Evaluate original triangle elevations at supported XY centres."""
    polygons = shapely.polygons(triangles[:, :, :2])
    supported = shapely.area(polygons) > 0
    triangles, polygons = triangles[supported], polygons[supported]
    centres, faces = shapely.STRtree(polygons).query(
        shapely.points(x.ravel(), y.ravel()), predicate="intersects")
    t = triangles[faces]
    a, b = t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]
    dx, dy = x.ravel()[centres]-t[:, 0, 0], y.ravel()[centres]-t[:, 0, 1]
    det = a[:, 0]*b[:, 1]-a[:, 1]*b[:, 0]
    z = t[:, 0, 2] + (dx*b[:, 1]-dy*b[:, 0])/det*a[:, 2] + (a[:, 0]*dy-a[:, 1]*dx)/det*b[:, 2]
    lower, upper = np.full(x.size, np.inf), np.full(x.size, -np.inf)
    np.minimum.at(lower, centres, z)
    np.maximum.at(upper, centres, z)
    return tuple(np.where(np.isfinite(a), a, np.nan).reshape(x.shape) for a in (lower, upper))


def roof_cell_peak(triangles, x, y, size):
    """Upper H on the roof faces that overlap one local metric cell."""
    cell = shapely.box(x-size/2, y-size/2, x+size/2, y+size/2)
    polys = shapely.polygons(triangles[:, :, :2])
    peaks = []
    for i in np.flatnonzero((shapely.area(polys) > 0) & shapely.intersects(cell, polys)):
        clipped = shapely.intersection(polys[i], cell)
        if clipped.area == 0:
            continue
        t = triangles[i]
        gradient = np.linalg.solve(t[1:, :2]-t[0, :2], t[1:, 2]-t[0, 2])
        z = t[0, 2] + (shapely.get_coordinates(clipped)-t[0, :2]) @ gradient
        peaks.append(float(z.max()))
    return max(peaks, default=None)


def p1_mesh(parent, label):
    root = parent/("p1-1a-final-b" if label == "F" else "p1-1b-final-d")
    folder = root if label == "F" else root/label
    manifest = json.loads((root/"manifest.json").read_text(encoding="utf8"))
    files = [folder/name for name in ("triangulated_vertices.npy", "triangulated_faces.npy", "geometry_diagnostics.json")]
    if any(sha(p) != manifest["outputs"][p.relative_to(root).as_posix()] for p in files):
        raise ValueError("P1 geometry evidence differs from its manifest")
    vertices, faces = [np.load(p, allow_pickle=False) for p in files[:2]]
    diagnostics = json.loads(files[2].read_text(encoding="utf8"))
    records = diagnostics.get("faces")
    if records is None and label == "F":
        roof_faces = faces  # F is the flat reference, use the upper extent of all faces.
    else:
        roof = np.repeat([f["semantic"] == "RoofSurface" for f in records], [f["triangles"] for f in records])
        roof_faces = faces[roof]
    return diagnostics["source_id"], vertices, faces, roof_faces, {p.name: sha(p) for p in files}


def audit(run, p1, ids_result, out):
    from pyproj import Transformer
    from voxcity.io import load_h5
    from voxcitygml.watertight import make_watertight_mesh

    out.mkdir()
    manifest = json.loads((run/"manifest.json").read_text(encoding="utf8"))
    source_cases = {c["source_id"]: c for c in manifest["profile_cases"]}
    for name in ("model.h5", "case_meshes.npz"):
        if sha(run/name) != manifest["outputs"][name]:
            raise ValueError(f"R1 output changed: {name}")
    identities = json.loads(ids_result.read_text(encoding="utf8"))
    if identities["input_sha256"]["model.h5"] != manifest["outputs"]["model.h5"]:
        raise ValueError("ID diagnostics refer to another model")
    city = load_h5(run/"model.h5")
    _, physical, local_transform, local_centres = frames(city)
    x, y = Transformer.from_crs(6668, 6677, always_xy=True).transform(*physical)
    to_lonlat = Transformer.from_crs(6677, 6668, always_xy=True)
    z0, size = city.extras["voxel_min_z"], city.voxels.meta.meshsize
    occupied = city.voxels.classes == -3
    top = z0 + np.max(np.where(occupied, np.arange(occupied.shape[2])+1, 0), axis=2)*size
    bottom = z0 + np.argmax(occupied, axis=2)*size
    cases, arrays = {}, dict(x=x, y=y, building=occupied, dem=city.dem.elevation)
    with np.load(run/"case_meshes.npz", allow_pickle=False) as meshes:
        for label in "FSMC":
            sid, vertices, faces, roofs, evidence = p1_mesh(p1, label)
            raw, rfaces = meshes[f"{sid}_vertices"], meshes[f"{sid}_faces"]
            compared = triangle_keys(project(raw), rfaces, precision=None)
            reference = triangle_keys(vertices, faces, precision=None)
            if source_cases[sid]["lod"] != 2 or compared != reference:
                raise ValueError(f"{label}: public API LoD2 faces differ from audited source")
            _, roof_top = surface_extrema(vertices[roofs], x, y)
            source_bottom, _ = surface_extrema(vertices[faces], x, y)
            supported = np.isfinite(roof_top)
            with_building = supported & occupied.any(axis=2)
            px, py = local_transform.transform(raw[:, 1], raw[:, 0])
            repair = make_watertight_mesh(np.column_stack((px, py, raw[:, 2])), rfaces, voxel_size=size)
            source_xy = local_transform.transform(*to_lonlat.transform(vertices[:, 0], vertices[:, 1]))
            local_roofs = np.column_stack((*source_xy, vertices[:, 2]))[roofs]
            delta = top-roof_top
            worst = np.unravel_index(np.argmax(np.where(with_building, delta, -np.inf)), x.shape)
            cell_peak = roof_cell_peak(local_roofs, *(a[worst] for a in local_centres), size)
            worst_cell = dict(row_col=list(map(int, worst)), roof_at_centre=float(roof_top[worst]),
                              highest_roof_in_cell=cell_peak, building_top=float(top[worst]))
            cases[label] = dict(source_id=sid, p1_sha256=evidence, exact_triangle_xyz_match=True,
                roof_centres=int(supported.sum()), roof_centres_without_building=int((supported & ~with_building).sum()),
                roof_h=span(roof_top[with_building]), voxel_top_h=span(top[with_building]),
                voxel_top_levels={str(h): int((top[with_building] == h).sum()) for h in np.unique(top[with_building])},
                top_minus_roof=span(delta[with_building]),
                centres_top_over_roof_by_more_than_1m=int((with_building & (delta > size)).sum()),
                maximum_centre_difference=worst_cell,
                bottom_minus_source_lower_mesh=span(bottom[with_building]-source_bottom[with_building]),
                id_evidence=identities["building_id_diagnostic"]["cases"][sid],
                isolated_repair=dict(method=repair.method, watertight=repair.is_watertight,
                                     source_faces=len(rfaces), repaired_faces=len(repair.faces)))
            arrays.update({f"{label}_roof_h": roof_top, f"{label}_lower_h": source_bottom,
                           f"{label}_voxel_top": np.where(with_building, top, np.nan)})
    np.savez_compressed(out/"roof_profiles.npz", **arrays, z0=z0, voxel_size=size)
    write(out/"roof_profiles.json", dict(cases=cases, model_sha256=sha(run/"model.h5"),
          id_audit_sha256=sha(ids_result), implementation_sha256=sha(__file__),
          arrays_sha256=sha(out/"roof_profiles.npz")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("run", "p1", "ids_result", "out"):
        parser.add_argument(arg, type=Path)
    audit(**vars(parser.parse_args()))
