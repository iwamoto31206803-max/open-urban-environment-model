"""Diagnose the official crop without feeding it into the R3 analysis."""

import argparse
import json
from pathlib import Path
from unittest.mock import patch

import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.windows import Window
from voxcity.downloader.cog import fetch_cog_crop
from voxcity.io import load_h5

from ouem.r1_base_city import write
from ouem.r1_base_city_audit import frames
from ouem.r2_canopy_trial import identify, source_sample


def audit_crop(model, original, official):
    _, (lon, lat), _, _ = frames(load_h5(model))
    a, b = (source_sample(path, lon, lat) for path in (original, official))
    known = ~(a.missing | a.outside | b.missing | b.outside)
    delta = (b.values - a.values)[known]
    with rasterio.open(original) as src, rasterio.open(official) as crop:
        x, y = ~src.transform * (crop.transform.c, crop.transform.f)
        window = Window(round(x), round(y), crop.width, crop.height)
        return dict(source=identify(original), official=identify(official),
                    same_crs=src.crs == crop.crs, same_resolution=src.res == crop.res,
                    source_pixel_offset=[x, y], crop_transform=list(crop.transform)[:6],
                    crop_shape=list(crop.shape),
                    crop_values_equal=np.array_equal(src.read(1, window=window), crop.read(1)),
                    crop_masks_equal=np.array_equal(src.read_masks(1, window=window), crop.read_masks(1)),
                    source_mask_flags=str(src.mask_flag_enums), crop_mask_flags=str(crop.mask_flag_enums),
                    crop_tags=crop.tags(), crop_nodata=crop.nodata,
                    centres=int(lon.size), known_both=int(known.sum()), outside_official=int(b.outside.sum()),
                    differing_centres=int((delta != 0).sum()), max_absolute_height_difference_m=float(np.abs(delta).max()),
                    positive_to_zero=int(((a.values > 0) & (b.values == 0) & known).sum()),
                    zero_to_positive=int(((a.values == 0) & (b.values > 0) & known).sum()))


def audit_missing(out):
    bbox = [(0, 0), (0, 4), (8, 4), (8, 0)]
    left, right, unavailable = (out/f"{key}.tif" for key in ("left", "right", "unavailable"))
    for path, x in ((left, 0), (right, 4)):
        data = np.full((4, 4), 8, dtype="uint8")
        mask = np.full((4, 4), 255, dtype="uint8")
        if path == left:
            data[1, 1] = 0  # Valid absence.
            mask[1, 2] = 0  # Unknown, with a nonzero raw sample.
        with rasterio.open(path, "w", driver="GTiff", count=1, height=4, width=4, dtype="uint8",
                           crs=4326, transform=from_origin(x, 4, 1, 1)) as ds:
            ds.write(data, 1)
            ds.write_mask(mask)
    output = {}
    for name, sources in (("all", [left, right]), ("partial", [left, unavailable]),
                          ("none", [unavailable])):
        target = out/f"result_{name}.tif"
        result = fetch_cog_crop([str(p) for p in sources], bbox, str(target), pad_pixels=0)
        if result is None:
            output[name] = dict(returned_none=True, file_written=target.exists())
        else:
            with rasterio.open(result) as ds:
                values, masks = ds.read(1), ds.read_masks(1)
                output[name] = dict(valid_zero=int(((values == 0) & (masks > 0)).sum()),
                                    masked=int((masks == 0).sum()),
                                    missing_source_half_rows=values[:, 4:].tolist())
    return output


def audit_grid_defaults(out):
    from voxcity.downloader import aws_opendata
    from voxcity.generator.grids import _finish_canopy_grid, get_canopy_height_grid
    from voxcity.generator.pipeline import mask_canopy_under_buildings

    with patch.object(aws_opendata, "fetch_chmv2_canopy_height", return_value=None):
        fallback_top, _ = get_canopy_height_grid(
            None, 1., "High Resolution 1m Global Canopy Height Maps v2", str(out), gridvis=False)
    top, bottom = _finish_canopy_grid(np.array([[255., 8.]]), 1., gridvis=False)
    clipped, _ = mask_canopy_under_buildings(np.array([[8., 8.]]), None, np.array([[3., 0.]]))
    return dict(fallback_top=fallback_top.tolist(), sentinel_top=top.tolist(),
                default_bottom=bottom.tolist(), masked_building_top=clipped.tolist())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model", "original", "official", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.out.mkdir()
    write(args.out/"report.json", dict(real=audit_crop(args.model, args.original, args.official),
                                      synthetic=audit_missing(args.out),
                                      grid_defaults=audit_grid_defaults(args.out)))


if __name__ == "__main__":
    main()
