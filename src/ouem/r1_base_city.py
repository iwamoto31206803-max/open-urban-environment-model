"""Run the first bounded R1 public CityGML-to-VoxCity experiment."""
import argparse
from collections import Counter
from dataclasses import asdict
import gzip
import hashlib
from importlib import metadata
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
from time import perf_counter
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import numpy as np
from pyproj import Transformer
import shapely

from ouem.runtime import memory_bytes

BOUNDS = (-34329, -33717, -34233, -33621)  # EPSG:6677, 96 m square
STOP_ID = "bldg_83ef12a8-8044-4e5e-870f-870ae08bd8f4"
DEFAULT_VOXEL_RAM_MB = 256.
GML = "{http://www.opengis.net/gml}"
BLDG = "{http://www.opengis.net/citygml/building/2.0}"
TRIANGLE = b"<gml:Triangle>"
END_TRIANGLE = b"</gml:Triangle>"
POS = re.compile(rb"<gml:posList>([^<]+)</gml:posList>")


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2, ensure_ascii=False, allow_nan=False)


def rectangle(bounds, pad=0):
    w, s, e, n = bounds
    transformer = Transformer.from_crs(6677, 6668, always_xy=True)
    return [transformer.transform(x, y) for x, y in (
        (w-pad, s-pad), (w-pad, n+pad), (e+pad, n+pad), (e+pad, s-pad)
    )]


def positions(blob):
    fields = POS.findall(blob)
    if len(fields) != 1:
        raise ValueError("Expected one inline position list per TIN patch")
    points = np.array([float(x) for x in fields[0].split()]).reshape(4, 3)
    if not np.isfinite(points).all() or not np.array_equal(points[0], points[-1]):
        raise ValueError("Invalid or unclosed TIN triangle")
    return points[:3]


def clip_tin(source, out, bbox):
    """Keep complete original triangle elements intersecting the lon/lat box."""
    with gzip.open(source, "rb") as stream:
        return clip_tin_stream(stream, out, bbox)


def clip_tin_stream(src, out, bbox):
    west, south, east, north = bbox
    kept = total = nbytes = 0
    patch = None
    with out.open("xb") as dst:
        for line in src:
            nbytes += len(line)
            if TRIANGLE in line:
                if patch is not None:
                    raise ValueError("Nested TIN triangle")
                patch = bytearray()
            if patch is None:
                dst.write(line)
                continue
            patch.extend(line)
            if END_TRIANGLE not in line:
                continue
            total += 1
            lat, lon, _ = positions(patch).T
            if min(lon) <= east and max(lon) >= west and min(lat) <= north and max(lat) >= south:
                dst.write(patch)
                kept += 1
            patch = None
    if not kept or patch is not None:
        raise ValueError("Missing or truncated TIN input")
    return dict(total_triangles=total, retained_triangles=kept, decompressed_bytes=nbytes, lonlat_bbox=bbox)


def tin_triangles(tin):
    """Read original lat/lon/H triangle vertices from a staged PLATEAU member."""
    root = ET.parse(tin).getroot()
    return np.array([[float(x) for x in e.text.split()]
                     for e in root.iter(GML + "posList")]).reshape(-1, 4, 3)[:, :3]


def interpolate_tin(triangles, lon, lat):
    """Evaluate the selected original planes at the corresponding coordinates."""
    x = lon - triangles[:, 0, 1]
    y = lat - triangles[:, 0, 0]
    a, b = triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]
    det = a[:, 1]*b[:, 0] - a[:, 0]*b[:, 1]
    if (det == 0).any():
        raise ValueError("Degenerate source triangle covers a grid centre")
    return triangles[:, 0, 2] + (x*b[:, 0]-y*b[:, 1])/det*a[:, 2] + (a[:, 1]*y-a[:, 0]*x)/det*b[:, 2]


def tin_heights(triangles, lon, lat):
    """Return the minimum and maximum height on every supported centre."""
    polygons = shapely.polygons(triangles[:, :, [1, 0]])
    cells, faces = shapely.STRtree(polygons).query(
        shapely.points(lon.ravel(), lat.ravel()), predicate="intersects")
    z = interpolate_tin(triangles[faces], lon.ravel()[cells], lat.ravel()[cells])
    lo, hi = np.full(lon.size, np.inf), np.full(lon.size, -np.inf)
    np.minimum.at(lo, cells, z)
    np.maximum.at(hi, cells, z)
    return lo.reshape(lon.shape), hi.reshape(lon.shape)


def source_tin(tin, lon, lat):
    """Independently interpolate on the supplied triangles, without retriangulation."""
    lo, hi = tin_heights(tin_triangles(tin), lon, lat)
    if not np.isfinite(lo).all():
        raise ValueError(f"Original TIN omits {np.count_nonzero(~np.isfinite(lo))} actual cell centres")
    return lo, float(np.max(hi-lo))


def stage(building, terrain, land_use, names, out, bounds, sizes, original):
    out.mkdir()
    paths = {kind: out/"udx"/kind/name for kind, name in zip(("bldg", "dem", "luse"), names, strict=True)}
    for path in paths.values():
        path.parent.mkdir(parents=True)
    shutil.copyfile(building, paths["bldg"])
    if sha(paths["bldg"]) != sha(building):
        raise ValueError("Building copy differs from input")
    frame = np.array(rectangle(bounds, pad=40))
    bbox = [*frame.min(axis=0), *frame.max(axis=0)]
    details = clip_tin_stream(terrain, paths["dem"], bbox)
    with paths["luse"].open("xb") as dst:
        shutil.copyfileobj(land_use, dst, length=1024*1024)
    if (details["decompressed_bytes"], paths["luse"].stat().st_size) != tuple(sizes):
        raise ValueError("Provider uncompressed sizes differ")
    write(out/"inputs.json", dict(original=original, selection=details,
          staged={p.relative_to(out).as_posix(): sha(p) for p in paths.values()}))


def prepare(building, terrain_gz, luse_gz, out, terrain_size, luse_size):
    with gzip.open(terrain_gz, "rb") as terrain, gzip.open(luse_gz, "rb") as land_use:
        stage(building, terrain, land_use, (building.name, terrain_gz.stem, luse_gz.stem), out,
              BOUNDS, (terrain_size, luse_size), {p.name: sha(p) for p in (building, terrain_gz, luse_gz)})


def prepare_archive(archive, building, terrain_member, land_use_member, out, bounds):
    with ZipFile(archive) as source:
        infos = [source.getinfo(member) for member in (terrain_member, land_use_member)]
        provenance = dict(archive_sha256=sha(archive), building_sha256=sha(building),
                          members={i.filename: dict(bytes=i.file_size, CRC32=f"{i.CRC:08x}") for i in infos})
        with source.open(infos[0]) as terrain, source.open(infos[1]) as land_use:
            stage(building, terrain, land_use, (building.name, *(Path(i.filename).name for i in infos)),
                  out, bounds, [i.file_size for i in infos], provenance)


def array_identity(a):
    if a is None:
        return None
    if a.dtype == object:
        data = json.dumps(a.tolist(), default=lambda v: v.tolist(), separators=(",", ":"))
        fingerprint = hashlib.sha256(data.encode()).hexdigest()
    else:
        fingerprint = hashlib.sha256(np.ascontiguousarray(a).tobytes()).hexdigest()
    return dict(shape=list(a.shape), dtype=str(a.dtype), sha256=fingerprint)


def snapshot(city):
    grids = dict(voxels=city.voxels.classes, ground=city.dem.elevation,
                 land_cover=city.land_cover.classes, id=city.buildings.ids,
                 height=city.buildings.heights, intervals=city.buildings.min_heights,
                 canopy_top=city.tree_canopy.top, canopy_bottom=city.tree_canopy.bottom)
    extras = city.extras
    return dict(grids={k: array_identity(a) for k, a in grids.items()}, metadata=asdict(city.voxels.meta),
                extras={k: extras.get(k) for k in ("rectangle_vertices", "rotation_angle", "voxel_min_z",
                        "dem_source", "land_cover_source", "canopy_height_source", "water_dem_flattening",
                        "center_lon", "center_lat")},
                vegetation_mask=array_identity(extras.get("mesh_vegetation_mask")),
                live_citygml_collection=extras.get("citygml_collection") is not None)


def profile(mesh, centre_lon, centre_lat, owner, voxels, ground_hi, dem, z0):
    lat, lon, z = mesh.vertices.T
    projected_faces = shapely.polygons(np.column_stack((lon, lat))[mesh.faces])
    footprint = shapely.union_all(projected_faces[shapely.area(projected_faces) > 0])
    mask = shapely.covers(footprint, shapely.points(centre_lon, centre_lat))
    hits = (voxels == -3) & (mask & owner)[:, :, None]
    occupied = hits.any(axis=2)
    first = np.argmax(hits, axis=2)
    kk = np.where(hits)[2]
    base_gap = (z0 + first - ground_hi)[occupied]
    return dict(source_id=mesh.feature_id, lod=mesh.attributes["lod"], mesh_faces=len(mesh.faces),
                source_h=[float(z.min()), float(z.max())], projected_mesh_centres=int(mask.sum()),
                id_matched_building_voxels=len(kk), id_matched_building_columns=int(occupied.sum()),
                owner_columns=int(owner.sum()), no_building_voxel_centres=int(np.count_nonzero(mask & ~np.any(voxels == -3, axis=2))),
                building_voxel_bounds_H=[z0+int(kk.min()), z0+int(kk.max())+1] if kk.size else None,
                base_minus_ground_top_m=span(base_gap) if kk.size else None,
                base_above_ground_columns=int(np.count_nonzero(base_gap > 0)),
                base_below_ground_columns=int(np.count_nonzero(base_gap < 0)),
                dem_at_projected_mesh_range=[float(dem[mask].min()), float(dem[mask].max())] if mask.any() else None)



def source_profiles(building, cases):
    """Verify case height ranges and selected LoD against the original member."""
    root = ET.parse(building).getroot()
    target = {b.get(GML + "id"): b for b in root.iter(BLDG + "Building")}
    for case in cases:
        element = target[case["source_id"]]
        lod = max(i for i in range(1, 5) if any(element.iter(BLDG + f"lod{i}Solid"))
                  or any(element.iter(BLDG + f"lod{i}MultiSurface")))
        containers = [*element.iter(BLDG + f"lod{lod}Solid"),
                      *element.iter(BLDG + f"lod{lod}MultiSurface")]
        heights = [float(z) for mesh in containers for pos in mesh.iter(GML + "posList")
                   for z in pos.text.split()[2::3]]
        if not heights or lod != case["lod"] or [min(heights), max(heights)] != case["source_h"]:
            raise ValueError(f"Source LoD or heights differ: {case['source_id']}")
        case["original_geometry_check"] = "selected LoD and absolute H extrema match"


def span(values):
    return [float(np.min(values)), float(np.median(values)), float(np.max(values))]


def run(dataset, out, bounds=BOUNDS, source_ids=None, *, max_voxel_ram_mb=DEFAULT_VOXEL_RAM_MB):
    from voxcitygml import generate_voxcity, VoxelizerConfig
    from voxcitygml.grid_utils import compute_grid_params
    from voxcity.io import save_h5, load_h5

    dataset = dataset.resolve()
    out = out.resolve()
    if dataset == out or dataset in out.parents:
        raise ValueError("Use a separate results directory")
    out.mkdir()
    staged = json.loads((dataset/"inputs.json").read_text(encoding="utf-8"))["staged"]
    found = sorted(p.relative_to(dataset).as_posix() for p in dataset.rglob("*.gml"))
    if found != sorted(staged) or any(sha(dataset/p) != h for p, h in staged.items()):
        raise ValueError("Staged input set or SHA differs")
    rect = rectangle(bounds)
    gp = compute_grid_params(rect, 1.)
    lon_n, lat_n = gp.cell_centres()
    tin, conflicts = source_tin(next((dataset/"udx"/"dem").glob("*.gml")), lon_n, lat_n)
    lon, lat, tin = (np.flipud(a) for a in (lon_n, lat_n, tin))
    cfg = VoxelizerConfig(citygml_path=str(dataset), rectangle_vertices=rect, meshsize=1.,
                          land_cover_source="CityGML", canopy_height_source="Static", static_tree_height=0.,
                          dem_source="CityGML Terrain", buffer_meters=20., flatten_water_dem=False,
                          building_lod=None, n_workers=1, include_bridges=False, use_parse_cache=False,
                          output_dir=str(out), gridvis=False, save_output=False,
                          use_3d_voxelizer=True, max_voxel_ram_mb=max_voxel_ram_mb)
    start = perf_counter()
    city = generate_voxcity(cfg)
    wall = perf_counter()-start
    vox, dem = city.voxels.classes, city.dem.elevation
    z0 = float(city.extras["voxel_min_z"])
    coll = city.extras["citygml_collection"]
    if (not coll.terrain or not np.isfinite(dem).all() or vox.shape[:2] != lon.shape
        or city.extras["dem_source"] != "CityGML Terrain" or coll.vegetation or np.any(vox == -2)
        or not math.isfinite(z0)):
        raise ValueError("Terrain, grid registration or tree-free model verification failed")
    level = np.arange(vox.shape[2])
    ground_idx = np.where((vox == -1) | (vox > 0), level, -1).max(axis=2)
    ground_top = z0+ground_idx+1
    if (ground_idx < 0).any():
        raise ValueError("Missing ground occupancy")
    x, y = Transformer.from_crs(6668, 6677, always_xy=True).transform(lon, lat)
    ids = city.buildings.ids
    meshes = coll.buildings
    ids_by_source = {m.feature_id: i for i, m in enumerate(meshes, 1)}
    if source_ids is not None:
        chosen = [ids_by_source[sid] for sid in source_ids]
    else:
        stop = ids_by_source[STOP_ID]
        other = max((i for i in range(1, len(meshes)+1) if i != stop), key=lambda i: np.count_nonzero(ids == i))
        chosen = [stop, other]
    cases = [profile(meshes[i-1], lon, lat, ids == i, vox, ground_top, dem, z0) for i in chosen]
    if source_ids is None and cases[0]["id_matched_building_columns"] == 0:
        raise ValueError("Known source building has no ID-matched final occupancy")
    if source_ids:
        arrays = {}
        for i in chosen:
            mesh = meshes[i-1]
            arrays[f"{mesh.feature_id}_vertices"] = mesh.vertices
            arrays[f"{mesh.feature_id}_faces"] = mesh.faces
        np.savez_compressed(out/"case_meshes.npz", **arrays)
    if cases:
        source_profiles(next((dataset/"udx"/"bldg").glob("*.gml")), cases)
    building_columns = np.any(vox == -3, axis=2)
    ground_delta = ground_top-dem
    tin_delta = dem-tin
    write(out/"before.json", snapshot(city))
    save_h5(out/"model.h5", city)
    reopened = load_h5(out/"model.h5")
    write(out/"same_process_readback.json", snapshot(reopened))
    np.savez_compressed(out/"grid_diagnostics.npz", x=x, y=y, lon=lon, lat=lat, original_tin_H=tin,
                       interpolated_dem_H=dem, ground_surface_H=ground_top, building_id=ids,
                       building_layers=np.count_nonzero(vox == -3, axis=2))
    if any(sha(dataset/p) != h for p,h in staged.items()):
        raise ValueError("Staged inputs changed during execution")
    settings = asdict(cfg)
    settings.pop("citygml_path"); settings.pop("output_dir")
    codes, counts = np.unique(vox, return_counts=True)
    write(out/"manifest.json", dict(settings=settings, analysis_bounds_6677=bounds, south_up=True,
          engine={n: metadata.version(n) for n in ("voxcity", "voxcitygml", "numba", "numpy")},
          upstream={n: metadata.distribution(n).read_text("direct_url.json") for n in ("voxcity", "voxcitygml")},
          python=sys.version, implementation_sha256=sha(__file__), staged=staged,
          shape=list(vox.shape), dtype=str(vox.dtype), z0=z0, class_counts=dict(zip(codes.tolist(), counts.tolist())),
          dem_H=span(dem), ground_surface_H=span(ground_top),
          original_tin_H=span(tin), dem_minus_original_tin=span(dem-tin), original_triangle_conflict_max=conflicts,
          ground_top_minus_dem=span(ground_delta),
          ground_top_minus_dem_without_building=span(ground_delta[~building_columns]),
          dem_minus_original_tin_abs_over_1cm=int(np.count_nonzero(np.abs(tin_delta) > 0.01)),
          land_cover_counts=Counter(city.land_cover.classes.ravel().tolist()),
          parsed_lods=Counter(m.attributes["lod"] for m in meshes),
          profile_cases=cases, public_api_seconds=wall, peak_working_set_bytes=memory_bytes(peak=True),
          outputs={p.name: sha(p) for p in out.iterdir() if p.is_file()},
          scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED", terrain_integration_ready=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    prep = commands.add_parser("prepare")
    for name in ("building", "terrain_gz", "luse_gz", "out"):
        prep.add_argument(name, type=Path)
    prep.add_argument("terrain_size", type=int)
    prep.add_argument("luse_size", type=int)
    archive = commands.add_parser("prepare-archive")
    archive.add_argument("archive", type=Path)
    archive.add_argument("building", type=Path)
    archive.add_argument("terrain_member")
    archive.add_argument("land_use_member")
    archive.add_argument("out", type=Path)
    archive.add_argument("--bounds", nargs=4, type=float, required=True)
    execute = commands.add_parser("run")
    execute.add_argument("dataset", type=Path)
    execute.add_argument("out", type=Path)
    execute.add_argument("--bounds", nargs=4, type=float, default=BOUNDS)
    execute.add_argument("--source-id", dest="source_ids", action="append")
    read = commands.add_parser("read")
    read.add_argument("model", type=Path)
    read.add_argument("out", type=Path)
    args = vars(parser.parse_args())
    command = args.pop("command")
    if command == "prepare":
        prepare(**args)
    elif command == "prepare-archive":
        prepare_archive(**args)
    elif command == "run":
        def reject_network(event, _):
            if event in {"socket.connect", "socket.getaddrinfo"}:
                raise RuntimeError("R1 only supports local CityGML inputs")
        sys.addaudithook(reject_network)
        run(**args)
    else:
        from voxcity.io import load_h5
        model, out = args["model"], args["out"]
        before = json.loads((model.parent/"before.json").read_text(encoding="utf-8"))
        after = snapshot(load_h5(model))
        after = json.loads(json.dumps(after))
        changed = [k for k in before if before[k] != after[k]]
        write(out, dict(model_sha256=sha(model), changed=changed, restored=after))
        if any(k != "live_citygml_collection" for k in changed):
            raise ValueError(f"Stored model identity differs: {changed}")


if __name__ == "__main__":
    main()
