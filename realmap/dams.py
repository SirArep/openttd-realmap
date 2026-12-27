"""Steps in big rivers where their real dams are, each with one lock: `dams:` in region.yaml.

Ships cannot climb a sloping river, so a river may only drop where a lock stands. Broad rivers come
out of rivers.py at one level from end to end, that of their lowest place. Here everything
above a dam is raised by one level. Rasters are [x, y], heights are of a tile's first corner.
"""
from __future__ import annotations

from collections import deque

import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree

from .rivers import allowed
from .terrain import limit_slopes

REACH = 16       # tiles from the real dam in which to look for a straight stretch of river
LEVEE = 7        # tiles beside a raised river over which low land rises with it, and up to as many more
WIDEST = 7
NE, SE, SW, NW = 0, 1, 2, 3  # DiagDirection in the game: -x, +y, +x, -y


def corners(tiles) -> np.ndarray:
    out = tiles.copy()
    for i, j in ((1, 0), (0, 1), (1, 1)):
        out[i:, j:] |= tiles[:tiles.shape[0] - i, :tiles.shape[1] - j]
    return out


def _flat(h, level=None) -> np.ndarray:
    """Level tiles, or only those at one level."""
    out = np.zeros(h.shape, bool)
    a, b, c, d = h[:-1, :-1], h[1:, :-1], h[:-1, 1:], h[1:, 1:]
    out[:-1, :-1] = (a == b) & (a == c) & (a == d)
    return out if level is None else out & (h == level)


def _cut(water, flat, x, y, axis):
    """(position along the axis, first and last tile across) if the river runs straight along it here, or None."""
    w, f = (water, flat) if axis == 0 else (water.T, flat.T)
    a, b = (x, y) if axis == 0 else (y, x)
    if not (4 <= a < w.shape[0] - 4 and WIDEST < b < w.shape[1] - WIDEST) or not w[a, b]:
        return None
    first = last = b
    while w[a, first - 1] and last - first < WIDEST:
        first -= 1
    while w[a, last + 1] and last - first < WIDEST:
        last += 1
    rows = np.s_[a - 2:a + 3, first:last + 1]
    if last - first < WIDEST and w[rows].all() and f[rows].all() and not (w[a - 2:a + 3, first - 1] | w[a - 2:a + 3, last + 1]).any():
        return int(a), int(first), int(last)
    return None


def _tiles(shape, axis, a, first, last) -> np.ndarray:
    out = np.zeros(shape, bool)
    out[np.s_[a, first:last + 1] if axis == 0 else np.s_[first:last + 1, a]] = True
    return out


def _way(water, start, goal) -> list[tuple[int, int]]:
    """The shortest way over water from one tile to another, or []."""
    before, todo = {start: None}, deque([start])
    while todo:
        p = todo.popleft()
        if p == goal:
            out = [p]
            while before[out[-1]] is not None:
                out.append(before[out[-1]])
            return out[::-1]
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            q = p[0] + d[0], p[1] + d[1]
            if 0 <= q[0] < water.shape[0] and 0 <= q[1] < water.shape[1] and water[q] and q not in before:
                before[q] = p
                todo.append(q)
    return []


def build(specs: dict, heights, water, courses, metres, number: dict[str, int], seed=0):
    """Put the dams in. Returns (heights, locks as rows of x, y, direction up).

    specs: {name: {river, tile: [x, y]}}, for each river in the order in which a ship going up meets them.
    """
    h, locks = heights.astype(int), []
    for name, s in specs.items():
        course = courses[courses[:, 2] == number[s["river"]], :2].astype(int)
        if metres[tuple(course[:8].T)].mean() < metres[tuple(course[-8:].T)].mean():
            course = course[::-1]  # now it runs downstream
        away = np.hypot(*(course - s["tile"]).T)
        for k in np.argsort(away):
            if away[k] > REACH:
                raise ValueError(f"{name}: no straight stretch of {s['river']} within {REACH} tiles")
            got = _dam(h, water, course, int(k), seed)
            if got:
                break
        h, new = got
        locks += new
    return h.astype(heights.dtype), np.array(locks, int).reshape(-1, 3)


def _dam(h, water, course, k, seed):
    """A dam at point k of the river's course: (heights, locks), or None if this is no place for one."""
    x, y = map(int, course[k])
    level, flat = h[x, y], _flat(h)
    for axis in (0, 1):
        spot = _cut(water, flat, x, y, axis)
        if spot:
            break
    else:
        return None
    a, first, last = spot
    ahead = course[max(k - 3, 0)] - course[min(k + 3, len(course) - 1)]
    up = 1 if ahead[axis] > 0 else -1
    cut = _tiles(water.shape, axis, a, first, last)
    high, low = ((a + d, first) if axis == 0 else (first, a + d) for d in (up, -up))
    pool = water & _flat(h, level)
    while True:
        way = _way(pool & ~cut, high, low)
        if not way:
            break
        # Another arm leads around the dam. It gets a weir, as near to the dam as it can be.
        aside = cKDTree(course).query(way)[0] > 4
        for p in sorted((p for p, ok in zip(way, aside) if ok), key=lambda p: abs(p[0] - x) + abs(p[1] - y)):
            spots = [(i, c) for i in (0, 1) if (c := _cut(water & ~cut, flat, *p, i))]
            if spots:
                cut |= _tiles(water.shape, spots[0][0], *spots[0][1])
                break
        else:
            return None
    label, _ = ndi.label(pool & ~cut, np.ones((3, 3)))  # ponds that touch it at a corner rise as well
    if label[high] == label[low]:
        return None
    out = _raise(h, water, cut, label == label[high], level, seed)
    if out is None:
        return None
    way = (SW if up > 0 else NE) if axis == 0 else (SE if up > 0 else NW)
    return out, [(a, first, way) if axis == 0 else (first, a, way)]  # beside it, water runs over the weir


def _raise(h, water, cut, above, level, seed):
    """One level more for the water above the cut, or None if that harms any other water."""
    pool, below = corners(above), corners(water & _flat(h, level) & ~above & ~cut)
    if (pool & below).any():
        return None
    # Low land beside it rises too, or the river would run along the top of a bank.
    noise = ndi.gaussian_filter(np.random.default_rng(seed).random(h.shape), 5)
    noise = (noise - noise.min()) / np.ptp(noise)
    land = (ndi.distance_transform_edt(~pool) <= LEVEE + LEVEE * noise) & (h == level)
    out = np.where(pool | land & ~corners(water), level + 1, h)
    ponds, _ = ndi.label(water & _flat(h, level) & ~above & ~cut)
    for k in np.unique(ponds[land & (ponds > 0)]):
        whole = corners(ponds == k)
        if land[whole].all():  # whole ponds only
            out[whole], below[whole] = level + 1, False
    was = allowed(h) & water
    for _ in range(50):  # rivers that flow in: what was a slope becomes level
        bad = was & ~allowed(out)
        if not bad.any():
            break
        out[corners(bad) & (out == level) & ~below] = level + 1
    top = int(out.max())
    out = np.maximum(out, top - limit_slopes(top - out).astype(int))
    if (out != h)[below].any() or not allowed(out)[was].all():
        return None
    return out
