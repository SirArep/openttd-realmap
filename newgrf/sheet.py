"""Drawings enlarged on green, to look at: python newgrf/sheet.py out.png [what ...]

what: the name of a drawing, a region for all its own drawings, or region:name for one of them. Without it, all of the shared file.
A cover that is drawn for slopes comes in three of them.
"""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

import draw
import landscape

TIMES = 3


def whole(job):
    """All tiles of one item in one picture."""
    pics, _, long = draw.pictures(job)
    h, w = pics[0].shape
    out = np.zeros((h + 16 * (long - 1), w + 32 * (long - 1)), np.uint8)
    for t, p in enumerate(pics):
        view = out[16 * t:16 * t + h, 32 * (long - 1 - t):32 * (long - 1 - t) + w]
        view[p > 0] = p[p > 0]
    return out


def jobs(words):
    regions = {p.stem for p in (draw.HERE / "regions").glob("*.yaml")}
    out = []
    for word in words or [None]:
        key, _, name = (word or "").rpartition(":")
        key = key or (word if word in regions else None)
        have = draw.listed(key)
        names = list(have) if word is None or word == key else [name]
        if unknown := set(names) - set(have):
            sys.exit(f"{__doc__}\nunknown: {', '.join(unknown)}\nthere are: {', '.join([*have, *sorted(regions)])}")
        out += [(key, n, s) for n in names for s in ((0, 1, 6) if have[n][3] and key else (landscape.SLOPES[0],) if have[n][3] else (None,))]
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    with ProcessPoolExecutor() as pool:
        pics = list(pool.map(whole, jobs(sys.argv[2:])))
    cols = min(6, len(pics))
    wide, high = max(p.shape[1] for p in pics) + 8, max(p.shape[0] for p in pics) + 8
    page = np.full((-(-len(pics) // cols) * high, cols * wide, 3), (64, 100, 36), np.uint8)
    for k, p in enumerate(pics):
        y, x = (k // cols + 1) * high - p.shape[0], k % cols * wide + (wide - p.shape[1]) // 2
        page[y:y + p.shape[0], x:x + p.shape[1]][p > 0] = draw.PALETTE[p[p > 0]]
    Image.fromarray(page).resize((page.shape[1] * TIMES, page.shape[0] * TIMES), 0).save(sys.argv[1])
