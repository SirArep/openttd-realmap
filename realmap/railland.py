"""Ground kept free for the player's stations in big cities: `stations:` in region.yaml.

A plot is a yard for the platforms, a throat for the switches and a strip out of the city, all level.
It is covered with "railway land" from the add-on file: towns cannot build on it, players can clear
it for nothing. Streets cross the strip in single gaps. Rasters are [x, y].
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy import ndimage as ndi

from . import terrain

PLATFORMS, THROAT, LINE = 7, 4, 2  # tiles: length of the platforms and the switches, width of the way out


SHORT = 6  # rows of corners; a piece between two arms of a river stays low if it is shorter


@dataclass
class Land:
    plain: np.ndarray  # yards
    line: dict[str, np.ndarray]  # the ways out, by direction: "x" or "y"
    streets: list = field(default_factory=list)  # [x, y, x2, y2]

    @property
    def all(self):
        return self.plain | self.line["x"] | self.line["y"]


def shape(specs: dict, heights, water, towns: dict[str, tuple[int, int]], crossings: dict | None = None):
    """Level the plots. Returns (heights, Land). towns: the centre of each, from which specs count."""
    h, empty = heights.astype(int), lambda: np.zeros(heights.shape, bool)
    out = Land(empty(), {"x": empty(), "y": empty()})
    for name, s in specs.items():
        s = _on_map(s, towns[s["town"]])
        first, last = s["tracks"]
        step = 1 if s["to"] > s["from"] else -1
        along = range(s["from"], s["to"] + step, step)
        middle = (first + last + 1 - LINE) // 2
        plot = empty()

        def tiles(a, b, c, d):  # a..b along the tracks, c..d across them
            (a, b), (c, d) = sorted((a, b)), sorted((c, d))
            return np.s_[a:b + 1, c:d + 1] if s["along"] == "x" else np.s_[c:d + 1, a:b + 1]

        def street(a, c, b, d):
            out.streets.append([a, c, b, d] if s["along"] == "x" else [c, a, d, b])

        yard, strip = empty(), empty()
        yard[tiles(along[0], along[PLATFORMS + THROAT - 1], first, last)] = True
        strip[tiles(along[PLATFORMS + THROAT], along[-1], middle, middle + LINE - 1)] = True
        plot |= yard | strip
        head = s["from"] - step
        street(head, first - 1, head, last + 1)
        plot[tiles(head, head, first - 1, last + 1)] = True
        for c in s.get("beside", ()):
            end = along[PLATFORMS + THROAT - 1]
            plot[tiles(head, end, c, c)] = True
            street(min(head, end), c, max(head, end), c)
        for a in s.get("streets", ()):
            if a not in along[PLATFORMS + THROAT:]:
                raise ValueError(f"{name}: the street at {a} does not cross the way out")
            strip[tiles(a, a, middle, middle + LINE - 1)] = False
            plot[tiles(a, a, middle - 2, middle + LINE + 1)] = True
            street(a, middle - 2, a, middle + LINE + 1)
        if (plot & water).any() or (out.all & plot).any():
            raise ValueError(f"{name}: water or another station is in the way")
        out.plain |= yard
        out.line[s["along"]] |= strip
        corners = plot.copy()
        for i, j in ((1, 0), (0, 1), (1, 1)):
            corners |= np.roll(plot, (i, j), (0, 1))
        h[corners] = h[corners].min()
        if s["up"]:  # the way out climbs on its first tile
            first = along[PLATFORMS + THROAT]
            n = np.arange(h.shape[0 if s["along"] == "x" else 1])
            beyond = n > first if step > 0 else n <= first
            h[corners & (beyond[:, None] if s["along"] == "x" else beyond[None, :])] += s["up"]
    for name, s in (crossings or {}).items():
        s = _on_map(s, towns[s["town"]])
        _cross(name, s, h, water, out)
    shaped = terrain.limit_slopes(h)
    if (shaped != heights)[water].any():
        raise ValueError("levelling the stations would move a river")
    return shaped, out


def _cross(name: str, s: dict, h, water, out: Land) -> None:
    """A strip over a river, for the player's own railway bridge: level with the water on both banks.

    With up: 1 it is a level higher, and slopes down to the banks.
    """
    (a, b), (c, d) = sorted((s["from"], s["to"])), s["tracks"]
    strip, streets = np.zeros(h.shape, bool), np.zeros(h.shape, bool)
    strip[np.s_[a:b + 1, c:d + 1] if s["along"] == "x" else np.s_[c:d + 1, a:b + 1]] = True
    if not (strip & water).any():
        raise ValueError(f"{name}: there is no river to cross")
    if (strip & out.all).any():
        raise ValueError(f"{name}: a station is in the way")
    for v in s["streets"]:
        ends = [v, c - 1, v, d + 1] if s["along"] == "x" else [c - 1, v, d + 1, v]
        out.streets.append(ends)
        streets[ends[0]:ends[2] + 1, ends[1]:ends[3] + 1] = True
    corners = (strip | streets) & ~water
    for i, j in ((1, 0), (0, 1), (1, 1)):
        corners |= np.roll((strip | streets) & ~water, (i, j), (0, 1))
    level = h[strip & water].min()
    wet = water.copy()
    for i, j in ((1, 0), (0, 1), (1, 1)):
        wet |= np.roll(water, (i, j), (0, 1))
    if s["along"] == "x":  # rows of corners across the strip, each all high or all low
        rows, low = corners.any(1), (corners & wet).any(1)
    else:
        rows, low = corners.any(0), (corners & wet).any(0)
    runs, n = ndi.label(rows & ~low)
    for k in range(1, n + 1):
        if (runs == k).sum() < SHORT:
            low |= runs == k
    high = np.where(low, level, level + s["up"])
    h[corners] = np.broadcast_to(high[:, None] if s["along"] == "x" else high[None, :], h.shape)[corners]
    out.line[s["along"]] |= strip & ~water & ~streets


def _on_map(s: dict, centre) -> dict:
    """From tiles counted from the town's centre to tiles of the map."""
    along, across = centre if s["along"] == "x" else centre[::-1]
    return {"along": s["along"], "from": s["from"] + along, "to": s["to"] + along, "tracks": [v + across for v in s["tracks"]], "up": s.get("up", 0),
            "streets": [v + along for v in s.get("streets", ())], "beside": [v + across for v in s.get("beside", ())]}
