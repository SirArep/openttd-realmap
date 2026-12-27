import numpy as np
import pytest

from realmap import railland, terrain

TOWNS = {"Town": (18, 10)}
SPEC = {"Main": {"town": "Town", "along": "y", "tracks": [2, 7], "from": 10, "to": 35, "streets": [28], "beside": [1]}}


def slopes(h):
    return max(abs(np.diff(h.astype(int), axis=a)).max() for a in (0, 1))


def test_the_yard_is_level_and_streets_cross_only_the_way_out():
    h = np.tile(np.minimum(np.arange(64) // 6 + 1, 5), (64, 1)).astype(np.uint8)  # rises along the tracks
    shaped, land = railland.shape(SPEC, h, np.zeros((64, 64), bool), TOWNS)
    assert land.plain.sum() == 6 * (railland.PLATFORMS + railland.THROAT)
    assert np.ptp(shaped[20:27, 20:32]) == 0
    assert not land.all[:, 38].any() and land.line["y"][22:24, 39].all() and not land.line["x"].any()
    for x, y, x2, y2 in land.streets:
        assert x <= x2 and y <= y2 and not land.all[x:x2 + 1, y:y2 + 1].any()
    assert slopes(shaped) <= 1


def test_the_way_out_follows_the_land_gently():
    h = np.tile(np.minimum(np.arange(64) // 3 + 1, 12), (64, 1)).astype(np.uint8)
    shaped, _ = railland.shape(SPEC, h, np.zeros((64, 64), bool), TOWNS)
    way = shaped[22:25, 31:47].astype(int)  # rows of corners from the end of the yard
    assert (way == way[0]).all() and way[0, -1] > way[0, 0] + 3
    steps = np.diff(way[0])
    assert steps[0] == 0 and steps[38 - 31] == 0  # its first tile, and the street
    assert not (steps[1:].astype(bool) & steps[:-1].astype(bool)).any()


def test_a_way_out_meets_the_strip_over_a_river():
    h, water = np.full((64, 64), 4, np.uint8), np.zeros((64, 64), bool)
    water[8:11] = True
    h[4:16] = 3
    h[5:15] = 2
    h[6:14] = 1
    bridge = {"Bridge": {"town": "Town", "along": "x", "tracks": [29, 30], "from": -14, "to": 3, "streets": []}}
    shaped, land = railland.shape(SPEC, h, water, TOWNS, bridge)  # it ends at x 21, beside the way out at 22 and 23
    assert (shaped[20:25, 39:42] == 1).all() and shaped[22, 46] > 1
    assert land.line["x"][21, 39:41].all() and land.line["y"][22, 39:41].all()
    bridge["Bridge"]["tracks"] = [25, 26]
    with pytest.raises(ValueError, match="Main: .* too close"):  # no room to come down from the yard
        railland.shape(SPEC, h, water, TOWNS, bridge)


def tunnel(first, last, level=6):
    h = terrain.hill(np.full((64, 64), 3, np.uint8), np.zeros((64, 64), bool), 21, 36, level, 24, 37)
    return railland.shape({"Main": {**SPEC["Main"], "streets": [], "tunnel": [first, last]}}, h, np.zeros((64, 64), bool), TOWNS)


def test_a_tunnel_has_a_mouth_on_both_sides_of_its_hill():
    h, land = tunnel(25, 28, level=4)
    assert (h[22:25, 35] == 3).all() and (h[22:25, 36:39] == 4).all() and (h[22:25, 39] == 3).all()
    assert land.line["y"][22:24, [35, 38]].all() and not land.line["y"][:, 36:38].any()


@pytest.mark.parametrize("ends", [(24, 28), (25, 29), (22, 24)])
def test_a_tunnel_that_does_not_fit_its_hill_is_refused(ends):
    with pytest.raises(ValueError, match="Main: no tunnel"):
        tunnel(*ends, level=4)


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
