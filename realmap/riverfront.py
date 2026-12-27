"""Hand-designed rivers through a city: `riverfronts:` in region.yaml, in tiles of that map.

A river that zigzags over the tiles leaves no good place for a row of bridges. Here it becomes
an even band, crossed by all bridges in the same direction and at the same length, with streets
along both banks. Rasters are [x, y]; the band runs along x and shifts in y.
"""
from __future__ import annotations

import numpy as np

from . import terrain

FLAT = 6  # tiles of level ground along both banks


def shape(spec: dict, heights, water, courses, number: dict[str, int]):
    """Reshape river and ground. Returns (heights, water, courses, what to build)."""
    (x0, first), (x1, last), w = spec["start"], spec["end"], spec["width"]
    rows = np.arange(x0, x1 + 1)
    left = np.round(first + (rows - x0) * (last - first) / (x1 - x0)).astype(int)  # first water tile per row
    west = dict(zip(rows.tolist(), left.tolist()))
    h, wet = heights.astype(int), water.copy()
    spans = [(name, x, west[x] - 1, west[x] + w) for name, x in sorted(spec["bridges"].items(), key=lambda b: b[1])]
    roads = []
    for (_, x, a, b), (_, x2, a2, b2) in zip(spans, spans[1:]):  # each bridge joined to the next, on both banks
        roads += [(x, b, x, b2 + 2), (x, b2 + 2, x2, b2 + 2), (x2, a2, x2, a - 2), (x2, a - 2, x, a - 2)]
    roads += [(spans[0][1], spans[0][2], spans[0][1], spans[0][2] - 4), (spans[-1][1], spans[-1][3], spans[-1][1], spans[-1][3] + 4)]

    river = np.zeros_like(wet)
    park = np.zeros_like(wet)
    isle = range(spec["island"][0], spec["island"][1] + 1) if "island" in spec else ()
    level = int(min(h[x, y] for x, y in np.argwhere(water[x0:x1 + 1, first - 6:last + w + 6]) + (x0, first - 6)))
    flat = np.zeros_like(wet)
    for x, y in west.items():
        wide = w + (2 if x in isle else 0)
        river[x, y:y + wide] = True
        if x in isle:
            park[x, y + 2:y + 4] = True
        # Whatever the river did here before becomes land; both banks are level.
        wet[x, y - 14:y + w + 22] = False
        flat[x:x + 2, y - FLAT:y + wide + FLAT + 1] = True
    if "arm" in spec:
        a = spec["arm"]
        y = west[x1] + w - 1
        river[a["row"], y:a["to"] + 1] = True
        flat[a["row"]:a["row"] + 2, y:a["to"] + 2] = True
    wet |= river & ~park
    for x, y, x2, y2 in roads:
        flat[min(x, x2):max(x, x2) + 2, min(y, y2):max(y, y2) + 2] = True
    h[flat] = level
    build = {}
    if "tunnel" in spec:  # a road tunnel straight on from a bridge, under a hill of terrain_by_hand
        (near, far), (x, a) = spec["tunnel"]["mouths"], next((x, a) for name, x, a, _ in spans if name == spec["tunnel"]["bridge"])
        ramp = np.s_[x:x + 2, near:a - 1]  # as high on both sides, or a street would climb it at a slant
        h[ramp] = h[ramp].min(0)
        build["tunnel"] = [x, a - 2, near, far]
    h = terrain.limit_slopes(h)
    wet &= river | water  # nothing new outside the design

    danube, out = number[spec["river"]], []
    mine = (courses[:, 2] == danube) & (courses[:, 0] >= x0) & (courses[:, 0] <= x1 + 1)
    k = int(np.flatnonzero(mine)[0])
    line = np.array([(x + 0.5, y + w / 2, danube, 1) for x, y in west.items()])
    if courses[mine][0, 0] > courses[mine][-1, 0]:
        line = line[::-1]
    out = [courses[:k][~mine[:k]], line, courses[k:][~mine[k:]]]
    courses = np.concatenate(out)
    if "arm" in spec:
        n = number[spec["arm"]["name"]]
        old = courses[:, 2] == n
        rest = courses[old & (courses[:, 0] > spec["arm"]["row"])]
        y = np.arange(west[x1] + w, spec["arm"]["to"] + 1)
        new = np.column_stack((np.full(len(y), spec["arm"]["row"] + 0.5), y + 0.5, np.full(len(y), n), np.zeros(len(y))))
        if len(rest) and np.hypot(*(rest[0, :2] - new[-1, :2])) > np.hypot(*(rest[-1, :2] - new[-1, :2])):
            new = new[::-1]
            courses = np.concatenate((courses[~old], rest, new))
        else:
            courses = np.concatenate((courses[~old], new, rest))

    build |= {"spans": spans, "roads": [list(map(int, r)) for r in roads], "other": spec["other"], "park": park, "share": spec.get("share")}
    return h, wet, courses, build
