"""Draw a network of main roads between the towns of a finished map.

Roads are drawn straight into the savegame, so only where the game itself would allow them:
every tile has a height at each end of its road, after the foundation the game puts under it,
and two tiles join only where these agree. See GetRoadFoundation() in road_cmd.cpp.
All arrays are [x, y].
"""
from __future__ import annotations

from collections import defaultdict
from heapq import heappop, heappush

import numpy as np
from scipy import ndimage as ndi
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree
from scipy.sparse.csgraph import connected_components, dijkstra

from . import savegame as sg

STEP = ((1, 0), (0, 1))            # along the X and the Y axis
BITS = ((8, 2), (1, 4))            # road bits towards the lower and the higher tile on each axis
OWNER_NONE = 16                    # belongs to nobody: players may remove it freely
LONGEST = 7                        # water tiles under a new bridge
HOUSE = 15                         # what it costs to pull one down, if a town has no other way out
# Houses of one tile, in the game's own numbers, but no churches, stadiums or historical ones.
SMALL = [*range(3), 4, 5, 6, *range(9, 20), *range(24, 32), *range(36, 40), *range(44, 60), *range(62, 66), *range(70, 74),
         *range(78, 83), 84, 85, 86, 89, 90, *range(92, 99), *range(101, 110)]
BAND = 12                          # how far a main route may stray from the real one: room for long steps
APART = 12                         # tiles between roads that run the same way, if they cannot share one
SPARE = 1.35                       # a stretch goes when the way round is at most this many times as long
TURN = 10                          # tiles of detour worth one corner less: railways cross only straight roads


def ends(h):
    """Heights of a road at both ends of each tile.

    Returns (z [axis, end, x, y], -1 where no road can go straight; level: tiles that take any bits).
    """
    h = h.astype(int)
    n, w, e, s = (np.pad(h[a, b], ((0, 1), (0, 1)), constant_values=99) for a, b in (
        (np.s_[:-1], np.s_[:-1]), (np.s_[1:], np.s_[:-1]), (np.s_[:-1], np.s_[1:]), (np.s_[1:], np.s_[1:])))
    c = np.stack([n, w, e, s])
    lo, hi = c.min(0), c.max(0)
    high = (c == hi).sum(0)
    gentle = hi - lo <= 1
    opposite = (high == 2) & (n == s)
    level = gentle & ((high == 4) | (high == 3) | opposite) & (hi < 99)
    z = np.full((2, 2, *h.shape), -1)
    for axis, (low, up) in enumerate((((n, e), (w, s)), ((n, w), (e, s)))):
        for end, (p, q) in enumerate((low, up)):
            z[axis, end] = np.where(level, hi, np.maximum(p, q))  # one raised corner: an inclined foundation
        side = gentle & (high == 2) & ~opposite & (low[0] != low[1])
        z[axis][:, side] = hi[side]                               # across a slope: a level foundation
        z[axis][:, ~gentle | (hi >= 99)] = -1
    return z, level


class Roads:
    def __init__(self, tiles, real, crossings=()):
        """real: where real main roads run; crossings: (x, y, design) where new bridges may go."""
        t = {k: v.T for k, v in tiles.items()}
        kind, self.height = sg.tile_types(t), t["height"].astype(int)
        self.shape = kind.shape
        self.z, self.level = ends(self.height)
        self.flat = self._even()
        above = t["type"] & 0x0C > 0
        self.free = np.isin(kind, (sg.TT_CLEAR, sg.TT_TREES)) & ~above
        self.free[:3], self.free[-4:], self.free[:, :3], self.free[:, -4:] = False, False, False, False
        street = (kind == sg.TT_ROAD) & (t["m5"] >> 6 == 0)
        self.bits = np.where(street, t["m5"] & 15, 0).astype(int)
        self.old, self.was_free = self.bits.copy(), self.free.copy()
        self.main = np.zeros(self.shape, bool)  # part of a motorway route
        self.water = (kind == sg.TT_WATER) & (t["m5"] >> 4 != 2)  # no bridges over locks
        self.house = (kind == sg.TT_HOUSE) & np.isin(t["m8"] & 0xFFF, SMALL) & ~above if "m8" in t else np.zeros(self.shape, bool)
        near = ndi.distance_transform_edt(real == 0) if real.any() else np.full(self.shape, 99.0)
        works = ndi.binary_dilation(kind == sg.TT_INDUSTRY, np.ones((3, 3)), iterations=2)
        self.cost = 1 + 0.8 * (near > BAND) + 1.0 * works + 0.3 * ~self.level
        self.new = np.zeros(self.shape, bool)
        self.spans = {}      # (axis, x, y, length) -> design, None for those already there
        self.built = []      # new bridges, in the same form with their design
        heads = (kind == sg.TT_TUNNELBRIDGE) & (t["m5"] & 0x80 > 0)
        for x, y in np.argwhere(heads & (t["m5"] & 3 == 2) | heads & (t["m5"] & 3 == 1)):
            axis = 0 if t["m5"][x, y] & 3 == 2 else 1
            k = 1
            while not heads[x + k * STEP[axis][0], y + k * STEP[axis][1]]:
                k += 1
            self.spans[axis, int(x), int(y), k] = None
        self._sites(crossings)

    def _even(self):
        h, out = self.height, np.zeros(self.shape, bool)
        out[:-1, :-1] = (h[:-1, :-1] == h[1:, :-1]) & (h[:-1, :-1] == h[:-1, 1:]) & (h[:-1, :-1] == h[1:, 1:])
        return out

    def _sites(self, crossings, reach=6):
        """Where new bridges could go: level ends on different banks, near a real bridge, but not
        beside one that a town has already."""
        def middle(axis, x, y, k):
            return np.array((x, y)) + np.array(STEP[axis]) * k / 2

        there = np.array([middle(*s) for s in self.spans]).reshape(-1, 2)
        for cx, cy, kind in crossings:
            for x in range(max(cx - reach, 4), min(cx + reach + 1, self.shape[0] - 14)):
                for y in range(max(cy - reach, 4), min(cy + reach + 1, self.shape[1] - 14)):
                    if not (self.free[x, y] and self.flat[x, y]):
                        continue
                    for axis, (dx, dy) in enumerate(STEP):
                        k = 1
                        while k <= LONGEST and self.water[x + k * dx, y + k * dy]:
                            k += 1
                        q = x + k * dx, y + k * dy
                        if k < 2 or not (self.free[q] and self.flat[q]) or self.height[q] != self.height[x, y]:
                            continue
                        if len(there) and np.hypot(*(there - middle(axis, x, y, k)).T).min() < (8 if k > 3 else 5):
                            continue
                        if self._crosses((x, y), q):
                            self.spans[axis, x, y, k] = kind

    def _crosses(self, p, q):
        """Different banks: no way round over land nearby."""
        x0, y0 = max(min(p[0], q[0]) - 10, 4), max(min(p[1], q[1]) - 10, 4)
        x1, y1 = min(max(p[0], q[0]) + 11, self.shape[0] - 5), min(max(p[1], q[1]) + 11, self.shape[1] - 5)
        if not (x0 <= p[0] and q[0] < x1 and y0 <= p[1] and q[1] < y1):
            return False
        label, _ = ndi.label(~self.water[x0:x1, y0:y1])
        return label[p[0] - x0, p[1] - y0] != label[q[0] - x0, q[1] - y0]

    def route(self, a, b, along=None, main=False, margin=30, cut=()):
        """Cheapest way between two tiles. Returns [(x, y, axis)] or None. A jump is a bridge.

        along: tiles of a real road to stay near, always for a main route; others rather share a road
        that is there already, if it is not too far off. cut: (axis, lower tile) of steps not to take.
        """
        x0, y0 = max(min(a[0], b[0]) - margin, 0), max(min(a[1], b[1]) - margin, 0)
        x1, y1 = min(max(a[0], b[0]) + margin + 1, self.shape[0]), min(max(a[1], b[1]) + margin + 1, self.shape[1])
        win = np.s_[x0:x1, y0:y1]
        bits, road = self.bits[win], self.bits[win] > 0
        size = road.size
        n = np.arange(size).reshape(road.shape)
        rows, cols, vals = [], [], []

        def link(p, q, v):
            rows.append(p), cols.append(q), vals.append(v)

        stray = 0
        if along is not None:
            p = np.array(along) - (x0, y0)
            p = p[((p >= 0) & (p < road.shape)).all(1)]
            off = np.ones(road.shape, bool)
            off[tuple(p.T)] = False
            far = ndi.distance_transform_edt(off)
            stray = 3.0 * np.where(road & (not main), far > 2 * BAND, far > BAND)
        price, opened = [], []
        for axis, (dx, dy) in enumerate(STEP):
            z = self.z[axis][(slice(None), *win)]
            through = bits & sum(BITS[axis]) == sum(BITS[axis])
            opened.append(np.where(road, self.level[win] | through, self.free[win] & (z[0] >= 0)))
            beside, close = (ndi.maximum_filter1d(through, 2 * k + 1, axis=1 - axis, mode="constant") for k in (1, APART))
            price.append(np.where(road, 0.35, self.cost[win] + 3.0 * beside + 0.6 * close) + stray)
        for axis, (dx, dy) in enumerate(STEP):
            z = self.z[axis][(slice(None), *win)]
            p = np.s_[:road.shape[0] - dx, :road.shape[1] - dy]
            q = np.s_[dx:, dy:]
            joined = (bits[p] & BITS[axis][1] > 0) & (bits[q] & BITS[axis][0] > 0)
            ok = joined | opened[axis][p] & opened[axis][q] & (z[1][p] == z[0][q])
            for k, (x, y) in cut:
                if k == axis:
                    ok[x - x0, y - y0] = False
            v = (price[axis][p] + price[axis][q]) / 2 + 2.0 * (road[p] & road[q] & ~joined)
            link(n[p][ok] + axis * size, n[q][ok] + axis * size, v[ok])
        turn = self.level[win] | road
        link(n[turn], n[turn] + size, np.where(road, 0.5, TURN)[turn])
        for (axis, x, y, k), kind in self.spans.items():
            dx, dy = STEP[axis]
            if kind is not None and not (self.free[x, y] and self.free[x + k * dx, y + k * dy]):
                continue  # a road runs there by now
            p, q = (x - dx, y - dy), (x + (k + 1) * dx, y + (k + 1) * dy)
            if not (x0 <= p[0] and q[0] < x1 and y0 <= p[1] and q[1] < y1):
                continue
            pw, qw = (p[0] - x0, p[1] - y0), (q[0] - x0, q[1] - y0)
            h = self.height[x, y]
            fine = [bits[w] & BITS[axis][1 - e] > 0 or opened[axis][w] and self.flat[o] and self.z[axis, 1 - e][t] == h
                    for e, (w, t, o) in enumerate(((pw, p, (x, y)), (qw, q, (x + k * dx, y + k * dy))))]
            if all(fine):
                link(np.array([n[pw] + axis * size]), np.array([n[qw] + axis * size]),
                     np.array([0.35 * k if kind is None else 4.0 + 4 * k]))
        g = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (2 * size,) * 2).tocsr()
        start, goal = (int(n[t[0] - x0, t[1] - y0]) for t in (a, b))
        dist, prev = dijkstra(g, directed=False, indices=start, return_predecessors=True)
        if not np.isfinite(dist[goal]):
            return None
        path = [goal]
        while path[-1] != start:
            path.append(int(prev[path[-1]]))
        path = [(k % size // road.shape[1] + x0, k % size % road.shape[1] + y0, k // size) for k in path[::-1]]
        # The way to a new bridge cannot lead over its own head: come from the side instead.
        on, back = {p[:2] for p in path}, []
        for p, q in zip(path, path[1:]):
            if length([p, q]) > 1:
                (dx, dy), low, high = STEP[p[2]], min(p, q), max(p, q)
                back += [s for s, head in (((p[2], low[:2]), (low[0] + dx, low[1] + dy)),
                                           ((p[2], (high[0] - dx, high[1] - dy)), (high[0] - dx, high[1] - dy))) if head in on]
        return self.route(a, b, along, main, margin, (*cut, *back)) if back else path

    def draw(self, path):
        for (x, y, a), (u, v, _) in zip(path, path[1:]):
            if (x, y) == (u, v):
                continue
            axis = 0 if u != x else 1
            (x, y), (u, v) = sorted(((x, y), (u, v)))
            for t, bit in (((x, y), BITS[axis][1]), ((u, v), BITS[axis][0])):
                self.new[t] |= not self.bits[t] & bit
                self.bits[t] |= bit
                self.free[t] = False
            k = (u - x) + (v - y) - 2
            if k < 0:
                continue
            dx, dy = STEP[axis]
            key = axis, x + dx, y + dy, k
            kind = self.spans[key]
            if kind is None:
                continue
            self.spans[key] = None
            self.built.append((*key, kind))
            gone = {(key[1] + i * dx, key[2] + i * dy) for i in range(k + 1)}
            for t in gone:
                self.free[t] = False
            for s in [s for s, d in self.spans.items() if d is not None]:  # sites now taken
                if any((s[1] + i * STEP[s[0]][0], s[2] + i * STEP[s[0]][1]) in gone for i in range(s[3] + 1)):
                    del self.spans[s]


    def _chains(self):
        """The network as stretches of new road between junctions, towns and old bridges.

        Returns (graph: {tile: {neighbour: tiles}}, chains: lists of tiles, ends included).
        """
        graph = defaultdict(dict)
        for axis, (dx, dy) in enumerate(STEP):
            p = np.argwhere(self.bits[:self.shape[0] - dx, :self.shape[1] - dy] & BITS[axis][1] > 0)
            for x, y in p[self.bits[tuple((p + (dx, dy)).T)] & BITS[axis][0] > 0].tolist():
                graph[x, y][x + dx, y + dy] = graph[x + dx, y + dy][x, y] = 1
        mine = set()
        built = {b[:4] for b in self.built}
        for (axis, x, y, k), kind in self.spans.items():
            dx, dy = STEP[axis]
            p, q = (x - dx, y - dy), (x + (k + 1) * dx, y + (k + 1) * dy)
            if kind is None and self.bits[p] & BITS[axis][1] and self.bits[q] & BITS[axis][0]:
                graph[p][q] = graph[q][p] = k + 2
                if (axis, x, y, k) in built:
                    mine |= {(p, q), (q, p)}

        def ours(p, q):  # is this step new?
            if graph[p][q] > 1:
                return (p, q) in mine
            axis = 0 if p[0] != q[0] else 1
            low = min(p, q)
            return not self.old[low] & BITS[axis][1] or not self.old[max(p, q)] & BITS[axis][0]

        chains, seen = [], set()
        for p in [p for p in graph if len(graph[p]) != 2 or self.old[p]]:
            for q in list(graph[p]):
                if (p, q) in seen or not ours(p, q):
                    continue
                chain = [p, q]
                while len(graph[chain[-1]]) == 2 and not self.old[chain[-1]]:
                    step = next(n for n in graph[chain[-1]] if n != chain[-2])
                    if not ours(chain[-1], step):
                        break
                    chain.append(step)
                seen |= {(chain[0], chain[1]), (chain[-1], chain[-2])}
                chains.append(chain)
        return graph, chains

    def _remove(self, chain):
        for p, q in zip(chain, chain[1:]):
            axis = 0 if p[0] != q[0] else 1
            low, high = min(p, q), max(p, q)
            self.bits[low] &= ~BITS[axis][1] | self.old[low]
            self.bits[high] &= ~BITS[axis][0] | self.old[high]
            k = length([low, high]) - 2
            if k >= 0:
                key = axis, low[0] + STEP[axis][0], low[1] + STEP[axis][1], k
                self.built = [b for b in self.built if b[:4] != key]
                del self.spans[key]
        for p in chain:
            self.new[p] = self.bits[p] != self.old[p]
            self.free[p] = self.was_free[p] and not self.bits[p]

    def simplify(self, spare=SPARE, slack=10):
        """Remove stretches that another way replaces, and those that lead nowhere.

        Routes are found one by one, so some run side by side or go two ways round a field. Such a
        stretch goes if the way round over the rest is not much longer: smaller roads first, long ones first.
        A motorway goes only if the other way runs close to it.
        Returns how many went.
        """
        gone = 0
        while True:
            graph, chains = self._chains()
            ends = [c for c in chains if any(len(graph[e]) == 1 and not self.old[e] for e in (c[0], c[-1]))]
            if ends:
                for c in ends:
                    self._remove(c)
                continue

            def main(c):
                return np.mean([self.main[p] for p in c]) > 0.5

            def replaced(c):
                other = _round(graph, c, length(c) * spare + slack)
                return other and (not main(c) or cKDTree(other).query(c)[0].max() <= 1.5 * BAND)
            for c in sorted(chains, key=lambda c: (main(c), -length(c))):
                if c[0] == c[-1] or replaced(c):
                    self._remove(c)
                    gone += 1
                    break  # junctions have changed
            else:
                return gone


def _round(graph, chain, most) -> list | None:
    """The other way between the ends of a stretch, if there is one of at most this length."""
    start, goal, no = chain[0], chain[-1], {(chain[0], chain[1]), (chain[-1], chain[-2])}
    far, back, todo = {start: 0}, {}, [(0, start)]
    while todo:
        d, p = heappop(todo)
        if p == goal:
            way = [p]
            while way[-1] != start:
                way.append(back[way[-1]])
            return way
        if d > far[p]:
            continue
        for q, k in graph[p].items():
            if (p, q) not in no and d + k <= most and d + k < far.get(q, np.inf):
                far[q], back[q] = d + k, p
                heappush(todo, (d + k, q))
    return None


def length(path):
    return sum(abs(p[0] - q[0]) + abs(p[1] - q[1]) for p, q in zip(path, path[1:]))


def neighbours(at):
    """Pairs of towns with no third one in the circle between them."""
    d = ((at[:, None] - at) ** 2).sum(-1)
    return [(i, j) for i in range(len(at)) for j in range(i)
            if not any(d[i, k] + d[j, k] < d[i, j] for k in range(len(at)) if k not in (i, j))]


def real_links(real, at, reach=10):
    """Towns next to each other along real main roads.

    real: 2 motorway, 1 other main road, 0 none. Returns [(i, j, tiles of the road, share of motorway)].
    """
    cells = np.argwhere(real > 0)
    if not len(cells):
        return []
    n = np.full(real.shape, -1)
    n[tuple(cells.T)] = np.arange(len(cells))
    rows, cols, vals = [], [], []
    for dx, dy in ((1, 0), (0, 1), (1, 1), (1, -1)):
        q = cells + (dx, dy)
        ok = ((q >= 0) & (q < real.shape)).all(1)
        p, q = np.flatnonzero(ok), n[tuple(q[ok].T)]
        rows.append(p[q >= 0]), cols.append(q[q >= 0]), vals.append(np.full((q >= 0).sum(), np.hypot(dx, dy)))
    rows, cols, vals = map(np.concatenate, (rows, cols, vals))
    town = {}  # its nearest piece of road -> town
    for i, p in enumerate(at):
        d = np.hypot(*(cells - p).T)
        if d.min() <= reach:
            town.setdefault(int(d.argmin()), i)
    if not town:
        return []
    g = coo_matrix((vals, (rows, cols)), (len(cells),) * 2).tocsr()
    dist, prev, source = dijkstra(g, directed=False, indices=list(town), return_predecessors=True, min_only=True)
    best = {}  # where the areas of two towns touch
    for a, b, v in zip(rows, cols, vals):
        if source[a] == source[b] or source[a] < 0 or source[b] < 0:
            continue
        i, j = town[source[a]], town[source[b]]
        if i > j:
            i, j, a, b = j, i, b, a
        if dist[a] + v + dist[b] < best.get((i, j), (np.inf,))[0]:
            best[i, j] = dist[a] + v + dist[b], a, b

    def back(k):
        out = [k]
        while prev[out[-1]] >= 0:
            out.append(prev[out[-1]])
        return out
    out = []
    for (i, j), (_, a, b) in best.items():
        way = back(a)[::-1] + back(b)
        out.append((i, j, [tuple(map(int, cells[k])) for k in way], float(np.mean(real[tuple(cells[way].T)] == 2))))
    return out


def connect(net: Roads, at, detour=1.8, detour_real=1.4, real=()):
    """Join towns, shortest links first, unless the way there is short enough already.

    First the motorway routes among the real links (see real_links), all of them; then links along
    other real main roads; then the rest. Returns (links made, pairs without a way).
    """
    start = _streets(net, at)
    graph, made, failed = defaultdict(dict), [], []

    def build(i, j, along=None, main=False, margin=30):
        path = net.route(start[i], start[j], along, main, margin)
        if path is None:
            failed.append((i, j))
            return
        net.draw(path)
        if main:
            net.main[tuple(np.array(path)[:, :2].T)] = True
        graph[i][j] = graph[j][i] = min(length(path), graph[i].get(j, np.inf))
        made.append((i, j))

    def direct(i, j, along=None, margin=30):
        path = net.route(start[i], start[j], along, margin=margin)
        return length(path) if path else np.inf
    known = [(direct(i, j, way), i, j, way, fast) for i, j, way, fast in real]
    for size, i, j, way, fast in sorted(known, key=lambda v: v[:3]):
        if fast >= 0.5 and size < np.inf:
            build(i, j, way, True)
    for size, i, j, way, fast in sorted(known, key=lambda v: v[:3]):
        if fast < 0.5 and size < np.inf and _way(graph, i, j) > size * detour_real:
            build(i, j, way)
    links = []
    for i, j in neighbours(np.array(at)):
        size = direct(i, j)
        if size == np.inf:
            failed.append((i, j))
        else:
            links.append((size, i, j))
    for size, i, j in sorted(links):
        if _way(graph, i, j) > size * detour:
            build(i, j)
    # In a narrow valley a town's own houses can close every street.
    for group in sorted(groups(net, at), key=len)[:-1]:
        near = [tuple(p) for p in np.argwhere(net.house) if min(np.abs(p - at[i]).max() for i in group) <= 25]
        for p in near:
            net.free[p] = True
            net.cost[p] += HOUSE
        for margin in (30, 90, 180):  # among high mountains the way may be a long one
            out = [(direct(i, j, margin=margin), i, j) for i, j in neighbours(np.array(at)) if (i in group) != (j in group)]
            if out and min(out)[0] < np.inf:
                build(*min(out)[1:], margin=margin)
                break
        for p in near:
            net.free[p] &= bool(net.new[p])
            net.cost[p] -= HOUSE
    return made, failed


def groups(net: Roads, at):
    """Towns joined by road, as lists of their numbers. Follows the bits, as vehicles do."""
    n = np.arange(net.bits.size).reshape(net.shape)
    rows, cols = [], []
    for axis, (dx, dy) in enumerate(STEP):
        p, q = np.s_[:net.shape[0] - dx, :net.shape[1] - dy], np.s_[dx:, dy:]
        ok = (net.bits[p] & BITS[axis][1] > 0) & (net.bits[q] & BITS[axis][0] > 0)
        rows.append(n[p][ok]), cols.append(n[q][ok])
    for (axis, x, y, k), kind in net.spans.items():
        dx, dy = STEP[axis]
        if kind is None and net.bits[x - dx, y - dy] & BITS[axis][1] and net.bits[x + (k + 1) * dx, y + (k + 1) * dy] & BITS[axis][0]:
            rows.append([n[x - dx, y - dy]]), cols.append([n[x + (k + 1) * dx, y + (k + 1) * dy]])
    rows, cols = np.concatenate(rows), np.concatenate(cols)
    _, label = connected_components(coo_matrix((np.ones(len(rows)), (rows, cols)), (n.size,) * 2))
    out = defaultdict(list)
    for i, p in enumerate(_streets(net, at)):
        out[label[n[p]]].append(i)
    return list(out.values())


def _streets(net, at):
    """The street nearest to the centre of each town."""
    streets = np.argwhere(net.bits > 0)
    return [tuple(map(int, streets[np.abs(streets - p).sum(1).argmin()])) for p in at]


def _way(graph, i, j):
    far, todo = {i: 0}, {i}
    while todo:
        k = min(todo, key=far.get)
        todo.remove(k)
        if k == j:
            return far[k]
        for m, d in graph[k].items():
            if far[k] + d < far.get(m, np.inf):
                far[m] = far[k] + d
                todo.add(m)
    return np.inf


def paint(tiles, net: Roads, towns) -> None:
    """Write the new roads and bridges. towns: {index: (x, y)}."""
    t = {k: v.T for k, v in tiles.items()}  # views
    index, at = np.array(list(towns)), np.array(list(towns.values()))
    for x, y in np.argwhere(net.new):
        if t["type"][x, y] >> 4 != sg.TT_ROAD:
            _clear(t, x, y, sg.TT_ROAD)
            t["m1"][x, y] = OWNER_NONE
            t["m2"][x, y] = index[np.abs(at - (x, y)).sum(1).argmin()]
            t["m3"][x, y], t["m6"][x, y], t["m8"][x, y] = 0xF0, t["m6"][x, y] & 3 | 1 << 3, 63 << 6
        t["m5"][x, y] = net.bits[x, y]
    for axis, x, y, k, kind in net.built:
        dx, dy = STEP[axis]
        for i, way in ((0, (2, 1)[axis]), (k, (0, 3)[axis])):
            p = x + i * dx, y + i * dy
            _clear(t, *p, sg.TT_TUNNELBRIDGE)
            t["m1"][p], t["m3"][p], t["m5"][p], t["m7"][p] = OWNER_NONE, 0xF0, 0x84 | way, OWNER_NONE
            t["m6"][p], t["m8"][p] = t["m6"][p] & 3 | kind << 2, 63 << 6
        for i in range(1, k):
            t["type"][x + i * dx, y + i * dy] |= 4 << axis


def _clear(t, x, y, kind):
    t["type"][x, y] = kind << 4 | t["type"][x, y] & 0x03
    for f in ("m1", "m2", "m3", "m4", "m5", "m7", "m8"):
        t[f][x, y] = 0
