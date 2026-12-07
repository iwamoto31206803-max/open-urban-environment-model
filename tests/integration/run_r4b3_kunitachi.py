"""Stage the approved single Kunitachi TIN and audit the existing R3 base."""

from collections import Counter
from pathlib import Path
import shutil
import sys
from unittest.mock import patch

import numpy as np
import shapely

from integration import run_r4a_scale as scale
from integration.run_r4b_input_audit import read
from integration.run_r4b2_tin_audit import gml_header, source_receipt, staged_tin, verify_source
from ouem import r1_base_city as r1
from ouem.r2_canopy_trial import identify, require


R4B = Path("data/work/r4b-271/final")
R4B2 = Path("data/work/r4b2-273")
CITY = "13215"
DEM_SHA = "0d13174603d71cfd55d6ce958e6d6d34f4e1f3969abd755a8e692ae39682afcf"
RAW_SHA = "e5ae3dff2a8f3adaf3a106f454867c0caa02b525f7a392f87382c65403dc9d96"
BUILDINGS = {"53394325", "53394326", "53394335", "53394336", "53394345", "53394346"}
BUILDING_AUDIT = "2f3a6b295c1e2cec97382342c9bca7c556610557f50dfc81ec2fd0cdd58d67cf"
BUILDING_PARSE = "d51d82d8c34ed8b5d9396b7555b836a36f720a47a0d594e41d42af5cec73b0e0"


def copy_input(source, target, digest):
    identify(source, digest)
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst, length=1024**2)
    return identify(target, digest)["sha256"]


def stage_inputs(out, bounds):
    dataset = out/"dataset"
    dataset.mkdir()
    buildings_path = R4B/"building-source-audit.json"
    identify(buildings_path, BUILDING_AUDIT)
    buildings = read(buildings_path)["members"]
    require(set(buildings) == BUILDINGS, "The approved six building members differ")
    dem_receipt = source_receipt(CITY)
    require(dem_receipt["sha256"] == RAW_SHA, "The approved raw Kunitachi TIN differs")
    raw = verify_source(CITY, dem_receipt)
    recorded = read(R4B2/"terrain-receipt.json")
    member = recorded["sources"][CITY]
    dem = staged_tin(R4B2, CITY)
    require(recorded["bounds_6677"] == bounds and member["sha256"] == DEM_SHA
            and member["receipt"] == dem_receipt and member["header"] == gml_header(raw)
            and member["staged_member"] == dem.relative_to(R4B2/"dataset").as_posix(),
            "The Kunitachi TIN staging evidence differs")
    land = "533943_luse_6697_op.gml"
    prior = read(scale.SOURCE/"dataset/inputs.json")
    land_original = scale.SOURCE/(land+".gz")
    identify(land_original, prior["original"][land_original.name])
    copies = {}
    for code, entry in sorted(buildings.items()):
        source = Path(entry["path"])
        require(source.name == f"{code}_bldg_6697_op.gml", "Unexpected building filename")
        copies[f"udx/bldg/{source.name}"] = source, entry["sha256"]
    copies[member["staged_member"]] = dem, DEM_SHA
    land_member = "udx/luse/"+land
    copies[land_member] = R4B/"support-diagnostic"/land_member, prior["staged"][land_member]
    staged = {name: copy_input(path, dataset/name, digest) for name, (path, digest) in copies.items()}
    identities = dict(
        buildings={name: identify(path, sha) for name, (path, sha) in copies.items() if name.startswith("udx/bldg/")},
        building_audit=identify(buildings_path, BUILDING_AUDIT), terrain=identify(raw, RAW_SHA),
        terrain_staging=identify(R4B2/"terrain-receipt.json"), land_use=identify(land_original))
    r1.write(dataset/"inputs.json", dict(original=identities, selection=member["selection"], staged=staged))
    return dataset, dataset/member["staged_member"]


def input_support(dataset, tin, config, halo):
    import rasterio
    from pyproj import Transformer
    from voxcitygml.grid_utils import compute_grid_params
    from voxcitygml.landcover.citygml_landcover import get_citygml_land_cover_polygons
    from ouem.r2_cpu_evaluation import photo_dates

    receipt = read(Path(config["chm_receipt"]))
    tile, dates = Path(config["chm_tile"]), Path(config["image_dates"])
    identify(tile, receipt["tiles"][0]["sha256"])
    identify(dates, config["image_dates_sha256"])
    lon, lat = compute_grid_params(halo.tolist(), 1.).cell_centres()
    heights, spread = scale.timed("buffered_tin", r1.source_tin)(tin, lon, lat)
    require(spread <= 1e-6, "Buffered original TIN heights disagree")
    polygons = scale.timed("buffered_land_cover", get_citygml_land_cover_polygons)(str(dataset), halo.tolist())
    points = shapely.points(lon, lat)
    coverage = shapely.union_all([poly for _, poly in polygons])
    shapely.prepare(coverage)
    require(shapely.covers(coverage, points).all(), "Buffered land use coverage is incomplete")
    unknown = shapely.union_all([poly for code, poly in polygons if code == 14])
    date_counts = scale.timed("buffered_image_dates", photo_dates)(dates, lon, lat)
    with rasterio.open(tile) as ds:
        x, y = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(*halo.T)
        col, row = ~ds.transform * (x, y)
        c0, r0 = np.floor([min(col), min(row)]).astype(int)-1
        c1, r1p = np.ceil([max(col), max(row)]).astype(int)+1
        require(0 <= c0 < c1 <= ds.width and 0 <= r0 < r1p <= ds.height, "CHMv2 buffer outside tile")
        chm = ds.read(1, masked=True, window=rasterio.windows.Window(c0, r0, c1-c0, r1p-r0))
        require(not np.ma.getmaskarray(chm).any() and np.isfinite(chm.data).all() and (chm.data >= 0).all(),
                "Unknown buffered CHMv2 pixels")
    return dict(
        model_bounds=config["bounds_6677"], buffer_corners=halo.tolist(), buffered_centres=int(lon.size),
        source_tin_height_m=r1.span(heights), source_tin_overlap_m=spread,
        land_use_uncovered_centres=0, land_use_unknown_centres=int(shapely.covers(unknown, points).sum()),
        chm_pixels=int(chm.size), dates=date_counts, chm=identify(tile), image_dates=identify(dates))


def prepare(out):
    bounds = scale.study_bounds(1024)
    dataset, tin = scale.timed("stage_inputs", stage_inputs)(out, bounds)
    config = read(Path("config/r3/kunitachi.json")) | dict(bounds_6677=bounds, dataset=str(dataset))
    r1.write(out/"eligibility.json", input_support(dataset, tin, config, np.array(r1.rectangle(bounds, pad=20))))
    r1.write(out/"scene.json", config)


def engine_buffer(out):
    from voxcity.io import load_h5

    config = read(out/"scene.json")
    dataset = Path(config["dataset"])
    (tin_member, digest), = [(name, digest) for name, digest in read(dataset/"inputs.json")["staged"].items()
                              if name.startswith("udx/dem/")]
    tin = dataset/tin_member
    identify(tin, digest)
    halo = np.array(load_h5(out/"base/model.h5").extras["buffered_rectangle"])
    r1.write(out/"engine-buffer.json", input_support(dataset, tin, config, halo))


def base_with_audit(out, runtime):
    import voxcitygml
    from voxcity.io import load_h5
    from ouem.r1_base_city_audit import frames

    identify(R4B/"building-public-parse.json", BUILDING_PARSE)
    expected = read(R4B/"building-public-parse.json")["ids"]
    generate = voxcitygml.generate_voxcity
    observed = {}

    def audited_generate(config):
        city = generate(config)
        coll = city.extras["citygml_collection"]
        actual = {m.feature_id: m.attributes["lod"] for m in coll.buildings}
        require(len(actual) == len(coll.buildings) and actual == expected, "The six-member building selection differs")
        require(len(coll.terrain) == 1, "The approved single TIN did not produce one terrain mesh")
        owner, mesh = next((i, m) for i, m in enumerate(coll.buildings, 1) if m.feature_id == r1.STOP_ID)
        observed.update(building_lods=Counter(actual.values()), terrain_faces=len(coll.terrain[0].faces),
                        stop_mesh=mesh, stop_owner=owner)
        return city

    require((out/"eligibility.json").is_file(), "Run the input eligibility gate before base")
    with patch.object(voxcitygml, "generate_voxcity", audited_generate):
        scale.worker(["base", str(out/"scene.json"), runtime, str(out/"base")])
    city = scale.timed("profile_load_base", load_h5)(out/"base/model.h5")
    _, (lon, lat), _, _ = frames(city)
    mesh = observed.pop("stop_mesh")
    raw_lat, raw_lon = mesh.vertices[:, :2].T
    nearby = (lon >= raw_lon.min()) & (lon <= raw_lon.max()) & (lat >= raw_lat.min()) & (lat <= raw_lat.max())
    yy, xx = np.where(nearby)
    crop = np.s_[yy.min():yy.max()+1, xx.min():xx.max()+1]
    with np.load(out/"base/grid_diagnostics.npz") as a:
        case = r1.profile(mesh, lon[crop], lat[crop], city.buildings.ids[crop] == observed["stop_owner"],
                          city.voxels.classes[crop], a["ground_surface_H"][crop], city.dem.elevation[crop],
                          city.extras["voxel_min_z"])
    source = Path(read(out/"scene.json")["dataset"])/"udx/bldg/53394336_bldg_6697_op.gml"
    r1.source_profiles(source, [case])
    r1.write(out/"base-audit.json", observed | dict(stop_case=case))


def reject_network(event, _):
    if event in {"socket.connect", "socket.getaddrinfo"}:
        raise RuntimeError("R4-B3 uses fixed local inputs")


if __name__ == "__main__":
    if sys.argv[1] == "worker":
        _, _, name, directory, *args = sys.argv
        sys.addaudithook(reject_network)
        fn = {"prepare": prepare, "base": base_with_audit, "engine-buffer": engine_buffer}[name]
        scale.timed(name+"_audit", fn)(Path(directory), *args)
    else:
        _, name, directory, *args = sys.argv
        out = Path(directory)
        sys.exit(scale.monitor(out/f"{name}.log", 6*scale.GIB, [name, directory, *args], worker_path=__file__))
