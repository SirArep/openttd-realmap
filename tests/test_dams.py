import numpy as np

from realmap import dams, rivers


def valley():
    """A river three tiles wide along x that ends at x = 63, with a pond and higher land beside it."""
    h, w = np.full((64, 40), 2, np.uint8), np.zeros((64, 40), bool)
    w[:63, 18:21] = True
    h[dams.corners(w)] = 1
    h[:, :4] = 5
    h = rivers.limit_slopes(h)
    metres = np.repeat(np.arange(64)[::-1, None], 40, 1).astype(float)
    return h, w, np.array([(x + 0.5, 19.5, 0, 1) for x in range(64)]), metres


def test_the_river_rises_above_the_dam_and_only_there():
    h, w, course, metres = valley()
    out, locks = dams.build({"dam": {"river": "r", "tile": [30, 19]}}, h, w, course, metres, {"r": 0})
    assert out[5, 19] == 2 and out[60, 19] == 1
    assert rivers.allowed(out)[w].all()
    assert max(np.abs(np.diff(out.astype(int), axis=a)).max() for a in (0, 1)) == 1
    assert (out[45:] == h[45:]).all()


def test_the_lock_leads_up():
    h, w, course, metres = valley()
    out, locks = dams.build({"dam": {"river": "r", "tile": [30, 19]}}, h, w, course, metres, {"r": 0})
    assert len(locks) == 1 and set(locks[:, 2]) == {dams.NE}
    for x, y, _ in locks:
        assert out[x, y] == 2 and out[x + 1, y] == 1  # the slope
        assert np.ptp(out[x + 1:x + 3, y:y + 2]) == np.ptp(out[x - 1:x + 1, y:y + 2]) == 0


def test_two_dams_make_two_steps():
    h, w, course, metres = valley()
    out, _ = dams.build({"low": {"river": "r", "tile": [45, 19]}, "high": {"river": "r", "tile": [20, 19]}}, h, w, course, metres, {"r": 0})
    assert [int(out[x, 19]) for x in (60, 30, 5)] == [1, 2, 3]


def test_another_arm_around_the_dam_gets_a_weir():
    h, w, course, metres = valley()
    w[10, 18:30] = w[55, 18:30] = w[10:56, 29] = True
    h[dams.corners(w)] = 1
    out, locks = dams.build({"dam": {"river": "r", "tile": [30, 19]}}, rivers.limit_slopes(h), w, course, metres, {"r": 0})
    assert len(locks) == 1 and rivers.allowed(out)[w].all()
    assert out[5, 19] == 2 and out[60, 19] == 1 and set(out[10:56, 29]) == {1, 2}


def test_a_pond_in_low_land_rises_with_it():
    h, w, course, metres = valley()
    h[1:, 22:36] = 1
    w[8:10, 26:28] = True
    out, _ = dams.build({"dam": {"river": "r", "tile": [30, 19]}}, rivers.limit_slopes(h), w, course, metres, {"r": 0})
    assert out[12, 24] == 2 and out[8, 26] == 2 and rivers.allowed(out)[w].all()
