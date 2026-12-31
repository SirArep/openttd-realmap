"""Put radio and television towers on a finished map.

Scripts cannot build transmitters, so they are written into the save. The game has one design; the
others come from newgrf/realmap-objects.grf, or from the region's own file (drawings.py). A player without that file sees the game's own instead.
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import savegame as sg, terrain
from .drawings import SHARED_ID

HAND_PICKED = 9999  # as height, so that they come first
DESIGNS = {"mast": None, "lakihegy": 0, "concrete": 1, "danube": 2, "kamzik": 3, "lattice": 4, "szechenyi": 8}  # number in the file


def choose(region, found: list[dict], least=60, apart=10, known=None, tile=None) -> list[dict]:
    """The towers to show: those in `known` first, then the tallest, some tiles apart.

    known: {name: {at: [lon, lat], design}}, and optionally tile: [x, y] to put it by hand.
    The design replaces the one guessed from the tags. high: true looks for the top of its mountain.
    tile: from a real position in tiles to the one on the map (Nearby.tile); as it is, by default.
    least: metres; lower ones count only if they are notable enough for Wikidata.
    """
    rows = [{"name": n, "lon": t["at"][0], "lat": t["at"][1], "design": t["design"], "metres": HAND_PICKED, "put": t.get("tile"), "high": t.get("high", False)} for n, t in (known or {}).items()]
    rows += sorted(({**t, "design": t["kind"]} for t in found if t["metres"] >= least or t["known"]), key=lambda t: -t["metres"])
    out = []
    for t in rows:
        x, y = real = tuple(map(int, region.to_tile(t["lon"], t["lat"])))
        if t.get("put"):
            x, y = t["put"]
        elif tile and 0 <= x < region.rows and 0 <= y < region.cols:
            x, y = tile((x + 0.5, y + 0.5))
        if not (12 <= x < region.rows - 12 and 12 <= y < region.cols - 12):
            continue
        if all(np.hypot(x - i, y - j) >= apart for o in out for i, j in (o["tile"], o["real"])):
            out.append({**t, "tile": (x, y), "real": real})
    return out


def summits(chosen: list[dict], heights, water, taken, near=6) -> np.ndarray:
    """Make room for one tile on the mountain top of each tower marked `high`, as steep peaks have no level ground. Returns the heights.

    taken: tiles whose ground must stay as it is. The towers get their tile as if it were chosen by hand.
    """
    h, fixed = heights.copy(), terrain.fixed_ground(heights, water)
    for i, j in ((0, 0), (1, 0), (0, 1), (1, 1)):
        fixed |= np.roll(taken, (i, j), (0, 1))
    for t in chosen:
        if not t.get("high") or t.get("put"):
            continue
        x, y = t["tile"]
        spots = [(i, j) for i in range(x - near, x + near + 1) for j in range(y - near, y + near + 1) if np.hypot(i - x, j - y) <= near and not fixed[i:i + 2, j:j + 2].any()]
        for i, j in sorted(spots, key=lambda s: np.hypot(s[0] - x, s[1] - y) - 2.0 * h[s[0]:s[0] + 2, s[1]:s[1] + 2].mean()):
            if terrain.level_plot(h, fixed, i, j, 1):
                t["put"] = t["tile"] = (i, j)
                break
    return h


def _picked(t):
    return t["metres"] == HAND_PICKED and not t.get("high")


def sites(tiles, chosen: list[dict], near=6, far=14) -> list[dict]:
    """A free, level tile for each, near its place and preferably on high ground.

    Adds `at`. Never crosses water: a tower belongs to its bank or island. Drops those without a
    tile. The hand-picked ones may stand further away, but are not drawn up the hills.
    """
    t = {k: v.T for k, v in tiles.items()}
    h, kind = t["height"].astype(int), sg.tile_types(t)
    level = np.zeros(h.shape, bool)
    level[:-1, :-1] = (h[:-1, :-1] == h[1:, :-1]) & (h[:-1, :-1] == h[:-1, 1:]) & (h[:-1, :-1] == h[1:, 1:])
    free = level & np.isin(kind, (sg.TT_CLEAR, sg.TT_TREES)) & (t["type"] & 0x0C == 0)
    # Nobody can remove a tower, so it must not stand in the way at the end of a street.
    free &= ~ndi.binary_dilation(np.isin(kind, (sg.TT_ROAD, sg.TT_TUNNELBRIDGE)), ndi.generate_binary_structure(2, 1))
    dry = ~np.isin(kind, (sg.TT_WATER, sg.TT_VOID))
    out = []
    for c in chosen:
        x, y = c["tile"]
        best, reach, climb = None, *((far, 0.5) if _picked(c) else (near, 2))
        x0, y0 = max(x - reach - 4, 0), max(y - reach - 4, 0)
        bank, _ = ndi.label(dry[x0:x + reach + 5, y0:y + reach + 5])  # pieces of land around it
        i, j = np.nonzero(bank)
        if not len(i):
            continue
        k = np.hypot(i + x0 - x, j + y0 - y).argmin()
        bank = bank == bank[i[k], j[k]]
        for i in range(x - reach, x + reach + 1):
            for j in range(y - reach, y + reach + 1):
                away = np.hypot(i - x, j - y)
                if free[i, j] and bank[i - x0, j - y0] and away <= reach and (best is None or away - climb * h[i, j] < best[0]):
                    best = away - climb * h[i, j], (i, j)
        if best:
            free[best[1]] = False
            out.append({**c, "at": best[1]})
    return out


def pinned(tiles, chosen: list[dict]) -> list[dict]:
    """Those with a place chosen by hand, with `at`. The ground must be level there."""
    h, out = tiles["height"].T, [{**c, "at": tuple(c["tile"])} for c in chosen if c.get("put")]
    for c in out:
        x, y = c["at"]
        if np.ptp(h[x:x + 2, y:y + 2]) or sg.tile_types(tiles)[y, x] not in (sg.TT_CLEAR, sg.TT_TREES):
            raise ValueError(f"{c['name']}: tile {x}, {y} is not level and free")
    return out


def design(name: str, own=None):
    """The number of a design: of the region's own (a drawings.Own), or of those for everybody."""
    if own and own.items.get(name, {}).get("kind") == "tower":
        return own.number(name)
    if name not in DESIGNS:
        raise ValueError(f"no radio tower looks like {name!r}; there are {', '.join([*DESIGNS, *(own.items if own else ())])}")
    return DESIGNS[name]


def build(save: sg.Savegame, tiles, placed: list[dict], seed=0, own=None) -> None:
    """Write the towers, as BuildObject() in object_cmd.cpp would. Call set_tiles() afterwards."""
    _write(save, tiles, [(*p["at"], design(p["design"], own)) for p in placed], seed)


def lay_land(save: sg.Savegame, tiles, land, seed=0) -> None:
    """Cover the ground kept for stations (a railland.Land). Call set_tiles() afterwards."""
    _write(save, tiles, [(int(x), int(y), number) for mask, number in ((land.plain, 5), (land.line["x"], 6), (land.line["y"], 7))
                         for x, y in np.argwhere(mask)], seed)


def set_down(save: sg.Savegame, tiles, landmarks: list[dict], seed=0) -> None:
    """Famous buildings (landmarks.place). Call set_tiles() afterwards."""
    _write(save, tiles, [(*p["at"], p["number"], p["long"]) for p in landmarks], seed)


def cover(save: sg.Savegame, tiles, covers, seed=0) -> None:
    """Vineyards and the like (landscape.lay). Call set_tiles() afterwards."""
    _write(save, tiles, covers, seed)


def settle(save: sg.Savegame) -> None:
    """Give every object to the nearest town, once all towns are there."""
    n = save.size[0]
    towns = np.array([(i, c["xy"] % n, c["xy"] // n) for i, c in save.table("CITY").items()])
    save.patch_all("OBJS", "town", lambda o: 1 + int(towns[np.abs(towns[:, 1:] - (o["location.tile"] % n, o["location.tile"] // n)).sum(1).argmin(), 0]))


def _write(save, tiles, rows_in, seed) -> None:
    """rows_in: x, y, number in the shared file or (ID of another file, number in it) or None for the game's own mast[, tiles long]."""
    known = {(r["grfid"], r["entity_id"]): i for i, r in save.table("OBID").items()}  # what the files call it -> what this save does
    n = save.size[0]
    if not rows_in:
        return
    town = min(save.table("CITY"))
    date, rng = save.table("DATE")[0]["date"], np.random.default_rng(seed)
    first, rows = max(save.table("OBJS"), default=-1) + 1, []
    for k, (x, y, number, *long) in enumerate(rows_in, first):
        long = long[0] if long else 1
        rows.append({"location.tile": y * n + x, "location.w": long, "location.h": 1, "build_date": date,
                     "town": 1 + town,  # until settle()
                     "colour": int(rng.integers(16)), "view": 0, "type": 0 if number is None else known[number if isinstance(number, tuple) else (SHARED_ID, number)]})
        for i in range(x, x + long):
            tiles["type"][y, i] = sg.TT_OBJECT << 4 | tiles["type"][y, i] & 0x03
            tiles["m1"][y, i] = 3 << 5 | sg.OWNER_NONE  # water class "invalid": on land
            tiles["m2"][y, i], tiles["m3"][y, i] = k & 0xFFFF, rng.integers(256)
            tiles["m6"][y, i] &= 0x03
            for f in ("m4", "m5", "m7", "m8"):
                tiles[f][y, i] = 0
    save.append("OBJS", rows)
