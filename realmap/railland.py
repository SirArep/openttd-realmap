"""Ground kept free for the player's stations in big cities: `stations:` in region.yaml.

A plot is a level yard for the platforms and the switches, and a strip out of the city that follows the land.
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
    """Shape the plots. Returns (heights, Land). towns: the centre of each, from which specs count."""
    h, empty = heights.astype(int), lambda: np.zeros(heights.shape, bool)
    out = Land(empty(), {"x": empty(), "y": empty()})
    fixed = empty()  # corners of the strips over rivers, which a way out has to meet
    for name, s in (crossings or {}).items():
        fixed |= _cross(name, _on_map(s, towns[s["town"]]), h, water, out)
    over_rivers, out.streets = out.streets, []
    ways = []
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
        way = along[PLATFORMS + THROAT:]
        yard[tiles(along[0], along[PLATFORMS + THROAT - 1], first, last)] = True
        strip[tiles(way[0], way[-1], middle, middle + LINE - 1)] = True
        head = s["from"] - step
        street(head, first - 1, head, last + 1)
        plot |= yard
        plot[tiles(head, head, first - 1, last + 1)] = True
        for c in s["beside"]:
            end = along[PLATFORMS + THROAT - 1]
            plot[tiles(head, end, c, c)] = True
            street(min(head, end), c, max(head, end), c)
        corners = _corners(plot)
        level = h[corners].min()
        h[corners] = level
        for a in (*s["streets"], *s["tunnel"]):
            if a not in way:
                raise ValueError(f"{name}: the street or tunnel at {a} is not on the way out")
        if s["tunnel"]:
            a, b = sorted(s["tunnel"])
            if b - a > 1:
                strip[tiles(a + 1, b - 1, middle, middle + LINE - 1)] = False  # nothing to keep free on top of it
        plot |= strip
        for a in s["streets"]:
            strip[tiles(a, a, middle, middle + LINE - 1)] = False
            plot[tiles(a, a, middle - 2, middle + LINE + 1)] = True
            street(a, middle - 2, a, middle + LINE + 1)
        if (plot & water).any() or (out.all & plot).any():
            raise ValueError(f"{name}: water or another station is in the way")
        out.plain |= yard
        out.line[s["along"]] |= strip
        ways.append((name, _Way(s["along"] == "x", way, middle, s["streets"], s["tunnel"]), level))
    out.streets += over_rivers  # built last, when there are more streets to join
    ground = h.copy()
    for name, way, level in ways:
        way.lay(name, h, ground, fixed, level)
    shaped = terrain.limit_slopes(h)
    for name, way, _ in ways:
        way.check(name, shaped)
    if (shaped != heights)[water].any():
        raise ValueError("levelling the stations would move a river")
    return shaped, out


def _corners(tiles):
    out = tiles.copy()
    for i, j in ((1, 0), (0, 1), (1, 1)):
        out |= np.roll(tiles, (i, j), (0, 1))
    return out


class _Way:
    """The way out of a station: its height follows the land, gently enough for trains."""

    def __init__(self, along_x: bool, way: range, middle: int, streets, tunnel):
        up = way.step > 0
        self.along_x, self.middle = along_x, middle
        self.rows = [way[0] + (not up), *(t + up for t in way)]  # rows of corners; tile k lies between k and k + 1
        self.streets = [way.index(a) for a in streets]
        self.tunnel = sorted(way.index(a) for a in tunnel)

    def corners(self, h, k: int, wide=0):
        """A view of the corners in one row, wide: that many tiles more on both sides."""
        at = np.s_[self.middle - wide:self.middle + LINE + 1 + wide]
        return h[self.rows[k], at] if self.along_x else h[at, self.rows[k]]

    def lay(self, name: str, h, ground, fixed, level: int) -> None:
        """Write the heights into h. The slopes beside the way may pull it down, so it is laid until it stays."""
        most = np.full(len(self.rows), 255)
        while True:
            trial, levels = h.copy(), self.profile(ground, fixed, level, most)
            if levels is None:
                raise ValueError(f"{name}: the yard, streets, tunnel and bridges are too close to each other for the climb between them")
            for k, z in enumerate(levels):
                if not self.inside(k):
                    self.corners(trial, k)[:] = z
            for k in self.streets:
                self.corners(trial, k, 2)[:] = self.corners(trial, k + 1, 2)[:] = levels[k]
            shaped = terrain.limit_slopes(trial)
            got = np.array([z if self.inside(k) else self.corners(shaped, k).min() for k, z in enumerate(levels)])
            if (got >= levels).all():
                h[:] = trial
                return
            most = np.where(got < levels, got, most)

    def inside(self, k: int) -> bool:
        return bool(self.tunnel) and self.tunnel[0] < k <= self.tunnel[1]

    def profile(self, ground, fixed, level: int, most) -> np.ndarray | None:
        """Heights nearest to the ground: at most one level a tile, never two slopes in a row, level where it must be. None if there are none."""
        n, top = len(self.rows), int(max(self.corners(ground, k).max() for k in range(len(self.rows)))) + 2
        cost = np.array([[0 if self.inside(k) else np.abs(self.corners(ground, k) - z).sum() for z in range(top)] for k in range(n)], float)
        for k in range(n):
            pinned = self.corners(fixed, k, 1)
            if pinned.any():
                cost[k, np.arange(top) != self.corners(ground, k, 1)[pinned].min()] = np.inf
            cost[k, most[k] + 1:] = np.inf
        cost[0] = np.where(np.arange(top) == level, 0, np.inf)
        flat = {0, *self.streets, *(range(self.tunnel[0], self.tunnel[1] + 1) if self.tunnel else ())}
        best, back = np.full((n, top, 2), np.inf), np.zeros((n, top, 2, 2), int)  # [row, height, did it get there by a slope?]
        best[0, :, 0] = cost[0]
        for k in range(1, n):
            for z in range(top):
                for slope in (0, 1):
                    for z0, s0 in [(z, 0), (z, 1)] if not slope else [(z - 1, 0), (z + 1, 0)] if k - 1 not in flat else []:
                        if 0 <= z0 < top and best[k - 1, z0, s0] + cost[k, z] + 0.5 * slope < best[k, z, slope]:
                            best[k, z, slope], back[k, z, slope] = best[k - 1, z0, s0] + cost[k, z] + 0.5 * slope, (z0, s0)
        z, s = np.unravel_index(np.argmin(best[-1]), best[-1].shape)
        if not np.isfinite(best[-1, z, s]):
            return None
        out = [z]
        for k in range(n - 1, 0, -1):
            z, s = back[k, z, s]
            out.append(z)
        return np.array(out[::-1])

    def check(self, name: str, h) -> None:
        """Did later plots leave the way as it was, and can a tunnel start and end where it should?"""
        for k in range(len(self.rows)):
            if not self.inside(k) and np.ptp(self.corners(h, k)):
                raise ValueError(f"{name}: the way out is not level across at {self.rows[k]}")
        if self.tunnel:
            a, b = self.tunnel
            z = int(self.corners(h, a)[0])
            over = [self.corners(h, k) for k in range(a + 1, b + 1)]
            if not over or (self.corners(h, b + 1) != z).any() or min(o.min() for o in over) <= z or (over[0] != z + 1).any() or (over[-1] != z + 1).any():
                raise ValueError(f"{name}: no tunnel fits from {self.rows[a]} to {self.rows[b + 1]}; it needs a hill with even slopes")


def _cross(name: str, s: dict, h, water, out: Land):
    """A strip over a river, for the player's own railway bridge: level with the water on both banks.

    With up: 1 it is a level higher, and slopes down to the banks. Returns the corners that it set.
    """
    (a, b), (c, d) = sorted((s["from"], s["to"])), s["tracks"]
    strip, streets = np.zeros(h.shape, bool), np.zeros(h.shape, bool)
    strip[np.s_[a:b + 1, c:d + 1] if s["along"] == "x" else np.s_[c:d + 1, a:b + 1]] = True
    if not (strip & water).any():
        raise ValueError(f"{name}: there is no river to cross")
    if (strip & out.all).any():
        raise ValueError(f"{name}: another crossing is in the way")
    for v in s["streets"]:
        ends = [v, c - 1, v, d + 1] if s["along"] == "x" else [c - 1, v, d + 1, v]
        out.streets.append(ends)
        streets[ends[0]:ends[2] + 1, ends[1]:ends[3] + 1] = True
    corners = _corners((strip | streets) & ~water)
    level = h[strip & water].min()
    wet = _corners(water)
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
    return corners


def _on_map(s: dict, centre) -> dict:
    """From tiles counted from the town's centre to tiles of the map."""
    along, across = centre if s["along"] == "x" else centre[::-1]
    return {"along": s["along"], "from": s["from"] + along, "to": s["to"] + along, "tracks": [v + across for v in s["tracks"]], "up": s.get("up", 0),
            "streets": [v + along for v in s.get("streets", ())], "beside": [v + across for v in s.get("beside", ())], "tunnel": [v + along for v in s.get("tunnel", ())]}
