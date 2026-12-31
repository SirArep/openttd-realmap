"""Famous buildings: `landmarks:` in region.yaml. They are set down before the towns grow around them."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

NAMES = ("parliament", "buda_castle", "esztergom", "pannonhalma", "debrecen", "szeged", "eger", "stephansdom", "riesenrad", "schonbrunn",
         "bratislava", "spis", "kosice", "wawel", "graz", "timisoara", "petrovaradin", "palanok")
FIRST = 9  # number of the first one in newgrf/realmap-objects.grf
# Drawn later: numbers may never change, so these come after everything else in the file. Same order as MORE in newgrf/landmarks.py.
MORE: tuple[str, ...] = ()
MORE_FIRST = 39
NUMBER = {**{n: FIRST + i for i, n in enumerate(NAMES)}, **{n: MORE_FIRST + i for i, n in enumerate(MORE)}}
LONG = {"parliament": 2, "buda_castle": 2, "schonbrunn": 2}  # tiles along x; the others stand on one


def design(name: str, own=None):
    """(number, tiles long) of a design: of the region's own (a drawings.Own), or of those for everybody."""
    if own and own.items.get(name, {}).get("kind") == "landmark":
        return own.number(name), own.items[name].get("long", 1)
    if name not in NUMBER:
        raise ValueError(f"no landmark is drawn under the name {name!r}; there are {', '.join([*(own.items if own else ()), *NUMBER])}")
    return NUMBER[name], LONG.get(name, 1)


def place(region, specs: dict, nearby, heights, water, towns: dict[str, tuple[int, int]], taken, reach=9, own=None) -> tuple[list[dict], list[str]]:
    """A level, dry and free place for each, near where it belongs. Returns (landmarks, names of those without one).

    at: longitude and latitude; high: look for the highest place around; tile: put by hand, no search.
    towns: their centres, whose own streets need room. taken: tiles to leave alone.
    """
    h = heights.astype(int)
    level = np.zeros(h.shape, bool)
    level[:-1, :-1] = (h[:-1, :-1] == h[1:, :-1]) & (h[:-1, :-1] == h[:-1, 1:]) & (h[:-1, :-1] == h[1:, 1:])
    shore = ndi.binary_dilation(water, np.ones((3, 3)))
    ok = level & ~taken & ~water & (h > 0)  # the sea comes over land at its own height
    for x, y in towns.values():  # the first streets run along x and y through the centre
        ok[max(x - 4, 0):x + 5, y] = ok[x, max(y - 4, 0):y + 5] = False
    out, failed = [], []
    for name, s in specs.items():
        number, n = design(s["design"], own)
        if "tile" in s:
            best = tuple(s["tile"])
        else:
            real = np.array(region.to_tile(*s["at"]), float) + 0.5
            tx, ty = nearby.tile(real)
            best, least = None, np.inf
            for x in range(max(tx - reach, 2), min(tx + reach + 1, h.shape[0] - n - 2)):
                for y in range(max(ty - reach, 2), min(ty + reach + 1, h.shape[1] - 3)):
                    if ok[x:x + n, y].all() and np.ptp(h[x:x + n + 1, y:y + 2]) == 0:
                        cost = np.hypot(x + (n - 1) / 2 - tx, y - ty) + shore[x:x + n, y].any() - (2.5 * h[x, y] if s.get("high") else 0)
                        cost += 0 if nearby.detour(real, np.array([x + 0.5, y + 0.5])) == 0 else np.inf
                        if cost < least:
                            best, least = (x, y), cost
        if best is None:
            failed.append(name)
            continue
        x, y = best
        if water[x:x + n, y].any() or h[x, y] == 0 or np.ptp(h[x:x + n + 1, y:y + 2]):
            raise ValueError(f"{name}: the ground at {x}, {y} is not level and dry")
        ok[max(x - 1, 0):x + n + 1, max(y - 1, 0):y + 2] = False  # streets fit between two of them
        out.append({"name": name, "at": (int(x), int(y)), "number": number, "long": n})
    return out, failed


def view(placed: list[dict], shape, free=2) -> np.ndarray:
    """The tiles in front of them, as the game looks at them, where trees would hide them."""
    out = np.zeros(shape, bool)
    for p in placed:
        x, y = p["at"]
        out[x:x + p["long"] + free, y:y + 1 + free] = True
    return out
