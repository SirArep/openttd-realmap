import numpy as np

from realmap import terrain
from realmap.banks import Course
from realmap.nearby import Nearby


def city(shift=(0, 0), **more):
    built = np.zeros((128, 128))
    built[50:71, 50:71] = 1  # the real town reaches 10 tiles from its centre at 60, 60
    town = {"name": "Town", "real": (60.5, 60.5), "tile": (60 + shift[0], 60 + shift[1]), "population": 10000, **more}
    return [town], built


def test_places_keep_their_side_of_a_town_that_is_drawn_bigger():
    near = Nearby(*city(), {}, {})
    x, y = near.place((60.5, 48.5))  # just outside the real town, in the west
    assert abs(x - 60.5) < 0.1 and y < 60.5 - near.size[0]
    x, y = near.place((60.5, 55.5))  # half way out stays half way out
    assert near.size[0] * 0.3 < 60.5 - y < near.size[0] * 0.7


def test_places_follow_a_town_that_was_moved_and_far_ones_stay():
    near = Nearby(*city((6, 0)), {}, {})
    assert np.allclose(near.place((60.5, 60.5)), (66.5, 60.5))
    assert np.allclose(near.place((60.5, 110.5)), (60.5, 110.5))


def test_places_stay_on_their_bank():
    real = {"River": Course([(x, 64.5) for x in range(0, 128)])}
    drawn = {"River": Course([(x, 58.5) for x in range(0, 128)])}  # drawn on the other side of the place
    near = Nearby(*city(), real, drawn)
    assert near.tile((60.5, 62.5))[1] < 58
    assert near.tile((60.5, 67.5))[1] > 58


def test_hill_rises_one_level_a_tile():
    h = terrain.hill(np.full((32, 32), 3, np.uint8), np.zeros((32, 32), bool), 16, 16, 7)
    assert (h[16:18, 16:18] == 7).all() and h[0, 0] == 3
    assert abs(np.diff(h.astype(int), axis=0)).max() == 1 and abs(np.diff(h.astype(int), axis=1)).max() == 1


def test_a_long_hill_has_even_slopes():
    h = terrain.hill(np.full((32, 32), 3, np.uint8), np.zeros((32, 32), bool), 10, 16, 5, 14, 16)
    assert (h[10:16, 16:18] == 5).all() and (h[10:16, 15] == 4).all() and (h[10:16, 18] == 4).all() and (h[10:16, 14] == 3).all()


def test_only_wide_rivers_are_never_crossed():
    real, q = {"River": Course([(x, 64.5) for x in range(0, 128)])}, np.array([[60.5, 60.5], [60.5, 70.5]])
    town, built = city()
    assert list(Nearby(town, built, real, real).detour((60.5, 62.5), q)) == [0, 8]
    assert list(Nearby(town, built, real, real, {"River"}).detour((60.5, 62.5), q)) == [0, np.inf]


def test_a_place_is_never_put_into_the_water():
    water = np.zeros((128, 128), bool)
    water[:, 60:65] = True
    river = {"River": Course([(x, 61.5) for x in range(0, 128)])}
    town, built = city()
    assert Nearby(town, built, river, river, {"River"}, water).tile((60.5, 62.5))[1] == 65
