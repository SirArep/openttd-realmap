"""Milestone 0: the whole engine path on a small hand-made map."""
import numpy as np
import pytest

from realmap import engine, savegame as sg

N = 256


def demo_build():
    y, x = np.mgrid[:N, :N]
    # A gentle plateau with a hill, sea along high Y, all slopes at most one level per tile.
    h = np.clip((225 - y) // 6, 0, 8)
    hill = 22 - (np.abs(x - 60) + np.abs(y - 50)) // 2
    h = np.maximum(h, np.where(h > 0, hill, 0)).astype(np.uint8)
    # A river straight down the slope: rows step evenly, so each drop is an incline.
    river = np.zeros((N, N), bool)
    river[30:226, 150:152] = True
    towns = [
        dict(key="t0", name="Győr", x=120, y=100, population=3000, city=True),
        dict(key="t1", name="Székesfehérvár", x=180, y=60, population=1200),
        dict(key="t2", name="Łódź", x=200, y=170, population=400),
    ]
    inds = [
        dict(key="i0", type=0, x=40, y=120),   # coal mine
        dict(key="i1", type=1, x=170, y=120),  # power station
        dict(key="i2", type=12, x=120, y=100, late=True),  # bank
    ]
    forest = np.zeros((N, N), np.uint8)
    forest[10:30, 200:240] = 3
    ground = np.zeros((N, N), np.uint8)
    ground[35:45, 200:240] = sg.ROCKS
    return engine.Build(h, river, towns, inds, forest, ground, np.where(ground > 0, 4, 0).astype(np.uint8), start_year=1950)


@pytest.fixture(scope="session")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("engine")
    b = demo_build()
    return b, engine.build(b, d / "work", d / "demo.scn"), d


def test_everything_is_where_it_should_be(built):
    b, report, d = built
    s = sg.Savegame.load(d / "demo.scn")
    tiles = s.tiles()
    towns = {t["name"]: t for t in s.table("CITY").values()}
    assert set(towns) == {"Győr", "Székesfehérvár", "Łódź"}
    for t in b.towns:
        r = report.towns[t["key"]]
        assert r["ok"] and max(abs(r["x"] - t["x"]), abs(r["y"] - t["y"])) <= 8
        assert towns[t["name"]]["xy"] == r["y"] * N + r["x"]
        assert 0.7 * t["population"] < r["population"] < 1.4 * t["population"]
    assert sorted(i["type"] for i in s.table("INDY").values()) == [0, 1, 12]
    assert all(i["ctlflags"] & 4 for i in s.table("INDY").values())  # never close for lack of service
    river = sg.river_mask(tiles)
    assert not (river & ~b.rivers).any()  # no rivers we did not ask for
    assert river[30:219, 150:152].mean() > 0.9  # town roads may bridge it, nothing else
    assert (sg.tile_types(tiles)[10:30, 200:240] == sg.TT_TREES).mean() > 0.9
    assert (tiles["m5"][35:45, 200:240] >> 2 == sg.ROCKS).mean() > 0.9
    date = s.table("DATE")[0]
    assert date["pause_mode"] == 0
    assert 711858 <= date["date"] <= 712223 + 5  # start of 1950, not later
    settings = s.table("PATS")[0]
    assert settings["game_creation.starting_year"] == 1950
    assert settings["economy.town_growth_rate"] == 2  # the player's value, not the builder's
    assert not s.table("SIGN")  # signs mark things that could not be placed
    assert s.table("GSDT")[0]["name"] == ""


def test_a_riverside_town_grows_on_both_banks(tmp_path):
    n = 128
    river = np.zeros((n, n), bool)
    river[:, 60:63] = True
    b = engine.Build(np.full((n, n), 3, np.uint8), river,
                     [dict(key="t0", name="Budapest", x=52, y=64, population=4000, city=True, crossings=[dict(x=61, y=y, water=1, line=[[x, k] for x in range(56, 67) for k in range(128)]) for y in (60, 72)])],
                     [dict(key="i0", type=1, x=88, y=64)])  # nearest to the far half, which is merged away
    report = engine.build(b, tmp_path / "work", tmp_path / "x.scn")
    assert report.halves
    assert [t["name"] for t in sg.Savegame.load(tmp_path / "x.scn").table("CITY").values()] == ["Budapest"]
    house = sg.tile_types(sg.Savegame.load(tmp_path / "x.scn").tiles()) == 3
    west, east = house[:, :60].sum(), house[:, 63:].sum()
    assert min(west, east) > 0.3 * (west + east), (west, east)


def test_result_reloads_and_keeps_running(built):
    _, _, d = built
    log = engine.run(d / "work", d / "demo.scn", 5000)
    assert "GameScript" not in log and "rror" not in log, log
    towns = sg.Savegame.load(d / "work/save/autosave/exit.sav").table("CITY").values()
    assert {t["name"] for t in towns} == {"Győr", "Székesfehérvár", "Łódź"}
    tiles = sg.Savegame.load(d / "work/save/autosave/exit.sav").tiles()
    assert (tiles["m3"][35:45, 200:240] & 0x10 > 0).mean() > 0.9  # snow does not melt


def test_rejected_map_is_an_error_not_the_title_game(built, tmp_path):
    b, _, _ = built
    with pytest.raises(engine.EngineError):
        engine.build(engine.Build(b.heights, b.rivers), tmp_path / "w", tmp_path / "x.scn")


def test_savegame_round_trip(built):
    import zlib
    _, _, d = built
    f = d / "work/save/autosave/exit.sav"
    s = sg.Savegame.load(f)
    s.set_tiles(s.tiles())
    assert s.body() == zlib.decompress(f.read_bytes()[8:])
    for c in s.chunks:
        if c.type >= sg.TABLE:
            s.table(c.name)


def test_a_polder_stays_dry_and_a_river_runs_into_the_sea(tmp_path):
    n = 128
    h = np.ones((n, n), np.uint8)
    h[100:] = 0
    river = np.zeros((n, n), bool)
    river[40:100, 60] = True
    b = engine.Build(h, river, [dict(key="t0", name="Polder", x=30, y=50, population=300)], start_year=1950, mouths=True)
    engine.build(b, tmp_path / "work", tmp_path / "polder.scn")
    before = sg.Savegame.load(tmp_path / "polder.scn").tiles()
    assert sg.river_mask(before)[99, 60] and before["height"][99, 60] == 1 and before["height"][100, 60] == 0
    engine.run(tmp_path / "work", tmp_path / "polder.scn", 3 * engine.TICKS_PER_YEAR)
    after = sg.Savegame.load(tmp_path / "work/save/autosave/exit.sav").tiles()
    assert ((sg.tile_types(after) == sg.TT_WATER) == (sg.tile_types(before) == sg.TT_WATER))[:98].all()
