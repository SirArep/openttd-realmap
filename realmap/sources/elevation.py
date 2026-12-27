"""Copernicus DEM GLO-90: 1x1 degree tiles in a public bucket. No tile = open sea."""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject

from ..region import Region
from .download import fetch

ATTRIBUTION = ("Elevation: Copernicus DEM GLO-90, produced using Copernicus WorldDEM-90 "
               "(c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018, provided "
               "under COPERNICUS by the European Union and ESA; all rights reserved.")
URL = "https://copernicus-dem-90m.s3.amazonaws.com/{0}/{0}.tif"


def _name(lat: int, lon: int) -> str:
    return (f"Copernicus_DSM_COG_30_{'N' if lat >= 0 else 'S'}{abs(lat):02d}_00_"
            f"{'E' if lon >= 0 else 'W'}{abs(lon):03d}_00_DEM")


def load(region: Region) -> np.ndarray:
    """Mean elevation in metres per map tile, [row, col], sea = 0."""
    w, s, e, n = region.bounds()
    names = [_name(la, lo) for la in range(math.floor(s), math.ceil(n))
             for lo in range(math.floor(w), math.ceil(e))]
    with ThreadPoolExecutor(8) as pool:
        paths = list(pool.map(lambda k: fetch(URL.format(k), f"dem90/{k}.tif"), names))
    out = np.zeros((region.rows, region.cols), np.float32)
    for p in filter(None, paths):
        part = np.full_like(out, np.nan)
        with rasterio.open(p) as src:
            reproject(rasterio.band(src, 1), part, dst_transform=region.transform,
                      dst_crs=region.crs, dst_nodata=np.nan, resampling=Resampling.average)
        out = np.where(np.isnan(part), out, part)
    return out
