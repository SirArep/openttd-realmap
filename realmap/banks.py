"""Keep towns on their real side of each river, and give them their real bridges."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import binary_dilation, maximum_filter, minimum_filter, uniform_filter
from scipy.spatial import cKDTree

from . import terrain

NEAR = 12   # tiles; rivers further from a town than this do not matter to it
MOVE = 10   # tiles a town may move to find room
FAR = 16    # if there is none that near


class Course:
    """A river as an ordered row of points (x, y) in tiles."""

    def __init__(self, points):
        self.p = np.asarray(points, float)
        k = np.arange(len(self.p))
        self.along = self.p[np.minimum(k + 3, k[-1])] - self.p[np.maximum(k - 3, 0)]
        self.tree = cKDTree(self.p)

    def distance(self, q):
        return self.tree.query(q)[0]

    def passes(self, q) -> bool:
        """Does the river run past this point, rather than begin or end before it?"""
        i = int(self.tree.query(q)[1])
        return 0 < i < len(self.p) - 1

    def side(self, q):
        """+1 or -1 for each point: left or right bank."""
        i = self.tree.query(q)[1]
        a, v = self.along[i], np.asarray(q, float) - self.p[i]
        return np.where(a[..., 0] * v[..., 1] - a[..., 1] * v[..., 0] >= 0, 1, -1)


def real_course(river: dict) -> Course:
    g = river["geometry"]
    g = max(getattr(g, "geoms", [g]), key=lambda v: v.length)
    return Course([g.interpolate(d).coords[0][::-1] for d in np.arange(0, g.length, 0.5)])


def weigh_banks(towns, real: dict[str, Course], wide: set[str], built, km=0.5, least=2000):
    """How big towns on a wide river spread over its banks, from the built-up land around them.

    Sets `share`, the part of the town on its own bank. A town whose real centre is right at the
    water, like Budapest, belongs to the bigger side: `across` then names the river to cross.
    """
    out, reach = [], round(10 / km)
    for t in towns:
        here, t = np.array([t["real"]]), dict(t)
        near = [(real[n].distance(here)[0], n) for n in wide if n in real] if t["population"] >= least else []
        if near and min(near)[0] <= NEAR:
            away, name = min(near)
            x, y = map(int, here[0])
            x0, y0 = max(x - reach, 0), max(y - reach, 0)
            b = built[x0:x + reach + 1, y0:y + reach + 1]
            q = np.stack(np.meshgrid(np.arange(x0, x0 + b.shape[0]), np.arange(y0, y0 + b.shape[1]), indexing="ij"), -1) + 0.5
            b = np.where(np.hypot(*np.moveaxis(q - here[0], -1, 0)) <= reach, b, 0)
            share = float(b[real[name].side(q) == real[name].side(here)[0]].sum() / max(b.sum(), 1e-9))
            if away * km <= 0.5 and share < 0.45:
                share, t["across"] = 1 - share, name
            t["share"] = round(share, 2)
        out.append(t)
    return out


def place_towns(heights, water, towns, real: dict[str, Course], drawn: dict[str, Course]):
    """Move each town to the nearest spot with room on its real bank, and level it.

    Returns (heights, towns). A town that has no such spot stays put, and is named.
    """
    h, fixed, out = heights.copy(), terrain.fixed_ground(heights, water), []
    rough = maximum_filter(h, 5).astype(int) - minimum_filter(h, 5) > 4
    wet = binary_dilation(water, np.ones((3, 3)))
    for t in towns:
        x, y = t["tile"]
        if "fixed" in t:
            terrain.level_plot(h, fixed, t["fixed"][0] - 2, t["fixed"][1] - 2)
            out.append({**t, "tile": t["fixed"]})
            continue
        x0, y0 = max(x - 20, 0), max(y - 20, 0)
        win = np.s_[x0:x + 21, y0:y + 21]
        dry = ~wet[win] & (h[win] > 0) & ~rough[win]
        q = np.stack(np.meshgrid(np.arange(x0, x0 + dry.shape[0]), np.arange(y0, y0 + dry.shape[1]), indexing="ij"), -1) + 0.5
        for name, course in real.items():
            here = np.array([t["real"]])
            if name in drawn and course.passes(here[0]) and course.distance(here)[0] <= NEAR and drawn[name].distance(here)[0] <= NEAR + 6:
                dry &= drawn[name].side(q) == course.side(here)[0] * (-1 if t.get("across") == name else 1)
        room = uniform_filter(dry.astype(np.float32), 11)
        away = np.maximum(abs(q[..., 0] - x), abs(q[..., 1] - y)) + np.hypot(q[..., 0] - x, q[..., 1] - y) / 100
        edge = (q.min(-1) < 14) | (q[..., 0] > h.shape[0] - 14) | (q[..., 1] > h.shape[1] - 14)
        spot = None
        for move, share in [(MOVE, s) for s in (0.65, 0.5, 0.35, 0.2, 0.05)] + [(FAR, s) for s in (0.35, 0.2, 0.05)]:
            cost = np.where(dry & ~edge & (room >= share) & (away <= move + 1), away, np.inf)
            for k in np.argsort(cost, axis=None)[:600]:
                i, j = np.unravel_index(k, cost.shape)
                if not np.isfinite(cost[i, j]):
                    break
                if terrain.level_plot(h, fixed, int(i + x0) - 2, int(j + y0) - 2):
                    spot = int(i + x0), int(j + y0)
                    break
            if spot:
                break
        if not spot:
            print(f"no room for {t['name']} on its real side of the river")
        out.append({**t, "tile": spot or (x, y)})
    return h, out


# The game's bridge designs that look most like a real structure.
DESIGNS = {"wooden": 0, "beam": 1, "arch": 2, "suspension": 3, "cable-stayed": 3, "chain": 4, "cantilever": 7}
TRUSSES = (6, 8, 9)  # brown, red, light


def design(crossing: dict) -> int:
    if crossing.get("structure") == "truss":
        return TRUSSES[sum(map(ord, crossing.get("name", ""))) % len(TRUSSES)]
    return DESIGNS.get(crossing.get("structure"), 1)


def use_front(town: dict, front: dict, river: str, crossings: list[dict]) -> None:
    """Replace the town's bridges over this river by those of a designed riverfront."""
    town["crossings"] = [c for c in town["crossings"] if not c["group"].endswith(":" + river)]
    town["spans"], town["park"] = [], front["park"]
    if front["share"]:
        town["share"] = front["share"]
    spans = []
    for name, x, a, b in front["spans"]:
        real = [c for c in crossings if c["river"] == river and c["name"] == name]
        if not real:
            raise ValueError(f"no bridge called {name} over {river}")
        real = min(real, key=lambda c: np.hypot(c["at"][0] - town["real"][0], c["at"][1] - town["real"][1]))
        group = f"{town['name']}:{name}"
        town["spans"].append({"group": group, "along": 0, "design": design(real), "course": [(0, (x, (a + b) / 2))]})
        spans.append({"x": int(x), "a": int(a), "b": int(b), "group": group})
    town["front"] = {"spans": spans, "roads": front["roads"], "other": list(front["other"])}
    if "tunnel" in front:
        town["front"]["tunnel"] = front["tunnel"]


def match_designs(built: list[tuple], crossings: list[dict]) -> list[int]:
    """The design of each built bridge (x, y, x, y, group).

    A town's bridges end up a little off their real places, so they are matched by their order
    along the river. When some could not be built, those nearest the centre are kept.
    """
    out = [1] * len(built)
    for group in {b[4] for b in built}:
        mine = [i for i, b in enumerate(built) if b[4] == group]
        real = sorted([c for c in crossings if c["group"] == group][:len(mine)], key=lambda c: c["along"])
        line = np.array([[*p, k] for c in crossings if c["group"] == group for k, p in c["course"]], float)  # x, y, position
        spot = {i: np.array([(built[i][0] + built[i][2]) / 2, (built[i][1] + built[i][3]) / 2]) for i in mine}
        mine.sort(key=lambda i: line[np.hypot(*(line[:, :2] - spot[i]).T).argmin(), 2])
        for i, c in zip(mine, real):
            out[i] = c["design"]
    return out


def assign_bridges(crossings, towns, drawn: dict[str, Course], wide: set[str], people_per_bridge=2500):
    """Give each real crossing to the town it belongs to, as many as fit at this scale.

    Returns {town index: crossings}. Those away from towns are left out. A crossing is
    x, y, the least width of `water` and `line`: the stretch of its own river near it, so that it is not built over another.
    """
    at = np.array([t["real"] for t in towns])
    now = np.array([t["tile"] for t in towns]) + 0.5
    reach = np.array([6 + t["population"] ** 0.5 / 6 for t in towns])
    given: dict[int, list] = {}

    def crossing(name, spot, c, group):
        return {**stretch(name, spot), "group": group, "along": int(drawn[name].tree.query(spot)[1]),
                "name": c.get("name", ""), "design": design(c),
                "course": [(int(k), tuple(map(float, drawn[name].p[k]))) for k in drawn[name].tree.query_ball_point(spot, 25)]}

    def stretch(name, spot):
        p = drawn[name].p
        p = p[np.abs(p - spot).sum(1) <= 16]
        if name in wide:  # told apart from side arms by its width
            return {"x": int(spot[0]), "y": int(spot[1]), "water": 2, "line": [[int(a), int(b)] for a, b in p]}
        clear = np.min([drawn[o].distance(p) for o in drawn if o != name] + [np.full(len(p), 99.0)], axis=0) > 4
        line = p[clear] if clear.any() else p
        return {"x": int(spot[0]), "y": int(spot[1]), "water": 1, "line": [[int(a), int(b)] for a, b in line]}

    def cut_off(i, name, spot):
        """Is there a wide river between the town and the crossing?"""
        both = np.array([now[i], spot])
        for o in wide - {name}:
            if o in drawn and drawn[o].distance(both).max() <= 20 and np.ptp(drawn[o].side(both)):
                return True
        return False

    for name in dict.fromkeys(c["river"] for c in crossings):
        if name not in drawn:
            continue
        course, mine = drawn[name], {}
        for c in (c for c in crossings if c["river"] == name):
            d = np.hypot(*(at - c["at"]).T)
            spot = tuple(course.p[course.tree.query(c["at"])[1]])
            near = [i for i in np.argsort(d / reach)[:4] if d[i] <= reach[i]]
            i = next((int(i) for i in near if not cut_off(i, name, spot)), None)
            if i is not None:
                mine.setdefault(i, []).append((d[i], spot, c))
        for i, spots in mine.items():
            # Close together in reality; the script spreads them along the river.
            limit = max(1, round(towns[i]["population"] / people_per_bridge))
            given.setdefault(i, []).extend(
                crossing(name, s, c, f"{towns[i]['name']}:{name}") for _, s, c in sorted(spots, key=lambda v: v[0])[:limit])
    return given


def road_sites(crossings, drawn: dict[str, Course]) -> list[tuple]:
    """Where a road may get a new bridge: real crossings, on their river as drawn: x, y, design."""
    out = []
    for c in crossings:
        if c["river"] in drawn:
            gap, k = drawn[c["river"]].tree.query(c["at"])
            if gap <= 8:
                out.append((*map(int, drawn[c["river"]].p[k]), design(c)))
    return out
