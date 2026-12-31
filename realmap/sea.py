"""Land below sea level: `sea:` in region.yaml.

Otherwise everything at 0 m or less is sea, which drowns a polder. Here the land cover says what is water, and only open
water that is joined to the sea becomes sea. All land stays at least one level above it, so the game never floods it.
Rasters are [x, y]. Heights are of a tile's first corner: a tile is sea only if all four of its corners are.
"""
from __future__ import annotations

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy import ndimage as ndi

LEAST = 200     # tiles; smaller pieces of low water at the edge of the map are river mouths
GAP = 2         # tiles of open water in a gap of a dike
ISLET = 12      # corners; smaller specks of land in the sea are left out
KEYS = {"dikes", "gaps", "channels", "bridges"}


def _corners(line, tiles: int, shape) -> np.ndarray:
    """All corners of a strip so many tiles wide along a line, given in tiles (col, row)."""
    out = rasterize([line], shape, transform=Affine.translation(-0.5, -0.5), all_touched=True).astype(bool)
    first = -(tiles // 2)
    return _grown(out, range(first, first + tiles + 1))


def _grown(mask, steps) -> np.ndarray:
    out = np.zeros_like(mask)
    full = np.pad(mask, len(steps) + 1)
    k = len(steps) + 1
    for i in steps:
        for j in steps:
            out |= np.roll(full, (i, j), (0, 1))[k:-k, k:-k]
    return out


def strips(spec: dict, kind: str) -> dict[str, tuple[int, list | None]]:
    """Dikes or channels: {name: (tiles wide, [[lon, lat], ...] or None if OpenStreetMap knows the name)}."""
    out = {}
    for name, v in (spec.get(kind) or {}).items():
        wide, along = (v.get("wide"), v.get("along")) if isinstance(v, dict) else (v, None)
        if not isinstance(wide, int) or not 1 <= wide <= 20:
            raise ValueError(f"sea: {kind}: {name} needs its width in tiles, 1 to 20")
        out[name] = wide, along
    return out


def shape(spec: dict, metres, cover: dict, lines: dict, gaps=()) -> tuple[np.ndarray, np.ndarray]:
    """Where the sea and where the dikes are: two masks of corners.

    lines: the course of every dike and channel in the settings, in tiles (col, row); gaps: tiles (x, y) where ships pass a dike.
    """
    if unknown := set(spec) - KEYS:
        raise ValueError(f"sea: knows {', '.join(sorted(KEYS))}, not {', '.join(sorted(unknown))}")
    land = sum(share for kind, share in cover.items() if kind != "water")
    dug, dikes = np.zeros(metres.shape, bool), np.zeros(metres.shape, bool)
    for name, (wide, _) in strips(spec, "channels").items():
        dug |= _corners(lines[name], wide, metres.shape)
    wet = (land < 0.5) & (metres <= 0) | dug
    label, n = ndi.label(wet)
    size = np.bincount(label.ravel(), minlength=n + 1)
    border = np.unique(np.concatenate([label[0], label[-1], label[:, 0], label[:, -1]]))
    sea = np.isin(label, [k for k in border if k and size[k] >= LEAST])
    sea = ndi.binary_dilation(sea, iterations=2, mask=sea | (land < 0.5))  # water that the satellite saw a little too high
    for name, (wide, _) in strips(spec, "dikes").items():
        dikes |= _corners(lines[name], wide, metres.shape)
    for x, y in gaps:
        r = GAP // 2 + 1  # one corner more on either side: the banks slope
        dikes[max(x - r, 0):x + r + 2, max(y - r, 0):y + r + 2] = False
        sea[max(x - r + 1, 0):x + r + 1, max(y - r + 1, 0):y + r + 1] = True
    sea &= ~dikes
    label, n = ndi.label(~sea)
    sea |= (np.bincount(label.ravel(), minlength=n + 1) < ISLET)[label]
    # A lone corner makes a pit and no water, so keep only those that belong to a whole tile.
    return ndi.binary_opening(sea, np.ones((2, 2))), dikes


def drowned(metres, cover: dict) -> float:
    """Share of the map that is land but would become sea without `sea:`."""
    land = sum(share for kind, share in cover.items() if kind != "water")
    return float(((metres <= 0) & (land >= 0.5)).mean())
