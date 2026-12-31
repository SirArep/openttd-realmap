import numpy as np

from realmap import region, terrain
from realmap.region import ROOT, Region


def on_screen(tile):
    """Where the game draws a tile (RemapCoords in OpenTTD's landscape.h)."""
    x, y = tile
    return (y - x), (x + y) / 2  # right, down


def test_north_is_at_the_top_of_the_screen():
    r = Region.load("hungary")
    mid = on_screen(r.to_tile(19.49, 47.47))
    for lon, lat, right, down in ((19.49, 48.5, 0, -1), (19.49, 46.5, 0, 1),
                                  (18.0, 47.47, -1, 0), (21.0, 47.47, 1, 0)):
        p = on_screen(r.to_tile(lon, lat))
        dx, dy = p[0] - mid[0], (p[1] - mid[1]) * 2  # the view is squashed to half height
        assert dx * right + dy * down > 150
        assert abs(dx * down - dy * right) < 12  # straight along the axis
    gyor, szfv = on_screen(r.to_tile(17.635, 47.684)), on_screen(r.to_tile(18.41, 47.19))
    assert szfv[0] > gyor[0] and szfv[1] > gyor[1]  # south-east of Győr


def test_coordinates_convert_both_ways():
    r = Region.load("hungary")
    x, y = np.meshgrid(np.arange(0, r.rows, 37), np.arange(0, r.cols, 37))
    back = r.to_tile(*r.to_lonlat(x, y))
    assert (back[0] == x).all() and (back[1] == y).all()


def test_slope_rule():
    rng = np.random.default_rng(1)
    raw = rng.integers(0, 60, (80, 90))
    h = terrain.limit_slopes(raw).astype(int)
    assert np.abs(np.diff(h, axis=0)).max() <= 1 and np.abs(np.diff(h, axis=1)).max() <= 1
    assert (h <= raw).all()
    assert (terrain.limit_slopes(h) == h).all()


def test_fitted_slopes_keep_peaks_higher():
    h = np.ones((40, 40), int)
    h[18:22, 18:22] = 40  # far too steep for the game
    fit = terrain.fit_slopes(h).astype(int)
    assert (terrain.limit_slopes(fit) == fit).all()
    assert fit.max() > terrain.limit_slopes(h).max()


def test_peaks_are_rock_and_plains_are_not():
    metres = np.tile(np.linspace(100, 2400, 200), (200, 1))
    cover = {"tree": np.ones_like(metres), "bare": np.zeros_like(metres)}
    trees, ground, snow = terrain.surface(metres, np.ones(metres.shape, np.uint8), cover)
    assert (ground[metres > 1700] == 2).all() and not trees[metres > 1700].any()
    assert (trees[metres < 1200] > 0).all()
    assert (snow[metres > 1900] == 4).all() and not snow[metres < 1200].any()


def test_plots_are_flat_and_leave_water_alone():
    rng = np.random.default_rng(3)
    h = terrain.fit_slopes(np.round(rng.random((80, 80)) * 6 + np.arange(80) / 3 + 1)).astype(np.uint8)
    water = np.zeros((80, 80), bool)
    water[:, 40] = True
    sites = [(10, 10), (30, 60), (60, 20), (60, 28)]
    out, skipped = terrain.level_plots(h, water, sites)
    assert (terrain.limit_slopes(out) == out).all()
    assert (out[water] == h[water]).all()
    assert not skipped
    for x, y in sites:
        assert np.ptp(out[x:x + 6, y:y + 6]) == 0


def test_plots_on_long_steep_slopes_keep_the_slope_rule():
    h = np.tile(np.minimum(np.arange(100) + 1, 90), (100, 1)).astype(np.uint8)
    h[48:56, 48:53] = 50  # a small ledge
    h = terrain.fit_slopes(h)
    out, _ = terrain.level_plots(h, np.zeros((100, 100), bool), [(49, 48), (20, 20)])
    assert (terrain.limit_slopes(out) == out).all()


def test_wanted_places_are_kept_whatever_their_size():
    from realmap import plan

    class Fake:
        rows = cols = 128
        config = {"towns": {"count": 1, "spacing": 22, "biggest": 9000, "exponent": 0.6, "city_from": 100000, "always": {"Small": 250}}}

        def to_tile(self, lon, lat):
            return lon, lat

    place = dict(country="HU", source="test")
    found = [dict(name=n, lon=x, lat=60, people=p, **place) for n, x, p in (("Big", 60, 10**6), ("Small", 75, 5000), ("Other", 100, 9000))]
    got = {t["name"]: t["population"] for t in plan.draft_towns(Fake(), found)}
    assert got == {"Small": 250, "Big": 9000}


def test_a_region_can_build_on_another():
    big, small = Region.load("hungary"), Region.load("hungary-512")
    assert small.km == 1 and small.config["size"] == [512, 512]
    assert small.config["bridges"] == big.config["bridges"] and small.config["terrain"]["smooth"] == big.config["terrain"]["smooth"]
    assert small.file("sites.yaml") == big.file("sites.yaml")


def test_settings_that_nothing_reads_are_named():
    for path in (ROOT / "regions").glob("*/region.yaml"):
        assert region.unknown(Region.load(path.parent.name).config) == []
    fine = {"towers": {"least": 60, "known": {"Tower": {"at": [5, 52], "design": "mast"}}}, "landmarks": None, "settings": {"economy.x": 1}, "bridges": {"Any": "arch"}}
    assert region.unknown(fine) == []
    slips = region.unknown({"known": {"Tower": {}}, "towns": {"cuont": 3}, "landmarks": {"Castle": {"at": [5, 52], "desing": "x"}}})
    assert slips == ["known (it belongs under towers:)", "towns: cuont", "landmarks: Castle: desing"]
