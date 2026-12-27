import numpy as np
import pytest

from realmap import railland, terrain

TOWNS = {"Town": (18, 10)}
SPEC = {"Main": {"town": "Town", "along": "y", "tracks": [2, 7], "from": 10, "to": 35, "streets": [28], "beside": [1]}}


def test_a_plot_is_level_and_streets_cross_only_the_way_out():
    h = np.tile(np.minimum(np.arange(64) // 6 + 1, 5), (64, 1)).astype(np.uint8)  # rises along the tracks
    shaped, land = railland.shape(SPEC, h, np.zeros((64, 64), bool), TOWNS)
    x, y = np.nonzero(land.all)
    assert len(np.unique(shaped[x.min():x.max() + 2, y.min():y.max() + 2][land.all[x.min():x.max() + 2, y.min():y.max() + 2]])) == 1
    assert land.plain.sum() == 6 * (railland.PLATFORMS + railland.THROAT)
    assert not land.all[:, 38].any() and land.line["y"][22:24, 39].all() and not land.line["x"].any()
    for x, y, x2, y2 in land.streets:
        assert x <= x2 and y <= y2 and not land.all[x:x2 + 1, y:y2 + 1].any()
    assert max(abs(np.diff(shaped.astype(int), axis=a)).max() for a in (0, 1)) <= 1


def test_a_plot_in_a_river_is_refused():
    water = np.zeros((64, 64), bool)
    water[22, 30] = True
    with pytest.raises(ValueError, match="Main"):
        railland.shape(SPEC, np.ones((64, 64), np.uint8), water, TOWNS)


def test_a_crossing_is_level_with_the_river_on_both_banks():
    heights, water = np.full((64, 64), 3, np.uint8), np.zeros((64, 64), bool)
    water[:, 30:33] = True
    heights[:, 27:37] = 2
    heights[:, 28:36] = 1
    bridge = {"Bridge": {"town": "Town", "along": "y", "tracks": [2, 3], "from": 10, "to": 32, "streets": [15]}}
    h, land = railland.shape({}, heights, water, TOWNS, bridge)
    assert (h[20:23, 20:44] == 1).all()
    assert land.line["y"][20:22, 20:25].all() and not land.line["y"][:, 25].any()  # a gap for the street
    assert not (land.all & water).any() and land.line["y"][20:22, 33:43].all()


def test_a_raised_crossing_slopes_down_to_the_river():
    heights, water = np.full((64, 64), 3, np.uint8), np.zeros((64, 64), bool)
    water[:, 30:33] = True
    heights[:, 27:37] = 2
    heights[:, 28:36] = 1
    bridge = {"Bridge": {"town": "Town", "along": "y", "tracks": [2, 3], "from": 5, "to": 34, "streets": [], "up": 1}}
    h, land = railland.shape({}, heights, water, TOWNS, bridge)
    assert (h[20:23, 15:30] == 2).all() and (h[20:23, 30:34] == 1).all() and (h[20:23, 34:46] == 2).all()


def test_industries_do_not_move_the_ground_of_a_station():
    h = np.full((64, 64), 3, np.uint8)
    h[:, 30:] = 4
    keep = np.zeros((64, 64), bool)
    keep[20:40, 34:36] = True
    out, _ = terrain.level_plots(h, np.zeros((64, 64), bool), [(28, 27)], keep)
    assert (out[20:41, 34:37] == h[20:41, 34:37]).all()
