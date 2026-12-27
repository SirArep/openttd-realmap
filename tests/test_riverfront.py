import numpy as np
from scipy.ndimage import label

from realmap import riverfront
from realmap.rivers import allowed


def test_all_bridges_cross_the_same_width_from_level_banks():
    n = 128
    h, water = np.full((n, n), 5), np.zeros((n, n), bool)
    for x in range(n):  # a river in big zigzags
        water[x, 50 + x // 16 * 8 - 24:54 + x // 16 * 8 - 24] = True
    h[water] = 4
    for x in range(15, 127, 16):
        water[x, 50 + x // 16 * 8 - 24:62 + x // 16 * 8 - 24] = True
    h[water] = 4
    courses = np.array([(x + 0.5, 52.0 + x // 16 * 8 - 24, 0, 1) for x in range(n)])
    spec = {"river": "R", "start": [40, 42], "end": [66, 58], "width": 4, "island": [43, 46],
            "bridges": {"A": 42, "B": 48, "C": 52, "D": 60}, "centre": [55, 70], "other": [50, 35], "tunnel": {"bridge": "B", "mouths": [38, 36]}}
    h2, wet, line, build = riverfront.shape(spec, h, water, courses, {"R": 0})
    for _, x, a, b in build["spans"]:
        assert wet[x, a + 1:b].all() and b - a == 5 and not wet[x, a] and not wet[x, b]
        assert np.ptp(h2[x:x + 2, a - 2:b + 4]) == 0
    assert (abs(np.diff(h2.astype(int), axis=0)) <= 1).all() and (abs(np.diff(h2.astype(int), axis=1)) <= 1).all()
    assert (wet[40:67] <= allowed(h2)[40:67]).all()
    assert build["park"].sum() == 8 and not wet[build["park"]].any()
    for x, y, x2, y2 in build["roads"]:
        assert not wet[min(x, x2):max(x, x2) + 1, min(y, y2):max(y, y2) + 1].any()
    assert label(wet[39:68], np.ones((3, 3)))[1] == 1
    x, street, near, far = build["tunnel"]
    assert (x, near, far) == (48, 38, 36) and street == next(a for _, row, a, _ in build["spans"] if row == 48) - 2
    assert (h2[48, near:street + 1] == h2[49, near:street + 1]).all()  # no slant on the way up
