"""ESA WorldCover 2021 (10 m), read at reduced resolution straight from its public bucket."""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject

from ..region import Region
from .download import CACHE

ATTRIBUTION = ("Land cover: (c) ESA WorldCover project 2021 / Contains modified Copernicus Sentinel "
               "data (2021) processed by ESA WorldCover consortium, CC BY 4.0.")
URL = ("https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
       "ESA_WorldCover_10m_2021_v200_{}_Map.tif")
CLASSES = {"tree": (10,), "bare": (60, 70, 100), "crop": (40,), "built": (50,), "water": (80,), "marsh": (90,), "grass": (30,)}
REDUCE = 16  # 160 m pixels


def _tile(name: str):
    path = CACHE / f"worldcover/{name}_r{REDUCE}.tif"
    if not path.exists():
        try:
            with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_USERAGENT="openttd-realmap/0.1"):
                with rasterio.open("/vsicurl/" + URL.format(name)) as src:
                    a = src.read(1, out_shape=(src.height // REDUCE, src.width // REDUCE))
                    profile = dict(driver="GTiff", dtype="uint8", count=1, height=a.shape[0],
                                   width=a.shape[1], crs=src.crs, compress="deflate",
                                   transform=src.transform @ rasterio.Affine.scale(REDUCE))
        except rasterio.errors.RasterioIOError as e:
            if "404" in str(e):  # open sea has no file
                return None
            raise
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        with rasterio.open(tmp, "w", **profile) as dst:
            dst.write(a, 1)
        tmp.rename(path)
    with rasterio.open(path) as src:
        return src.read(1), src.transform, src.crs


def load(region: Region) -> dict[str, np.ndarray]:
    """Share of each map tile (0-1) covered by each class, [row, col]."""
    w, s, e, n = region.bounds()
    names = [f"{'N' if la >= 0 else 'S'}{abs(la):02d}{'E' if lo >= 0 else 'W'}{abs(lo):03d}"
             for la in range(math.floor(s / 3) * 3, math.ceil(n), 3)
             for lo in range(math.floor(w / 3) * 3, math.ceil(e), 3)]
    with ThreadPoolExecutor(8) as pool:
        tiles = [t for t in pool.map(_tile, names) if t]

    def share(codes):
        out = np.zeros((region.rows, region.cols), np.float32)
        for a, transform, crs in tiles:
            part = np.full_like(out, np.nan)
            reproject(np.isin(a, codes).astype(np.float32), part, src_transform=transform, src_crs=crs,
                      dst_transform=region.transform, dst_crs=region.crs, dst_nodata=np.nan,
                      resampling=Resampling.average)
            out = np.where(np.isnan(part), out, part)
        return out

    with ThreadPoolExecutor(6) as pool:
        return dict(zip(CLASSES, pool.map(share, CLASSES.values())))
