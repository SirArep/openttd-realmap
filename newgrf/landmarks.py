"""Famous buildings, drawn after the real ones. x runs to the lower left, y to the lower right; see solid.py."""
import numpy as np
from scipy.ndimage import gaussian_filter

from solid import Solid

GLASS, DARK, WHITE, GOLD = (58, 72, 104), (72, 68, 68), (240, 238, 230), (228, 180, 52)
STONE, PALE, SAND, GREY = (222, 212, 188), (232, 228, 216), (200, 180, 144), (164, 156, 140)
COPPER, TILES, SLATE, PAVING, LAWN = (104, 152, 132), (172, 72, 48), (92, 92, 100), (148, 146, 142), (68, 104, 36)
ROCK = (140, 134, 122)


def wall(base, *rows, panes=6, glass=GLASS, fill=0.5, plinth=None, stripes=None):
    """Colour of a wall: windows in the rows (from, to), so many to a side."""
    def colour(z, u, side):
        c = np.tile(np.array(base, float), (len(z), 1))
        if stripes:
            c[z % stripes[0] < stripes[0] / 3] = stripes[1]
        for lo, hi in rows:
            c[(z >= lo) & (z < hi) & (np.abs(u * panes % 1 - 0.5) < fill / 2)] = glass
        if plinth:
            c[z < plinth[0]] = plinth[1]
        return c
    return colour


def spire(c, x, y, r, z0, z1, colour, sides=4, tip=0.0):
    c.body([(z0, r), (z1, tip or 0.06)], colour, sides=sides, at=(x, y))


def tower(c, x, y, r, z0, z1, base, roof, colour, rows=(), panes=2, sides=4):
    """A tower with a pointed roof of the given height."""
    c.body([(z0, r), (z1, r)], wall(base, *rows, panes=panes), sides=sides, at=(x, y))
    c.body([(z1, r + 0.25), (z1 + roof, 0.06)], colour, sides=sides, at=(x, y))


def onion(c, x, y, r, z, colour, sides=8):
    """A baroque cap: swelling, neck, small swelling, tip."""
    c.body([(z, r * 1.15), (z + 2.5 * r, r * 0.95), (z + 4 * r, r * 0.35), (z + 4.8 * r, r * 0.5), (z + 6 * r, 0.12), (z + 8.5 * r, 0.06)], colour, sides=sides, at=(x, y))


def dome(c, x, y, r, z, colour, high=2.6, lantern=5):
    t = np.linspace(0, np.pi / 2, 9)
    c.body([(z + high * r * np.sin(a), max(r * np.cos(a), 0.3)) for a in t], colour, at=(x, y))
    if lantern:
        top = z + high * r
        c.body([(top - 0.5, r * 0.22), (top + lantern * 0.6, r * 0.2)], WHITE, at=(x, y))
        c.body([(top + lantern * 0.6, r * 0.25), (top + lantern, 0.06)], colour, at=(x, y))


def mound(c, r, z, colour=ROCK, green=LAWN, seed=1, at=(0, 0)):
    """A rocky knoll with grass in patches."""
    rng = np.random.default_rng(seed)
    bumps = gaussian_filter(rng.random((40, 160)), (2.0, 1.5), mode="wrap")
    bumps = bumps.argsort(axis=None).argsort().reshape(bumps.shape) / bumps.size
    def f(h, u, side):
        k = bumps[(h / max(z, 1) * 39).astype(int).clip(0, 39), (u * 160).astype(int) % 160]
        return np.where(k[:, None] < 0.62, np.array(green) * (0.75 + 0.55 * k[:, None]), np.array(colour) * (2.2 - 1.45 * k[:, None]))
    c.body([(0, r), (z * 0.55, r * 0.86), (z, r * 0.68)], f, at=at)


def parliament():
    """Budapest: a long neo-Gothic front with a red dome in its middle and rows of pinnacles."""
    c, red, stone = Solid(110, 92, 30, 2), (148, 60, 48), (228, 220, 200)
    c.ground(lambda x, y: np.abs(y) < 7, PAVING)
    c.box(-6.5, 22.5, -3, 3, 0, 13, wall(stone, (2, 5), (7, 11), panes=22, fill=0.55))
    c.gable(-6.5, 22.5, -3, 3, 13, 5, red, stone)
    for x0, x1 in ((-7.4, -4), (20, 23.4)):  # the ends
        c.box(x0, x1, -4, 4, 0, 15, wall(stone, (2, 5), (7, 12), panes=5))
        c.gable(x0, x1, -4, 4, 15, 6, red, stone, "y")
    for x0, x1 in ((0, 3.4), (12.6, 16)):  # the two chambers
        c.box(x0, x1, -4, 4, 0, 18, wall(stone, (2, 5), (7, 15), panes=5))
        c.gable(x0, x1, -4, 4, 18, 7, red, stone, "y")
    c.box(5, 11, -4.6, 4.6, 0, 17, wall(stone, (1, 6), (8, 14), panes=6), red)
    c.body([(17, 3.1), (25, 3.0)], wall(stone, (18.5, 24), panes=16), at=(8, 0))
    dome(c, 8, 0, 2.9, 25, lambda z, u, s: np.where((u * 16 % 1 < 0.2)[:, None], (224, 190, 150), red), 3.4, 10)
    for x in (-7.2, -4.2, 0.2, 3.2, 5.2, 10.8, 12.8, 15.8, 20.2, 23.2):
        for y in (-4, 4):
            c.body([(0, 0.35), (21, 0.35), (27, 0.05)], stone, sides=4, at=(x, y))
    for x in np.arange(-3, 21, 2.0):
        c.body([(12, 0.22), (17.5, 0.05)], WHITE, sides=4, at=(x, 3))
    return c


def buda_castle():
    """The palace on its rampart above the Danube, with a green dome."""
    c, cream, roof = Solid(110, 84, 30, 2), (232, 218, 184), (112, 114, 116)
    c.box(-7.6, 23.6, -6.5, 6.8, 0, 9, lambda z, u, s: np.where(((z % 3 < 0.7) | (u * 26 % 1 < 0.08))[:, None], (148, 132, 104), SAND), LAWN)
    c.box(-6.5, 22.5, -3, 2.4, 9, 22, wall(cream, (11, 13.5), (15, 20), panes=20))
    c.gable(-6.5, 22.5, -3, 2.4, 22, 5, roof, cream)
    for x0, x1 in ((-7, -2.6), (18.6, 23)):
        c.box(x0, x1, -3, 5.4, 9, 23, wall(cream, (11, 13.5), (15, 20.5), panes=4))
        c.gable(x0, x1, -3, 5.4, 23, 5, roof, cream, "y")
    c.box(4.4, 11.6, -3.5, 4, 9, 25, wall(cream, (11, 14), (16, 23), panes=6), roof)
    c.body([(25, 2.8), (31, 2.7)], wall(cream, (26.5, 30.2), panes=14), at=(8, 0))
    dome(c, 8, 0, 2.7, 31, COPPER, 2.6, 7)
    return c


def esztergom():
    """The basilica: a green dome on a ring of columns, two square towers and a front with columns."""
    c = Solid(64, 84)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7.6, PAVING)
    c.box(-6.4, 4.4, -4.6, 4.6, 0, 15, wall(STONE, (3, 11), panes=6, fill=0.3), (150, 148, 140))
    for y in (-5, 5):  # towers beside the front
        c.box(2, 5.2, y - 1.6, y + 1.6, 0, 20, wall(STONE, (3, 8), (12, 18), panes=1, fill=0.4), (150, 148, 140))
        c.body([(20, 1.2), (22, 1.1)], STONE, sides=8, at=(3.6, y))
        dome(c, 3.6, y, 1.1, 22, COPPER, 2.2, 2)
    c.box(4.4, 6.8, -3.4, 3.4, 0, 12, wall(PALE, (1.5, 11), panes=8, glass=(112, 104, 92), fill=0.5), PALE)
    c.gable(4.4, 6.9, -3.6, 3.6, 12, 4.5, (150, 148, 140), PALE)
    c.body([(15, 3.6), (18, 3.6)], STONE, at=(-1.6, 0))
    c.body([(18, 3.1), (25, 3.1)], wall(PALE, (18.6, 24.4), panes=20, glass=(104, 100, 96)), at=(-1.6, 0))
    c.body([(25, 3.5), (26, 3.5)], PALE, at=(-1.6, 0))
    dome(c, -1.6, 0, 3.2, 26, lambda z, u, s: np.where((u * 16 % 1 < 0.15)[:, None], (148, 188, 168), COPPER), 2.5, 6)
    return c


def pannonhalma():
    """The abbey on its hill: long yellow wings around a tall tower."""
    c, yellow = Solid(64, 86), (228, 204, 140)
    mound(c, 7.9, 5, seed=3)
    c.box(-5.4, 5.4, -4.6, -1.6, 4, 14, wall(yellow, (6, 8), (10, 12.5), panes=9))
    c.gable(-5.4, 5.4, -4.6, -1.6, 14, 4, TILES, yellow)
    c.box(-5.4, -2.6, -4.6, 5, 4, 14, wall(yellow, (6, 8), (10, 12.5), panes=8))
    c.gable(-5.4, -2.6, -4.6, 5, 14, 4, TILES, yellow, "y")
    c.box(0.4, 5.6, 0.4, 3.2, 4, 12, wall(yellow, (6, 8), (9, 11), panes=5))
    c.gable(0.4, 5.6, 0.4, 3.2, 12, 4, TILES, yellow)
    c.box(-1.7, 1.7, -2.2, 1.2, 4, 26, wall(PALE, (8, 11), (14, 17), (20, 24.5), panes=2, fill=0.4), PALE)
    c.box(-1.3, 1.3, -1.8, 0.8, 26, 34, wall(PALE, (27, 33), panes=3, glass=(96, 92, 92), fill=0.55), PALE)
    c.body([(34, 1.3), (37, 1.2)], PALE, sides=8, at=(0, -0.5))
    dome(c, 0, -0.5, 1.3, 37, COPPER, 2.4, 6)
    return c


def debrecen():
    """The Great Church: yellow, two towers and a gable between them."""
    c, yellow = Solid(64, 76), (240, 204, 100)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7.6, PAVING)
    c.box(-6.6, 3, -3.4, 3.4, 0, 15, wall(yellow, (4, 11), panes=5, glass=(96, 100, 116), fill=0.3, plinth=(1.5, WHITE)))
    c.gable(-6.6, 3, -3.4, 3.4, 15, 7, (124, 72, 60), yellow)
    c.box(2.4, 5.6, -5.4, 5.4, 0, 17, wall(yellow, (2, 6), (9, 14), panes=7, fill=0.35, plinth=(1.5, WHITE)), WHITE)
    c.gable(2.4, 5.7, -2.6, 2.6, 17, 6, WHITE, yellow)
    for y in (-4.2, 4.2):
        c.box(2.6, 5.6, y - 1.5, y + 1.5, 17, 30, wall(yellow, (19, 21), (23, 28), panes=1, fill=0.45), WHITE)
        c.body([(30, 1.8), (31, 1.8)], WHITE, sides=4, at=(4.1, y))
        onion(c, 4.1, y, 1.45, 31, (96, 108, 104))
    return c


def szeged():
    """The Votive Church: brick with pale bands, two very tall towers and a dome behind them."""
    c, brick = Solid(64, 104), (180, 100, 68)
    look = dict(stripes=(5, (224, 200, 164)))
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7.6, PAVING)
    c.box(-6.8, 3.4, -3, 3, 0, 17, wall(brick, (5, 13), panes=5, fill=0.35, **look))
    c.gable(-6.8, 3.4, -3, 3, 17, 6, (108, 76, 68), brick)
    c.box(-5, -0.4, -4.8, 4.8, 0, 16, wall(brick, (5, 12), panes=3, fill=0.35, **look), (108, 76, 68))
    c.body([(19, 2.7), (26, 2.7)], wall(brick, (20.5, 24.5), panes=12, **look), at=(-2.6, 0))
    dome(c, -2.6, 0, 2.7, 26, (112, 128, 120), 2.4, 5)
    c.box(3, 5.4, -3, 3, 0, 22, wall(brick, (1, 7), (12, 18), panes=3, fill=0.5, **look))
    c.gable(3, 5.5, -3, 3, 22, 6, (108, 76, 68), PALE)
    for y in (-4.4, 4.4):
        c.box(2.8, 5.6, y - 1.4, y + 1.4, 0, 46, wall(brick, (8, 13), (18, 23), (28, 33), (38, 44), panes=2, fill=0.4, **look), brick)
        c.body([(46, 1.5), (60, 0.06)], (112, 128, 120), sides=4, at=(4.2, y))
        for dx, dy in ((1.2, 1.2), (1.2, -1.2), (-1.2, 1.2)):
            c.body([(46, 0.3), (51, 0.05)], PALE, sides=4, at=(4.2 + dx, y + dy))
    return c


def rampart(c, r, z, colour=SAND, inner=LAWN, bastions=(), top=1.5):
    """A square of walls with battlements around a yard, and round bastions at the given corners."""
    def stones(h, u, s):
        crown = (h > z - top * 0.6) & (u * 14 % 1 < 0.4)
        return np.where(crown[:, None], np.array(colour) * 0.62, np.where(((h % 3 < 0.6) & (u * 9 % 1 < 0.6))[:, None], np.array(colour) * 0.84, colour))
    c.box(-r, r, -r, r, 0, z, stones, inner)
    for x, y in bastions:
        c.body([(0, 2.1), (z, 1.9)], stones, at=(x * r, y * r))
        c.body([(z, 1.9), (z + 0.2, 1.9)], inner, at=(x * r, y * r))


def flag(c, x, y, z, *bands):
    c.beam((x, y, z), (x, y, z + 11), DARK, 0.8)
    for k, colour in enumerate(bands):
        c.beam((x, y + 0.2, z + 10.4 - 1.6 * k), (x, y + 2.6, z + 10.4 - 1.6 * k), colour, 1.6)


def eger():
    """The castle: broad stone walls with bastions, the bishop's house and a flag."""
    c = Solid(64, 62)
    rampart(c, 6.2, 9, bastions=((1, 1), (1, -1), (-1, 1)))
    c.box(-5, -1.6, -5, 4.4, 9, 16, wall(PALE, (11, 14), panes=6, fill=0.4))
    c.gable(-5, -1.6, -5, 4.4, 16, 6, TILES, PALE, "y")
    c.box(0.4, 3.4, -5, -1.4, 9, 14, wall(PALE, (11, 13), panes=3, fill=0.4))
    c.gable(0.4, 3.4, -5, -1.4, 14, 5, TILES, PALE)
    flag(c, 6.2, 6.2, 9, (204, 44, 40), WHITE, (56, 128, 64))
    return c


def stephansdom():
    """Vienna: one very tall spire, and a steep roof with a zigzag of coloured tiles."""
    c, stone = Solid(64, 122), (204, 188, 148)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7.8, PAVING)
    def tiles(t, u):
        zig = (t * 1.6 + np.abs(u * 4 % 1 - 0.5) * 1.2) % 1
        return np.select([zig[:, None] < 0.36, zig[:, None] < 0.68], [(236, 208, 92), (52, 108, 76)], (76, 72, 76))
    c.box(-6.8, 5.4, -3.4, 3.4, 0, 16, wall(stone, (4, 13), panes=5, glass=(84, 80, 88), fill=0.35))
    c.gable(-6.8, 5.4, -3.4, 3.4, 16, 17, tiles, stone)
    for x in np.arange(-6.6, 1, 2.45):
        c.body([(0, 0.4), (13, 0.35), (16, 0.05)], stone, sides=4, at=(x, 3.6))
    for y in (-2.6, 1.6):  # the towers of the west front
        tower(c, 5.6, y, 1.0, 0, 26, stone, 10, (148, 136, 108), rows=((17, 22),), panes=1)
    c.box(1.6, 5.8, 3.0, 7.0, 0, 26, wall(stone, (4, 12), (16, 23), panes=1, glass=(84, 80, 88), fill=0.35), stone)
    c.body([(26, 1.95), (48, 1.35)], wall(stone, (30, 44), panes=1, glass=(100, 92, 84), fill=0.35), sides=4, at=(3.7, 5.0))
    c.body([(48, 1.6), (49, 1.5), (92, 0.1)], lambda z, u, s: np.where((z % 5 < 1.3)[:, None], np.array(stone) * 0.7, stone), sides=8, at=(3.7, 5.0))
    c.body([(92, 0.25), (95, 0.1)], GOLD, at=(3.7, 5.0))
    for x, y in ((1.7, 6.9), (5.7, 6.9), (5.7, 3.1)):
        c.body([(24, 0.5), (31, 0.45), (39, 0.05)], stone, sides=4, at=(x, y))
    return c


def riesenrad():
    """The giant wheel in Vienna's Prater, with red cabins."""
    c, steel = Solid(72, 92), (156, 152, 152)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7, PAVING)
    hub, r = 34.0, 11.4
    ring = [(r * np.sin(a), hub + r * 2.449 * np.cos(a)) for a in np.linspace(0, 2 * np.pi, 31)]
    for x, shade in ((-1.0, 0.75), (1.0, 1.0)):
        tone = tuple(int(v * shade) for v in steel)
        for (y0, z0), (y1, z1) in zip(ring, ring[1:]):
            c.beam((x, y0, z0), (x, y1, z1), tone, 1.0)
        for y, z in ring[::2]:
            c.beam((x, 0, hub), (x, y, z), tone, 0.45)
    for y, z in ring[:-1:2]:
        c.box(-1.1, 1.1, y - 0.95, y + 0.95, z - 4.2, z - 0.4, wall((200, 48, 36), (z - 3.2, z - 1.6), panes=2, glass=WHITE, fill=0.6), (150, 36, 30))
    for x in (-2.6, 2.6):
        for y in (-4.5, 4.5):
            c.beam((x, y, 0), (x * 0.6, 0, hub), (112, 108, 108), 1.3)
    c.body([(hub - 1.5, 0.9), (hub + 1.5, 0.9)], DARK, at=(1.6, 0))
    c.box(2.6, 5.6, -3.4, 3.4, 0, 6, wall((214, 190, 150), (1.5, 4), panes=5), TILES)
    return c


def schonbrunn():
    """The palace in Vienna: yellow, wide and even, with a garden in front."""
    c, yellow = Solid(110, 66, 30, 2), (240, 204, 104)
    rng = np.random.default_rng(4)
    c.ground(lambda x, y: np.abs(y) < 7.7, (196, 184, 152))
    for x in (-4.5, 0.6, 15.4, 20.5):  # flower beds
        c.ground(lambda px, py, x=x: (np.abs(px - x) < 2) & (np.abs(py - 5.4) < 1.7), LAWN, 0.1)
        for _ in range(14):
            c.body([(0, 0.25), (1, 0.1)], ((216, 64, 72), (236, 200, 80), WHITE)[rng.integers(3)], at=(x + rng.uniform(-1.6, 1.6), 5.4 + rng.uniform(-1.3, 1.3)))
    look = dict(panes=1, fill=0.4, glass=(72, 92, 84))
    def front(z, u, side, n=24):
        out = wall(yellow, (2, 4.5), (6.5, 11), (12.5, 14.5), panes=n if side else 6, fill=0.42, glass=(72, 92, 84), plinth=(1, WHITE))(z, u, side)
        out[(z > 15.2) | (np.abs(z - 5.6) < 0.5)] = WHITE
        return out
    c.box(-6.6, 22.6, -3.4, 1.6, 0, 16, front, (132, 80, 68))
    for x0, x1 in ((-7.2, -3.6), (19.6, 23.2)):
        c.box(x0, x1, -4.4, 2.6, 0, 17, lambda z, u, s: front(z, u, s, 3), (132, 80, 68))
    c.box(3.6, 12.4, -4, 2.8, 0, 19, lambda z, u, s: front(z, u, s, 7), (132, 80, 68))
    c.box(5.6, 10.4, -3, 1.8, 19, 24, wall(yellow, (20, 23), panes=4, fill=0.4), (132, 80, 68))
    for x in np.arange(-6, 23, 2.2):
        c.body([(16, 0.25), (18.5, 0.12)], WHITE, at=(x, 1.5))
    c.body([(0, 1.4), (1, 1.4), (1, 0.5), (4, 0.4)], (140, 176, 196), at=(8, 5.6))
    return c


def bratislava():
    """The castle: a white block with a red roof and a tower on each corner."""
    c = Solid(64, 80)
    mound(c, 7.9, 6, seed=5)
    c.box(-4.6, 4.6, -4.6, 4.6, 5, 21, wall(WHITE, (8, 10.5), (13, 16), (18, 20), panes=6, fill=0.4), (120, 70, 56))
    c.body([(21, 4.9), (28, 2.4), (28.1, 0)], TILES, sides=4)
    for x, y, r, z in ((-4.4, -4.4, 1.3, 27), (4.4, -4.4, 1.9, 31), (4.4, 4.4, 1.3, 27), (-4.4, 4.4, 1.3, 27)):
        tower(c, x, y, r, 5, z, WHITE, 7, TILES, rows=((z - 5, z - 2.5),), panes=2)
    return c


def spis():
    """Spiš Castle: the ruins of a huge castle on a bare rock."""
    c, stone = Solid(64, 70), (216, 204, 176)
    mound(c, 7.9, 11, (164, 156, 136), (120, 136, 72), seed=8)
    rng = np.random.default_rng(6)
    def ruin(a, b, high, steps=7):
        for k in range(steps):
            p, q = (np.array(a) + (np.array(b) - a) * t for t in (k / steps, (k + 1) / steps))
            z = high + rng.uniform(-2.5, 2.5)
            lo, hi = np.minimum(p, q) - 0.25, np.maximum(p, q) + 0.25
            c.box(lo[0], hi[0], lo[1], hi[1], 6, z, wall(stone, (z - 4, z - 2), panes=1, glass=(100, 92, 84), fill=0.4), stone)
    ruin((-4.6, -4.4), (-4.6, 3.6), 22)
    ruin((-4.6, -4.4), (3.4, -4.4), 20)
    ruin((-4.6, 3.6), (1.6, 3.6), 17)
    ruin((3.4, -4.4), (3.4, 0.4), 15)
    ruin((1.6, 0.4), (1.6, 3.6), 15)
    c.box(-4, -0.6, -4, 0, 8, 25, wall(stone, (12, 15), (18, 22), panes=2, glass=(100, 92, 84), fill=0.35), (120, 108, 92))
    c.body([(8, 1.7), (34, 1.55)], wall(stone, (26, 29), panes=6, glass=(100, 92, 84), fill=0.3), at=(-2.4, 1.6))
    c.body([(34, 1.2), (34.1, 1.2)], (100, 92, 84), at=(-2.4, 1.6))
    return c


def kosice():
    """St Elisabeth's Cathedral: Gothic, with a patterned roof and two unequal towers."""
    c, stone = Solid(64, 88), (208, 196, 164)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7.6, PAVING)
    def tiles(t, u):
        k = ((t * 4 + u * 8) % 1 < 0.25) | ((t * 4 - u * 8) % 1 < 0.25)
        return np.where(k[:, None], (228, 196, 116), (132, 72, 60))
    c.box(-6.8, 3.4, -3.4, 3.4, 0, 14, wall(stone, (3, 11), panes=6, glass=(64, 68, 88), fill=0.35))
    c.gable(-6.8, 3.4, -3.4, 3.4, 14, 13, tiles, stone)
    c.box(-3.4, 0.4, -4.8, 4.8, 0, 14, wall(stone, (3, 11), panes=2, glass=(64, 68, 88), fill=0.4))
    c.gable(-3.4, 0.4, -4.8, 4.8, 14, 10, tiles, stone, "y")
    for x in np.arange(-6.6, 3, 1.9):
        c.body([(0, 0.4), (15, 0.35), (19, 0.05)], stone, sides=4, at=(x, 3.7))
    c.box(3, 5.8, -2, 2, 0, 22, wall(stone, (1, 6), (10, 17), panes=1, glass=(64, 68, 88), fill=0.5), stone)
    tower(c, 4.4, -3.4, 1.6, 0, 40, stone, 4, (112, 132, 116), rows=((8, 13), (20, 25), (32, 37)), panes=1, sides=8)
    onion(c, 4.4, -3.4, 1.3, 41, (112, 144, 124))
    tower(c, 4.4, 3.4, 1.6, 0, 28, stone, 9, (112, 132, 116), rows=((8, 13), (19, 24)), panes=1)
    return c


def wawel():
    """Wawel in Kraków: brick walls on the rock, the cathedral with its three towers and a golden dome."""
    c, brick = Solid(64, 88), (176, 104, 76)
    mound(c, 7.9, 6, (196, 188, 168), seed=9)
    c.body([(4, 6.0), (10, 5.9)], lambda z, u, s: np.where((z > 9)[:, None], (120, 68, 52), brick), sides=8)
    c.body([(10, 5.9), (10.1, 5.9)], (168, 160, 136), sides=8)
    c.box(-4.6, 1.6, -4.4, -2, 10, 19, wall(PALE, (12, 14), (16, 18), panes=6, fill=0.4))
    c.gable(-4.6, 1.6, -4.4, -2, 19, 5, TILES, PALE)
    c.box(-4.6, -2.4, -4.4, 3.4, 10, 19, wall(PALE, (12, 14), (16, 18), panes=6, fill=0.4))
    c.gable(-4.6, -2.4, -4.4, 3.4, 19, 5, TILES, PALE, "y")
    c.box(-1, 4, -0.6, 2, 10, 20, wall(PALE, (12, 17), panes=5, fill=0.35))
    c.gable(-1, 4, -0.6, 2, 20, 6, (116, 140, 124), PALE)
    tower(c, 3.6, -1.6, 1.25, 10, 36, brick, 1, COPPER, rows=((24, 27), (30, 34)), panes=1)
    onion(c, 3.6, -1.6, 1.2, 36, COPPER)
    c.body([(29, 0.75), (29.1, 0.75)], GOLD, at=(4.6, -1.6))
    tower(c, -0.8, -1.2, 1.2, 10, 30, brick, 8, COPPER, rows=((23, 27),), panes=1)
    tower(c, 4.4, 2.6, 1.0, 10, 24, brick, 7, COPPER, rows=((18, 22),), panes=1)
    c.box(0.6, 2.8, 2, 4.2, 10, 15, wall(PALE, (11, 14), panes=1, fill=0.35), PALE)
    dome(c, 1.7, 3.1, 1.15, 15, GOLD, 2.6, 3)
    return c


def graz():
    """The clock tower on the Schlossberg: a stout white tower, a wooden gallery and clocks to be seen from afar."""
    c = Solid(64, 84)
    mound(c, 7.9, 15, (148, 132, 112), seed=12)
    c.box(-4.6, 4.4, -4.4, 4.4, 9, 15, lambda z, u, s: np.where((z % 2.5 < 0.5)[:, None], (168, 148, 120), SAND), LAWN)
    def face(z, u, s):
        out = np.tile(np.array(WHITE, float), (len(z), 1))
        far = np.hypot((u - 0.5) * 5.2 * 2.449, z - 30)
        out[far < 5.2], out[far < 4.3] = GOLD, (48, 48, 60)
        out[(far < 4) & (np.abs((u - 0.5) * 12.7 - (z - 30) * 0.3) < 0.7) & (z > 30)] = GOLD
        out[(z > 18) & (z < 21) & (np.abs(u - 0.5) < 0.1)] = GLASS
        return out
    c.box(-2.6, 2.6, -2.6, 2.6, 13, 37, face, WHITE)
    c.box(-3.3, 3.3, -3.3, 3.3, 37, 40, lambda z, u, s: np.where((u * 9 % 1 < 0.45)[:, None], (92, 60, 40), (152, 104, 68)), DARK)
    c.body([(40, 3.7), (54, 0.7), (54, 0.8), (58, 0.8)], (140, 68, 52), sides=4)
    c.body([(58, 0.9), (63, 0.06)], (140, 68, 52), sides=4)
    return c


def timisoara():
    """The Orthodox cathedral: brick in patterns under a crowd of green-tiled spires."""
    c, brick, green = Solid(64, 104), (208, 148, 92), (76, 124, 84)
    look = dict(stripes=(4, (236, 212, 156)))
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7.6, PAVING)
    c.box(-6.2, 5.8, -3.6, 3.6, 0, 15, wall(brick, (4, 11), panes=6, fill=0.3, **look), green)
    c.box(-3.6, 1.4, -5.2, 5.2, 0, 14, wall(brick, (4, 11), panes=3, fill=0.3, **look), green)
    roof = lambda z, u, s: np.where((z % 4 < 1.2)[:, None], (184, 176, 96), green)
    for x, y, r, z, up in ((4.4, -3, 1.4, 27, 14), (4.4, 3, 1.4, 27, 14), (-4.6, -3, 1.1, 22, 10), (-4.6, 3, 1.1, 22, 10),
                           (-1.2, -4.4, 1.0, 20, 9), (-1.2, 4.4, 1.0, 20, 9), (1.9, -1.9, 0.8, 24, 9), (1.9, 1.9, 0.8, 24, 9)):
        tower(c, x, y, r, 0, z, brick, up, roof, rows=((z - 6, z - 1.5),), panes=1, sides=8)
    tower(c, -1.2, 0, 2.2, 14, 42, brick, 26, roof, rows=((22, 28), (33, 40)), panes=1, sides=8)
    c.body([(68, 0.2), (72, 0.1)], GOLD, at=(-1.2, 0))
    return c


def petrovaradin():
    """The fortress above the Danube at Novi Sad, with its white clock tower."""
    c, brick = Solid(64, 66), (188, 140, 104)
    rampart(c, 6.4, 13, brick, bastions=((1, 1), (1, -1), (-1, 1)))
    c.box(-5.4, -2.2, -5.4, 4.6, 13, 20, wall((236, 216, 164), (15, 18), panes=10, fill=0.4))
    c.gable(-5.4, -2.2, -5.4, 4.6, 20, 5, TILES, PALE, "y")
    c.box(2.8, 5.4, 2.8, 5.4, 13, 26, WHITE, WHITE)
    for x, y in ((5.5, 4.1), (4.1, 5.5)):  # the clock with its long hour hand
        c.body([(20, 0.9), (24, 0.9)], WHITE, at=(4.1, 4.1))
    c.box(2.7, 5.5, 2.7, 5.5, 19.5, 24.5, lambda z, u, s: np.where((np.hypot((u - 0.5) * 6.8, z - 22) < 2.1)[:, None], np.where((np.abs((u - 0.5) * 6.8) < 0.45)[:, None], GOLD, (40, 40, 48)), WHITE), WHITE)
    c.body([(26, 1.7), (32, 0.5), (32, 0.6), (34, 0.6), (38, 0.06)], TILES, sides=4, at=(4.1, 4.1))
    return c


def palanok():
    """Palanok Castle at Mukachevo: towers and red roofs around a yard, on a steep hill."""
    c, wash = Solid(64, 76), (232, 220, 188)
    mound(c, 7.9, 17, (140, 128, 104), seed=15)
    c.body([(12, 5.4), (20, 5.2)], wall(SAND, panes=1), sides=8)
    c.body([(20, 5.2), (20.1, 5.2)], (168, 160, 136), sides=8)
    for box, way in (((-4.2, 3.6, -4.2, -1.8), "x"), ((-4.2, -1.8, -4.2, 3.8), "y"), ((-0.2, 3.6, 1.2, 3.4), "x")):
        c.box(*box, 20, 29, wall(wash, (22, 24), (26, 28), panes=6, fill=0.4))
        c.gable(*box, 29, 5, TILES, wash, way)
    tower(c, 3.8, -3.4, 1.5, 14, 33, wash, 9, TILES, rows=((28, 31),), panes=6, sides=16)
    tower(c, 3.8, 3.0, 1.4, 14, 30, wash, 8, TILES, rows=((25, 28),), panes=6, sides=16)
    tower(c, -3.4, 3.8, 1.2, 14, 31, wash, 7, TILES, rows=((26, 29),), panes=1)
    return c


# In the order of their numbers in the file, which begin at 9.
ALL = [parliament, buda_castle, esztergom, pannonhalma, debrecen, szeged, eger, stephansdom, riesenrad, schonbrunn,
       bratislava, spis, kosice, wawel, graz, timisoara, petrovaradin, palanok]
MORE = ()  # drawn later, for other regions; the names go into MORE in realmap/landmarks.py, in the same order
