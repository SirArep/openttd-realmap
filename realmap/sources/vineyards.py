"""Vineyards in named wine regions, and other planted land such as olive groves, from OpenStreetMap."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import requests
from rasterio.features import rasterize
from rasterio.transform import Affine
from pyproj import Transformer

from ..region import Region
from .download import CACHE, HEADERS
from .waterways import URL

ATTRIBUTION = "Vineyards and other planted land: (c) OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)."
FINE = 5  # samples per tile side


def load(region: Region, areas: dict, tags=None) -> np.ndarray:
    """Share of each tile (0-1) that is vineyard, [x, y]. areas: {name: [longitude, latitude, km around it]}.

    tags: other land to look for, by its tags in OpenStreetMap: {landuse: orchard, trees: olive_trees}, or a list of such sets.
    """
    if not areas:
        return np.zeros((region.rows, region.cols), np.float32)
    kinds = ["".join(f'["{k}"="{v}"]' for k, v in t.items()) for t in (tags if isinstance(tags, list) else [tags or {"landuse": "vineyard"}])]
    around = "".join(f"way{kind}(around:{km * 1000:.0f},{lat},{lon});" for lon, lat, km in areas.values() for kind in kinds)
    query = f"[out:json][timeout:55];({around});out geom;"
    path = CACHE / f"osm/{region.key}-vineyards-{hashlib.sha1(query.encode()).hexdigest()[:10]}.json"
    if not path.exists():
        r = requests.post(URL, data={"data": query}, headers=HEADERS, timeout=58)
        r.raise_for_status()
        if "remark" in r.json():
            raise RuntimeError(f"OpenStreetMap query failed: {r.json()['remark']}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([[[p["lon"], p["lat"]] for p in w["geometry"]] for w in r.json()["elements"]]), encoding="utf-8")
    to_map = Transformer.from_crs(4326, region.crs, always_xy=True)
    shapes = []
    for line in json.loads(path.read_text(encoding="utf-8")):
        if len(line) >= 4:
            shapes.append({"type": "Polygon", "coordinates": [list(zip(*to_map.transform(*zip(*line))))]})
    grid = region.transform @ Affine.scale(1 / FINE)
    fine = rasterize(shapes, (region.rows * FINE, region.cols * FINE), transform=grid, dtype="uint8")
    return fine.reshape(region.rows, FINE, region.cols, FINE).mean((1, 3), dtype=np.float32)
