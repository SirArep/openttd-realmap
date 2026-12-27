"""Real main roads from Natural Earth: motorways and main roads, simplified for 1:10 million."""
from __future__ import annotations

import io
import zipfile

import numpy as np
import shapefile
from rasterio.features import rasterize
from shapely.geometry import LineString

from ..region import Region
from .download import fetch

ATTRIBUTION = "Main roads: Natural Earth, public domain (naturalearthdata.com)."
URL = "https://naciscdn.org/naturalearth/10m/cultural/ne_10m_roads.zip"


def load(region: Region) -> np.ndarray:
    """Real main roads on the map [x, y]: 2 motorway or similar, 1 other, 0 none."""
    z = zipfile.ZipFile(fetch(URL, "naturalearth/ne_10m_roads.zip"))
    part = {k: io.BytesIO(z.read(f"ne_10m_roads.{k}")) for k in ("shp", "dbf", "shx")}
    lines = []
    for r in shapefile.Reader(**part, encoding="utf-8", encodingErrors="replace").iterShapeRecords(bbox=region.bounds()):
        s, rank = r.shape, 2 if r.record["type"] == "Major Highway" else 1
        p, ends = np.array(s.points), [*s.parts, len(s.points)]
        for a, b in zip(ends, ends[1:]):
            x, y = region.to_tile(p[a:b, 0], p[a:b, 1])
            lines.append((LineString(np.column_stack((y, x))), rank))  # column, row
    if not lines:
        return np.zeros((region.rows, region.cols), np.uint8)
    return rasterize(sorted(lines, key=lambda v: v[1]), (region.rows, region.cols), all_touched=True, dtype="uint8")
