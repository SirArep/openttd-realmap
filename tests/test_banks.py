import numpy as np

from realmap import banks


def test_towns_stay_on_their_bank_and_only_get_real_bridges():
    n = 128
    h, water = np.full((n, n), 3, np.uint8), np.zeros((n, n), bool)
    water[:, 60:63] = True  # drawn two tiles off its real course
    real = {"R": banks.Course([(x, 59.0) for x in range(n)])}
    drawn = {"R": banks.Course([(x + 0.5, 61.5) for x in range(n)])}
    towns = [{"name": "Left", "tile": (40, 58), "real": (40.5, 58.0), "population": 900},
             {"name": "Right", "tile": (90, 60), "real": (90.5, 60.5), "population": 900}]
    _, placed = banks.place_towns(h, water, towns, real, drawn)
    assert placed[0]["tile"][1] < 60 and placed[1]["tile"][1] > 62
    crossings = [{"river": "R", "at": (41.0, 59.0)}, {"river": "R", "at": (43.0, 59.0)}, {"river": "R", "at": (10.0, 59.0)}]
    given = banks.assign_bridges(crossings, placed, drawn, {"R"})
    assert {i: len(v) for i, v in given.items()} == {0: 1}  # one is enough for a small town, none for the other


def test_bridge_belongs_to_its_own_river():
    """As at Vác: the only real bridge is over the side arm behind the main river."""
    drawn = {"Main": banks.Course([(x + 0.5, 60.5) for x in range(128)]),
             "Arm": banks.Course([(x + 0.5, 70.5) for x in range(128)])}
    towns = [{"name": "Vác", "tile": (60, 55), "real": (60.5, 55.5), "population": 9000},
             {"name": "Island", "tile": (90, 65), "real": (90.5, 65.5), "population": 900}]
    given = banks.assign_bridges([{"river": "Arm", "at": (60.5, 70.5)}, {"river": "Arm", "at": (90.5, 70.5)}],
                                        towns, drawn, {"Main"})
    assert set(given) == {1}
    assert all(y == 70 for _, y in given[1][0]["line"])


def test_town_at_the_water_belongs_to_the_bigger_bank():
    built = np.zeros((128, 128), np.float32)
    built[50:71, 50:59], built[50:71, 60:78] = 0.5, 0.5  # twice as much on the far side
    real = {"R": banks.Course([(x, 59.5) for x in range(128)])}
    near, far = ({"name": n, "real": (60.5, y), "population": 9000} for n, y in (("Budapest", 59.0), ("Inland", 55.0)))
    a, b = banks.weigh_banks([near, far], real, {"R"}, built)
    assert a["across"] == "R" and 0.6 < a["share"] < 0.75
    assert "across" not in b and b["share"] < 0.5


def test_bridges_keep_their_real_order():
    drawn = {"R": banks.Course([(x + 0.5, 60.5) for x in range(128)])}
    towns = [{"name": "T", "tile": (60, 55), "real": (60.5, 57.5), "population": 9000}]
    crossings = [{"river": "R", "at": (x, 60.5), "structure": s} for x, s in ((57, "arch"), (60, "chain"), (62, "suspension"), (66, "truss"))]
    given = banks.assign_bridges(crossings, towns, drawn, {"R"})
    built = [(70, 58, 70, 63, "T:R"), (50, 58, 50, 63, "T:R"), (60, 58, 60, 63, "T:R")]  # one could not be built
    assert banks.match_designs(built, given[0]) == [3, 2, 4]


def test_a_river_that_ends_before_a_town_has_no_sides_there():
    course = banks.Course([(x, 60.0) for x in range(50)])
    assert course.passes((30, 55)) and not course.passes((56, 57))
