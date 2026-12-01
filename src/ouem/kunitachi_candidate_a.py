"""Build the bounded Candidate A scene from verified Building and Envelope outputs."""

import argparse
import json
from pathlib import Path
import time

import geopandas as gpd
import numpy as np

from ouem import height_envelope as env
from ouem.canopy_height_candidate import effective_hag, map_envelope_fields, meta_presence_fields
from ouem.candidate_b_canopy_run import restore_sparse_segments
from ouem.consumers._source_h_geometry import decode
from ouem.consumers.source_h_standard import Watch
from ouem.e2e_config import Extent
from ouem.komae_integration import voxcity_provenance
from ouem.native.building.source_h_geometry import open_readonly, require
from ouem.real_komae_solar import integrate_common_canopy, sample_canopy, shared_grid
from ouem.real_komae_source_h import digest, write
from ouem.real_komae_voxel import execute_model

TARGET = (-35148, -33576, -34892, -33320)
DOMAIN = (-35174, -33593, -34877, -33308)
TARGET_SHA = "ae7cd6d87215dc4ab699ad5d12a6aa5151f20f8e9c3d27c15e7ac6ab943e3233"
CHM_SHA = "2355b33f4d14a728620ac7b9543c44cf85f0c7039c4efb6c426a61207d66982a"
TERRAIN_SHA = "95bb96b1845fee4257fd64eab7ff18bc924f54e1862013b02f558e7250ad81e1"
RASTERS = ("canopy_top_z.tif", "canopy_bottom_z.tif", "height_envelope_state.tif")


def capture(watch, key, path, sha, *, as_json=False):
    locator = Path(path).resolve(strict=True).relative_to(watch.root).as_posix()
    return watch.capture(key, locator, sha, json_data=as_json)


def bind_inputs(root, target, receipt, receipt_sha, envelope, envelope_sha):
    watch = Watch(root)
    held = capture(watch, "target", target, TARGET_SHA, as_json=True)
    checked = capture(watch, "building_receipt", receipt, receipt_sha, as_json=True)
    made = capture(watch, "envelope_manifest", envelope, envelope_sha, as_json=True)
    require(held["aoi"]["bounds"] == list(TARGET) and checked["aoi"]["bounds"] == list(DOMAIN)
            and held["source"] == checked["raw_source"], "Building", "target and context source or bounds differ")
    require(checked["schema"] == "ouem-mixed-lod-consumer-receipt/v0.1"
            and checked["execution_status"] == "COMPLETED" and checked["consumer_validation"] == "PASS",
            "Building", "completed Mixed-LoD Consumer receipt required")
    grid = env.GridSpec(DOMAIN)
    require(made["status"] == "COMPLETED" and made["grid_spec"] == json.loads(json.dumps(grid.metadata()))
            and made["inputs"]["terrain"] == TERRAIN_SHA and made["inputs"]["chm"] == CHM_SHA
            and made["cr_model"] == env.ConstantCR(.60).specification(), "Envelope", "unexpected sources, grid or CR")
    gpkg_ref = checked["artifacts"]["standard_gpkg"]
    gpkg = watch.capture("building", gpkg_ref["path"], gpkg_ref["sha256"], gpkg_ref["size_bytes"])
    terrain = capture(watch, "terrain", made["input_files"]["terrain"]["path"], TERRAIN_SHA)
    chm = capture(watch, "chm", made["input_files"]["chm"]["path"], CHM_SHA)
    rasters = [capture(watch, name, Path(envelope).with_name(name), made["outputs"][name]["sha256"]) for name in RASTERS]
    target_ids = {row["source_id"] for row in held["records"] if row["aoi_intersects"]}
    with open_readonly(gpkg) as db:
        features = {sid: (decode(blob), lod, measured) for sid, blob, lod, measured in db.execute(
            "SELECT source_id, geometry, source_lod, measured_height FROM building")}
    require(len(target_ids) == 179 and len(features) == 225
            and features.keys() == set(checked["validation"]["matched_ids"]) and target_ids <= features.keys(),
            "Building", "saved target/context inventory differs")
    return watch, grid, terrain, chm, rasters, features, target_ids


def export_scene(out, arrays, scene, *, title="Kunitachi Candidate A"):
    """QGIS-readable PointZ samples at actual engine centres and voxel-centre H."""
    d0 = scene["D0_effective_H_m"]
    model = arrays["current"]
    gpkg = out / "scene_points.gpkg"
    for name, code in (("surface", 1), ("building", -3), ("tree", -2)):
        u, v, k = np.nonzero(model == code)
        x, y = arrays["centre_x"][u, v], arrays["centre_y"][u, v]
        h = d0 + k + .5
        frame = gpd.GeoDataFrame(dict(u=u, v=v, k=k, h_m=h, owner=arrays["building_ids"][u,v],
                                      in_target=arrays["roi_mask"][u,v].astype(int)),
                                 geometry=gpd.points_from_xy(x, y, h), crs=6677)
        frame.to_file(gpkg, layer=name, driver="GPKG", index=False)
        saved = gpd.read_file(gpkg, layer=name)
        require(saved.crs.to_epsg() == 6677 and all(np.array_equal(expected, actual) for expected, actual in (
            (x, saved.geometry.x), (y, saved.geometry.y), (h, saved.geometry.z),
            *( (frame[key], saved[key]) for key in ("u", "v", "k", "h_m", "owner", "in_target") ),
        )), "GIS", f"{name} PointZ readback differs")

    render_scene_preview(out / "scene_preview.png", arrays, scene, title=title)


def exposed_building_sides(model):
    """Return occupied building centres with a free horizontal face."""
    building = model == -3
    padded = np.pad(building, ((1, 1), (1, 1), (0, 0)))
    enclosed = padded[:-2, 1:-1] & padded[2:, 1:-1] & padded[1:-1, :-2] & padded[1:-1, 2:]
    return np.nonzero(building & ~enclosed)


def render_scene_preview(path, arrays, scene, *, title, building_sides=False, thin=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    model, d0 = arrays["current"], scene["D0_effective_H_m"]
    fig = plt.figure(figsize=(11, 9))
    ax = fig.add_subplot(projection="3d")
    x0, y0, x1, y1 = scene["projected_domain_bounds"]
    points, colors, sizes, legend = [], [], [], []
    for label, code, color, size in (("Surface", 1, "#aead9c", .5), ("Building", -3, "#805340", 1.2),
                                     ("TREE", -2, "#216b47", 1.2)):
        columns = np.any(model == code, axis=2)
        u, v = np.nonzero(columns)
        if thin:
            step = max(1, (len(u)+119999)//120000)
            u, v = u[::step], v[::step]
        tops = model.shape[2] - 1 - np.argmax(model[u,v,::-1] == code, axis=1)
        points.append(np.column_stack((arrays["centre_x"][u,v]-x0, arrays["centre_y"][u,v]-y0, d0+tops+.5)))
        colors.extend([color] * len(u))
        sizes.extend([size] * len(u))
        legend.append(Line2D([], [], marker="o", color=color, linestyle="none", markersize=3, label=label))
    if building_sides:
        u, v, k = exposed_building_sides(model)
        step = max(1, (len(k)+159999)//160000)
        u, v, k = u[::step], v[::step], k[::step]
        points.append(np.column_stack((arrays["centre_x"][u,v]-x0, arrays["centre_y"][u,v]-y0, d0+k+.5)))
        colors.extend(["#986c51"] * len(k))
        sizes.extend([1.5] * len(k))
        title += "\nColumn tops and sampled exposed building sides"
    if thin:
        title += " (display samples)"
    ax.scatter(*np.concatenate(points).T, c=colors, s=sizes, depthshade=False, linewidths=0)
    ax.set(xlim=(0, x1-x0), ylim=(0, y1-y0), xlabel="East from west bound (m)",
           ylabel="North from south bound (m)", zlabel="Voxel-centre H (m)", title=title)
    ax.set_box_aspect((1, .96, .27))
    ax.legend(handles=legend, loc="upper right")
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


def write_sparse_segments(path, cells, shape):
    """Write the existing sparse JSON shape with bounded row serialization."""
    header = '{"shape":'+json.dumps(list(shape))+',"cells":[\n'
    with path.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write(header)
        for index, cell in enumerate(cells):
            stream.write(('' if not index else ',')+json.dumps(cell, allow_nan=False)+'\n')
        stream.write(']}\n')
    with path.open(encoding='utf-8') as stream:
        require(stream.readline() == header, "segments", "saved shape differs")
        for index, cell in enumerate(cells):
            line = stream.readline()
            require(line.startswith(',') == bool(index) and json.loads(line.lstrip(',')) == cell,
                    "segments", "saved sparse row differs")
        require(stream.read() == ']}\n', "segments", "saved row count differs")


def export_scene_rasters(out, arrays, scene):
    from ouem.b2_gvi import raster
    from ouem.kunitachi_candidate_a_environment import actual_affine

    affine = actual_affine(scene, arrays)
    for key, units in (("terrain_H", "m"), ("effective_ground_H", "m"), ("building_ids", "owner code"),
                       ("roi_mask", "category")):
        raster(out/(key+".tif"), arrays[key], affine, metric=key, units=units)
    raster(out/"tree_columns.tif", arrays["tree"].any(axis=2), affine, metric="TREE presence", units="category")
    render_scene_preview(out/"scene_preview.png", arrays, scene, title="Kunitachi 2 km scene",
                         building_sides=True, thin=True)


def run(root, target, receipt, receipt_sha, envelope, envelope_sha, output):
    start = time.perf_counter()
    watch, grid, terrain, chm, rasters, features, target_ids = bind_inputs(
        root, target, receipt, receipt_sha, envelope, envelope_sha)
    return run_bound(watch, grid, terrain, chm, rasters, features, target_ids, envelope_sha, output,
                     target=TARGET, schema="ouem-kunitachi-candidate-a/v0.1", start=start)


def run_bound(watch, grid, terrain, chm, rasters, features, target_ids, envelope_sha, output, *,
              target, schema, start, building_sources=None, pointz=True):
    engine = voxcity_provenance()
    require(engine["verified"], "VoxCity", "pinned CPU engine installation required")
    out = Path(output)
    out.mkdir()
    from ouem.b2_gvi import memory_bytes

    timing = {}
    stage = time.perf_counter()
    try:
        arrays, meta, _, cells = execute_model(features, terrain, extent=Extent(analysis=target),
            processing_bounds=grid.bounds, target_source_ids=target_ids)
        timing["building_and_base_seconds"] = time.perf_counter()-stage
        timing["peak_through_base_bytes"] = memory_bytes(peak=True)
        stage = time.perf_counter()
        ids = arrays["building_ids"]
        segments = restore_sparse_segments(cells, ids)
        x, y = arrays["centre_x"], arrays["centre_y"]
        hag = env.sample_raster(chm, grid)
        presence = map_envelope_fields(grid, meta_presence_fields(hag, effective_hag(hag)), x, y, centre_epsg=6677)
        sampled = sample_canopy(rasters, x, y)
        d0 = meta["grid"]["D0_effective_H_m"]
        current, control, tree, high, low, qa = integrate_common_canopy(
            arrays.pop("voxels"), arrays, segments, presence, sampled["top"], sampled["bottom"], sampled["valid"], d0,
            profile="meta_estimated_canopy_hag", provenance=envelope_sha, numba=meta["numba"])
        arrays.update(current=current, no_canopy=control, tree=tree, relative_top=high, relative_bottom=low,
                      **presence, **sampled)
        timing["canopy_seconds"] = time.perf_counter()-stage
        timing["peak_through_canopy_bytes"] = memory_bytes(peak=True)
        stage = time.perf_counter()
        del segments
        bundle = out / "model.npz"
        with bundle.open("xb") as stream:
            np.savez_compressed(stream, **arrays)
        with np.load(bundle, allow_pickle=False) as saved:
            require(set(saved.files) == set(arrays) and all(saved[k].dtype == v.dtype
                    and np.array_equal(saved[k], v) for k, v in arrays.items()), "Model", "array readback differs")
        scene = shared_grid(meta["grid"], qa)
        title = "Kunitachi Candidate A" if building_sources is None else "Mixed-LoD canopy scene"
        if pointz:
            write(out / "building_segments.json", dict(shape=list(ids.shape), cells=cells))
            export_scene(out, arrays, scene, title=title)
        else:
            write_sparse_segments(out / "building_segments.json", cells, ids.shape)
            del cells
            export_scene_rasters(out, arrays, scene)
        watch.unchanged()
        values, counts = np.unique(current, return_counts=True)
        timing["save_and_gis_seconds"] = time.perf_counter()-stage
        timing["peak_working_set_bytes"] = memory_bytes(peak=True)
        result = dict(status="COMPLETED", schema=schema, grid=scene, building=meta, canopy=qa,
                      counts={str(v): int(n) for v, n in zip(values, counts)},
                      modelled_presence={k: int(v.sum()) for k,v in presence.items()}, engine=engine,
                      implementation_sha256=digest(__file__), inputs=watch.identities,
                      timing=timing, full_pointz=pointz,
                      outputs={p.name: digest(p) for p in out.iterdir() if p.is_file()},
                      elapsed_seconds=time.perf_counter()-start, terrain_integration_ready=False,
                      scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED")
        if building_sources is not None:
            result["building_sources"] = building_sources
        pending = out / "manifest.pending.json"
        write(pending, result)
        pending.rename(out / "manifest.json")
        return result
    except Exception as exc:
        write(out / "failure.json", dict(status="BLOCKED", error=str(exc), timing=timing,
            elapsed_seconds=time.perf_counter()-start, peak_working_set_bytes=memory_bytes(peak=True)))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "target", "receipt", "receipt-sha", "envelope", "envelope-sha", "output"):
        parser.add_argument("--"+name, required=True)
    args = vars(parser.parse_args())
    print(json.dumps(run(**args)["counts"]))


if __name__ == "__main__":
    main()
