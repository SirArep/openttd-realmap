import sys

import numpy as np
import pytest

from realmap import drawings, landmarks, landscape, savegame as sg, towers
from realmap.region import ROOT

sys.path.insert(0, str(ROOT / "newgrf"))
OWN = drawings.Own("test", 1234, {"castle": {"number": 0, "kind": "landmark", "name": "Castle", "long": 2}, "needle": {"number": 1, "kind": "tower", "name": "Needle"},
                                  "rack": {"number": 2, "kind": "cover", "name": "Rack"}, "grove": {"number": 3, "kind": "cover", "name": "Grove", "slopes": True}})


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "regions/my-land").mkdir(parents=True)
    (tmp_path / "regions/my-land/region.yaml").write_text("name: My Land\n", encoding="utf-8")
    return tmp_path


def test_an_id_is_written_like_in_nml():
    assert drawings.id_bytes(r"RMT\01") == b"RMT\x01" and drawings.id_bytes(r"R\3F\A2\1C") == b"\x52\x3f\xa2\x1c"
    assert int.from_bytes(drawings.id_bytes(r"RMT\01"), "little") == drawings.SHARED_ID
    for wrong in ("RMT", "RMTXX", r"\FF\01\02\03"):
        with pytest.raises(ValueError):
            drawings.id_bytes(wrong)


def test_a_new_region_gets_a_file_of_its_own(folder):
    drawings.start("my-land", "My Land", folder)
    c = drawings.read("my-land", folder)
    assert c["items"] == {} and c["version"] == 1
    assert drawings.id_bytes(c["grfid"])[:2] != b"RM"
    assert "\ndrawings: my-land " in (folder / "regions/my-land/region.yaml").read_text(encoding="utf-8")
    compile((folder / "newgrf/regions/my-land.py").read_text(encoding="utf-8"), "my-land.py", "exec")
    with pytest.raises(ValueError, match="exists"):
        drawings.start("my-land", "My Land", folder)


def test_a_number_cannot_be_used_twice(folder):
    lst, _ = drawings.start("my-land", "My Land", folder)
    text = lst.read_text(encoding="utf-8")
    lst.write_text(text + "  a: {number: 0, kind: tower, name: A}\n  b: {number: 0, kind: tower, name: B}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="twice"):
        drawings.read("my-land", folder)
    lst.write_text(text + "  a: {number: 0, kind: house, name: A}\n", encoding="utf-8")
    with pytest.raises(ValueError, match="house"):
        drawings.read("my-land", folder)


def test_a_name_cannot_smuggle_code_into_the_drawings(folder):
    for wrong in ('X"""\nprint(1)\n"""', "X\\", "X\nY", "a/b", "", None):
        with pytest.raises(ValueError, match="name"):
            drawings.start("my-land", wrong, folder)
    assert not (folder / "newgrf").exists()
    drawings.start("my-land", "Côte d'Azur", folder)
    compile((folder / "newgrf/regions/my-land.py").read_text(encoding="utf-8"), "my-land.py", "exec")


@pytest.mark.parametrize("key", ["../x", "../../build/x", "/tmp/x", "x/y", "X", "x\n", ""])
def test_drawings_only_come_from_their_folder(folder, key):
    draw = pytest.importorskip("draw")
    for f in (lambda: drawings.read(key, folder), lambda: drawings.start(key, "X", folder), lambda: draw.regional(key)):
        with pytest.raises(ValueError, match="key"):
            f()


def test_a_design_of_the_region_comes_first():
    assert landmarks.design("castle", OWN) == ((1234, 0), 2)
    assert landmarks.design("graz", OWN) == landmarks.design("graz") == (landmarks.NUMBER["graz"], 1)
    assert towers.design("needle", OWN) == (1234, 1) and towers.design("mast", OWN) is None
    for wrong in (lambda: landmarks.design("needle", OWN), lambda: towers.design("castle", OWN), lambda: landmarks.design("castle")):
        with pytest.raises(ValueError):
            wrong()


class Save:
    """Just enough of a savegame for towers._write."""
    size = 64, 64

    def __init__(self):
        rows = [(drawings.SHARED_ID, 0), (drawings.SHARED_ID, 1), (1234, 0), (1234, 1)]
        self.tables = {"OBID": {5 + i: {"grfid": g, "entity_id": e} for i, (g, e) in enumerate(rows)}, "CITY": {0: {}}, "DATE": {0: {"date": 1}}, "OBJS": {}}
        self.added = []

    def table(self, name):
        return self.tables[name]

    def append(self, _, rows):
        self.added += rows


def test_two_files_may_use_the_same_number():
    save, tiles = Save(), {f: np.zeros((64, 64), np.uint16) for f in ("type", "m1", "m2", "m3", "m4", "m5", "m6", "m7", "m8")}
    towers._write(save, tiles, [(3, 3, 0), (6, 3, (1234, 0)), (9, 3, 1), (12, 3, (1234, 1)), (15, 3, None)], 1)
    assert [r["type"] for r in save.added] == [5, 7, 6, 8, 0]


class Region:
    rows = cols = 64
    km = 1

    def to_tile(self, lon, lat):
        return np.array(lon), np.array(lat)


def lay(rule, height=None, real=None, water=None):
    t = {k: np.zeros((64, 64), np.uint8) for k in ("type", "height", "m5")}
    t["height"][:] = 1 if height is None else height
    spec, water = {"own": {"it": rule}}, np.zeros((64, 64), bool) if water is None else water
    cover = {"grass": np.ones((64, 64)), "crop": np.zeros((64, 64))}
    wanted = landscape.choose_own(Region(), spec, {"it": real}, cover, water, np.tile(np.arange(64) * 10, (64, 1)))
    rows = landscape.lay_own(t, spec, wanted, [(32, 32, 0)], OWN)["it"]
    return [r[:2] for r in rows], rows


def test_scattered_things_keep_apart_and_in_their_place():
    at, rows = lay({"grow": "scattered", "designs": ["rack", "sheep"], "places": {"A": [32, 32, 20]}, "apart": 6, "below": 400})
    assert len(at) > 15 and (32, 32) not in at
    assert all(max(abs(x - i), abs(y - j)) >= 6 for x, y in at for i, j in at if (x, y) != (i, j))
    assert all(np.hypot(x - 32, y - 32) <= 20 and y <= 40 for x, y in at)
    assert {n for _, _, n in rows} == {(1234, 2), landscape.SHEEP}


def test_patches_are_denser_in_the_middle():
    at, _ = lay({"grow": "patches", "designs": ["grove"], "places": {"A": [32, 32, 28]}, "share": 0.6})
    away = np.array([np.hypot(x - 32, y - 32) for x, y in at])
    assert (away < 14).sum() / (np.pi * 14 ** 2) > 1.4 * (away >= 14).sum() / (np.pi * (28 ** 2 - 14 ** 2))
    assert lay({"grow": "patches", "designs": ["grove"], "places": {"A": [32, 32, 28]}, "land": ["crop"]})[0] == []


def test_real_land_is_used_only_where_it_is():
    real = np.zeros((64, 64))
    real[20:26, 20:26] = 1
    at, _ = lay({"grow": "real", "designs": ["grove"], "places": {"A": [32, 32, 28]}, "tags": {"landuse": "orchard"}}, real=real)
    assert 30 <= len(at) <= 70 and all(17 <= v <= 28 for xy in at for v in xy)
    assert lay({"grow": "real", "designs": ["grove"], "places": {"A": [32, 32, 28]}, "tags": {"landuse": "orchard"}}, real=0 * real)[0] == []


def test_only_what_is_drawn_for_slopes_lies_on_them():
    steps = np.tile(np.arange(64) // 2, (64, 1))  # tiles are [y, x]: every other column is level
    rule = {"grow": "scattered", "places": {"A": [32, 32, 28]}}
    level = lambda x: steps[0, x] == steps[0, x + 1]  # noqa: E731
    assert all(level(x) for x, _ in lay({**rule, "designs": ["rack"]}, steps)[0])
    assert not all(level(x) for x, _ in lay({**rule, "designs": ["grove"]}, steps)[0])


@pytest.mark.parametrize("wrong", [{"grow": "wild"}, {"grow": "patches", "apart": 3}, {"grow": "real"}])
def test_a_wrong_rule_is_reported(wrong):
    with pytest.raises(ValueError, match="landscape it"):
        landscape.rules({"own": {"it": {"designs": ["rack"], "places": {}, **wrong}}})


@pytest.mark.parametrize("key", sorted(p.stem for p in drawings.lists().glob("*.yaml")))
def test_every_list_fits_its_drawings_and_its_file(key):
    draw = pytest.importorskip("draw")
    c, listed = drawings.read(key), draw.listed(key)
    assert all(callable(i[2]) for i in listed.values())
    text = (ROOT / f"newgrf/objects-{key}.nml").read_text(encoding="utf-8")
    assert f'grfid: "{c["grfid"]}"' in text and f"version: {c['version']};" in text  # drawn again after the last change?
    assert all(f"item(FEAT_OBJECTS, {name}, {i['number']})" in text for name, i in c["items"].items())
    assert (ROOT / "newgrf" / drawings.Own(key, 0).file).exists()


def test_every_landscape_for_everybody_has_its_number():
    draw = pytest.importorskip("draw")
    names = [i[0] for i in draw.items()]
    assert all(names[number] == name for name, number in landscape.SHARED.items())
