from types import SimpleNamespace

import numpy as np

from realmap import terrain
from realmap.industries import TYPES, Picker


def test_everyone_has_a_customer_and_rivals_keep_apart():
    n = 256
    rng = np.random.default_rng(1)
    h = terrain.fit_slopes(np.round(rng.random((n, n)) * 3 + 2)).astype(np.uint8)
    water = np.zeros((n, n), bool)
    water[:, 128] = True
    towns = [{"name": f"T{x}-{y}", "tile": (x, y), "population": 1500}
             for x in range(30, n - 20, 45) for y in range(30, n - 20, 45)]
    ones = np.ones((n, n))
    p = Picker(SimpleNamespace(rows=n, cols=n), h, water, {"tree": ones, "crop": ones}, ones, towns, 1, 40)
    p.by_land("forest", 6, ones, "")
    p.by_land("farm", 6, ones, "")
    p.add("coal_mine", 60, 60, "pit", "")
    p.by_field("coal_mine", 5)
    p.connect(120)
    assert len(p._of("coal_mine")) == 5
    assert not p.far_from_customers(120)
    for a in p.chosen:
        x, y = a["tile"]
        assert np.ptp(p.heights[x:x + 6, y:y + 6]) == 0
        assert not water[x:x + 6, y:y + 6].any()
        for b in p.chosen:
            if b["type"] in TYPES[a["type"]].get("avoid", ()):
                assert max(abs(x - b["tile"][0]), abs(y - b["tile"][1])) > 14


def test_areas_limit_what_they_hold_and_trial_tunnels_are_no_mines():
    from realmap.sources.sites import _type

    assert _type({"man_made": "adit", "resource": "coal", "length": "80.7"}) is None
    assert _type({"man_made": "adit", "resource": "coal", "rock": "andezit-agglomerátum"}) is None
    assert _type({"landuse": "quarry", "resource": "coal"}) == "coal_mine"
    assert _type({"man_made": "works", "product": "steel_products;metal_structures"}) is None
    assert _type({"man_made": "works", "product": "steel"}) == "steel_mill"


def test_extra_farms_come_on_top():
    n, ones = 256, np.ones((256, 256))
    region = SimpleNamespace(rows=n, cols=n, to_lonlat=lambda x, y: (x, y))
    area = {"box": [0, 0, 128, 256], "most": {"farm": 2}, "extra": {"farm": 5}}
    towns = [{"name": "T", "tile": (128, 128), "population": 1500}]
    p = Picker(region, np.full((n, n), 3, np.uint8), np.zeros((n, n), bool), {}, ones, towns, 1, 40, {"plain": area})
    p.by_land("farm", 6, ones, "")
    before = list(p.chosen)
    p.by_extra("farm", ones, "")
    assert p.chosen[:6] == before and len(p.chosen) == 11
    assert p._in(p.areas[0][0], "farm") <= 7
