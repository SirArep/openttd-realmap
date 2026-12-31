"""Which waters of a finished map hang together for ships. A beach or a slope that closes a passage is hard to see on a picture."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import savegame as sg
from .dams import _flat

LARGE = 300     # tiles; smaller pieces of water are ponds and brooks
NEAR = 8        # tiles from a town's centre, or from a gap in a dike, in which to look for water
SHOWN = 6       # pieces in the report


def waters(tiles) -> np.ndarray:
    """A number for every tile where ships can sail, alike for all they can reach from there, and 0 elsewhere, as [x, y]."""
    t = {k: tiles[k].T for k in ("type", "m5", "height")}
    wet = sg.tile_types(t) == sg.TT_WATER
    lock = wet & (t["m5"] >> 4 & 3 == 2)  # the two bits above may be left of a tree
    return ndi.label(wet & _flat(t["height"].astype(int)) | lock)[0]


def _around(label, x, y) -> np.ndarray:
    return label[max(x - NEAR, 0):x + NEAR + 1, max(y - NEAR, 0):y + NEAR + 1]


def report(label, rivers: dict[str, np.ndarray], towns: dict[str, tuple[int, int]], gaps: dict[str, tuple[int, int]] | None = None) -> list[str]:
    """Lines for the build report: the large pieces of water with their rivers and towns, and gaps in dikes that are closed.

    rivers: the tiles (x, y) of each as it is drawn; towns and gaps: tiles.
    """
    size = np.bincount(label.ravel())
    size[0] = 0
    large = [int(k) for k in np.argsort(-size) if size[k] >= LARGE]
    out = []
    for k in large[:SHOWN]:
        on = [n for n, p in rivers.items() if len(p) and (label[tuple(np.asarray(p, int).T)] == k).mean() >= 0.5]
        by = [n for n, (x, y) in towns.items() if (_around(label, x, y) == k).any()]
        names = "; ".join(", ".join(v[:8]) + (f" and {len(v) - 8} more" if len(v) > 8 else "") for v in (on, by) if v)
        out.append(f"{size[k]} tiles of water in one piece: {names or 'no river or town'}")
    if len(large) > SHOWN:
        out.append(f"and {len(large) - SHOWN} smaller pieces")
    for name, (x, y) in (gaps or {}).items():
        sides = set(np.unique(_around(label, x, y)).tolist()) & set(large)
        if len(sides) != 1:
            out.append(f"{name} is closed: " + ("ships cannot get from one side to the other. Move the point by a tile or two" if sides else "there is no open water at it"))
    return out
