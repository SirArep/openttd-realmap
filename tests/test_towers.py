import numpy as np

from realmap import savegame as sg, towers


class Region:
    rows = cols = 64

    def to_tile(self, lon, lat):
        return lon, lat


def test_famous_towers_come_first_and_keep_apart():
    found = [{"name": n, "lon": x, "lat": 30, "metres": m, "known": k, "kind": "mast"}
             for n, x, m, k in (("tall", 30, 300, False), ("beside", 33, 200, False), ("low", 50, 20, False), ("noted", 15, 0, True))]
    got = towers.choose(Region(), found, known={"mine": {"at": [32, 30], "design": "danube"}})
    assert [t["name"] for t in got] == ["mine", "noted"]


def test_a_tower_stands_on_high_free_ground_away_from_streets():
    t = {k: np.zeros((64, 64), "u1") for k in ("type", "height")}
    t["height"][:] = 2
    t["height"][28:32, 33:37] = 3  # a hill at x = 33.., y = 28..
    t["type"][30, 30] = sg.TT_ROAD << 4
    (p,) = towers.sites(t, [{"tile": (30, 30), "metres": 100}])
    x, y = p["at"]
    assert t["height"][y, x] == 3 and abs(x - 30) + abs(y - 30) > 1


def test_a_tower_stays_on_its_side_of_the_river():
    t = {k: np.zeros((64, 64), "u1") for k in ("type", "height")}
    t["height"][:] = 1
    t["height"][:, 36:] = 5
    t["type"][:, 33:35] = sg.TT_WATER << 4
    for metres in (100, towers.HAND_PICKED):
        (p,) = towers.sites(t, [{"tile": (31, 30), "metres": metres}])
        assert p["at"][0] < 33


def test_a_moved_tower_still_stands_for_the_one_at_its_real_place():
    found = [{"name": "same", "lon": 31, "lat": 30, "metres": 192, "known": True, "kind": "mast"}]
    got = towers.choose(Region(), found, known={"mine": {"at": [30, 30], "tile": [30, 50], "design": "szechenyi"}})
    assert [(t["name"], t["tile"]) for t in got] == [("mine", (30, 50))]


def test_a_tower_marked_high_gets_level_ground_on_its_summit():
    i, j = np.ogrid[:40, :40]
    peak = np.maximum(1, 14 - np.abs(i - 20) - np.abs(j - 22))
    chosen = [{"name": "A", "tile": (18, 21), "high": True}, {"name": "B", "tile": (8, 8)}]
    h = towers.summits(chosen, peak, np.zeros(peak.shape, bool), np.zeros(peak.shape, bool))
    x, y = chosen[0]["put"]
    assert np.ptp(h[x:x + 2, y:y + 2]) == 0 and h[x, y] >= 12
    assert max(np.abs(np.diff(h, axis=k)).max() for k in (0, 1)) <= 1 and (h != peak).sum() <= 6
    assert "put" not in chosen[1]
    taken = np.ones(peak.shape, bool)
    chosen = [{"name": "A", "tile": (18, 21), "high": True}]
    assert (towers.summits(chosen, peak, np.zeros(peak.shape, bool), taken) == peak).all() and "put" not in chosen[0]
