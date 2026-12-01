"""Diagnose roof and terrain heights on Stage 4's first owner grid, before extrusion."""

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import subprocess
import time

import geopandas as gpd
import numpy as np
import rasterio

from ouem.b2_gvi import memory_bytes
from ouem.height_envelope import nearest_cells
from ouem.komae_integration import voxcity_provenance
from ouem.mixed_lod_canopy_scene import bind
from ouem.native.building.source_h_geometry import open_readonly, require
from ouem.real_komae_source_h import digest, write
from ouem.real_komae_voxel import owner_positions, prepare_scene_frame, terrain_centres


EXPECTED_INPUTS = {
    "readiness": "f409694eee5b887175391774efa3c33f9090bfdd3df9a45589aa23d64075ae64",
    "envelope": "c414c4d903a52957614d515633c17e4a95663be8a42a29375f8c12d60abeb0cd",
    "terrain": "d13370d21ed1d028d80c76fd1e616f267b04b0d0960f4aba08865d4fb2dc54e2",
}
KNOWN_ID = "bldg_83ef12a8-8044-4e5e-870f-870ae08bd8f4"


def describe(values):
    a = np.asarray(values, dtype=np.float64)
    if not a.size:
        return dict(n=0)
    q = np.quantile(a, [0, .05, .25, .5, .75, .95, 1])
    return dict(n=int(a.size), mean=float(a.mean()), population_std=float(a.std()), **dict(zip(
        ("min", "p05", "p25", "median", "p75", "p95", "max"), q.tolist(), strict=True)))


def owner_diagnostics(ground, bottom, top, measured, measured_raw):
    """Use the production sum and quantization arithmetic without choosing a policy."""
    fsum_ground = math.fsum(ground)/len(ground)
    numpy_ground = float(np.mean(ground, dtype=np.float64))
    height = top-fsum_ground
    span = top-bottom
    stats = describe(ground)
    return dict(dem_min=stats["min"], dem_p05=stats["p05"], dem_median=stats["median"], dem_p95=stats["p95"],
        dem_max=stats["max"], dem_population_std=stats["population_std"],
        dem_range=stats["max"]-stats["min"], ground_fsum=fsum_ground, ground_numpy=numpy_ground,
        fsum_minus_numpy=fsum_ground-numpy_ground, source_bottom=bottom, source_top=top, source_span=span,
        measured_height=measured, measured_height_raw=measured_raw, roof_minus_ground=height,
        bottom_minus_ground=bottom-fsum_ground, max_cell_abs_conditioning=max(fsum_ground-stats["min"], stats["max"]-fsum_ground),
        measured_minus_span=None if measured is None else measured-span,
        span_roof_shift=fsum_ground-bottom,
        measured_roof_shift=None if measured is None else measured-height)


def empty_candidate(height):
    return height <= 0 or int(float(height)+.5) == 0


def classify(row):
    height = row["roof_minus_ground"]
    measured = row["measured_height"]
    return dict(nonpositive=height <= 0, positive_under_half=0 < height < .5,
        positive_rounds_empty=height > 0 and empty_candidate(height), below_one=height < 1,
        bottom_over_three=abs(row["bottom_minus_ground"]) > 3,
        ground_range_over_three=row["dem_range"] > 3,
        source_span_nonpositive=row["source_span"] <= 0, measured_missing=measured is None,
        measured_nonpositive=measured is not None and measured <= 0)


def tile_grid(watch, x, y):
    locator = Path(watch.identities["terrain_manifest"]["resolved_path"])
    derived = json.loads(watch.resolve(locator.as_posix()).read_text(encoding="utf-8"))
    evidence = derived["derived_inputs"]
    files = {role:watch.capture(role, evidence[role]["path"], evidence[role]["sha256"], evidence[role]["size_bytes"])
             for role in ("mosaic", "terrain_source_tile.tif")}
    tiles = {r["code"]:r["tile"] for r in json.loads(files["mosaic"].read_text(encoding="utf-8"))["tiles"]}
    with rasterio.open(files["terrain_source_tile.tif"]) as src:
        inside, r, c = nearest_cells(src.transform, src.width, src.height, x, y)
        require(inside.all() and src.crs.to_epsg()==6677, "lookup", "actual centres outside source-tile lookup")
        grid = src.read(1)[r,c].reshape(x.shape)
    require(set(np.unique(grid)) <= tiles.keys(), "lookup", "unknown source tile code")
    return grid, tiles


def provenance_attributes(watch, identities, members):
    fields = {}
    for i, member in enumerate(members):
        key = f"member_{i}"
        def path(role):
            return watch.resolve(watch.identities[f"{key}_{role}"]["resolved_path"])

        manifest = json.loads(path("selector_manifest").read_text(encoding="utf-8"))
        with open_readonly(path("standard_gpkg")) as db:
            heights = dict(db.execute("SELECT source_id, measured_height_raw FROM building"))
        added = member.get("added_context", [])
        if added:
            with open_readonly(path("lod1_gpkg")) as db:
                raw = dict(db.execute('SELECT id, measuredHeight FROM "bldg:Building"'))
            heights.update({sid:raw[sid] for sid in added})
        for r in manifest["records"]:
            sid = r["source_id"]
            if sid in identities:
                city_codes = {c["value"] for c in r["city_attributes"] if c["value"]}
                fields[sid] = (next(iter(city_codes)) if len(city_codes)==1 else None, heights[sid])
    return fields


def summary(rows):
    key_fields = ("roof_minus_ground", "bottom_minus_ground", "dem_range", "dem_population_std",
                  "max_cell_abs_conditioning", "fsum_minus_numpy", "source_span", "measured_height",
                  "measured_minus_span", "span_roof_shift", "measured_roof_shift")
    result = {}
    for scope, cohort in (("all", rows), ("target", [r for r in rows if r["target"]]),
                           ("context", [r for r in rows if not r["target"]]),
                           ("lod1", [r for r in rows if r["lod"]==1]), ("lod2", [r for r in rows if r["lod"]==2])):
        flags = list(classify(cohort[0])) if cohort else []
        principal = ("nonpositive", "positive_rounds_empty", "bottom_over_three", "ground_range_over_three")
        intersections = Counter("+".join(k for k in principal if r[k]) or "none" for r in cohort)
        comparison = {}
        for height, shift in (("roof_minus_ground", None), ("source_span", "span_roof_shift"),
                              ("measured_height", "measured_roof_shift")):
            held = [r for r in cohort if r[height] is not None]
            comparison[height] = dict(available=len(held), missing=len(cohort)-len(held),
                nonpositive=sum(r[height]<=0 for r in held), empty=sum(empty_candidate(r[height]) for r in held),
                nominal_roof_shift_over_half=sum(abs(r[shift])>.5 for r in held) if shift else 0,
                ordinary_roof_shift_over_half=sum(abs(r[shift])>.5 and not empty_candidate(r['roof_minus_ground'])
                                                  and not r['bottom_over_three'] for r in held) if shift else 0)
        result[scope] = dict(buildings=len(cohort), flags={k:sum(r[k] for r in cohort) for k in flags},
            intersections=intersections, descriptions={k:describe([r[k] for r in cohort if r[k] is not None]) for k in key_fields},
            thresholds={str(t):{k:sum(abs(r[k])>t for r in cohort) for k in ("bottom_minus_ground", "dem_range", "max_cell_abs_conditioning")}
                        for t in (.5,1,2,3,5)}, comparison=comparison)
    return result


def plot_map(path, rows):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, ax = plt.subplots(figsize=(8, 7), layout="constrained")
    ax.scatter([r["x"] for r in rows], [r["y"] for r in rows], c="#c7cdd0", s=1, label="Initial owner centroids")
    for key, label, color in (("ground_range_over_three", "Owned DEM range > 3 m", "#bd802a"),
                              ("bottom_over_three", "|Source bottom − ground| > 3 m", "#326e9a"),
                              ("positive_rounds_empty", "Positive, rounds to 0 layers", "#a34895"),
                              ("nonpositive", "Roof at/below ground", "#b31b28")):
        subset = [r for r in rows if r[key]]
        ax.scatter([r["x"] for r in subset], [r["y"] for r in subset], c=color, s=18, label=label)
    west,south,east,north = -36000,-34700,-34000,-32700
    ax.plot([west,east,east,west,west],[south,south,north,north,south],color="#37534e",lw=1,label="Target extent")
    ax.set(xlabel="Easting (m)", ylabel="Northing (m)", aspect="equal", title="Stage 4 building–terrain diagnostic · EPSG:6677")
    ax.legend(loc="best",fontsize="small",markerscale=1.2)
    fig.savefig(path,dpi=140)
    plt.close(fig)


def run(root, configuration, output):
    from voxcity.geoprocessor.raster import create_building_height_grid_from_gdf_polygon as rasterize

    started = time.perf_counter()
    watch, settings, grid, sources, _, features, targets, identities, members = bind(root,configuration)
    require(all(watch.identities[k]["sha256"]==v for k,v in EXPECTED_INPUTS.items()), "inputs", "unexpected Stage 4 scene SHA")
    engine = voxcity_provenance()
    require(engine["verified"], "VoxCity", "pinned CPU engine required")
    out = Path(output).resolve()
    require(not any(out in watch.resolve(r["path"]).parents for r in watch.identities.values()), "output", "would contain an input")
    out.mkdir()
    rectangle, geom, dem, x, y = terrain_centres(sources["terrain"], grid.bounds)
    selected, projected, inventory, _, origin, u, v, repairs, excluded = prepare_scene_frame(features,grid.bounds,targets,geom,dem.shape)
    require(dem.shape==(2200,2218) and (len(features),len(targets),len(selected),len(excluded))==(15927,13034,15596,331)
            and (selected.height==1.).all(), "scene", "unexpected diagnostic population or grid")
    t0 = time.perf_counter()
    heights, segments, raw_ids, filtered = rasterize(selected.copy(),1.,rectangle,overlapping_footprint=True)
    timing = dict(preparation_seconds=t0-started, rasterize_seconds=time.perf_counter()-t0, peak_after_rasterize_bytes=memory_bytes(peak=True))
    require(heights.shape==segments.shape==raw_ids.shape==dem.shape and np.isfinite(raw_ids).all(), "rasterize", "invalid output grid")
    ids = raw_ids.astype(np.int64)
    require(np.array_equal(raw_ids,ids), "rasterize", "nonintegral owner ID")
    require(filtered.id.tolist()==selected.id.tolist() and list(filtered.geometry.to_wkb())==list(selected.geometry.to_wkb())
            and set(np.unique(ids))-{0}==set(selected.id), "rasterize", "owner coverage, geometry or order changed")
    companions = np.fromiter(map(len,segments.flat),dtype=np.int32,count=ids.size).reshape(ids.shape)
    require(np.array_equal(companions>0,ids>0), "segments", "contributor count differs from occupied owner support")
    del heights,segments,raw_ids
    west,south,east,north=settings["target"]
    roi = (x>=west)&(x<east)&(y>=south)&(y<north)
    source_tiles, tile_codes = tile_grid(watch,x,y)
    arrays = dict(owner_ids=ids, raw_dem=dem, centre_x=x,centre_y=y,centre_lon=geom['lons'],centre_lat=geom['lats'],
                  target_mask=roi, contributor_count=companions,source_tile=source_tiles)
    checkpoint = out/"initial_ownership.npz"
    with checkpoint.open("xb") as f:
        np.savez_compressed(f,**arrays)
    with np.load(checkpoint,allow_pickle=False) as saved:
        require(set(saved.files)==set(arrays) and all(np.array_equal(saved[k],v) for k,v in arrays.items()),
                "output", "saved first grid readback differs")
    attrs = provenance_attributes(watch,identities,members)
    about = {r['id']:r for r in inventory}
    footprints = dict(zip(projected.id,projected.geometry,strict=True))
    rows = []
    for owner, cells in owner_positions(ids):
        b=about[owner]; sid=b['source_id']; p=footprints[owner]; centre=p.centroid
        city, raw=attrs[sid]
        cells_tiles=Counter(tile_codes[c] for c in source_tiles.ravel()[cells])
        row=dict(source_id=sid,ouem_id=b['ouem_id'],owner_id=owner,member=identities[sid]['member'],
                 lod=identities[sid]['lod'],target=sid in targets,source_city=city,x=centre.x,y=centre.y,area_m2=p.area,
                 cells=len(cells),overlap_owned_cells=int(np.count_nonzero(companions.ravel()[cells]>1)),
                 source_tiles=json.dumps(cells_tiles,sort_keys=True))
        row.update(owner_diagnostics(dem.ravel()[cells],b['z_bottom_geom_abs'],b['z_top_abs'],b['measured_height'],raw))
        row.update(classify(row)); rows.append(row)
    known = next(r for r in rows if r['source_id']==KNOWN_ID)
    require(known['cells']==52 and known['ground_fsum']==82.90959607637845 and known['source_top']==82.9
            and known['overlap_owned_cells']==0 and json.loads(known['source_tiles'])=={'09LD1124':52},
            "checkpoint", "known stop does not reproduce")
    with (out/"owners.csv").open("x",encoding="utf-8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    frame=gpd.GeoDataFrame(rows,geometry=gpd.points_from_xy([r['x'] for r in rows],[r['y'] for r in rows]),crs=6677)
    frame.to_file(out/"owner_centroids.gpkg",layer="owners",driver="GPKG",index=False)
    reopened=gpd.read_file(out/"owner_centroids.gpkg",layer="owners")
    require(reopened.crs.to_epsg()==6677 and reopened.source_id.tolist()==frame.source_id.tolist()
            and np.array_equal(reopened.geometry.x,frame.x) and np.array_equal(reopened.geometry.y,frame.y),
            "GIS", "centroid readback differs")
    plot_map(out/"anomaly_map.png",rows)
    watch.unchanged()
    report=dict(status="COMPLETED", scientific_validation="NOT_VERIFIED", formal_acceptance="NOT_VERIFIED",
        terrain_integration_ready=False, scope="first public raster with constant initial height; no stabilized ownership or extrusion",
        grid=dict(shape=list(dem.shape),target=settings['target'],processing=settings['domain'],
                  origin_lonlat=origin.tolist(),u_step=u.tolist(),v_step=v.tolist(),source_tile_codes=tile_codes),
        candidate_count=len(features),target_count=len(targets),unsupported_context=excluded,geographic_repairs=repairs,
        known_stop=known,cohorts=summary(rows),outputs={p.name:digest(p) for p in out.iterdir()},inputs=watch.identities,
        engine=engine,git_head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=Path(__file__).resolve().parents[2],text=True).strip(),
        implementation_sha256=digest(__file__),timing=timing | dict(total_seconds=time.perf_counter()-started,peak_bytes=memory_bytes(peak=True)))
    write(out/"manifest.json",report)
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ("root","configuration","output"):
        parser.add_argument("--"+arg,required=True,type=Path)
    report=run(**vars(parser.parse_args()))
    print(json.dumps(report["cohorts"]["all"]["flags"]))


if __name__=="__main__":
    main()
