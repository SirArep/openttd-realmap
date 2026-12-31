import numpy as np
from shapely.geometry import LineString

from realmap import rivers, terrain
from realmap.region import Region


def test_rivers_only_use_allowed_slopes_and_never_flow_uphill():
    r = Region("test", {"centre": [19, 47], "size": [128, 128], "km_per_tile": 0.5, "north": "top"})
    rng = np.random.default_rng(3)
    x, y = np.mgrid[:128, :128]
    metres = 100 + 9.0 * x + 60 * np.sin(y / 9) + rng.random((128, 128)) * 40  # drains to low x
    h = terrain.levels(metres, 40, 0.8, 60)

    def line(*tiles):
        return LineString([(b + 0.5, a + 0.5) for a, b in tiles])

    net = rivers.Network(r, metres, np.zeros((128, 128)))
    net.add(line((126, 70), (60, 60), (0, 55)), 2)
    net.add(line((100, 110), (60, 60)))
    lake = np.zeros((128, 128), bool)
    lake[56:66, 57:69] = True
    out, water = net.carve(h, metres, lake)

    assert water.sum() > 200
    assert (terrain.limit_slopes(out) == out).all()
    assert (out <= h).all()  # carved, never raised
    assert rivers.allowed(out)[water].all()
    assert len(np.unique(out[57:66, 58:69])) == 1  # lakes are level
    level = rivers._blocks(out, np.min).astype(int)
    for up, down in net._downstream(metres):
        assert 0 <= level[up] - level[down] <= 1
        assert water[up[0] * 2, up[1] * 2]


def test_an_arm_leaves_an_island():
    r = Region("test", {"centre": [19, 47], "size": [128, 128], "km_per_tile": 0.5, "north": "top"})
    metres = np.tile(np.arange(128)[:, None] + 100.0, (1, 128))
    net = rivers.Network(r, metres, np.zeros((128, 128)))
    net.add(LineString([(60, 127), (60, 0)]), 2)
    net.add(LineString([(61, 100), (66, 90), (66, 40), (61, 30)]), 1, 15)
    _, water = net.carve(np.full((128, 128), 5, np.uint8), metres, np.zeros((128, 128), bool))
    for x in range(48, 84):
        wet = np.flatnonzero(water[x])
        assert np.diff(wet).max() >= 4, f"no island in row {x}"


def test_a_lake_split_by_reeds_becomes_one():
    water, marsh = np.zeros((60, 60)), np.zeros((60, 60))
    water[10:25, 20:35], water[29:40, 20:35], marsh[22:32, 18:40] = 1, 1, 1
    label, n = rivers.ndi.label(rivers.lakes(water, None, marsh))
    assert n == 1


def test_a_braided_river_with_a_gap_becomes_one_course():
    from realmap.sources.waterways import _course
    line = _course([LineString([(0, 0), (30, 0)]), LineString([(30, 0), (35, 3), (40, 0)]),
                    LineString([(30, 0), (35, -1), (40, 0)]), LineString([(43, 0), (90, 0)])])
    assert {line.coords[0], line.coords[-1]} == {(0, 0), (90, 0)}
    assert line.length < 92


def test_a_river_gets_two_tiles_wide_from_a_place_on():
    r = Region("test", {"centre": [19, 47], "size": [128, 128], "km_per_tile": 0.5, "north": "top"})
    metres = np.tile(np.arange(128)[:, None] + 100.0, (1, 128))  # flows to low x
    net = rivers.Network(r, metres, np.zeros((128, 128)))
    net.add(LineString([(60, 127), (60, 0)]), 1, 3, np.array([64, 60]))
    h, water = net.carve(np.full((128, 128), 5, np.uint8), metres, np.zeros((128, 128), bool))
    across = water.sum(1)
    assert np.median(across[6:58]) == 2 and across[6:58].min() >= 2
    assert np.median(across[72:120]) == 1
    assert rivers.allowed(h)[water].all()


def test_a_dry_flood_reservoir_is_no_lake(monkeypatch):
    from realmap.sources import waterways
    r = Region("test", {"centre": [19, 47], "size": [128, 128], "km_per_tile": 0.5, "north": "top"})

    def ring(x, y):
        return [[list(map(float, r.to_lonlat(x + a, y + b))) for a, b in ((0, 0), (20, 0), (20, 20), (0, 20), (0, 0))]]
    monkeypatch.setattr(waterways, "_query", lambda *_: [{"lines": [["", ring(20, 20)]]}, {"lines": [["", ring(80, 80)]]}])
    wet = np.zeros((128, 128))
    wet[80:100, 80:90] = 1
    out = waterways.lakes(r, wet)
    assert out[90, 95] == 1 and out[30, 30] == 0


def test_wide_rivers_that_fall_far_and_rivers_listed_twice_are_pointed_out():
    settings = {"centre": [19, 47], "size": [128, 128], "km_per_tile": 0.5, "north": "top", "terrain": {"metres_per_level": 30}}
    metres, water = np.tile(400.0 - 3 * np.arange(128)[:, None], (1, 128)), np.ones((128, 128))  # falls towards high x
    whole = {"name": "Rhein", "km": 64, "geometry": LineString([(60, 0), (60, 127)]), "arms": []}
    part = {"name": "Oberrhein", "km": 30, "geometry": LineString([(60, 60), (60, 120)]), "arms": []}

    def doubts(found, **c):
        return rivers.doubts(Region("test", {**settings, "rivers": {"wide_from": 2, **c}}), metres, water, found)

    assert doubts([whole]) == []  # narrow
    assert "falls" in doubts([whole], wide_from=0.8)[0]
    (one,) = doubts([whole, part])
    assert one.startswith("Oberrhein is a part of Rhein")
    r = Region("test", settings)
    lon, lat = r.to_lonlat(110, 60)
    assert doubts([whole], two_wide={"Rhein": [float(lon), float(lat)]}) == []  # only the last, level part
    lon, lat = r.to_lonlat(5, 60)
    assert len(doubts([whole], two_wide={"Rhein": [float(lon), float(lat)]})) == 1
