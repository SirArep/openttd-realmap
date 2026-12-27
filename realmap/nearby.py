"""Where a real place belongs on the map, seen from the town next to it.

Towns are moved a little to find room, and drawn at another size than they have. A tower on the hill
west of a city would then end up inside it. So places near a town keep their direction from its
centre, and lie inside or outside of it as in reality; further away, true positions take over.
"""
from __future__ import annotations

import numpy as np

from .banks import NEAR

SPREAD = 0.17  # radius of a town in the game, in tiles, per square root of its people
DETOUR = 8     # tiles that being on the right bank of a small river is worth
FADE = 16      # tiles beyond the edge of a town over which true positions take over


class Nearby:
    def __init__(self, towns: list[dict], built, real: dict, drawn: dict, wide=(), water=None):
        """real, drawn: the courses of the rivers; wide: names of those that nothing may cross; water: tiles."""
        self.dry = None if water is None else ~water
        self.built, self.real, self.drawn, self.wide = built > 0.35, real, drawn, wide
        self.centre = np.array([t["real"] for t in towns], float)
        # A city with a designed riverfront has its real centre at the water, between its two halves.
        self.at = np.array([np.mean([t["tile"], t["front"]["other"]], 0) if t.get("front") else t["tile"] for t in towns], float) + 0.5
        self.size = SPREAD * np.sqrt([t["population"] for t in towns])

    def _edge(self, c, u) -> float:
        """How far the real town reaches from its centre in this direction."""
        last = 0
        for s in range(1, 26):
            x, y = (c + u * s).astype(int)
            if s - last > 3 or not (0 <= x < self.built.shape[0] and 0 <= y < self.built.shape[1]):
                break
            if self.built[x, y]:
                last = s
        return max(last, 3)

    def place(self, p) -> np.ndarray:
        """Real position to position on the map, both in tiles."""
        p = np.asarray(p, float)
        away = np.hypot(*(self.centre - p).T)
        i = int((away - self.size).argmin())
        d, c = away[i], self.centre[i]
        u = (p - c) / max(d, 1e-9)
        edge = self._edge(c, u)
        far = max(edge, self.size[i]) + FADE
        if d >= far:
            return p
        if d <= edge:
            return self.at[i] + u * d * self.size[i] / edge
        inner, outer = self.at[i] + u * self.size[i], c + u * far
        return inner + (outer - inner) * (d - edge) / (far - edge)

    def detour(self, p, q) -> np.ndarray:
        """What it costs, in tiles, that the map positions q (.., 2) are on another bank than the real place p."""
        p, q = np.array([p], float), np.asarray(q, float)
        cost = np.zeros(q.shape[:-1])
        for name, course in self.real.items():
            if name in self.drawn and course.distance(p)[0] <= NEAR and course.passes(p[0]) and self.drawn[name].distance(p)[0] <= NEAR + 6:
                cost += np.where(self.drawn[name].side(q) == course.side(p)[0], 0, np.inf if name in self.wide else DETOUR)
        return cost

    def tile(self, p, reach=14) -> tuple[int, int]:
        """The tile for a real place, on dry land and moved to its own bank if need be."""
        x, y = np.floor(self.place(p)).astype(int)
        q = np.stack(np.mgrid[x - reach:x + reach + 1, y - reach:y + reach + 1], -1)
        d = np.hypot(*np.moveaxis(q - (x, y), -1, 0)) + self.detour(p, q + 0.5)
        if self.dry is not None:
            n, m = self.dry.shape
            inside = (q[..., 0] >= 0) & (q[..., 0] < n) & (q[..., 1] >= 0) & (q[..., 1] < m)
            d[~inside | ~self.dry[q[..., 0].clip(0, n - 1), q[..., 1].clip(0, m - 1)]] = np.inf
        i, j = np.unravel_index(d.argmin(), d.shape)
        return tuple(map(int, q[i, j])) if np.isfinite(d[i, j]) else (int(x), int(y))
