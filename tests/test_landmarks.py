import numpy as np

from realmap import landmarks, landscape, savegame as sg


class Region:
    rows = cols = 64
    km = 1

    def to_tile(self, lon, lat):
        return np.array(lon), np.array(lat)


class Nearby:
    def tile(self, p):
        return tuple(map(int, p))

    def detour(self, p, q):
        return np.array(0 if q[1] < 40 else np.inf)  # a river at y = 40


def place(specs, h=None, taken=None, towns=None):
    h = np.ones((64, 64), np.uint8) if h is None else h
    water = np.zeros((64, 64), bool)
    water[:, 40:43] = True
    return landmarks.place(Region(), specs, Nearby(), h, water, towns or {}, np.zeros((64, 64), bool) if taken is None else taken)


def test_a_landmark_keeps_off_streets_plots_and_the_other_bank():
    taken = np.zeros((64, 64), bool)
    taken[20:40, 30:39] = True
    (p,), _ = place({"a": {"at": [30, 38], "design": "wawel"}}, taken=taken, towns={"t": (30, 38)})
    x, y = p["at"]
    assert not taken[x, y] and y < 40 and x != 30


def test_a_landmark_by_the_sea_stands_above_it():
    h = np.ones((64, 64), np.uint8)
    h[:, :31] = 0  # level, but the sea will come over it
    (p,), _ = place({"a": {"at": [30, 27], "design": "wawel"}}, h)
    assert p["at"][1] >= 31


def test_a_long_landmark_needs_all_its_ground_level():
    h = np.ones((64, 64), np.uint8)
    h[31:, :] = 2
    (p,), _ = place({"a": {"at": [30, 20], "design": "parliament"}}, h)
    x, y = p["at"]
    assert p["long"] == 2 and np.ptp(h[x:x + 3, y:y + 2]) == 0


def test_castles_seek_high_ground():
    h = np.ones((64, 64), np.uint8)
    h[24:27, 24:27] = 2
    (p,), _ = place({"a": {"at": [22, 25], "design": "spis", "high": True}}, h)
    assert h[p["at"]] == 2


def test_every_landmark_has_its_number():
    assert landmarks.FIRST + len(landmarks.NAMES) == landscape.VINES[0]


def test_covers_leave_towns_fields_and_slopes_alone():
    t = {k: np.zeros((64, 64), "u2") for k in ("type", "height", "m5")}
    t["type"][30, 30] = sg.TT_HOUSE << 4
    t["m5"][10:20, 10:20] = 3 << 2  # fields
    t["height"][50:, :] = 1
    everywhere = np.ones((64, 64), bool)
    got = {(x, y): n for x, y, n in landscape.lay(t, {"vines": ~everywhere, "reeds": everywhere, "puszta": ~everywhere})}
    assert (30, 33) not in got and (30, 38) in got
    assert (15, 15) not in got and (5, 49) not in got and (5, 55) in got


def test_pastures_are_scattered_over_open_grass():
    t = {k: np.zeros((64, 64), "u2") for k in ("type", "height", "m5")}
    t["m5"][:, 40:] = 2 << 2  # rocks, at x from 40
    everywhere = np.ones((64, 64), bool)
    got = landscape.lay(t, {"vines": ~everywhere, "reeds": ~everywhere, "puszta": ~everywhere, "pasture": everywhere})
    at = np.array([p[:2] for p in got])
    assert {p[2] for p in got} == {landscape.SHEEP, landscape.HAY, landscape.HUT}
    assert at[:, 0].max() < 40
    apart = np.abs(at[:, None] - at[None]).max(2) + 99 * np.eye(len(at), dtype=int)
    assert apart.min() >= landscape.PASTURE_APART
