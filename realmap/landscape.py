"""Vineyards, reeds, dry steppe and mountain pastures on a finished map: objects that anything can be built over.

A region can have more, from drawings of its own: `own:` under `landscape:`, see OWN.
"""
from __future__ import annotations

import zlib

import numpy as np
from scipy import ndimage as ndi

from . import savegame as sg

VINES, REEDS, PUSZTA, WELL, CATTLE = (27, 28), (29, 30, 31), (32, 33), 34, 35
SHEEP, HAY, HUT = 36, 37, 38  # numbers in newgrf/realmap-objects.grf
TOWN, INDUSTRY = 5, 3  # tiles to keep away from: towns cannot remove any object, and farms want room for fields
FIELDS = 3  # ground of a clear tile
PASTURE_APART = 4  # tiles between flocks, hay stacks and huts
SHARED = {"vines_x": 27, "vines_y": 28, "reeds_1": 29, "reeds_2": 30, "reeds_3": 31, "puszta_1": 32, "puszta_2": 33, "well": 34, "cattle": 35,
          "sheep": 36, "hay": 37, "hut": 38}
ON_SLOPES = {"vines_x", "vines_y", "sheep", "hay"}
# How a landscape of the region's own may grow, and the settings of each with their defaults
OWN = {"real": {"tags": None, "from": 0.05, "tiles": (0, 300)},  # where OpenStreetMap has it: share of a tile; least and most per place
       "patches": {"land": ("grass",), "share": 0.5},  # wide patches on this land cover, denser towards the middle of each place
       "scattered": {"land": ("grass",), "apart": 5}}  # single things so many tiles apart
ANY = {"designs", "grow", "places", "below", "above"}  # below, above: metres over the sea


def _noise(shape, sigma, seed):
    a = ndi.gaussian_filter(np.random.default_rng(seed).random(shape), sigma)
    return a.argsort(axis=None).argsort().reshape(shape) / a.size


def within(region, places: dict) -> dict[str, np.ndarray]:
    """{name: distance in km of each tile from its centre, as a share of its radius}; places: {name: [longitude, latitude, km]}."""
    i, j = np.ogrid[:region.rows, :region.cols]
    out = {}
    for name, (lon, lat, km) in places.items():
        x, y = region.to_tile(lon, lat)
        out[name] = np.hypot(i - x, j - y) * region.km / km
    return out


def choose(region, spec: dict, vines, cover, water, seed=0) -> dict[str, np.ndarray]:
    """Where each of them is wanted, as masks [x, y]: vines, reeds, puszta and pasture."""
    (least, most), wanted = spec.get("vineyard_tiles", (30, 300)), np.zeros(vines.shape, bool)
    vines = ndi.gaussian_filter(vines, 0.8)  # whole slopes, not single tiles
    for away in within(region, spec.get("vineyards") or {}).values():
        share = np.where((away <= 1.1) & ~water, vines, 0)
        order = np.argsort(-share, axis=None)[:most]
        got = share.ravel()[order]
        wanted.ravel()[order[(got >= spec.get("vineyard_from", 0.05)) | (np.arange(len(order)) < least) & (got > 0.03)]] = True
    reeds = (cover["marsh"] >= spec.get("reeds_from", 0.5)) & ~water
    patches, puszta = _noise(vines.shape, 2.2, seed), np.zeros(vines.shape, bool)
    for away in within(region, spec.get("puszta") or {}).values():
        puszta |= (cover["grass"] >= 0.6) & (patches > 0.35 + 0.5 * np.clip(away, 0, None) ** 3) & (away <= 1)
    pasture = np.zeros(vines.shape, bool)
    for away in within(region, spec.get("pastures") or {}).values():
        pasture |= (cover["grass"] >= 0.6) & (away <= 1)
    return {"vines": wanted, "reeds": reeds, "puszta": puszta & ~reeds & ~water, "pasture": pasture & ~reeds & ~water}


def rules(spec: dict | None) -> dict[str, dict]:
    """The landscapes of the region's own, checked and with their defaults."""
    out = {}
    for name, rule in ((spec or {}).get("own") or {}).items():
        grow = rule.get("grow")
        if grow not in OWN:
            raise ValueError(f"landscape {name}: grow must be one of {', '.join(OWN)}, not {grow}")
        if wrong := set(rule) - ANY - set(OWN[grow]):
            raise ValueError(f"landscape {name}: {', '.join(sorted(wrong))} means nothing to {grow}")
        if missing := {"designs", "places"} - set(rule) | ({"tags"} - set(rule) if grow == "real" else set()):
            raise ValueError(f"landscape {name} lacks {', '.join(sorted(missing))}")
        out[name] = {**OWN[grow], **rule}
    return out


def choose_own(region, spec: dict, real: dict[str, np.ndarray], cover, water, metres=None, seed=0) -> dict[str, np.ndarray]:
    """Where each landscape of the region's own is wanted, as masks [x, y]. real: share of each tile, for those that grow so."""
    out = {}
    for name, rule in rules(spec).items():
        mask = np.zeros(water.shape, bool)
        fits = ~water
        if metres is not None:
            fits = fits & (metres <= rule.get("below", np.inf)) & (metres >= rule.get("above", -np.inf))
        if rule["grow"] == "real":
            (least, most), share = rule["tiles"], ndi.gaussian_filter(real[name], 0.8)
            for away in within(region, rule["places"]).values():
                here = np.where((away <= 1.1) & fits, share, 0)
                order = np.argsort(-here, axis=None)[:most]
                got = here.ravel()[order]
                mask.ravel()[order[(got >= rule["from"]) | (np.arange(len(order)) < least) & (got > 0.6 * rule["from"])]] = True
        else:
            fits = fits & (sum(cover[k] for k in rule["land"]) >= 0.6)
            patches = _noise(water.shape, 2.2, [seed, zlib.crc32(name.encode())])
            for away in within(region, rule["places"]).values():
                dense = patches > 1 - rule["share"] * (1 - np.clip(away, 0, 1) ** 3) if rule["grow"] == "patches" else True
                mask |= fits & dense & (away <= 1)
        out[name] = mask
    return out


def numbers(rule: dict, own) -> list[tuple]:
    """The designs of a landscape: (number for towers.cover, may it lie on slopes)."""
    out = []
    for name in rule["designs"]:
        if own and own.items.get(name, {}).get("kind") == "cover":
            out.append((own.number(name), own.items[name].get("slopes", False)))
        elif name in SHARED:
            out.append((SHARED[name], name in ON_SLOPES))
        else:
            raise ValueError(f"no landscape is drawn under the name {name!r}; there are {', '.join([*(own.items if own else ()), *SHARED])}")
    return out


def lay_own(tiles, spec: dict, wanted: dict[str, np.ndarray], before: list, own=None, seed=0) -> dict[str, list[tuple]]:
    """What the region's own landscapes add on this map: {name: [(x, y, number)]}. before: what lies there already, from lay()."""
    t = {k: v.T for k, v in tiles.items()}
    free, level = _free(t)
    grass = (sg.tile_types(t) == sg.TT_CLEAR) & (t["m5"] >> 2 & 7 < 2)  # neither rocks nor woods
    for x, y, _ in before:
        free[x, y] = False
    out = {}
    for name, rule in rules(spec).items():
        rng, designs, rows, placed = np.random.default_rng([seed, zlib.crc32(name.encode())]), numbers(rule, own), [], np.zeros(free.shape, bool)
        spots, gap = np.argwhere(wanted[name] & free & (grass if rule["grow"] == "scattered" else True)), rule.get("apart", 0)
        for x, y in rng.permutation(spots) if gap else spots:
            fit = [n for n, slopes in designs if slopes or level[x, y]]
            if not fit or gap and placed[max(x - gap + 1, 0):x + gap, max(y - gap + 1, 0):y + gap].any():
                continue
            rows.append((int(x), int(y), fit[int(rng.integers(len(fit)))]))
            placed[x, y], free[x, y] = True, False
        out[name] = rows
    return out


def _free(t) -> tuple[np.ndarray, np.ndarray]:
    """Tiles where a cover may lie, and those that are level. t: tiles as [x, y]."""
    kind, h = sg.tile_types(t), t["height"].astype(int)

    def near(types, tiles):
        return ndi.binary_dilation(np.isin(kind, types), np.ones((2 * tiles + 1,) * 2))
    clear = (kind == sg.TT_CLEAR) & (t["m5"] >> 2 & 7 < FIELDS) | (kind == sg.TT_TREES)
    free = clear & (t["type"] & 0x0C == 0) & ~near((sg.TT_HOUSE,), TOWN) & ~near((sg.TT_INDUSTRY,), INDUSTRY)
    free &= ~near((sg.TT_ROAD, sg.TT_TUNNELBRIDGE), 1)
    level = np.zeros(h.shape, bool)
    level[:-1, :-1] = (h[:-1, :-1] == h[1:, :-1]) & (h[:-1, :-1] == h[:-1, 1:]) & (h[:-1, :-1] == h[1:, 1:])
    return free, level


def lay(tiles, wanted: dict[str, np.ndarray], seed=0) -> list[tuple[int, int, int]]:
    """What to put where on this map: (x, y, number of the object)."""
    t = {k: v.T for k, v in tiles.items()}
    kind, h = sg.tile_types(t), t["height"].astype(int)
    rng = np.random.default_rng(seed)
    free, level = _free(t)
    out = []
    way = _noise(h.shape, 3, seed + 1) > 0.5  # neighbouring vineyards run the same way
    for x, y in np.argwhere(wanted["vines"] & free):
        out.append((int(x), int(y), VINES[int(way[x, y])]))
    for name, numbers in (("reeds", REEDS), ("puszta", PUSZTA)):
        for x, y in np.argwhere(wanted[name] & free & level & ~wanted["vines"]):
            out.append((int(x), int(y), int(rng.choice(numbers))))
    # Now and then a well or a herd, well apart
    steppe = [k for k, p in enumerate(out) if p[2] in PUSZTA]
    placed: list = []
    for k in rng.permutation(steppe):
        x, y, _ = out[k]
        if all(max(abs(x - i), abs(y - j)) > 6 for i, j in placed):
            out[k] = (x, y, CATTLE if len(placed) % 2 else WELL)
            placed.append((x, y))
    # Flocks, hay and now and then a hut, scattered over open grass
    taken = np.zeros(h.shape, bool)
    taken[tuple(np.array([p[:2] for p in out], int).reshape(-1, 2).T)] = True
    open_grass = free & (kind == sg.TT_CLEAR) & (t["m5"] >> 2 & 7 < 2) & ~taken  # neither rocks nor woods
    placed, huts = [], []
    for x, y in rng.permutation(np.argwhere(wanted.get("pasture", taken & False) & open_grass)):
        if any(max(abs(x - i), abs(y - j)) < PASTURE_APART for i, j in placed):
            continue
        hut = level[x, y] and all(max(abs(x - i), abs(y - j)) > 12 for i, j in huts)
        if hut:
            huts.append((x, y))
        out.append((int(x), int(y), HUT if hut else SHEEP if len(placed) % 2 else HAY))
        placed.append((x, y))
    return out
