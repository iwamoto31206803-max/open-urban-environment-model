"""Screen saved R4-C inputs and run the eligible scale experiment."""

import math
from pathlib import Path
import sys

import numpy as np
from pyproj import Transformer
import shapely

from integration import run_r4a_scale as scale
from integration.run_r4b_input_audit import audit_buildings, mesh_box, read, receipt_index
from integration.run_r4b2_tin_audit import CITIES, gml_header, source_receipt, verify_source
from integration.run_r4b3_kunitachi import copy_input, input_support
from ouem import r1_base_city as r1
from ouem.r2_canopy_trial import identify, require, source_sample


SCREEN = [-37000, -35200, -33200, -32000]
STEP = 10
PROJECT = Transformer.from_crs(6677, 6668, always_xy=True)
CHECK = {
    "fixed_2048": scale.study_bounds(2048),
    "m4_center_2048": [-36024, -34724, -33976, -32676],
    "m4_target_2000": [-36000, -34700, -34000, -32700],
}
SAVED_BUILDINGS = {f"533943{row}{col}" for row in (2, 3, 4) for col in (4, 5, 6)}


def date_support(path, points):
    coverage = np.zeros(points.shape, dtype=np.uint16)
    for feature in read(path)["features"]:
        polygon = shapely.geometry.shape(feature["geometry"])
        shapely.prepare(polygon)
        coverage += shapely.intersects(polygon, points)
    return coverage == 1


def fitting_windows(mask, cells):
    """Return coarse origins whose full (positive-area) window is sampled."""
    prefix = np.pad(mask, ((1, 0), (1, 0))).cumsum(axis=0).cumsum(axis=1)
    hits = prefix[cells:, cells:] - prefix[:-cells, cells:] - prefix[cells:, :-cells] + prefix[:-cells, :-cells]
    return np.where(hits == cells*cells)


def candidate_windows(masks):
    results = {}
    for city, mask in masks.items():
        choices = {}
        for width in (2048, 2000, 1792, 1664, 1536, 1408, 1280):
            cells = (width+40+STEP-1)//STEP
            yy, xx = fitting_windows(mask, cells)
            if not len(xx):
                continue
            cx = SCREEN[0] + (xx+cells/2)*STEP
            cy = SCREEN[1] + (yy+cells/2)*STEP
            # Favour the previous experiment's centre among equally supported sampled windows.
            nearest = np.argmin((cx+34281)**2 + (cy+33669)**2)
            h = width//2
            x, y = int(cx[nearest]), int(cy[nearest])
            choices[width] = dict(bounds=[x-h, y-h, x+h, y+h], windows=int(len(xx)))
        results[city] = choices
    return results


def screen(out):
    from voxcitygml.landcover.citygml_landcover import get_citygml_land_cover_polygons

    centres = [np.arange(a+STEP/2, b, STEP) for a, b in zip(SCREEN[:2], SCREEN[2:], strict=True)]
    x, y = np.meshgrid(*centres)
    lon, lat = PROJECT.transform(x, y)
    points = shapely.points(lon, lat)
    frame = np.asarray(r1.rectangle(SCREEN))
    bbox = [*frame.min(axis=0), *frame.max(axis=0)]
    config = read(Path("config/r3/kunitachi.json"))
    tile = Path(config["chm_tile"])
    identify(tile, read(Path(config["chm_receipt"]))["tiles"][0]["sha256"])
    dates = Path(config["image_dates"])
    identify(dates, config["image_dates_sha256"])
    sample = source_sample(tile, lon, lat)
    build, _ = receipt_index()
    have = {name.split("_", 1)[0] for name, item in build.items() if Path(item["path"]).is_file()}
    if not SAVED_BUILDINGS.issubset(have):
        raise ValueError("The nine saved M4 building members were not all found")
    building = shapely.union_all([mesh_box(code) for code in SAVED_BUILDINGS])
    land = get_citygml_land_cover_polygons("data/work/r4b3-275/dataset", frame.tolist())
    static = dict(building=shapely.covers(building, points),
                  land=shapely.covers(shapely.union_all([g for _, g in land]), points),
                  chm=~(sample.missing | sample.outside) & np.isfinite(sample.values) & (sample.values >= 0),
                  dates=date_support(dates, points))
    common = np.logical_and.reduce(list(static.values()))
    terrain, provenance = {}, {}
    clips = out/"screen-tin"
    clips.mkdir()
    for city in CITIES:
        receipt = source_receipt(city)
        source = verify_source(city, receipt)
        staged = clips/f"{city}.gml"
        selection = scale.timed("screen_clip_"+city, r1.clip_tin)(source, staged, bbox)
        lo, hi = scale.timed("screen_support_"+city, r1.tin_heights)(r1.tin_triangles(staged), lon, lat)
        terrain[city] = np.isfinite(lo) & ((hi-lo) <= 1e-6)
        provenance[city] = dict(raw=receipt["sha256"], clip=r1.sha(staged), selection=selection)
    compared = {}
    for name, (w, s, e, n) in CHECK.items():
        region = (x >= w-20) & (x < e+20) & (y >= s-20) & (y < n+20)
        compared[name] = dict(bounds=[w, s, e, n], samples=int(region.sum()),
                              unsupported={key: int((region & ~v).sum()) for key, v in (static | terrain).items()})
    np.savez_compressed(out/"screen.npz", x=x, y=y, **static, **terrain)
    r1.write(out/"screen.json", dict(step_m=STEP, box=SCREEN, compared=compared, provenance=provenance,
            candidates=candidate_windows({city: common & support for city, support in terrain.items()})))


def prepare(out, city, *coordinates):
    from voxcitygml import VoxelizerConfig
    from voxcitygml.models import resolve_rectangles

    bounds = list(map(int, coordinates))
    width = bounds[2]-bounds[0]
    require(width == bounds[3]-bounds[1] and 1024 < width <= 2048, "Expected one square R4-C candidate")
    out.mkdir()
    dataset = out/"building-diagnostic"
    frame = np.array(r1.rectangle(bounds, pad=40))
    bbox = [*frame.min(axis=0), *frame.max(axis=0)]
    receipt = source_receipt(city)
    raw = verify_source(city, receipt)
    tin_member = f"udx/dem/533943_dem_6697_op_{city}.gml"
    tin = dataset/tin_member
    tin.parent.mkdir(parents=True)
    selection = scale.timed("clip_tin", r1.clip_tin)(raw, tin, bbox)
    require(selection["decompressed_bytes"] == receipt["catalog_gml_bytes"], "TIN expanded byte count differs")
    land_member = "udx/luse/533943_luse_6697_op.gml"
    old_land = Path("data/work/r4b3-275/dataset")/land_member
    prior = read(scale.SOURCE/"dataset/inputs.json")
    land_raw = scale.SOURCE/"533943_luse_6697_op.gml.gz"
    identify(land_raw, prior["original"][land_raw.name])
    land_sha = copy_input(old_land, dataset/land_member, prior["staged"][land_member])
    cfg = VoxelizerConfig(citygml_path=str(dataset), rectangle_vertices=r1.rectangle(bounds), buffer_meters=20.)
    _, halo, _, _ = resolve_rectangles(cfg)
    config = read(Path("config/r3/kunitachi.json")) | dict(bounds_6677=bounds, dataset=str(dataset))
    support = scale.timed("actual_read_buffer", input_support)(dataset, tin, config, np.array(halo))
    nominal = shapely.Polygon(halo)
    needed = {code for code in SAVED_BUILDINGS if mesh_box(code).intersection(nominal).area > 0}
    receipts, _ = receipt_index()
    selected = {code: receipts[f"{code}_bldg_6697_op.gml"] for code in needed}
    building_h = scale.timed("building_audit", audit_buildings)(out, bounds=bounds, source=selected,
                                                               read_rectangle=halo)
    terrain_h = r1.tin_triangles(tin)[:, :, 2]
    estimated_z = math.ceil(max(terrain_h.max(), building_h[1])-min(terrain_h.min(), building_h[0])+2)
    voxel_mib = width**2*estimated_z*2/(1024**2)
    guard = max(256, math.ceil(voxel_mib/32)*32)
    require(guard <= 1024, "Estimated int16 allocation requires a guard above 1024 MiB")
    config["max_voxel_ram_mb"] = guard
    staged = {name: r1.sha(dataset/name) for name in [tin_member,
              *(f"udx/bldg/{code}_bldg_6697_op.gml" for code in sorted(needed))]}
    staged[land_member] = land_sha
    r1.write(dataset/"inputs.json", dict(original=dict(tin=receipt, tin_header=gml_header(raw),
             land_use=identify(land_raw), building_audit=identify(out/"building-source-audit.json")),
             selection=selection, staged=staged))
    r1.write(out/"eligibility.json", support | dict(terrain_vertex_h=[float(terrain_h.min()),float(terrain_h.max())],
             building_h=building_h, estimated_layers=estimated_z, estimated_int16_MiB=voxel_mib,
             max_voxel_ram_mb=guard))
    r1.write(out/"scene.json", config)


def verify_base(out):
    from ouem import r3_city

    config, bounds = r3_city.load_config(out/"scene.json")
    limit = r3_city.voxel_ram_limit(config)
    city, manifest, _ = r3_city.load_base(out/"base", bounds, max_voxel_ram_mb=limit)
    support = read(out/"eligibility.json")
    np.testing.assert_array_equal(city.extras["buffered_rectangle"], support["buffer_corners"])
    require(manifest["parsed_lods"] == read(out/"building-public-parse.json")["by_lod"],
            "Base building LoD counts differ from the audited source selection")
    require(manifest["original_triangle_conflict_max"] <= 1e-6, "Base original TIN heights disagree")
    r1.write(out/"base-verified.json", dict(manifest=identify(out/"base/manifest.json"), exact_buffer=True,
             shape=manifest["shape"], max_voxel_ram_mb=limit, int16_MiB=city.voxels.classes.nbytes/(1024**2)))


def offline(event, _):
    if event in {"socket.connect", "socket.getaddrinfo"}:
        raise RuntimeError("Use saved R4-C inputs")


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        _, _, op, target, *args = sys.argv
        sys.addaudithook(offline)
        if op in {"screen", "prepare", "verify-base"}:
            scale.timed(op, {"screen": screen, "prepare": prepare, "verify-base": verify_base}[op])(Path(target), *args)
        else:
            scale.worker([op, target, *args])
    else:
        _, op, target, *args = sys.argv
        out = Path(target)
        if op in {"screen", "prepare", "verify-base"}:
            log_root = out.parent if op == "prepare" else out
            budget = 4 if op == "verify-base" else 6
            sys.exit(scale.monitor(log_root/f"{op}.log", budget*scale.GIB, [op, target, *args], worker_path=__file__))
        minutes, budget, *command = args
        if op not in {"base", "run", "read"}:
            sys.exit(f"Unknown R4-C operation: {op}")
        command_args = {"base": 3, "run": 4, "read": 1}
        if len(command) != command_args[op]:
            sys.exit(f"R4-C {op} expects {command_args[op]} arguments for ouem.r3_city")
        budget = float(budget)
        require(0. < budget <= 8., "The R4-C private budget must be at most 8 GiB")
        sys.exit(scale.monitor(out/f"{op}.log", int(budget*scale.GIB), [op, *command],
                               worker_path=__file__, max_seconds=int(minutes)*60))
