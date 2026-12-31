import numpy as np
import pytest
from scipy import ndimage as ndi
from shapely.geometry import LineString

from realmap import dams, sea, terrain

N = 96


def polder():
    """Sea in the west, a lake joined to it in the north, and land that lies 4 m below both but for a dune."""
    water = np.zeros((N, N))
    water[:, :20] = water[:30, :] = 1
    metres = np.where(water > 0, 0.0, -4.0)
    metres[60:70, 60:70] = 30
    return metres, {"water": water, "grass": 1 - water}


def flat_sea(coast, metres):
    h = terrain.levels(metres, 12, 0.8, 60, lowest=0, sea=coast)
    assert (h[~coast] >= 1).all() and (h[coast] == 0).all()
    return dams._flat(h.astype(int), 0)


def test_land_below_the_sea_stays_dry_and_open_water_does_not():
    metres, cover = polder()
    assert sea.drowned(metres, cover) > 0.4
    assert (terrain.levels(metres)[cover["water"] == 0] == 0).mean() > 0.9  # without it, the polder drowns
    coast, _ = sea.shape({}, metres, cover, {})
    assert (coast == (cover["water"] > 0)).all()
    flat_sea(coast, metres)


def test_an_inland_lake_and_a_small_river_mouth_are_no_sea():
    metres, cover = polder()
    cover["water"][50:56, 40:50] = cover["water"][80:83, 90:] = 1
    cover["grass"] = 1 - cover["water"]
    coast, _ = sea.shape({}, metres, cover, {})
    assert not coast[45:, 30:].any()


def test_a_dike_parts_the_water_and_a_gap_lets_ships_through():
    metres, cover = polder()
    line = {"dike": LineString([(50, -1), (50, 40)])}  # across the lake, from the edge of the map to the land
    for gaps, parts in (((), 2), (((12, 50),), 1)):
        coast, dikes = sea.shape({"dikes": {"dike": 2}}, metres, cover, line, gaps)
        assert dikes[20, 50] and not coast[20, 50]
        assert ndi.label(flat_sea(coast, metres))[1] == parts


def test_a_channel_is_dug_at_sea_level():
    metres, cover = polder()
    coast, _ = sea.shape({"channels": {"canal": 3}}, metres, cover, {"canal": LineString([(15, 60), (80, 75)])})
    label, n = ndi.label(flat_sea(coast, metres))
    assert n == 1 and label[72, 70] == 1


def test_wrong_settings_are_named():
    metres, cover = polder()
    with pytest.raises(ValueError, match="dams"):
        sea.shape({"dams": {}}, metres, cover, {})
    with pytest.raises(ValueError, match="canal"):
        sea.strips({"channels": {"canal": {"along": [[5, 52], [5.1, 52]]}}}, "channels")
