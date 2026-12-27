import numpy as np

from realmap import roads, savegame as sg, terrain


def land(h):
    n = h.shape[0]
    t = {k: np.zeros((n, n), d) for k, d in dict(type="u1", height="u1", m1="u1", m2=">u2", m3="u1", m4="u1",
                                                 m5="u1", m6="u1", m7="u1", m8=">u2").items()}
    t["height"][:] = h.T
    return t


def street(t, *tiles):
    for x, y in tiles:
        t["type"][y, x], t["m5"][y, x], t["m1"][y, x] = sg.TT_ROAD << 4, 15, 15


def test_road_heights_follow_the_foundations():
    h = np.full((8, 8), 2)
    h[4:] = 3               # rises along x at tiles 3
    z, level = roads.ends(h)
    assert (z[0, 0, 3, 3], z[0, 1, 3, 3]) == (2, 3) and not level[3, 3]
    assert (z[1, 0, 3, 3], z[1, 1, 3, 3]) == (3, 3)  # across the slope, on a foundation
    h = np.full((8, 8), 2)
    h[4, 4] = 3             # one corner: north of tile 4,4 and south of 3,3
    z, level = roads.ends(h)
    assert (z[0, 0, 4, 4], z[0, 1, 4, 4]) == (3, 2) and (z[0, 0, 3, 3], z[0, 1, 3, 3]) == (2, 3)
    assert not level[4, 4] and level[1, 1]


def test_towns_are_joined_over_hills_and_only_by_real_bridges():
    n = 128
    rng = np.random.default_rng(2)
    h = terrain.fit_slopes(np.round(rng.random((n, n)) * 2 + 2)).astype(int)
    h[:, 56:72] = 2
    h = terrain.limit_slopes(h).astype(int)
    t = land(h)
    t["type"][62:65] = sg.TT_WATER << 4  # a river along x at y = 62..64
    towns = [(30, 30), (90, 30), (60, 100)]
    street(t, *towns)
    away = np.zeros((n, n))
    net = roads.Roads(t, away)
    made, failed = roads.connect(net, towns)
    assert len(roads.groups(net, towns)) == 2 and failed  # no bridge, no road

    net = roads.Roads(t, away, [(60, 63, 2)])
    made, failed = roads.connect(net, towns)
    assert not failed and len(net.built) == 1
    assert len(roads.groups(net, towns)) == 1
    z, level = roads.ends(h)
    for x, y in np.argwhere(net.new):
        for axis, (dx, dy) in enumerate(roads.STEP):
            if net.bits[x, y] & roads.BITS[axis][1] and net.bits[x + dx, y + dy]:
                assert net.bits[x + dx, y + dy] & roads.BITS[axis][0]
                assert z[axis, 1, x, y] == z[axis, 0, x + dx, y + dy] >= 0
        if net.bits[x, y] not in (5, 10):
            assert level[x, y]
    roads.paint(t, net, {4: (30, 30)})
    kind = sg.tile_types(t).T
    assert (kind[net.new] == sg.TT_ROAD).all() and (kind == sg.TT_TUNNELBRIDGE).sum() == 2
    assert (t["type"] & 0x0C > 0).sum() == net.built[0][3] - 1


def test_a_main_route_keeps_near_the_real_road_in_long_steps():
    n = 160
    t = land(np.full((n, n), 2))
    towns = [(20, 20), (130, 130), (130, 30)]
    street(t, *towns)
    real = np.zeros((n, n), np.uint8)
    for k in range(20, 131):  # a motorway across the grid
        real[k, k] = 2
    links = roads.real_links(real, towns)
    assert [(i, j, share) for i, j, _, share in links] == [(0, 1, 1.0)]
    net = roads.Roads(t, real)
    roads.connect(net, towns[:2], real=links)
    x, y = np.argwhere(net.new).T
    assert (abs(x - y) / 2 ** 0.5).max() <= roads.BAND + 1
    corners = sum(int(b) not in (5, 10) for b in net.bits[net.new])
    assert 3 <= corners <= 12  # neither one big corner nor a zigzag
    assert net.new.sum() <= 221


def test_spare_stretches_and_dead_ends_go():
    n = 64
    t = land(np.full((n, n), 2))
    street(t, (10, 10), (50, 10))
    net = roads.Roads(t, np.zeros((n, n)))

    def line(*corners):
        tiles = [corners[0]]
        for x, y in corners[1:]:
            while tiles[-1] != (x, y):
                u, v = tiles[-1]
                tiles.append((u + np.sign(x - u), v) if u != x else (u, v + np.sign(y - v)))
        net.draw([(int(x), int(y), 0) for x, y in tiles])
    line((10, 10), (50, 10))
    line((20, 10), (20, 16), (40, 16), (40, 10))  # beside the first, and a little longer
    line((30, 10), (30, 4))                       # to nowhere
    assert net.simplify() == 1  # the two ends were streets before
    assert net.new[:, 10].sum() == 39 and not net.new[:, 11:].any() and not net.new[:, :10].any()
    assert len(roads.groups(net, [(10, 10), (50, 10)])) == 1


def test_a_new_bridge_keeps_off_roads_drawn_before():
    n = 64
    t = land(np.full((n, n), 2))
    t["type"][30:33] = sg.TT_WATER << 4  # y = 30..32
    towns = [(20, 20), (20, 45), (50, 29)]
    street(t, *towns)
    net = roads.Roads(t, np.zeros((n, n)), [(20, 31, 1)])
    net.draw([(x, 29, 0) for x in range(8, 51)])  # along the bank, over the places for bridge heads
    made, _ = roads.connect(net, towns)
    for axis, x, y, k, _ in net.built:
        dx, dy = roads.STEP[axis]
        assert not net.bits[x, y] and not net.bits[x + k * dx, y + k * dy]


def test_a_town_closed_in_by_houses_gives_up_one():
    t = land(np.full((64, 64), 2))
    towns = [(20, 30), (44, 30)]
    street(t, *towns)
    for x in range(18, 23):
        for y in range(28, 33):
            if max(abs(x - 20), abs(y - 30)) == 2 or max(abs(x - 20), abs(y - 30)) == 1:
                t["type"][y, x] = sg.TT_HOUSE << 4  # house number 0: one tile
    net = roads.Roads(t, np.zeros((64, 64)))
    roads.connect(net, towns)
    assert len(roads.groups(net, towns)) == 1
    assert (net.new & net.house).sum() == 2  # straight through both rings
