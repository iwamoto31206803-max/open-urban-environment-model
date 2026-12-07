"""Audit the saved PLATEAU inputs for the 1024 m experiment without creating a model."""

from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sys
from xml.etree import ElementTree as ET
from zlib import crc32

import numpy as np
from pyproj import Transformer
import shapely
from shapely.ops import polygonize

from ouem import r1_base_city as r1
from ouem.mixed_lod_selector import _read_member, canonical
from ouem.native.building.source_h_lod2 import _signature
from integration.run_r4a_scale import GIB, SOURCE, monitor, study_bounds, timed


R4A = Path("data/work/r4a-269")
M4 = Path("data/work/m4-stage4-readiness-240")
CITIES = ("13215", "13214", "13206", "13202", "13212")
PROJECT = Transformer.from_crs(6668, 6677, always_xy=True)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def city_shapes():
    paths = [Path("data/work/kunitachi-source-preflight/20261030-01/municipality-border.geojson"),
             *(M4/f"{city}-border.geojson" for city in CITIES[1:])]
    projected = {}
    for city, path in zip(CITIES, paths, strict=True):
        feature, = read(path)["features"]
        if feature["properties"]["city_code"] != city:
            raise ValueError(f"Unexpected municipality in {path}")
        polygons = list(polygonize(shapely.geometry.shape(feature["geometry"]).geoms))
        projected[city] = shapely.transform(shapely.union_all(polygons), PROJECT.transform, interleaved=False)
    return projected


def mesh_box(code):
    from voxcitygml.citygml.coordinates import decode_mesh_code

    south, west, north, east = decode_mesh_code(code)
    return shapely.box(west, south, east, north)


def receipt_index():
    controls = [M4.parent/"m4-stage4-inputs-242/acquisition-receipt.json",
                Path("data/raw/building/plateau_kunitachi/preflight-20261030-01/download-receipts.json")]
    receipts = {Path(x["path"]).name: x for path in controls for x in read(path) if "_bldg_" in x["path"]}
    zip_rows = {city["city"]: {x["code"]: (x["bytes"], x["crc32"]) for x in city["matches"]}
                for city in read(M4/"zip-directory-receipts.json")}
    return receipts, zip_rows


def verify_member(path, identity, receipt):
    size = path.stat().st_size
    sha = r1.sha(path)
    if size != identity["bytes"] or size != receipt["bytes"] or sha != identity["sha256"] or sha != receipt["sha256"]:
        raise ValueError(f"Building original disagrees with acquisition evidence: {path}")
    if "/13215_kunitachi-shi_pref_2025_citygml_1_op/" not in receipt["url"]:
        raise ValueError(f"Unexpected release for {path}")
    crc = 0
    with path.open("rb") as stream:
        while block := stream.read(1024**2):
            crc = crc32(block, crc)
    return size, f"{crc:08x}"


def distinct_buildings(buildings):
    """Report repeated feature IDs and exact, order-independent selected shapes."""
    by_id, by_shape = defaultdict(list), defaultdict(list)
    for member, sid, lod, signature in buildings:
        by_id[sid].append((member, lod, signature))
        by_shape[signature].append((member, sid, lod))
    return (
        {sid: dict(members=[row[0] for row in group],
                   same_lod_and_geometry=len({row[1:] for row in group}) == 1)
         for sid, group in by_id.items() if len(group) > 1},
        [group for group in by_shape.values() if len(group) > 1],
    )


def overlaps(candidates):
    """Rank possible overlaps across files using projected hulls and positive Z overlap."""
    rows, hulls = zip(*candidates, strict=True)
    left, right = shapely.STRtree(hulls).query(hulls, predicate="intersects")
    matches = []
    for i, j in zip(left, right, strict=True):
        a, b = rows[i], rows[j]
        if i >= j or a["member"] == b["member"]:
            continue
        low, high = zip(a["height_m"], b["height_m"], strict=True)
        dz = min(high)-max(low)
        area = hulls[i].intersection(hulls[j]).area
        if dz > 0 and area > 0:
            matches.append(dict(ids=[a["id"], b["id"]], members=[a["member"], b["member"]],
                                dz_m=dz, hull_overlap_m2=area,
                                smaller_hull_fraction=area/min(hulls[i].area, hulls[j].area)))
    return sorted(matches, key=lambda row: row["smaller_hull_fraction"], reverse=True)


def audit_buildings(out, *, bounds=None, source=None, read_rectangle=None):
    from voxcitygml.citygml.parser import parse_citygml_directory

    bounds = study_bounds(1024) if bounds is None else bounds
    padded = [v + d for v, d in zip(bounds, (-20, -20, 20, 20), strict=True)]
    halo = shapely.box(*padded)
    model = shapely.box(*bounds)
    rect = r1.rectangle(bounds, pad=20) if read_rectangle is None else read_rectangle
    nominal = shapely.Polygon(rect)
    municipal = city_shapes()
    if source is None:
        source = read(R4A/"larger-input-screen.json")["1024"]["members"]
    index, zip_rows = receipt_index()
    one = {code: mesh_box(code).intersection(nominal).area for code in source}
    if any(area <= 0 for area in one.values()) or not nominal.difference(
        shapely.union_all([mesh_box(code) for code in source])
    ).is_empty:
        raise ValueError("Unexpected nominal member coverage")
    directory = out/"building-diagnostic"/"udx"/"bldg"
    directory.mkdir(parents=True)
    members, empty_catalogue, boundary, candidates, inventory, indexed = {}, [], [], [], [], {}
    for code, identity in sorted(source.items()):
        path = Path(identity["path"])
        receipt = index[path.name]
        size_crc = verify_member(path, identity, receipt)
        mesh = shapely.transform(mesh_box(code), PROJECT.transform, interleaved=False)
        block = mesh.intersection(halo)
        overlap = {city: block.intersection(area).area for city, area in municipal.items()}
        for city, area in overlap.items():
            if area <= 0:
                continue
            entry = zip_rows.get(city, {}).get(code)
            if entry is None:
                empty_catalogue.append(dict(city=city, member=code, area_m2=area,
                                            bounds_6677=list(block.intersection(municipal[city]).bounds)))
            elif entry != size_crc:
                raise ValueError(f"Municipal member index differs for {city}/{code}")
        if zip_rows["13215"][code] != size_crc:
            raise ValueError(f"Original differs from Kunitachi ZIP directory: {path}")
        shutil.copyfile(path, directory/path.name)
        if r1.sha(directory/path.name) != identity["sha256"]:
            raise ValueError(f"Diagnostic copy differs: {path}")
        _, rows, geometries = timed(f"source_{code}", _read_member)(
            lambda: path.open("rb"), path.name, size_crc[0], padded, PROJECT, set())
        selected = [row for row in rows if row["aoi_intersects"]]
        print(f"{code}: source Buildings {len(rows)}, original geometry intersects halo {len(selected)}", flush=True)
        members[code] = dict(identity | dict(url=receipt["url"], crc32=size_crc[1], raw_count=len(rows),
                             city_area_m2=overlap,
                             all_city_codes=Counter(a["value"] for row in rows for a in row["city_attributes"]),
                             halo_city_codes=Counter(a["value"] for row in selected for a in row["city_attributes"]),
                             original_lod_halo=Counter(row["selected_lod"] for row in selected)))
        for row in rows:
            sid, lod = row["source_id"], row["selected_lod"]
            faces = geometries.get(sid)
            if faces is None:
                raise ValueError(f"Original lacks selected LoD geometry: {code}/{sid}")
            digest = hashlib.sha256(canonical(_signature(faces))).hexdigest()
            inventory.append((code, sid, lod, digest))
            indexed[sid] = (code, lod)
            if not row["aoi_intersects"]:
                continue
            raw = np.concatenate([ring for face in faces for ring in face])
            x, y = PROJECT.transform(raw[:, 0], raw[:, 1])
            envelope = shapely.convex_hull(shapely.multipoints(np.column_stack((x, y))))
            record = dict(member=code, id=sid, lod=lod, height_m=[float(raw[:, 2].min()), float(raw[:, 2].max())],
                          bounds=list(envelope.bounds), crosses_mesh=not mesh.covers(envelope),
                          crosses_halo=not halo.covers(envelope),
                          cities=[c for c, area in municipal.items() if area.intersection(envelope).area > 0],
                          intersects_model=bool(model.intersects(envelope)))
            candidates.append((record, envelope))
            if record["crosses_mesh"] or record["crosses_halo"] or len(record["cities"]) > 1 or sid == r1.STOP_ID:
                boundary.append(record)
    ids, shapes = distinct_buildings(inventory)
    overlap_pairs = overlaps(candidates)
    r1.write(out/"building-source-audit.json",
             dict(members=members, municipal_empty_catalogue=empty_catalogue, exact_geometry_duplicates=shapes,
                  repeated_ids=ids, boundary_envelope_candidates=boundary, cross_member_envelope_overlaps=overlap_pairs))
    if ids or shapes:
        raise ValueError("Review duplicate building source identities or geometries before engine use")
    collection = timed("public_building_parse", parse_citygml_directory)(
        str(directory.parent.parent), rectangle_vertices=rect, feature_types=["building"], building_lod=None,
        n_workers=1, use_parse_cache=False)
    actual = {m.feature_id: m.attributes["lod"] for m in collection.buildings}
    expected = {row["id"] for row, _ in candidates}
    if len(actual) != len(collection.buildings) or any(
        sid not in indexed or indexed[sid][1] != lod for sid, lod in actual.items()
    ):
        raise ValueError("Public parse has duplicate, unknown or unexpected LoD IDs")
    by_member = Counter(indexed[sid][0] for sid in actual)
    r1.write(out/"building-public-parse.json", dict(count=len(actual), by_member=by_member,
             by_lod=Counter(actual.values()), ids=actual, original_in_halo=len(expected),
             original_halo_missing_from_engine=sorted(expected-actual.keys()),
             engine_bbox_only=sorted(actual.keys()-expected)))
    if not expected.issubset(actual):
        raise ValueError("Public parse omitted original buildings intersecting the read halo")
    return [min(float(m.vertices[:, 2].min()) for m in collection.buildings),
            max(float(m.vertices[:, 2].max()) for m in collection.buildings)]


def audit_support(out):
    import rasterio
    from voxcitygml.grid_utils import compute_grid_params
    from voxcitygml.landcover.citygml_landcover import get_citygml_land_cover_polygons
    from ouem.r2_canopy_trial import identify
    from ouem.r2_cpu_evaluation import photo_dates

    bounds = study_bounds(1024)
    source = read(SOURCE/"dataset/inputs.json")["original"]
    for kind in ("dem", "luse"):
        path = SOURCE/f"533943_{kind}_6697_op.gml.gz"
        identify(path, source[path.name])
    scene = read(Path("config/r3/kunitachi.json"))
    tile, dates = Path(scene["chm_tile"]), Path(scene["image_dates"])
    identify(tile, read(Path(scene["chm_receipt"]))["tiles"][0]["sha256"])
    identify(dates, scene["image_dates_sha256"])
    dataset = out/"support-diagnostic"
    dem, land = dataset/"udx/dem/533943_dem_6697_op.gml", dataset/"udx/luse/533943_luse_6697_op.gml"
    dem.parent.mkdir(parents=True)
    land.parent.mkdir(parents=True)
    corners = np.array(r1.rectangle(bounds, pad=40))
    cut = timed("clip_original_tin", r1.clip_tin)(SOURCE/(dem.name+".gz"), dem,
                                                [*corners.min(axis=0), *corners.max(axis=0)])
    with gzip.open(SOURCE/(land.name+".gz"), "rb") as src, land.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=1024**2)
    root = ET.parse(dem).getroot()
    triangles = np.array([[float(x) for x in e.text.split()] for e in root.iter(r1.GML+"posList")])
    tin = shapely.STRtree(shapely.polygons(triangles.reshape(-1, 4, 3)[:, :3, [1, 0]]))
    supports = {}
    municipal = city_shapes()
    for pad in (0, 20):
        rect = r1.rectangle(bounds, pad=pad)
        lon, lat = compute_grid_params(rect, 1.).cell_centres()
        points = shapely.points(lon.ravel(), lat.ravel())
        indices, _ = timed(f"tin_support_{pad}", tin.query)(points, predicate="intersects")
        missing = np.bincount(indices, minlength=lon.size) == 0
        polygons = timed(f"land_cover_{pad}", get_citygml_land_cover_polygons)(str(dataset), rect)
        luse = shapely.union_all([poly for _, poly in polygons])
        unknown = shapely.union_all([poly for code, poly in polygons if code == 14])
        x, y = PROJECT.transform(lon.ravel()[missing], lat.ravel()[missing])
        unsupported = shapely.points(x, y)
        supports[pad] = dict(grid=list(lon.shape), tin_missing=int(missing.sum()),
                              tin_missing_bbox=list(shapely.total_bounds(unsupported)) if missing.any() else None,
                              tin_missing_city={city: int(shapely.covers(poly, unsupported).sum())
                                                for city, poly in municipal.items()},
                              land_cover_missing=int((~shapely.covers(luse, points)).sum()),
                              land_cover_source_unknown=int(shapely.covers(unknown, points).sum()),
                              dates=timed(f"dates_{pad}", photo_dates)(dates, lon, lat))
        east, north = PROJECT.transform(lon, lat)
        np.savez_compressed(out/f"tin-support-{pad}.npz", missing=missing.reshape(lon.shape), easting=east, northing=north)
    halo = np.array(r1.rectangle(bounds, pad=20))
    with rasterio.open(tile) as ds:
        x, y = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(*halo.T)
        col, row = ~ds.transform * (x, y)
        c0, r0 = np.floor([min(col), min(row)]).astype(int)-1
        c1, r1p = np.ceil([max(col), max(row)]).astype(int)+1
        if not (0 <= c0 < c1 <= ds.width and 0 <= r0 < r1p <= ds.height):
            raise ValueError("Buffered CHM window is outside the saved tile")
        chm = ds.read(1, masked=True, window=rasterio.windows.Window(c0, r0, c1-c0, r1p-r0))
    r1.write(out/"source-support.json", dict(
        supports=supports, tin_cut=cut, tin_sha=r1.sha(dem), luse_sha=r1.sha(land),
        chm_pixels=int(chm.size), chm_invalid=int((np.ma.getmaskarray(chm) | ~np.isfinite(chm.data) | (chm.data < 0)).sum())))
    if any(s["tin_missing"] or s["land_cover_missing"] for s in supports.values()):
        raise ValueError("Original TIN or land-use coverage is incomplete. Base generation remains blocked.")


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        op = {"buildings": audit_buildings, "support": audit_support}[sys.argv[2]]
        def reject_network(event, _):
            if event in {"socket.connect", "socket.getaddrinfo"}:
                raise RuntimeError("Use the saved local inputs")
        sys.addaudithook(reject_network)
        timed(sys.argv[2], op)(Path(sys.argv[3]))
    else:
        op, directory = sys.argv[1:]
        out = Path(directory)
        sys.exit(monitor(out/f"{op}.log", 6*GIB, [op, directory], worker_path=__file__))
