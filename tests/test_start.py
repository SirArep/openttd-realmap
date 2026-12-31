import sys

import pytest

from realmap import landmarks, landscape, package, plan, start
from realmap.region import ROOT, Region

sys.path.insert(0, str(ROOT / "newgrf"))


@pytest.fixture
def folder(tmp_path, monkeypatch):
    (tmp_path / "config").mkdir()
    (tmp_path / "config/region-template.yaml").write_bytes((ROOT / "config/region-template.yaml").read_bytes())
    for module in (start, sys.modules["realmap.region"]):
        monkeypatch.setattr(module, "ROOT", tmp_path)
    return tmp_path


@pytest.mark.parametrize("size, km", [(256, 1), (512, 0.5), (1024, 0.5), (2048, 0.25)])
def test_new_region_has_sensible_settings(folder, size, km):
    r = start.new("my-land", "My Land", (14.8, 46.0), size, km)
    assert (r.rows, r.km, r.config["name"]) == (size, km, "My Land")
    assert 4 <= r.config["towns"]["count"] <= 600 and r.config["rivers"]["min_km"] >= 20
    x, y = r.to_tile(14.8, 46.0)
    assert abs(x - size // 2) <= 1 and abs(y - size // 2) <= 1
    with pytest.raises(ValueError):
        start.new("my-land", "My Land", (14.8, 46.0), size, km)


@pytest.mark.parametrize("name", ["../../x", "/tmp/x", "Trentino/Südtirol", "C:x", 'X"""', "X\nsize: 1", " "])
def test_names_that_do_not_fit_into_a_file_name_are_refused(folder, name):
    with pytest.raises(ValueError, match="name"):
        start.new("my-land", name, (14.8, 46.0), 256, 0.5)
    assert not (folder / "regions").exists()


@pytest.mark.parametrize("name", ["Baden-Württemberg", "St. Gallen", "Côte d'Azur", "Łódź (city)"])
def test_real_names_are_fine(folder, name):
    assert start.new("my-land", name, (14.8, 46.0), 256, 0.5).config["name"] == name


def test_settings_cannot_lead_out_of_the_folder(folder):
    file = start.new("my-land", "My Land", (14.8, 46.0), 256, 0.5).dir / "region.yaml"
    good = file.read_text(encoding="utf-8")
    for text, what in ((good + "\nbased_on: ../../x\n", "key"), (good.replace("name: My Land", "name: ../../x"), "name")):
        file.write_text(text, encoding="utf-8")
        with pytest.raises(ValueError, match=what):
            Region.load("my-land")
    with pytest.raises(ValueError, match="key"):
        Region.load("../regions/my-land")


def test_skipped_towns_are_left_out(folder):
    r = start.new("a", "A", (14.8, 46.0), 256, 0.5)
    r.config["towns"]["skip"] = ["Wrong"]
    found = [{"name": n, "lon": 14.8 + d, "lat": 46.0, "people": 5000, "country": "SI", "source": ""} for n, d in (("Wrong", 0), ("Right", 0.3))]
    assert [t["name"] for t in plan.draft_towns(r, found)] == ["Right"]


def test_numbers_of_landmarks_match_the_drawings():
    draw = pytest.importorskip("draw")
    items = [i[0] for i in draw.items()]
    assert all(items[number] == name for name, number in landmarks.NUMBER.items())
    assert items[landscape.HUT] == "hut" and landmarks.MORE_FIRST == landscape.HUT + 1


def test_readme_of_any_region_can_be_written():
    text = package.about(Region.load("slovenia"), True)
    assert "real towns" in text and max(map(len, text.splitlines())) <= 96


def test_readme_does_not_count_the_towns_of_the_region_it_is_based_on():
    r = Region.load("hungary-512")
    text = package.about(r, True)
    assert f"{len(plan.read(r)['towns'])} real towns" in text and "18 landmarks" not in text
    assert "158 real towns" in package.about(Region.load("hungary"), True)
