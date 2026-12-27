import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "newgrf"))
from solid import Solid  # noqa: E402


def test_a_round_floor_shows_its_top():
    c = Solid(40, 40)
    c.body([(0, 5), (4, 5)], (200, 200, 200))
    cover, _ = c.picture()
    rows, cols = np.nonzero(cover > 0.5)
    assert 26 <= np.ptp(cols) <= 30  # 5 units are 14 pixels to each side
    assert 16 <= np.ptp(rows) <= 20  # half as deep, and 4 high


def test_what_is_nearer_covers_what_is_behind():
    c = Solid(40, 40)
    c.box(2, 4, -2, 2, 0, 9, (200, 0, 0))
    c.box(-4, -2, -2, 2, 0, 9, (0, 0, 200))
    cover, rgb = c.picture()
    assert rgb[24 - 4 + 3, 18, 0] > rgb[24 - 4 + 3, 18, 2]


def test_the_left_wall_is_the_lighter_one():
    c = Solid(40, 40)
    c.box(-3, 3, -3, 3, 0, 12, (200, 200, 200))
    _, rgb = c.picture()
    assert rgb[24, 16, 0] > rgb[24, 24, 0] + 20
