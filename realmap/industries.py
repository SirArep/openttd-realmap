"""Choose industry sites: real places first, then whatever makes the map playable."""
from __future__ import annotations

import numpy as np
import yaml
from scipy.ndimage import binary_dilation, distance_transform_edt, maximum_filter, minimum_filter, uniform_filter

from . import terrain
from .region import ROOT, Region

TYPES = yaml.safe_load((ROOT / "config/industries.yaml").read_text(encoding="utf-8"))
APART_DENSITY = 11.5  # the density that "apart" in industries.yaml is meant for
CONFLICT = 20  # the game wants 14 tiles between the corners; industries are up to 4-5 wide
# Raw materials come first, so that their customers can be put within reach.
ORDER = ("coal_mine", "iron_ore_mine", "oil_wells", "power_station", "steel_mill", "oil_refinery",
         "forest", "farm", "sawmill", "factory", "bank")


class Picker:
    """All arrays are [row, col] = [x, y]."""

    def __init__(self, region: Region, heights, water, cover, metres, towns, seed=0, density=APART_DENSITY, areas=None, nearby=None, land=None):
        """nearby: a Nearby, to see real places from their towns; land: tiles kept for stations."""
        self.region, self.towns, self.nearby = region, towns, nearby
        self.closer = (APART_DENSITY / density) ** 0.5
        self.rng = np.random.default_rng(seed)
        self.cover, self.metres = cover, metres
        h = heights.astype(int)
        self.heights, self.fixed = heights.copy(), terrain.fixed_ground(heights, water)
        # The plot reaches from the tile itself to 5 further on; terrain.level_plots flattens it.
        ok = maximum_filter(h, 6, origin=-3) - minimum_filter(h, 6, origin=-3) <= 3
        ok &= ~maximum_filter(binary_dilation(water, np.ones((3, 3)), iterations=3), 6, origin=-3)
        ok[:8], ok[-9:], ok[:, :8], ok[:, -9:] = False, False, False, False
        if land is not None:
            ok &= ~maximum_filter(binary_dilation(land, np.ones((3, 3))), 6, origin=-3)
        self.town_at = np.array([t["tile"] for t in towns])
        self.people = np.array([t["population"] for t in towns])
        xx, yy = np.ogrid[:h.shape[0], :h.shape[1]]
        for (x, y), n in zip(self.town_at, self.people):
            r = n ** 0.5 / 6 + 6
            ok[(xx - x) ** 2 + (yy - y) ** 2 < r * r] = False
        self.ok = ok
        self.chosen: list[dict] = []
        self.areas = [(self._area(a), a) for a in (areas or {}).values()]

    def _area(self, a):
        """The tiles of an area: box is west, south, east, north; below is a height in metres."""
        x, y = np.mgrid[:self.metres.shape[0], :self.metres.shape[1]]
        lon, lat = self.region.to_lonlat(x, y)
        w, s, e, n = a["box"]
        return (lon > w) & (lon < e) & (lat > s) & (lat < n) & (self.metres < a.get("below", np.inf))

    def _in(self, mask, kind):
        return sum(bool(mask[tuple(t)]) for t in self._of(kind))

    def _full(self, kind):
        """Tiles where an area has all it may have of this type."""
        out = np.zeros(self.metres.shape, bool)
        for mask, a in self.areas:
            if kind in a.get("most", {}) and self._in(mask, kind) >= a["most"][kind]:
                out |= mask
        return out

    def _of(self, *types):
        return np.array([i["tile"] for i in self.chosen if i["type"] in types]).reshape(-1, 2)

    def add_real(self, kind, x, y, name, why) -> bool:
        """add() for a real place: near the same side of the same town, and on the same bank."""
        if not self.nearby:
            return self.add(kind, x, y, name, why)
        p = x + 0.5, y + 0.5
        return self.add(kind, *self.nearby.tile(p), name, why, detour=lambda q: self.nearby.detour(p, q))

    def add(self, kind, x, y, name, why, reach=25, detour=None) -> bool:
        """Put one industry on the nearest suitable tile. False if there is none in reach."""
        spec = TYPES[kind]
        same = self._of(kind)
        if len(same) and np.hypot(*(same - (x, y)).T).min() < max(12, spec["apart"] * self.closer):
            return False
        if kind != "bank":
            full = self._full(kind)
            x0, y0 = max(x - reach, 0), max(y - reach, 0)
            ok = self.ok[x0:x + reach + 1, y0:y + reach + 1].copy()
            ok &= ~full[x0:x + reach + 1, y0:y + reach + 1]
            ii, jj = np.ogrid[x0:x0 + ok.shape[0], y0:y0 + ok.shape[1]]
            rivals = [k for k, s in TYPES.items() if k in spec["avoid"] or kind in s.get("avoid", ())]
            for (a, b), gap in [(t, CONFLICT) for t in self._of(*rivals)] + [(i["tile"], 7) for i in self.chosen]:
                ok &= np.maximum(abs(ii - a), abs(jj - b)) >= gap
            d = np.where(ok, np.hypot(ii - x, jj - y), np.inf)
            if detour:
                d += detour(np.stack(np.broadcast_arrays(ii, jj), -1) + 2.5)
            ok = np.isfinite(d)
            if not ok.any():
                return False
            for k in np.argsort(d, axis=None)[:200:5]:
                i, j = np.unravel_index(k, d.shape)
                if ok[i, j] and terrain.level_plot(self.heights, self.fixed, int(i + x0), int(j + y0)):
                    break
            else:
                return False
            x, y = int(i + x0), int(j + y0)
        self.chosen.append({"type": kind, "name": name, "tile": (x, y), "why": why})
        return True

    def real(self, kind, count, by_hand, found):
        """Hand-picked places, then the densest clusters of mapped sites."""
        size = self.region.rows, self.region.cols

        def inside(x, y):
            return 8 <= x < size[0] - 8 and 8 <= y < size[1] - 8

        for name, (lon, lat) in by_hand.get(kind, {}).items():
            x, y = map(int, self.region.to_tile(lon, lat))
            if inside(x, y) and len(self._of(kind)) < count:
                self.add_real(kind, x, y, name, "hand-picked place")
        sites = [s for s in found if s["type"] == kind]
        if not sites:
            return
        x, y = self.region.to_tile([s["lon"] for s in sites], [s["lat"] for s in sites])
        near = (np.maximum(abs(x[:, None] - x), abs(y[:, None] - y)) <= 8).sum(1)
        for i in np.argsort(-near, kind="stable"):
            if len(self._of(kind)) >= count:
                break
            if inside(x[i], y[i]):
                self.add_real(kind, int(x[i]), int(y[i]), sites[i]["name"] or self.nearest_town(x[i], y[i]), sites[i]["source"])

    def nearest_town(self, x, y):
        return self.towns[int(np.hypot(*(self.town_at - (x, y)).T).argmin())]["name"]

    def by_land(self, kind, count, share, why):
        """Spread over the land where this cover dominates; areas that want a number of them first."""
        for mask, a in self.areas:
            if kind in a.get("least", {}):
                self._spread(kind, lambda: self._in(mask, kind) >= a["least"][kind], np.where(mask, share, 0), why)
        self._spread(kind, lambda: len(self._of(kind)) >= count, share, why)

    def by_extra(self, kind, share, why):
        """What an area gets on top of the mix, so that nothing else has to make room for it."""
        for mask, a in self.areas:
            if kind in a.get("extra", {}):
                goal = self._in(mask, kind) + a["extra"][kind]
                a.get("most", {}).pop(kind, None)
                self._spread(kind, lambda: self._in(mask, kind) >= goal, np.where(mask, share, 0), why)

    def _spread(self, kind, enough, share, why):
        score = np.where(self.ok, uniform_filter(share, 9), 0)
        idx = np.flatnonzero(score > 0.45)
        # In random order: best land first would crowd them all into one corner.
        for k in self.rng.permutation(idx)[:4000]:
            if enough():
                return
            x, y = map(int, np.unravel_index(k, score.shape))
            self.add(kind, x, y, self.nearest_town(x, y), why, reach=6)

    def by_field(self, kind, count):
        """More of the same around the real ones, so that mining areas form clusters."""
        gap = max(12, TYPES[kind]["apart"] * self.closer)
        real = [i for i in self.chosen if i["type"] == kind]
        for ring in (1.3, 2.2, 3.1):
            for turn in range(6):  # one for each field in turn, not all for the first
                for f in (real[k] for k in self.rng.permutation(len(real))):
                    a = self.rng.uniform(0, np.pi / 3) + turn * np.pi / 3
                    if len(self._of(kind)) >= count:
                        return
                    x, y = (int(v + ring * gap * w) for v, w in zip(f["tile"], (np.cos(a), np.sin(a))))
                    if 8 <= x < self.ok.shape[0] - 8 and 8 <= y < self.ok.shape[1] - 8:
                        self.add(kind, x, y, self.nearest_town(x, y), f"same field as {f['name']}", reach=6)

    def by_town(self, kind, count):
        """At the biggest towns, one each."""
        for i in np.argsort(-self.people, kind="stable"):
            if len(self._of(kind)) >= count:
                return
            if kind == "bank" and self.people[i] < 1700:  # the game asks for 1200
                return
            self.add(kind, *map(int, self.town_at[i]), self.towns[i]["name"], "large town")

    def connect(self, haul, counts=None):
        """Give every producer a customer within reach, near a town in between.

        With counts, stop at that many customers of each type.
        """
        for kind in ORDER:
            for buyer in TYPES[kind].get("to", ()):
                for p in [i for i in self.chosen if i["type"] == kind]:
                    if counts and len(self._of(buyer)) >= counts.get(buyer, 0):
                        break
                    d = self._of(buyer) - np.array(p["tile"])
                    if len(d) and np.hypot(*d.T).min() <= haul:
                        continue
                    away = np.hypot(*(self.town_at - p["tile"]).T)
                    for t in np.argsort(abs(away - haul * 0.5)):
                        if away[t] > haul - 25:
                            continue
                        if self.add(buyer, *map(int, self.town_at[t]), self.towns[t]["name"], f"customer for {p['name']}"):
                            break
                    else:  # no town will do: somewhere in the open
                        for k in range(24):
                            r, a = haul * (0.35, 0.5, 0.65)[k // 8], k * np.pi / 4
                            x, y = int(p["tile"][0] + r * np.cos(a)), int(p["tile"][1] + r * np.sin(a))
                            if 8 <= x < self.ok.shape[0] - 8 and 8 <= y < self.ok.shape[1] - 8 and self.add(
                                    buyer, x, y, self.nearest_town(x, y), f"customer for {p['name']}"):
                                break

    def far_from_customers(self, haul):
        out = []
        for p in self.chosen:
            for buyer in TYPES[p["type"]].get("to", ()):
                d = self._of(buyer) - np.array(p["tile"])
                if not len(d) or np.hypot(*d.T).min() > haul:
                    out.append(f"{p['type']} {p['name']}")
        return out


def draft(region: Region, heights, water, cover, metres, towns, found, nearby=None, land=None) -> tuple[list[dict], list[str]]:
    c = region.config["industries"]
    path = region.file("sites.yaml")
    by_hand = (yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None) or {}
    total = c["density"] * region.rows * region.cols / 256 ** 2
    counts = {k: round(total * share / sum(c["mix"].values())) for k, share in c["mix"].items()}
    pick = Picker(region, heights, water, cover, metres, towns, region.config["seed"], c["density"], c.get("areas"), nearby, land)
    for kind in ORDER:
        n = counts.get(kind, 0)
        pick.real(kind, n, by_hand, found)
        if kind == "forest":
            pick.by_land(kind, n, np.where(metres < 1100, cover["tree"], 0), "wooded land")
        elif kind == "farm":
            pick.by_land(kind, n, cover["crop"], "farmland")
        elif kind in ("coal_mine", "iron_ore_mine", "oil_wells"):
            pick.by_field(kind, n)
    pick.connect(c["longest_haul"])               # everyone gets a customer
    pick.connect(c["longest_haul"] * 0.6, counts)  # then closer ones, while there are any left to place
    for kind in ("power_station", "sawmill", "factory", "bank"):
        pick.by_town(kind, counts.get(kind, 0))
    pick.by_extra("farm", cover["crop"], "farmland")
    pick.connect(c["longest_haul"])
    rows = []
    for i in pick.chosen:
        lon, lat = region.to_lonlat(*i["tile"])
        rows.append({"type": i["type"], "name": i["name"], "lon": round(float(lon), 5), "lat": round(float(lat), 5),
                     "why": i["why"]})
    return rows, pick.far_from_customers(c["longest_haul"])


BY_HAND = "placed by hand"  # why: in plan.yaml, for those that no rule may move


def resite(region: Region, heights, water, cover, metres, towns, found, planned, nearby, land=None):
    """Put the planned industries with a real place where they belong seen from their town.

    planned: rows of plan.yaml with their tile. All others stay. Returns (rows, what moved).
    """
    path = region.file("sites.yaml")
    by_hand = (yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else None) or {}
    osm = {s["source"]: (s["lon"], s["lat"]) for s in found}
    pick = Picker(region, heights, water, cover, metres, towns, region.config["seed"], region.config["industries"]["density"],
                  nearby=nearby, land=land)
    real = [by_hand.get(i["type"], {}).get(i["name"]) if i["why"] == "hand-picked place" else osm.get(i["why"]) for i in planned]
    for i, at in zip(planned, real):
        if not at:
            pick.chosen.append({k: i[k] for k in ("type", "name", "tile", "why")})
    rows, moved = [], []
    waiting = [i for i, at in zip(planned, real) if at]
    for i, at in zip(planned, real):
        new = {k: i[k] for k in ("type", "name", "lon", "lat", "why")}
        if at:
            waiting.pop(0)
            done = pick.chosen
            pick.chosen = done + waiting  # those whose turn is still to come hold their places
            ok = pick.add_real(i["type"], *map(int, region.to_tile(*at)), i["name"], i["why"])
            tile = pick.chosen[-1]["tile"] if ok else i["tile"]
            p = np.array(region.to_tile(*at)) + 0.5
            old, goal = np.array(i["tile"]), nearby.tile(p)
            off = [np.hypot(*(np.array(t) - goal)) + nearby.detour(p, np.array(t) + 2.5) for t in (old, tile)]
            free = land is None or not land[old[0]:old[0] + 6, old[1]:old[1] + 6].any()
            if free and off[0] <= off[1] + 1:
                tile = tuple(i["tile"])  # not worth a move
            pick.chosen = done + [{**{k: i[k] for k in ("type", "name", "why")}, "tile": tile}]
            if tile != tuple(i["tile"]):
                lon, lat = region.to_lonlat(*tile)
                new.update(lon=round(float(lon), 5), lat=round(float(lat), 5))
                moved.append((i, tile, tuple(map(int, region.to_tile(*at)))))
        rows.append(new)
    return rows, moved
