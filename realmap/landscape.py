"""Vineyards, reeds, dry steppe and mountain pastures on a finished map: objects that anything can be built over."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import savegame as sg

VINES, REEDS, PUSZTA, WELL, CATTLE = (27, 28), (29, 30, 31), (32, 33), 34, 35
SHEEP, HAY, HUT = 36, 37, 38  # numbers in newgrf/realmap-objects.grf
TOWN, INDUSTRY = 5, 3  # tiles to keep away from: towns cannot remove any object, and farms want room for fields
FIELDS = 3  # ground of a clear tile
PASTURE_APART = 4  # tiles between flocks, hay stacks and huts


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


def lay(tiles, wanted: dict[str, np.ndarray], seed=0) -> list[tuple[int, int, int]]:
    """What to put where on this map: (x, y, number of the object)."""
    t = {k: v.T for k, v in tiles.items()}
    kind, h = sg.tile_types(t), t["height"].astype(int)
    rng = np.random.default_rng(seed)

    def near(types, tiles):
        return ndi.binary_dilation(np.isin(kind, types), np.ones((2 * tiles + 1,) * 2))
    clear = (kind == sg.TT_CLEAR) & (t["m5"] >> 2 & 7 < FIELDS) | (kind == sg.TT_TREES)
    free = clear & (t["type"] & 0x0C == 0) & ~near((sg.TT_HOUSE,), TOWN) & ~near((sg.TT_INDUSTRY,), INDUSTRY)
    free &= ~near((sg.TT_ROAD, sg.TT_TUNNELBRIDGE), 1)
    level = np.zeros(h.shape, bool)
    level[:-1, :-1] = (h[:-1, :-1] == h[1:, :-1]) & (h[:-1, :-1] == h[:-1, 1:]) & (h[:-1, :-1] == h[1:, 1:])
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
