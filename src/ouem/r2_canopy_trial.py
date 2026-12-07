"""Bounded diagnostic of the R1 HDF5 → VoxCityGML canopy connection (#257)."""

import argparse
import copy
from importlib import metadata
import json
from pathlib import Path
import platform
import sys
from time import perf_counter
from types import SimpleNamespace

from affine import Affine
import numpy as np
from pyproj import Transformer
import rasterio

from ouem.b1_conditions import B1
from ouem.b2_metrics import SETTINGS, distribution, observers
from ouem.height_envelope import sample_raster
from ouem.r1_base_city import sha, snapshot, source_tin, write
from ouem.r1_base_city_audit import frames
from ouem.runtime import memory_bytes

VOXCITY = "fa212656305328a9a657973bae26f352bfe813bc"
RELEASE = "dinov3_global_chm_v2_ml3"
CR = .60
UNKNOWN, ABSENT, PRESENT = 0, 1, 2
AIR, TREE, BUILDING, GROUND = 0, -2, -3, -1


def require(condition, message):
    if not condition:
        raise ValueError(message)


def identify(path, expected=None):
    digest = sha(path)
    if expected is not None:
        require(digest == expected, f"SHA-256 mismatch for {path}")
    return dict(path=str(path.resolve()), sha256=digest, bytes=path.stat().st_size)


def classify(sample, tin):
    hag_valid = ~(sample.missing | sample.outside) & np.isfinite(sample.values) & (sample.values >= 0)
    present = hag_valid & (sample.values > 0)
    horizontal = np.where(hag_valid, np.where(present, PRESENT, ABSENT), UNKNOWN).astype("uint8")
    absolute_valid = hag_valid & np.isfinite(tin)
    top = np.where(hag_valid, sample.values, np.nan)
    bottom = top * (1 - CR)
    return dict(horizontal=horizontal, hag_valid=hag_valid, absolute_valid=absolute_valid,
                hag_top=top, hag_bottom=bottom, tin=tin,
                tin_z_top=np.where(absolute_valid, tin + top, np.nan),
                tin_z_bottom=np.where(absolute_valid, tin + bottom, np.nan))


def ground_seat(base, dem, z0):
    """Return the edge index above the final ground, with the pinned DEM fallback."""
    surface = (base == GROUND) | (base > 0)
    has_surface = surface.any(axis=2)
    seat = base.shape[2] - surface[:, :, ::-1].argmax(axis=2)
    fallback = np.ceil(np.round(dem - z0, 9)).astype(int)
    return np.where(has_surface, seat, fallback), has_surface


def intervals(spatial, seat, z0):
    """Unclipped edge indices for the HAG trial and the absolute-TIN diagnostic."""
    present = spatial["horizontal"] == PRESENT
    edges = []
    for bound in ("bottom", "top"):
        hag = spatial[f"hag_{bound}"]
        absolute = spatial[f"tin_z_{bound}"]
        hag_edge = np.where(present, seat + np.rint(hag), 0).astype(int)
        tin_edge = np.where(present, np.rint(absolute - z0), 0).astype(int)
        edges.append((hag_edge, tin_edge))
    return edges[0][0], edges[1][0], edges[0][1], edges[1][1]


def interval_cells(lower, upper, nz):
    k = np.arange(nz)
    return (lower[:, :, None] <= k) & (k < upper[:, :, None])


def compare_placement(city, spatial, apply_canopy):
    """Apply only the HAG candidate through the public upstream API."""
    z0 = float(city.extras["voxel_min_z"])
    base = city.voxels.classes
    original_nz = base.shape[2]
    require(city.voxels.meta.meshsize == 1 and np.isfinite(z0), "R2 requires a finite 1 m grid")
    require(not (base == TREE).any(), "R1 base contains TREE")
    mask = city.extras["mesh_vegetation_mask"]
    require(mask.shape == base.shape[:2] and not mask.any(), "R1 mesh vegetation mask must be empty")
    dem = city.dem.elevation
    require(dem.shape == base.shape[:2] and np.isfinite(dem).all(), "R1 DEM is not supported")
    require(spatial["absolute_valid"].shape == base.shape[:2] and spatial["absolute_valid"].all(),
            "Unknown CHM or unsupported TIN centres block the canopy trial")
    seat, has_surface = ground_seat(base, dem, z0)
    lo, hi, tin_lo, tin_hi = intervals(spatial, seat, z0)
    present = spatial["horizontal"] == PRESENT
    require(min(lo.min(), tin_lo.min()) >= 0, "Crown interval below model origin")
    # Continuous upper endpoints can exceed the model even when rounded ends fit.
    hag_continuous_layers = seat + spatial["hag_top"]
    required_hag = max(int(hi.max()), int(np.ceil(hag_continuous_layers[present].max(initial=0))))
    required_tin = max(int(tin_hi.max()), int(np.ceil((spatial["tin_z_top"][present] - z0).max(initial=0))))
    shared_nz = max(original_nz, required_hag)
    no_canopy = copy.deepcopy(city)
    no_canopy.voxels.classes = np.pad(base, ((0, 0), (0, 0), (0, shared_nz-original_nz)))
    current = copy.deepcopy(no_canopy)
    apply_canopy(current, spatial["hag_top"], spatial["hag_bottom"])
    assert_pair(city, current, no_canopy)

    # Demand/overlap accounting only. The TIN hypothesis is never materialized as a city.
    audit_nz = max(shared_nz, required_tin)
    occupied = np.pad(base, ((0, 0), (0, 0), (0, audit_nz-original_nz)))
    hag_cells = interval_cells(lo, hi, audit_nz)
    tin_cells = interval_cells(tin_lo, tin_hi, audit_nz)
    hag_air = hag_cells & (occupied == AIR)
    tin_air = tin_cells & (occupied == AIR)
    placed = current.voxels.classes == TREE
    require(np.array_equal(placed, hag_air[:, :, :shared_nz]), "Upstream TREE differs from interval audit")
    building = (base == BUILDING).any(axis=2)
    changed = (hag_air ^ tin_air).any(axis=2)
    old_top = z0 + original_nz
    counts = dict(
        present=int(present.sum()), absent=int((spatial["horizontal"] == ABSENT).sum()),
        buildings=int(building.sum()), positive_in_building_columns=int((present & building).sum()),
        present_ground_fallback=int((present & ~has_surface).sum()),
        original_layers=original_nz, original_top_z_m=old_top, shared_layers=shared_nz,
        required_hag_layers=required_hag, diagnostic_tin_layers=required_tin,
        hag_top_above_original=int((present & (hag_continuous_layers > original_nz)).sum()),
        hag_voxels_past_original=int(hag_air[:, :, original_nz:].sum()),
        quantized_empty=int((present & (lo == hi)).sum()),
        hag_interval_voxels=int(hag_cells.sum()), hag_air_voxels=int(hag_air.sum()),
        hag_building_conflicts=int((hag_cells & (occupied == BUILDING)).sum()),
        tin_non_air_conflicts=int((tin_cells & (occupied != AIR)).sum()),
        tin_building_conflicts=int((tin_cells & (occupied == BUILDING)).sum()),
        tin_air_voxels=int(tin_air.sum()), tree_columns=int(placed.any(axis=2).sum()),
        positive_without_tree=int((present & ~placed.any(axis=2)).sum()),
        differing_air_voxels=int((hag_air ^ tin_air).sum()),
        impact_columns=int(changed.sum()), impact_open_columns=int((changed & ~building).sum()),
        hag_seat_minus_tin_m=distribution((z0 + seat - spatial["tin"])[present]),
        dem_minus_tin_m=distribution((dem - spatial["tin"])[present]),
        hag_top_edge_minus_tin_top_m=distribution((z0 + hi - spatial["tin_z_top"])[present]),
        hag_bottom_edge_minus_tin_bottom_m=distribution((z0 + lo - spatial["tin_z_bottom"])[present]),
    )
    arrays = dict(building=building, ground_surface=has_surface, ground_or_fallback_z=z0+seat,
                  dem=dem, hag_start=lo, hag_end=hi, tin_start=tin_lo, tin_end=tin_hi,
                  differing_tree_columns=changed, tree_columns=placed.any(axis=2))
    return current, no_canopy, counts, arrays, tin_air


def assert_pair(original, current, no_canopy):
    a, b, base = current.voxels.classes, no_canopy.voxels.classes, original.voxels.classes
    require(a.shape == b.shape and b.shape[:2] == base.shape[:2] and b.shape[2] >= base.shape[2],
            "Scenario dimensions differ from the base or each other")
    require(np.array_equal(b[:, :, :base.shape[2]], base) and not b[:, :, base.shape[2]:].any(),
            "No-Canopy changed base occupancy or its AIR extension")
    require(np.array_equal(np.where(a == TREE, AIR, a), b), "Non-TREE occupancy changed")
    require(not (b == TREE).any(), "No-Canopy contains TREE")
    states = [snapshot(scene) for scene in (original, current, no_canopy)]
    for key in ("metadata", "extras", "vegetation_mask"):
        require(states[0][key] == states[1][key] == states[2][key], f"Scenario mismatch in {key}")
    for key in ("ground", "land_cover", "id", "height", "intervals"):
        require(len({s["grids"][key]["sha256"] for s in states}) == 1, f"Scenario mismatch in {key}")


def observer_diagnostic(current, no_canopy, tin_air, lon, lat, z0):
    """Independent reconstruction of the identical fixed B1 and generic B2 scan."""
    index, valid, origin = observers(current.voxels.classes)
    base_index, base_valid, _ = observers(no_canopy.voxels.classes)
    require(np.array_equal(valid, base_valid) and np.array_equal(index, base_index),
            "Scenario observer XYZ or valid mask differs")
    require(valid.any(), "No valid observation points")
    r, c = np.where(valid)
    tin_origin = tin_air[r, c, index[valid]]
    height = np.where(valid, z0 + index + .5, np.nan)
    qa = dict(valid=int(valid.sum()), excluded=int((~valid).sum()),
              air_origin=int((origin[valid] == AIR).sum()), tree_origin=int((origin[valid] == TREE).sum()),
              tin_hypothesis_tree_origin=int(tin_origin.sum()),
              changed_origin_class=int(((origin[valid] == TREE) != tin_origin).sum()),
              z_m=distribution(height), shared_origin_rule="fixed CPU B1 and generic CPU B2; first transition from below")
    return qa, dict(observer_index=index, observer_valid=valid, observer_class=origin,
                    observer_lon=np.where(valid, lon, np.nan), observer_lat=np.where(valid, lat, np.nan),
                    observer_z=height)


def boundary_diagnostic(city, arrays, spatial):
    """Straight-line face exits in an empty box, before any in-model occlusion."""
    from voxcity.utils.orientation import direction_to_axis_vector

    shape = city.voxels.classes.shape
    z0 = city.extras["voxel_min_z"]
    rotation = city.extras["rotation_angle"]
    valid = arrays["observer_valid"]
    r, c = np.where(valid)
    origins = np.column_stack((r+.5, c+.5, arrays["observer_z"][valid]-z0))
    # Keep the central half of each axis as a candidate reporting window.
    roi = np.zeros(shape[:2], dtype=bool)
    nr, nc = shape[:2]
    roi[nr//4:nr-nr//4, nc//4:nc-nc//4] = True

    def exit_times(direction):
        distance = np.where(direction > 0, np.asarray(shape) - origins, origins)
        t = np.divide(distance, np.abs(direction), out=np.full_like(origins, np.inf),
                      where=np.abs(direction) > 1e-12)
        return t[:, :2].min(axis=1), t[:, 2]

    sun = direction_to_axis_vector(B1["azimuth_degrees_ori"], B1["elevation_degrees"], rotation)
    horizontal, vertical = exit_times(sun)
    # The known occupied top is an edge, not the height of the highest observer.
    occupied_layers = (city.voxels.classes != AIR).any(axis=(0, 1))
    occupied_top = int(np.flatnonzero(occupied_layers).max(initial=-1)) + 1
    positive = spatial["horizontal"] == PRESENT
    hag_top = arrays["ground_or_fallback_z"][positive] + spatial["hag_top"][positive]
    known_top = max(occupied_top, (hag_top-z0).max(initial=0),
                    (spatial["tin_z_top"][positive]-z0).max(initial=0))
    b1_below_known = horizontal < (known_top-origins[:, 2])/sun[2]
    b1_box = horizontal < vertical
    settings = SETTINGS
    az = np.linspace(0., 360., settings["N_azimuth"], endpoint=False)
    el = np.linspace(settings["elevation_min_degrees"], settings["elevation_max_degrees"],
                     settings["N_elevation"])
    directions = direction_to_axis_vector(az[None, :], el[:, None]).reshape(-1, 3)
    side = np.zeros(len(origins), dtype=np.uint16)
    near = np.zeros_like(side)
    near_count = 0
    for direction in directions:
        horizontal, vertical = exit_times(direction)
        side += horizontal < vertical
        if abs(direction[2]) <= np.sin(np.deg2rad(2)):
            near += horizontal < vertical
            near_count += 1

    def totals(mask):
        return dict(observers=int(mask.sum()), b1_side_before_box_top=int(b1_box[mask].sum()),
                    b1_side_below_known_top=int(b1_below_known[mask].sum()),
                    b2_side_rays=int(side[mask].sum()), b2_rays=int(len(directions)*mask.sum()),
                    b2_near_horizontal_side_rays=int(near[mask].sum()),
                    b2_near_horizontal_rays=int(near_count*mask.sum()))

    side_map = np.full(valid.shape, np.nan)
    side_map[valid] = side / len(directions)
    supported_b1 = np.zeros_like(valid)
    supported_b1[valid] = ~b1_below_known
    return dict(known_top_z_m=float(z0+known_top), rotation_deg=rotation,
                b1_grid_axis_direction=sun.tolist(), all=totals(np.ones(len(r), dtype=bool)),
                central_half=totals(roi[valid])), dict(roi=roi, b2_box_side_fraction=side_map,
                                                      b1_clears_known_top=supported_b1)


def plot_section(path, city, spatial, arrays, boundary):
    import matplotlib.pyplot as plt
    from matplotlib.colors import BoundaryNorm, ListedColormap

    row = int(arrays["differing_tree_columns"].sum(axis=1).argmax())
    a = city.voxels.classes
    z0 = city.extras["voxel_min_z"]
    fig, panels = plt.subplots(1, 3, figsize=(13, 4), layout="constrained")
    panels[0].imshow(spatial["hag_top"], origin="lower", cmap="YlGn")
    panels[0].contour(arrays["building"], levels=[.5], colors="#555555", linewidths=.5)
    panels[0].contour(boundary["roi"], levels=[.5], colors="#385fc4", linewidths=1)
    panels[0].axhline(row, color="#97134d", linewidth=1)
    panels[0].set_title("CHMv2 HAG and building outlines")
    panels[1].imshow(arrays["differing_tree_columns"], origin="lower", cmap="Purples", vmin=0, vmax=1)
    panels[1].axhline(row, color="#97134d", linewidth=1)
    panels[1].set_title("Columns with different AIR-eligible TREE")
    extent = (-.5, a.shape[1]-.5, z0, z0+a.shape[2])
    classes = np.where(a[row] == TREE, 3, np.where(a[row] == BUILDING, 2, a[row] != AIR))
    colours = ListedColormap(["white", "#ac876a", "#6b737a", "#299552"])
    panels[2].imshow(classes.T, origin="lower", extent=extent, aspect="auto", cmap=colours,
                     norm=BoundaryNorm(np.arange(5)-.5, 4), interpolation="nearest")
    columns = np.arange(a.shape[1])
    present = spatial["horizontal"][row] == PRESENT
    panels[2].plot(columns, spatial["tin"][row], color="#463c30", label="Source TIN")
    panels[2].scatter(columns[present], spatial["tin_z_top"][row, present], s=7, c="#e48d13", label="TIN crown top")
    panels[2].scatter(columns[present], spatial["tin_z_bottom"][row, present], s=7, c="#a33672", label="TIN crown base")
    panels[2].set(xlabel="Column", ylabel="Z (m)", title=f"HAG trial and TIN endpoints, row {row}")
    panels[2].legend(loc="lower left", fontsize=7)
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return row


def write_gis(path, values, easting, northing, *, quantity):
    """Index-preserving display affine fitted in EPSG:6677, with northern rows first."""
    data = values[::-1].astype("uint8") if values.dtype == bool else values[::-1]
    row, col = np.indices(data.shape, dtype=float)
    xy = np.stack((easting[::-1], northing[::-1]), axis=-1)
    design = np.stack((col + .5, row + .5, np.ones(col.shape)), axis=-1)
    fit, *_ = np.linalg.lstsq(design.reshape(-1, 3), xy.reshape(-1, 2), rcond=None)
    error = float(np.linalg.norm(design @ fit - xy, axis=-1).max())
    affine = Affine(*fit[:, 0], *fit[:, 1])
    nodata = np.nan if data.dtype.kind == "f" else None
    with rasterio.open(path, "w", driver="GTiff", count=1, crs=6677, transform=affine,
                       width=data.shape[1], height=data.shape[0], dtype=data.dtype,
                       nodata=nodata, compress="deflate") as ds:
        ds.write(data, 1)
        ds.update_tags(quantity=quantity, coordinates="Fitted display affine; original centers in diagnostics.npz")
    with rasterio.open(path) as ds:
        require(ds.crs.to_epsg() == 6677 and ds.transform == affine and ds.tags()["quantity"] == quantity,
                "GeoTIFF metadata readback mismatch")
        require(np.array_equal(ds.read(1), data, equal_nan=True)
                and np.array_equal(ds.read_masks(1) != 0, np.isfinite(data)), "GeoTIFF data or mask mismatch")
    return error


def source_sample(path, lon, lat):
    grid = SimpleNamespace(height=lon.shape[0], width=lon.shape[1], epsg=4326,
                           centres=lambda: (lon, lat))
    return sample_raster(path, grid)


def verify_footprint(path, transform, local):
    """Check a source-pixel window enclosing the model footprint with one extra pixel."""
    x, y = local
    corners_x = np.array([x.min()-.5, x.min()-.5, x.max()+.5, x.max()+.5])
    corners_y = np.array([y.min()-.5, y.max()+.5, y.min()-.5, y.max()+.5])
    with rasterio.open(path) as ds:
        lon, lat = transform.inverse(corners_x, corners_y)
        sx, sy = Transformer.from_crs(4326, ds.crs, always_xy=True).transform(lon, lat)
        col, row = ~ds.transform * (sx, sy)
        c0, r0 = np.floor([col.min(), row.min()]).astype(int) - 1
        c1, r1 = np.ceil([col.max(), row.max()]).astype(int) + 1
        require(0 <= c0 < c1 <= ds.width and 0 <= r0 < r1 <= ds.height,
                "Model footprint is not supported by this single source tile")
        data = ds.read(1, masked=True, window=rasterio.windows.Window(c0, r0, c1-c0, r1-r0))
        require(not np.ma.getmaskarray(data).any() and np.isfinite(data.data).all() and (data.data >= 0).all(),
                "CHM pixels with unknown support in the model footprint window")
    return dict(source_row_col_bounds=[int(r0), int(c0), int(r1), int(c1)], pixels=int(data.size))


def run(r1, acquisition, out):
    from voxcity.io import load_h5, save_h5
    from voxcitygml import reapply_canopy

    started = perf_counter()
    engine = metadata.distribution("voxcity")
    direct = json.loads(engine.read_text("direct_url.json"))
    require(engine.version == "1.7.0" and direct["vcs_info"]["commit_id"] == VOXCITY
            and metadata.version("voxcitygml") == "0.3.0", "Use the approved R1 engine environment")
    receipt = json.loads(acquisition.read_text(encoding="utf-8"))
    require(receipt["status"] == "COMPLETED" and receipt["source"]["provider_release"] == RELEASE
            and len(receipt["tiles"]) == 1, "Expected a completed, single-tile CHMv2 acquisition record")
    model = r1 / "model.h5"
    manifest = r1 / "manifest.json"
    base_record = json.loads(manifest.read_text(encoding="utf-8"))
    tin_members = [key for key in base_record["staged"] if key.startswith("udx/dem/")]
    (tin_member,) = tin_members
    tin_file = r1.parent / "dataset" / tin_member
    tile = Path(receipt["tiles"][0]["path"])
    inputs = dict(base=identify(model, base_record["outputs"]["model.h5"]),
                  r1_manifest=identify(manifest), tin=identify(tin_file, base_record["staged"][tin_member]),
                  receipt=identify(acquisition), chm_tile=identify(tile, receipt["tiles"][0]["sha256"]),
                  historical_crop=identify(Path(receipt["output"]["path"]), receipt["output"]["sha256"]))
    city = load_h5(str(model))
    _, (lon, lat), frame, local = frames(city)
    sample = source_sample(tile, lon, lat)
    footprint = verify_footprint(tile, frame, local)
    crop = source_sample(Path(receipt["output"]["path"]), lon, lat)
    tin, conflicts = source_tin(tin_file, lon, lat)
    require(conflicts <= 1e-6, f"Ambiguous original TIN heights ({conflicts} m spread)")
    spatial = classify(sample, tin)
    out.mkdir(parents=True, exist_ok=False)
    write(out / "input_report.json", dict(inputs=inputs, source=receipt["source"],
          source_raster=sample.metadata, crop_centres_outside=int(crop.outside.sum()),
          horizontal_codes=dict(unknown=UNKNOWN, absent=ABSENT, present=PRESENT),
          horizontal_counts={str(i): int((spatial["horizontal"] == i).sum()) for i in range(3)},
          absolute_invalid=int((~spatial["absolute_valid"]).sum()), tin_max_overlap_spread_m=conflicts,
          footprint_window=footprint))
    require(not spatial["absolute_valid"].all() or
            ((spatial["horizontal"] == PRESENT).any() and (spatial["horizontal"] == ABSENT).any()),
            "Scene requires H>0 and H=0")
    current, no_canopy, stats, arrays, tin_air = compare_placement(city, spatial, reapply_canopy)
    z0 = float(city.extras["voxel_min_z"])
    observer_qa, observer_arrays = observer_diagnostic(current, no_canopy, tin_air, lon, lat, z0)
    boundary_qa, boundary_arrays = boundary_diagnostic(current, arrays | observer_arrays, spatial)
    easting, northing = Transformer.from_crs(4326, 6677, always_xy=True).transform(lon, lat)
    np.savez_compressed(out / "diagnostics.npz", lon=lon, lat=lat, easting=easting, northing=northing,
                        **spatial, **arrays, **observer_arrays, **boundary_arrays)
    fields = dict(chm_presence=spatial["horizontal"], chm_hag=spatial["hag_top"],
                  hag_seat_minus_tin=arrays["ground_or_fallback_z"]-tin,
                  buildings=arrays["building"], tree=arrays["tree_columns"],
                  changed_tree_columns=arrays["differing_tree_columns"],
                  observer_valid=observer_arrays["observer_valid"], **boundary_arrays)
    error = {key: write_gis(out / f"{key}.tif", value, easting, northing, quantity=key)
             for key, value in fields.items()}
    section_row = plot_section(out / "section.png", current, spatial, arrays, boundary_arrays)
    for name, scene in (("current", current), ("no_canopy", no_canopy)):
        save_h5(out / f"{name}.h5", scene)
        require(snapshot(load_h5(out / f"{name}.h5")) == snapshot(scene), f"{name} HDF5 readback mismatch")
    for value in inputs.values():
        require(sha(value["path"]) == value["sha256"], "Input bytes changed during the trial")
    outputs = {path.name: identify(path) for path in sorted(out.iterdir())}
    write(out / "report.json", dict(stage="HAG placement trial; B1/B2 require review of this evidence",
          platform=platform.platform(), host=platform.node(), python=sys.version,
          versions={name: metadata.version(name) for name in ("voxcity", "voxcitygml", "numba", "numpy", "rasterio", "pyproj")},
          reapply_sha256=sha(reapply_canopy.__code__.co_filename), voxcity_commit=VOXCITY,
          implementation_sha256=sha(__file__), z0=z0, cr=CR, placement=stats, observers=observer_qa,
          geometric_exits=boundary_qa, section_row=section_row,
          display_affine_max_error_m=error, outputs=outputs, wall_seconds=perf_counter()-started,
          peak_working_set_bytes=memory_bytes(peak=True)))


def read_back(model, trial, out):
    from voxcity.io import load_h5

    original, current, no_canopy = (load_h5(path) for path in
                                    (model, trial / "current.h5", trial / "no_canopy.h5"))
    report = json.loads((trial / "report.json").read_text(encoding="utf-8"))
    for identity in report["outputs"].values():
        identify(trial / Path(identity["path"]).name, identity["sha256"])
    assert_pair(original, current, no_canopy)
    with np.load(trial / "diagnostics.npz") as arrays:
        for scene in (current, no_canopy):
            _, (lon, lat), _, _ = frames(scene)
            require(np.array_equal(lon, arrays["lon"]) and np.array_equal(lat, arrays["lat"]),
                    "Actual XY centers differ after HDF5 readback")
            index, valid, _ = observers(scene.voxels.classes)
            require(np.array_equal(valid, arrays["observer_valid"])
                    and np.array_equal(index, arrays["observer_index"]), "Observer index readback differs")
    write(out, dict(current=snapshot(current), no_canopy=snapshot(no_canopy), base=identify(model)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, args in (("trial", ("r1", "acquisition", "out")), ("read", ("model", "trial", "out"))):
        command = commands.add_parser(name)
        for arg in args:
            command.add_argument(arg, type=Path)
    args = vars(parser.parse_args())
    command = args.pop("command")
    (run if command == "trial" else read_back)(**args)


if __name__ == "__main__":
    main()
