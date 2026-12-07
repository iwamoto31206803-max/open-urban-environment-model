"""Check the three acquired PLATEAU TINs before any 1024 m model generation."""

import gzip
from itertools import combinations
from pathlib import Path
import re
import sys

import numpy as np
from scipy.spatial import cKDTree
import shapely

from integration.run_r4a_scale import GIB, SOURCE, monitor, study_bounds, timed
from integration.run_r4b_input_audit import PROJECT, city_shapes, read
from ouem import r1_base_city as r1


RAW = Path("data/raw/terrain/plateau_2025/r4b2-273")
MEMBER = "533943_dem_6697_op.gml"
CITIES = ("13206", "13214", "13215")
EPSG = "http://www.opengis.net/def/crs/EPSG/0/6697"
Z_LIMIT = 1e-6


def staged_tin(out, city):
    return out/"dataset/udx/dem"/f"{MEMBER[:-4]}_{city}.gml"


def source_receipt(city):
    if city == "13214":
        path = SOURCE/(MEMBER+".gz")
        catalogue = read(SOURCE/f"{city}-dem-catalog.json")["cities"][0]
        metadata, = [x for x in catalogue["files"]["dem"] if x["code"] == "533943"]
        return dict(municipality=city, year=catalogue["year"], specification=catalogue["spec"],
                    url=metadata["url"], path=str(path), catalog_gml_bytes=metadata["fileSize"],
                    sha256=read(SOURCE/"dataset/inputs.json")["original"][path.name],
                    received_bytes=52880302, source_member="udx/dem/"+MEMBER)
    return read(RAW/city/"receipt.json")


def verify_source(city, receipt):
    source = Path(receipt["path"])
    if (receipt["municipality"] != city or receipt["year"] != 2025 or receipt["specification"] != "5.0"
            or receipt["source_member"] != "udx/dem/"+MEMBER or source.name != MEMBER+".gz"
            or source.stat().st_size != receipt["received_bytes"] or r1.sha(source) != receipt["sha256"]):
        raise ValueError(f"TIN original disagrees with its release or acquisition receipt: {city}")
    return source


def gml_header(source):
    with gzip.open(source, "rb") as stream:
        header = stream.read(8192).decode("utf-8").split("<gml:trianglePatches>", 1)[0]
    declarations = set(re.findall(r'\bsrsName="([^"]+)"', header))
    sizes = set(re.findall(r'\bsrsDimension="([^"]+)"', header))
    env = re.findall(r"<gml:(?:lowerCorner|upperCorner)>([^<]+)</gml:(?:lowerCorner|upperCorner)>", header)
    if declarations != {EPSG} or sizes != {"3"} or len(env) != 2 or "<dem:TINRelief" not in header:
        raise ValueError(f"Unexpected original TIN CRS, dimension or type: {source}")
    return dict(srs=EPSG, dimensions=3, tuple_order=["latitude", "longitude", "H"],
                declared_bounds=[list(map(float, corner.split())) for corner in env],
                creation_dates=sorted(set(re.findall(r"<core:creationDate>([^<]+)</core:creationDate>", header))))


def stage(out):
    bounds = study_bounds(1024)
    frame = np.array(r1.rectangle(bounds, pad=40))
    bbox = [*frame.min(axis=0), *frame.max(axis=0)]
    entries, staged = {}, {}
    for city in CITIES:
        receipt = source_receipt(city)
        original = verify_source(city, receipt)
        header = gml_header(original)
        target = staged_tin(out, city)
        target.parent.mkdir(parents=True, exist_ok=True)
        details = timed(f"clip_{city}", r1.clip_tin)(original, target, bbox)
        if details["decompressed_bytes"] != receipt["catalog_gml_bytes"]:
            raise ValueError(f"Uncompressed provider size differs for {city}")
        name = target.relative_to(out/"dataset").as_posix()
        staged[name] = r1.sha(target)
        entries[city] = dict(receipt=receipt, header=header, selection=details, staged_member=name, sha256=staged[name])
    r1.write(out/"terrain-receipt.json", dict(bounds_6677=bounds, sources=entries, staged=staged))


def verified_triangles(out):
    receipt = read(out/"terrain-receipt.json")
    expected = {staged_tin(out, city).relative_to(out/"dataset").as_posix() for city in CITIES}
    found = {p.relative_to(out/"dataset").as_posix() for p in (out/"dataset/udx/dem").glob("*.gml")}
    if (found != expected or set(receipt["staged"]) != expected or set(receipt["sources"]) != set(CITIES)
            or receipt["bounds_6677"] != study_bounds(1024)):
        raise ValueError("The staged TIN set differs from the receipt")
    triangles = {}
    for city in CITIES:
        city_receipt = receipt["sources"][city]
        verify_source(city, city_receipt["receipt"])
        path = staged_tin(out, city)
        key = path.relative_to(out/"dataset").as_posix()
        if not (city_receipt["staged_member"] == key and r1.sha(path) == receipt["staged"][key] == city_receipt["sha256"]):
            raise ValueError(f"Staged TIN digest differs for {city}")
        triangles[city] = r1.tin_triangles(path)
    return triangles


def centre_statistics(triangles, lon, lat):
    support, minima, maxima = {}, {}, {}
    for city, faces in triangles.items():
        lo, hi = r1.tin_heights(faces, lon, lat)
        support[city] = np.isfinite(lo)
        minima[city], maxima[city] = lo, hi
    count = np.sum(list(support.values()), axis=0)
    delta = np.max(list(maxima.values()), axis=0) - np.min(list(minima.values()), axis=0)
    per_source = {}
    for city in support:
        mask = support[city]
        per_source[city] = dict(supported=int(mask.sum()),
                                internal_conflicts=int(((maxima[city]-minima[city]) > Z_LIMIT).sum()))
    pairs = {}
    for left, right in combinations(triangles, 2):
        both = support[left] & support[right]
        z = np.maximum(maxima[left][both], maxima[right][both]) - np.minimum(minima[left][both], minima[right][both])
        pairs[f"{left}/{right}"] = dict(supported=int(both.sum()), conflicts=int((z > Z_LIMIT).sum()),
                                       max_conflict_m=float(z.max(initial=0.)))
    stats = dict(per_source=per_source, pairs=pairs,
                 count_by_sources=np.bincount(count.ravel(), minlength=len(support)+1).tolist(),
                 conflict_count=int((delta > Z_LIMIT).sum()), max_conflict_m=float(delta.max(initial=0.)))
    return stats, support, count, delta


def issue_locations(mask, x, y, municipal):
    if not mask.any():
        return dict(count=0)
    points = shapely.points(x[mask], y[mask])
    return dict(count=len(points), bounds_6677=list(shapely.total_bounds(points)),
                by_city={city: int(shapely.covers(area, points).sum()) for city, area in municipal.items()})


def centres(out):
    from voxcitygml.grid_utils import compute_grid_params

    triangles = verified_triangles(out)
    municipal = city_shapes()
    bounds = study_bounds(1024)
    results = {}
    for pad in (0, 20):
        lon, lat = compute_grid_params(r1.rectangle(bounds, pad=pad), 1.).cell_centres()
        stats, support, count, delta = timed(f"centres_{pad}", centre_statistics)(triangles, lon, lat)
        x, y = PROJECT.transform(lon, lat)
        kokubunji = shapely.covers(municipal["13214"], shapely.points(x, y))
        previous = ~support["13214"]
        remaining = count == 0
        stats.update(shape=list(lon.shape), previous_missing=int(previous.sum()),
                     repaired_coverage=int((previous & ~remaining).sum()),
                     previous_missing_inside_kokubunji=int((previous & kokubunji).sum()),
                     remaining_inside_kokubunji=int((remaining & kokubunji).sum()),
                     unsupported=issue_locations(remaining, x, y, municipal),
                     conflict=issue_locations(delta > Z_LIMIT, x, y, municipal))
        results[pad] = stats
        np.savez_compressed(out/f"tin-centres-{pad}.npz", easting=x, northing=y, count=count, delta_H=delta, **support)
    r1.write(out/"tin-centres.json", results)
    if any(s["unsupported"]["count"] or s["conflict_count"] for s in results.values()):
        raise ValueError("1024 m input fails original TIN centre support or elevation agreement")


def face_keys(triangles):
    """Exact XYZ identity, independent of start vertex and winding."""
    order = np.lexsort((triangles[:, :, 2], triangles[:, :, 1], triangles[:, :, 0]))
    rows = np.take_along_axis(triangles, order[:, :, None], axis=1)
    flat = np.ascontiguousarray(rows).reshape(-1, 9)
    return flat.view(np.dtype((np.void, flat.dtype.itemsize*9))).ravel()


def update_overlay(stats, name, xy, pair, spread):
    row = stats[name]
    row["conflicting_pairs"] += len(np.unique(pair[spread > Z_LIMIT]))
    at = int(spread.argmax())
    if spread[at] > row["max_z_difference_m"]:
        row["max_z_difference_m"] = float(spread[at])
        row["max_at_6677"] = list(PROJECT.transform(*xy[at]))


def seam_overlay(first, second, halo):
    """Compare original planes at vertices of their intersection, including contacts."""
    a, b = (shapely.polygons(v[:, :, [1, 0]]) for v in (first, second))
    ak, bk = face_keys(first), face_keys(second)
    stats = dict(exact_face_pairs=0,
                 area_overlap=dict(pairs=0, conflicting_pairs=0, max_z_difference_m=0., summed_m2=0.),
                 contacts=dict(pairs=0, conflicting_pairs=0, max_z_difference_m=0.))
    tree = shapely.STRtree(b)
    for start in range(0, len(a), 2048):
        left, right = tree.query(a[start:start+2048], predicate="intersects")
        left += start
        duplicate = ak[left] == bk[right]
        stats["exact_face_pairs"] += int(duplicate.sum())
        left, right = left[~duplicate], right[~duplicate]
        overlap = shapely.intersection(shapely.intersection(a[left], b[right]), halo)
        is_empty = shapely.is_empty(overlap)
        area = shapely.area(overlap) > 0.
        for tag, mask in (("area_overlap", area), ("contacts", ~area & ~is_empty)):
            selected = overlap[mask]
            stats[tag]["pairs"] += len(selected)
            if not selected.size:
                continue
            if tag == "area_overlap":
                projected = shapely.transform(selected, PROJECT.transform, interleaved=False)
                stats[tag]["summed_m2"] += float(shapely.area(projected).sum())
            xy, pair = shapely.get_coordinates(selected, return_index=True)
            z1 = r1.interpolate_tin(first[left[mask][pair]], *xy.T)
            z2 = r1.interpolate_tin(second[right[mask][pair]], *xy.T)
            update_overlay(stats, tag, xy, pair, np.abs(z1-z2))
    return stats


def vertex_overlap(first, second):
    """Diagnose the original shared XY and the upstream rounded XY collisions."""
    xy = [v.reshape(-1, 3)[:, [1, 0, 2]] for v in (first, second)]
    unique = [np.unique(v, axis=0) for v in xy]
    projected = [np.column_stack(PROJECT.transform(*v[:, :2].T)) for v in unique]
    near = cKDTree(projected[0]).sparse_distance_matrix(cKDTree(projected[1]), 0.001, output_type="coo_matrix")
    a, b = unique[0][near.row], unique[1][near.col]
    z = np.abs(a[:, 2]-b[:, 2])
    exact = np.equal(a[:, :2], b[:, :2]).all(axis=1)
    rounded = np.equal(np.round(a[:, :2], 10), np.round(b[:, :2], 10)).all(axis=1)
    groups = {}
    for name, subset in (("exact_xy", exact), ("upstream_rounded_xy", rounded), ("near_distinct_xy_1mm", ~exact)):
        spread = z[subset]
        groups[name] = dict(pairs=int(subset.sum()), conflicts=int((spread > Z_LIMIT).sum()),
                            max_z_difference_m=float(spread.max(initial=0.)))
    return groups


def seams(out):
    triangles = verified_triangles(out)
    halo = shapely.Polygon(r1.rectangle(study_bounds(1024), pad=20))
    selected = {}
    source_summary = {}
    for city, faces in triangles.items():
        polygons = shapely.polygons(faces[:, :, [1, 0]])
        touches = shapely.intersects(halo, polygons)
        valid = shapely.area(polygons) > 0.
        selected[city] = faces[touches & valid]
        source_summary[city] = dict(
            halo_faces=int(touches.sum()), degenerate_faces_in_halo=int((touches & ~valid).sum()),
            exact_internal_duplicates=int(len(faces)-len(np.unique(face_keys(faces)))),
            h_range_m=[float(faces[:, :, 2].min()), float(faces[:, :, 2].max())])
    pairs = {}
    for a, b in combinations(selected, 2):
        result = timed(f"overlap_{a}_{b}", seam_overlay)(selected[a], selected[b], halo)
        result["vertex_pairs"] = timed(f"vertices_{a}_{b}", vertex_overlap)(selected[a], selected[b])
        pairs[f"{a}/{b}"] = result
    r1.write(out/"tin-seams.json", dict(sources=source_summary, pairs=pairs))


def upstream(out):
    from voxcitygml.citygml.parser import merge_terrain_meshes, parse_citygml_directory
    from voxcitygml.terrain.processor import _collect_terrain_points

    verified_triangles(out)
    rect = r1.rectangle(study_bounds(1024), pad=20)
    loaded = timed("read_three_tins", parse_citygml_directory)(
        str(out/"dataset"), rectangle_vertices=rect, feature_types=["terrain"], n_workers=1,
        use_parse_cache=False)
    merged, = timed("concatenate_meshes", merge_terrain_meshes)(loaded.terrain)
    meshes = [dict(id=m.feature_id, faces=len(m.faces), vertices=len(m.vertices)) for m in loaded.terrain]
    if len(meshes) != len(CITIES) or len(merged.faces) != sum(m["faces"] for m in meshes):
        raise ValueError("Upstream did not read and concatenate the three staged terrain files")
    vertices = timed("dem_vertex_selection", _collect_terrain_points)([merged])
    reversed_vertices = timed("reversed_dem_vertex_selection", _collect_terrain_points)(loaded.terrain[::-1])
    np.testing.assert_array_equal(np.round(vertices[:, :2], 10), np.round(reversed_vertices[:, :2], 10))
    differences = vertices != reversed_vertices
    r1.write(out/"tin-upstream.json", dict(parsed=meshes, merged_faces=len(merged.faces),
             merged_vertices=len(merged.vertices), unique_rounded_xy=len(vertices),
             reversed_order_xy_changes=int(differences[:, :2].any(axis=1).sum()),
             reversed_order_height_changes=int(differences[:, 2].sum())))


def reject_network(event, _):
    if event in {"socket.connect", "socket.getaddrinfo"}:
        raise RuntimeError("Use the acquired local TINs")


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        _, _, name, directory = sys.argv
        work = {"stage": stage, "centres": centres, "seams": seams, "upstream": upstream}[name]
        sys.addaudithook(reject_network)
        timed(name, work)(Path(directory))
    else:
        _, name, directory = sys.argv
        out = Path(directory)
        budget = 4 if name in {"seams", "upstream"} else 6
        sys.exit(monitor(out/f"{name}.log", budget*GIB, [name, directory], worker_path=__file__))
