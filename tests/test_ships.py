import numpy as np

from realmap import savegame as sg, ships


def two_lakes(middle):
    """Two lakes with a strip of three tiles between them, made of `middle`: (type, m5, height of its corners)."""
    n = 64
    t = {"type": np.full((n, n), sg.TT_CLEAR << 4, np.uint8), "m5": np.zeros((n, n), np.uint8), "height": np.ones((n, n), np.uint8)}
    t["type"][10:50, 5:28] = t["type"][10:50, 31:55] = sg.TT_WATER << 4
    kind, m5, height = middle
    t["type"][30, 28:31], t["m5"][30, 28:31] = kind << 4, m5
    t["height"][30, 29] = height
    return ships.waters(t)


GAP = {"Gap": (29, 30)}


def test_open_water_and_a_lock_join_two_lakes():
    for middle in ((sg.TT_WATER, 0, 1), (sg.TT_WATER, 2 << 4, 1), (sg.TT_WATER, 2 << 4 | 1 << 6, 2)):
        label = two_lakes(middle)
        lines = ships.report(label, {"River": np.array([[29, 30], [20, 30]])}, {"Town": (3, 30), "Far": (60, 60)}, GAP)
        assert len(lines) == 1 and "River" in lines[0] and "Town" in lines[0] and "Far" not in lines[0]


def test_a_beach_between_them_closes_the_gap():
    lines = ships.report(two_lakes((sg.TT_WATER, 1 << 4, 2)), {}, {}, GAP)
    assert len(lines) == 3 and "Gap is closed" in lines[2]


def test_a_gap_away_from_the_water_is_named():
    assert "no open water" in ships.report(two_lakes((sg.TT_CLEAR, 0, 1)), {}, {}, {"Gap": (60, 60)})[-1]
