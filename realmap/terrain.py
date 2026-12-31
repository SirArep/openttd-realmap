"""Real elevation to OpenTTD height levels."""
from __future__ import annotations

import numpy as np
from scipy.ndimage import binary_dilation, gaussian_filter, maximum_filter, minimum_filter

from .savegame import GRASS, ROCKS, ROUGH


def limit_slopes(h: np.ndarray) -> np.ndarray:
    """Lower tiles until neighbours differ by at most one level (the game's rule)."""
    h = h.astype(np.int16).copy()
    for axis in (0, 1):  # lowest h[j] + |i - j| along each axis gives the Manhattan cone
        a = np.moveaxis(h, axis, 0)
        for i in range(1, len(a)):
            np.minimum(a[i], a[i - 1] + 1, out=a[i])
        for i in range(len(a) - 2, -1, -1):
            np.minimum(a[i], a[i + 1] + 1, out=a[i])
    return h.astype(np.uint8)


def hill(h: np.ndarray, water: np.ndarray, x: int, y: int, level: int, x2: int | None = None, y2: int | None = None) -> np.ndarray:
    """Raise the ground to a level top at tile (x, y), or from there to (x2, y2), with slopes down to what is there."""
    x2, y2 = x if x2 is None else x2, y if y2 is None else y2
    i, j = np.ogrid[:h.shape[0], :h.shape[1]]
    away = np.maximum(np.maximum(x - i, i - x2 - 1), 0) + np.maximum(np.maximum(y - j, j - y2 - 1), 0)
    out = np.maximum(h.astype(int), level - away)
    if (out != h)[water].any():
        raise ValueError(f"a hill at {x}, {y} would reach into a river")
    return out.astype(h.dtype)


def fit_slopes(h: np.ndarray) -> np.ndarray:
    """Meet the slope rule by half lowering peaks and half raising valleys.

    Only lowering would flatten steep mountains. Both the lowest and the highest
    allowed surface obey the rule, and so does their average.
    """
    h = h.astype(int)
    top = int(h.max())
    raised = top - limit_slopes(top - h).astype(int)
    return ((limit_slopes(h).astype(int) + raised) // 2).astype(np.uint8)


def make_room(h: np.ndarray, towns) -> np.ndarray:
    """Even out the ground under towns, which otherwise get stuck on steep land."""
    h = h.astype(float)
    for (x, y), people in towns:
        r = people ** 0.5 / 6 + 3
        k = int(r * 2)
        win = np.s_[max(x - k, 0):min(x + k + 1, h.shape[0]), max(y - k, 0):min(y + k + 1, h.shape[1])]
        i, j = np.ogrid[win]
        d = np.hypot(i - x, j - y)
        level = np.median(h[win][d <= r])
        keep = np.clip((d - r) / r, 0, 1)  # flat inside r, untouched beyond 2r
        h[win] = np.where(h[win] > 0, np.maximum(1, level + (h[win] - level) * keep), 0)
    sea = h == 0
    out = fit_slopes(np.round(h))
    out[sea] = 0
    return limit_slopes(out)


PLOT = 5  # tiles; the largest built-in industry


def fixed_ground(h: np.ndarray, water: np.ndarray) -> np.ndarray:
    """Where levelling may not change anything: rivers with their banks, and the sea."""
    return binary_dilation(water, np.ones((3, 3))) | (h == 0)


def level_plot(h: np.ndarray, fixed: np.ndarray, x: int, y: int, size: int = PLOT) -> bool:
    """Level a plot with its first corner at (x, y), in place. False if that is impossible.

    Many industries need perfectly flat land. The ground around the plot rises or falls
    one level per tile, which keeps the slope rule. The plot is then marked as fixed.
    """
    core = np.s_[x:x + size + 1, y:y + size + 1]
    x0, y0 = max(x - 24, 0), max(y - 24, 0)
    win = np.s_[x0:x + size + 25, y0:y + size + 25]
    old = h[win].astype(int)
    i, j = np.ogrid[x0:x0 + old.shape[0], y0:y0 + old.shape[1]]
    dx = np.maximum(np.maximum(x - i, i - x - size), 0)
    dy = np.maximum(np.maximum(y - j, j - y - size), 0)
    edge = np.maximum(dx, dy)
    d = dx + dy if size == 1 else edge  # a summit may keep its steep corners
    stay = fixed[win] | (edge == 24)  # on long steep slopes a plot would move ground without end
    best = None
    for level in range(max(1, int(h[core].min())), int(h[core].max()) + 1):
        new = np.clip(old, level - d, level + d)
        changed = new != old
        if not (changed & stay).any() and (best is None or changed.sum() < best[0]):
            best = changed.sum(), new
    if best is None:
        return False
    h[win] = best[1]
    fixed[core] = True
    return True


def level_plots(h: np.ndarray, water: np.ndarray, sites, keep=None):
    """level_plot() for each site in turn; returns (heights, sites left as they were).

    keep: tiles whose ground must stay as it is.
    """
    h, fixed = h.copy(), fixed_ground(h, water)
    if keep is not None:
        for i, j in ((0, 0), (1, 0), (0, 1), (1, 1)):  # their four corners
            fixed |= np.roll(keep, (i, j), (0, 1))
    return h, [s for s in sites if not level_plot(h, fixed, *s)]


def surface(metres, heights, cover, trees_from=0.45, most_trees=4, rough_from=500,
            rocks_from=1250, rocks_full=1650, outcrops_from=700,
            snow_from=1350, snow_full=1700, seed=0):
    """Trees per tile (0-4), ground type and snow (0-4), [row, col], from land cover and height.

    Between rocks_from and rocks_full, forest gives way to rock. Steep slopes above
    outcrops_from have rocky patches. Bare land is rocky at any height. The game draws
    rocks as green land with grey stones, so only snow makes peaks stand out.
    """
    rng = np.random.default_rng(seed)
    noise = gaussian_filter(rng.random(metres.shape), 1.0)  # patches, not single specks
    noise = noise.argsort(axis=None).argsort().reshape(metres.shape) / metres.size
    tree = cover["tree"]
    trees = np.where(tree >= trees_from,
                     np.clip(np.ceil((tree - trees_from) / (1 - trees_from) * most_trees), 1, most_trees), 0)
    steep = (maximum_filter(heights, 5).astype(int) - minimum_filter(heights, 5)) >= 5
    rock = np.clip((metres - rocks_from) / (rocks_full - rocks_from), 0, 1)
    rock = np.maximum(rock, np.where(steep & (metres > outcrops_from), 0.2, 0))
    ground = np.where(noise < np.clip((metres - rough_from) / 600, 0, 0.7), ROUGH, GRASS)
    rocky = (noise < rock) | (cover["bare"] > 0.3)
    wet = cover.get("marsh", np.zeros_like(tree)) >= 0.2
    ground[wet] = ROUGH
    trees[wet] = noise[wet] > 0.9
    rocky &= ~wet
    ground[rocky] = ROCKS
    trees[rocky] = 0
    snow = np.clip(np.ceil((metres - snow_from) / (snow_full - snow_from) * 4 + (noise - 0.5) * 2), 0, 4)
    return trees.astype(np.uint8), ground.astype(np.uint8), snow.astype(np.uint8)


def levels(metres: np.ndarray, metres_per_level=40, smooth=0.8, max_level=60, lowest=None, sea=None) -> np.ndarray:
    """0 is sea, 1 the lowest land. Broad plains come out flat, mountains keep their shape.

    lowest: metres of level 1, and all land below it is level 1 too. sea: where it is (sea.py), if not everywhere at 0 m or less.
    """
    sea = metres <= 0 if sea is None else sea
    land = metres[~sea]
    base = lowest if lowest is not None else np.percentile(land, 1) if land.size else 0
    z = gaussian_filter(np.where(sea, 0, metres), smooth)
    h = np.clip(1 + (z - base) / metres_per_level, 1, max_level).round().astype(int)
    h = fit_slopes(h)
    h[sea] = 0
    return limit_slopes(h)  # down to the coast
