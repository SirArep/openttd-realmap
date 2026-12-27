"""Drawings enlarged on green, to look at: python newgrf/sheet.py out.png [name ...]; without names, all of them."""
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image

import draw
import landscape

TIMES = 3


def whole(number):
    """All tiles of one item in one picture."""
    name = draw.items()[number][0]
    pics, _, long = draw.pictures((number, landscape.SLOPES[0] if name.startswith(("vines", "sheep", "hay")) else None))
    h, w = pics[0].shape
    out = np.zeros((h + 16 * (long - 1), w + 32 * (long - 1)), np.uint8)
    for t, p in enumerate(pics):
        view = out[16 * t:16 * t + h, 32 * (long - 1 - t):32 * (long - 1 - t) + w]
        view[p > 0] = p[p > 0]
    return out


if __name__ == "__main__":
    names = [i[0] for i in draw.items()]
    unknown = set(sys.argv[2:]) - set(names)
    if len(sys.argv) < 2 or unknown:
        sys.exit(f"{__doc__}\nunknown: {', '.join(unknown)}\nthere are: {', '.join(names)}")
    with ProcessPoolExecutor() as pool:
        pics = list(pool.map(whole, [names.index(n) for n in sys.argv[2:] or names]))
    cols = min(6, len(pics))
    wide, high = max(p.shape[1] for p in pics) + 8, max(p.shape[0] for p in pics) + 8
    page = np.full((-(-len(pics) // cols) * high, cols * wide, 3), (64, 100, 36), np.uint8)
    for k, p in enumerate(pics):
        y, x = (k // cols + 1) * high - p.shape[0], k % cols * wide + (wide - p.shape[1]) // 2
        page[y:y + p.shape[0], x:x + p.shape[1]][p > 0] = draw.PALETTE[p[p > 0]]
    Image.fromarray(page).resize((page.shape[1] * TIMES, page.shape[0] * TIMES), 0).save(sys.argv[1])
