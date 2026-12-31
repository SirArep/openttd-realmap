"""Fit rivers and lakes to OpenTTD's rules.

A river tile must be flat or slope straight along one axis. To guarantee that,
rivers run on a lattice of nodes two tiles apart. Each node owns the four
corners of its own tile, all at one level, and no two nodes share a corner. A
tile between two neighbouring nodes is then flat, or a straight incline if their
levels differ by one. Everything else follows from choosing one level per node.
"""
from __future__ import annotations

from collections import deque

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, box
from shapely.affinity import scale
from shapely.ops import linemerge

from .terrain import limit_slopes

FALL = 3  # levels that a wide river may fall on the map before doubts() speaks up
NEAR = ((1, 0), (-1, 0), (0, 1), (0, -1))


def lakes(water, named=None, marsh=None, smallest=12, reach=3) -> np.ndarray:
    """Tiles of lakes, from shares of open water, named lakes and marsh.

    Unnamed open water counts if at least about three tiles wide, so not the rivers.
    Lakes grow into marsh next to them: reeds hide much of a shallow lake from satellites.
    """
    wet = water >= 0.5
    core = ndi.binary_opening(wet, np.ones((3, 3)))
    out = ndi.binary_dilation(core, np.ones((3, 3)), iterations=2, mask=wet)
    if named is not None:
        out |= named >= 0.5
    out = _large(out, smallest)
    if marsh is not None:
        out = ndi.binary_dilation(out, iterations=reach, mask=out | (marsh + np.maximum(water, 0 if named is None else named) >= 0.5))
        out |= ndi.binary_closing(np.pad(out, 3), np.ones((3, 3)))[3:-3, 3:-3]
    out |= ~out & ~_large(~out, smallest)  # specks of land
    out[:3], out[-4:], out[:, :3], out[:, -4:] = False, False, False, False
    return out


def _large(mask, smallest):
    label, n = ndi.label(mask)
    keep = np.bincount(label.ravel(), minlength=n + 1) >= smallest
    keep[0] = False
    return keep[label]


def _blocks(a, how):
    r, c = a.shape
    return how(a.reshape(r // 2, 2, c // 2, 2), axis=(1, 3))


class Network:
    def __init__(self, region, metres, water):
        self.shape = region.rows // 2, region.cols // 2
        self.water = np.clip(_blocks(water, np.max) / 0.4, 0, 1)
        z = self.z = _blocks(metres, np.mean)
        above = z - ndi.minimum_filter(z, 9)  # height over the local valley floor
        self.cost = 1 + 2 * (1 - self.water) + np.clip(above / 25, 0, 4)
        self.river = np.zeros(self.shape, bool)
        self.taken = np.zeros(self.shape, bool)  # river nodes and their extra width
        self.links: dict = {}   # node -> set of neighbouring nodes along a river
        self.paths: list = []   # nodes of each routed part, in the direction of the line
        self.wide: list = []    # (extra node, node it copies)
        self.half: list = []    # the same for rivers two tiles wide: extra nodes that stay dry themselves
        self.frame = box(1.5, 1.5, self.shape[1] - 1.5, self.shape[0] - 1.5)

    def _inside(self, i, j):
        return 1 <= i < self.shape[0] - 1 and 1 <= j < self.shape[1] - 1

    def add(self, geometry, width=1, apart=3, broad=None) -> int:
        """Route one river, given in tiles (col, row). Returns the number of nodes added.

        apart: how strongly to avoid running next to rivers already there. High for the
        arms of a river, so that the island between them stays.
        broad: tile (x, y) from which the river is two tiles wide, down to its lower end.
        """
        line = scale(geometry, 0.5, 0.5, origin=(0, 0)).intersection(self.frame)
        parts = [g for g in getattr(line, "geoms", [line]) if isinstance(g, LineString)]
        merged = linemerge(parts) if len(parts) > 1 else line
        before = int(self.river.sum())
        for part in sorted(getattr(merged, "geoms", [merged]), key=lambda g: -g.length):
            if isinstance(part, LineString) and part.length >= 4:
                self._route(part, width, apart)
                if broad is not None:
                    self._broaden(self.paths[-1], broad)
        return int(self.river.sum()) - before

    def _snap(self, x, y):
        i = int(np.clip(y, 1, self.shape[0] - 2))
        j = int(np.clip(x, 1, self.shape[1] - 2))
        if min(i, j, self.shape[0] - 1 - i, self.shape[1] - 1 - j) <= 2:
            return i, j  # leaves the map here
        i0, j0 = max(i - 4, 1), max(j - 4, 1)
        win = np.s_[i0:min(i + 5, self.shape[0] - 1), j0:min(j + 5, self.shape[1] - 1)]
        ii, jj = np.mgrid[win]
        away = np.hypot(ii - i, jj - j)
        join = self.river[win] & (away <= 3)
        if join.any():  # the river already there
            k = np.where(join, away, np.inf)
        else:
            k = self.cost[win] + away * 0.7
        a, b = np.unravel_index(k.argmin(), k.shape)
        return int(ii[a, b]), int(jj[a, b])

    def _route(self, part, width, apart):
        x0, y0, x1, y1 = part.bounds
        i0, j0 = max(int(y0) - 7, 1), max(int(x0) - 7, 1)
        i1, j1 = min(int(y1) + 8, self.shape[0] - 1), min(int(x1) + 8, self.shape[1] - 1)
        win = np.s_[i0:i1, j0:j1]
        drawn = rasterize([part], (i1 - i0, j1 - j0), transform=Affine.translation(j0, i0),
                          all_touched=True).astype(bool)
        off = ndi.distance_transform_edt(~drawn)
        cost = self.cost[win] + 3 * off + apart * ndi.binary_dilation(self.taken, np.ones((3, 3)))[win]
        ok = off <= 6
        a, b = (self._snap(*p) for p in (part.coords[0], part.coords[-1]))
        for i, j in (a, b):
            ok[i - i0, j - j0] = True
        n = np.arange(cost.size).reshape(cost.shape)
        rows, cols, vals = [], [], []
        for s, t in ((np.s_[1:, :], np.s_[:-1, :]), (np.s_[:, 1:], np.s_[:, :-1])):
            m = ok[s] & ok[t]
            rows.append(n[s][m]), cols.append(n[t][m])
            vals.append((cost[s][m] + cost[t][m]) / 2)
        g = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                       (cost.size,) * 2).tocsr()
        start, k = n[a[0] - i0, a[1] - j0], n[b[0] - i0, b[1] - j0]
        dist, prev = dijkstra(g, directed=False, indices=start, return_predecessors=True)
        if not np.isfinite(dist[k]):
            return
        path = [k]
        while path[-1] != start:
            path.append(prev[path[-1]])
        nodes = [(int(k // cost.shape[1]) + i0, int(k % cost.shape[1]) + j0) for k in path]
        self.paths.append(nodes[::-1])
        for p, q in zip(nodes, nodes[1:]):
            self.links.setdefault(p, set()).add(q)
            self.links.setdefault(q, set()).add(p)
        for i, j in nodes:
            self.river[i, j] = True
            if width > 1:
                self.wide += [((i + di, j + dj), (i, j)) for di, dj in ((1, 0), (0, 1))
                              if self._inside(i + di, j + dj)]
        self.taken |= self.river
        for extra, _ in self.wide:
            self.taken[extra] = True

    def _broaden(self, path, start):
        """Two tiles wide from the node nearest to start (a tile) on to the lower end."""
        if self.z[path[0]] < self.z[path[-1]]:
            path = path[::-1]
        k = int(np.hypot(*(np.array(path) * 2 + 1 - start).T).argmin())
        for i, j in path[k:]:
            for p in ((i + 1, j), (i, j + 1), (i + 1, j + 1)):
                if self._inside(*p):
                    self.half.append((p, (i, j)))
                    self.taken[p] = True

    def stranded(self, lake) -> list[tuple[int, int]]:
        """One tile (x, y) of every river system that reaches neither the map edge nor a lake."""
        edge = np.ones(self.shape, bool)
        edge[4:-4, 4:-4] = False
        edge |= ndi.binary_dilation(_blocks(lake, np.max), iterations=2)
        label, n = ndi.label(self.taken)
        out = [np.argwhere(label == k)[0] * 2 for k in range(1, n + 1) if not edge[label == k].any()]
        return [tuple(map(int, p)) for p in out]

    def _downstream(self, metres):
        """(node, next node downstream) pairs, outlets first. An outlet is the lowest edge crossing."""
        z, seen, order = _blocks(metres, np.mean), set(), []
        for first in self.links:
            if first in seen:
                continue
            group, todo = {first}, [first]
            while todo:
                for q in self.links[todo.pop()]:
                    if q not in group:
                        group.add(q)
                        todo.append(q)
            edge = [p for p in group if min(p[0], p[1], self.shape[0] - 1 - p[0], self.shape[1] - 1 - p[1]) <= 3]
            outlet = min(edge or group, key=lambda p: z[p])
            seen.add(outlet)
            queue = deque([outlet])
            while queue:
                p = queue.popleft()
                for q in sorted(self.links[p]):
                    if q not in seen:
                        seen.add(q)
                        order.append((q, p))
                        queue.append(q)
        return order

    def carve(self, heights, metres, lake):
        """Lower the terrain for all water. Returns (heights, water tiles)."""
        level = _blocks(heights, np.min).astype(int)
        flow = self._downstream(metres)
        lake_node = _blocks(lake, np.max)
        # A lake tile's far corners belong to the next nodes.
        far = np.zeros_like(lake)
        far[1:, 1:] = lake[:-1, :-1] | lake[1:, :-1] | lake[:-1, 1:]
        lake_node |= _blocks(far, np.max)
        label, n_lakes = ndi.label(lake_node, np.ones((3, 3)))
        wet = self.river | lake_node
        for extra, _ in self.wide:
            wet[extra] = True
        # Of the four tiles that a node stands for, those of a dry extra node stay land.
        dry = np.zeros(self.shape, bool)
        for extra, _ in self.half:
            dry[extra] = not wet[extra]
        for extra, _ in self.half:
            wet[extra] = True
        for _ in range(500):
            old = level.copy()
            if n_lakes:
                low = np.concatenate(([0], ndi.minimum(level, label, range(1, n_lakes + 1)))).astype(int)
                level = np.where(label > 0, low[label], level)
            for p, q in self.wide + self.half:
                level[p] = level[q] = min(level[p], level[q])
            for up, down in reversed(flow):
                level[down] = min(level[down], level[up])
            for up, down in flow:
                level[up] = min(level[up], level[down] + 1)
            corner = np.repeat(np.repeat(level, 2, 0), 2, 1)
            h = np.where(np.repeat(np.repeat(wet, 2, 0), 2, 1), corner, heights)
            h = limit_slopes(h).astype(int)
            level = np.where(wet, _blocks(h, np.min), level)
            if (level == old).all():
                break
        else:
            raise RuntimeError("river levels did not settle")

        tiles = lake.copy()
        tiles[::2, ::2] |= wet & ~lake_node | self.river
        near = np.abs(np.diff(level, axis=0)) <= 1
        tiles[1:-1:2, ::2] |= wet[1:] & wet[:-1] & near & ~(lake_node[1:] & lake_node[:-1])
        near = np.abs(np.diff(level, axis=1)) <= 1
        tiles[::2, 1:-1:2] |= wet[:, 1:] & wet[:, :-1] & near & ~(lake_node[:, 1:] & lake_node[:, :-1])
        four = wet[1:, 1:] & wet[:-1, 1:] & wet[1:, :-1] & wet[:-1, :-1]
        four &= ~(lake_node[1:, 1:] & lake_node[:-1, 1:] & lake_node[1:, :-1] & lake_node[:-1, :-1])
        tiles[1:-1:2, 1:-1:2] |= four
        tiles &= lake | ~np.repeat(np.repeat(dry, 2, 0), 2, 1)
        return h.astype(np.uint8), tiles & allowed(h)


def allowed(h: np.ndarray) -> np.ndarray:
    """Tiles whose slope can carry a river: flat, or inclined along one axis."""
    h = h.astype(int)
    a, b, c, d = h[:-1, :-1], h[1:, :-1], h[:-1, 1:], h[1:, 1:]
    out = np.zeros(h.shape, bool)
    out[:-1, :-1] = (a == b) & (c == d) & (abs(a - c) <= 1) | (a == c) & (b == d) & (abs(a - b) <= 1)
    return out


def build(region, heights, metres, cover, found, named_lakes, sea=None):
    """All rivers (in the order given) and lakes.

    sea: tiles of the sea and its dikes, if they are known (sea.py). No lake may take them in.

    Returns (heights, water tiles, courses as drawn: rows of x, y, river number, whether wide).
    """
    c, open_water = region.config["rivers"], np.maximum(cover["water"], named_lakes)
    net = Network(region, metres, open_water)
    courses = []
    for number, r in enumerate(found):
        g = r["geometry"]
        width = 2 if not r.get("arm") and _fill(g, cover["water"]) >= c["wide_from"] else 1
        before = len(net.paths)
        broad = c.get("two_wide", {}).get(r["name"])
        if broad is not None:
            broad = np.array(region.to_tile(*broad), float)
        net.add(g, width, 15 if r.get("arm") else 3, broad)
        middle = 1.5 if width > 1 else 0.5 if broad is None else 1.0
        courses += [(2 * i + middle, 2 * j + middle, number, width > 1) for part in net.paths[before:] for i, j in part]
        for arm in r["arms"]:
            net.add(arm, 1, 15)
    sea = np.zeros(heights.shape, bool) if sea is None else sea
    inland = [np.where(sea, 0, a) for a in (cover["water"], named_lakes, cover["marsh"])]
    lake = lakes(*inland, smallest=round(3 / region.km ** 2) if region.km < 1 else 5) & ~sea
    for x, y in net.stranded(lake | sea):
        lon, lat = region.to_lonlat(x, y)
        print(f"river system near {lat:.2f} N {lon:.2f} E does not reach the map edge")
    heights, water = net.carve(heights, metres, lake)
    return heights, water | pools(heights, cover["marsh"], region.config["seed"]), np.array(courses)


def doubts(region, metres, water, found) -> list[str]:
    """What to look at in the settings: wide rivers that fall far, as they are drawn level, and rivers that are listed twice.

    water: share of open water; found: as from waterways.rivers().
    """
    c, step, out = region.config["rivers"], region.config["terrain"].get("metres_per_level", 40), []
    low = ndi.minimum_filter(metres, 3)
    for r in found:
        g, locks = r["geometry"], sum(d["river"] == r["name"] for d in (region.config.get("dams") or {}).values())
        for o in found:
            if o["km"] > r["km"] and np.mean([o["geometry"].distance(g.interpolate(d)) for d in np.arange(0, g.length, 5)]) < 1.5:
                out.append(f"{r['name']} is a part of {o['name']}, listed once more: put it under rivers: skip:")
                break
        p = np.array([g.interpolate(d).coords[0] for d in np.arange(0, g.length, 3)]).astype(int)
        p = p[((p >= 0) & (p < np.array(metres.shape)[::-1])).all(1)]
        start = (c.get("two_wide") or {}).get(r["name"])
        if len(p) < 2 or start is None and (r.get("arm") or _fill(g, water) < c["wide_from"]):
            continue
        z = low[p[:, 1], p[:, 0]]
        if start is not None and _fill(g, water) < c["wide_from"]:  # wide from there on only
            z, p = (z, p) if z[0] >= z[-1] else (z[::-1], p[::-1])
            z = z[np.hypot(*(p[:, ::-1] - np.array(region.to_tile(*start))).T).argmin():]
        fall = float(z.max() - z.min())
        if fall > (FALL + locks) * step:
            out.append(f"{r['name']} is wide and falls {fall:.0f} m, but wide rivers are drawn level: it will lie up to {fall / step:.0f} levels deep. "
                       "Raise wide_from: and give the lower part alone two_wide:")
    return out


def pools(h, marsh, seed=0, share=0.45) -> np.ndarray:
    """Ponds scattered over marsh, more where it is wetter. The game has no marsh of its own."""
    noise = ndi.gaussian_filter(np.random.default_rng(seed).random(h.shape), 0.7)
    noise = noise.argsort(axis=None).argsort().reshape(h.shape) / h.size
    marsh = ndi.gaussian_filter(marsh.astype(float), 0.7)
    corners = np.stack([h, np.roll(h, -1, 0), np.roll(h, -1, 1), np.roll(h, (-1, -1), (0, 1))])
    out = (marsh >= 0.15) & (np.ptp(corners, axis=0) == 0) & (h > 0) & (noise < share * marsh)
    out[:3], out[-4:], out[:, :3], out[:, -4:] = False, False, False, False
    return out


def _fill(line, water) -> float:
    """How much of the tiles along a river is open water: 1 for one over a tile wide."""
    p = np.array([line.interpolate(d).coords[0] for d in np.arange(0, line.length, 3)]).astype(int)
    p = p[((p > 0) & (p < np.array(water.shape)[::-1] - 1)).all(1)]
    return float(np.median(ndi.maximum_filter(water, 3)[p[:, 1], p[:, 0]])) if len(p) else 0.0
