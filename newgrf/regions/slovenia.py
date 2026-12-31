"""Drawings of Slovenia and its neighbours, after the real ones. x runs to the lower left, y to the lower right; see solid.py."""
import numpy as np
from scipy.ndimage import gaussian_filter

from draw import CONCRETE, GRAVEL, band, disc, fence, hoops
from landmarks import COPPER, DARK, GLASS, GOLD, LAWN, PALE, PAVING, ROCK, SAND, SLATE, TILES, WHITE, dome, flag, mound, onion, tower, wall
from landscape import ground_of, patch, shade, specks
from solid import Solid

LIME, BROWN = (208, 204, 192), (112, 80, 64)  # limestone; the castle's roofs
WATER, WOODS = (44, 92, 116), ((60, 100, 40), (76, 116, 44), (52, 88, 36), (96, 124, 44))


def trees(c, spots, seed=1, size=1.0):
    """Round tree tops: (x, y, foot in pixels) each."""
    rng = np.random.default_rng(seed)
    for x, y, z in spots:
        r = size * rng.uniform(0.85, 1.2)
        c.body([(z, r * 0.5), (z + 1.5 * r, r), (z + 4 * r, r * 0.9), (z + 6 * r, r * 0.25)], WOODS[rng.integers(4)], sides=10, at=(x, y))


def crown(c, x0, x1, y0, y1, z, colour, step=1.3):
    """Battlements on the two sides that face us, and on the far ones."""
    for x in np.arange(x0 + 0.3, x1, step):
        for y in (y0 + 0.3, y1 - 0.3):
            c.box(x - 0.3, x + 0.3, y - 0.3, y + 0.3, z, z + 2, colour, colour)
    for y in np.arange(y0 + 0.3, y1, step):
        for x in (x0 + 0.3, x1 - 0.3):
            c.box(x - 0.3, x + 0.3, y - 0.3, y + 0.3, z, z + 2, colour, colour)


def ljubljana():
    """The castle above the city: a ring of stone houses under brown roofs, and the white clock tower with its flag."""
    c, stone = Solid(64, 92), (196, 180, 144)
    mound(c, 7.9, 14, seed=21)
    trees(c, [(6.6, -1, 1), (6.4, 2.4, 1), (4.6, 5.2, 1), (1.6, 6.8, 1), (-2.4, 6.9, 1), (6.2, -4, 1)], 2)
    c.body([(8, 6.3), (16, 6.1)], lambda z, u, s: np.where(((z % 3 < 0.7) & (u * 5 % 1 < 0.6))[:, None], np.array(stone) * 0.82, stone), sides=8)
    c.body([(16, 6.1), (16.1, 6.1)], (164, 156, 132), sides=8)
    for box, way, up in (((-5.4, 1.6, -5.2, -2.4), "x", 25), ((-5.4, -2.6, -5.2, 4.8), "y", 25), ((-2.6, 3.4, 2.4, 5.2), "x", 23)):
        c.box(*box, 14, up, wall(PALE, (up - 6, up - 3), panes=7, fill=0.35), PALE)
        c.gable(*box, up, 7, BROWN, PALE, way)
    c.box(3.2, 6.0, 1.2, 4.6, 12, 24, wall(stone, (19, 21.5), panes=2, fill=0.35), stone)  # the pentagonal tower
    c.body([(24, 2.2), (31, 0.06)], BROWN, sides=4, at=(4.6, 2.9))
    def clock(z, u, s):
        out = np.where((z < 27)[:, None], stone, WHITE).astype(float)
        far = np.hypot((u - 0.5) * 3.2 * 2.449, z - 38)
        out[far < 3.0], out[far < 2.2] = (72, 72, 84), WHITE
        out[(z > 29) & (z < 33) & (np.abs(u - 0.5) < 0.16)] = GLASS
        return out
    c.box(2.2, 5.4, -4.6, -1.4, 10, 44, clock, PALE)
    crown(c, 2.0, 5.6, -4.8, -1.2, 44, WHITE, 1.1)
    flag(c, 3.8, -3, 46, WHITE, (48, 84, 164), (204, 44, 40))
    return c


def bled():
    """The island in its lake: a white church with a slender dark spire among trees, the long stairs, and a boat."""
    c = Solid(110, 92, 30, 2)
    def lake(grow):
        return lambda x, y: ((x - 8) / (15.2 + grow)) ** 2 + (y / (7.2 + grow)) ** 2 < 1 + 0.05 * np.sin(5 * np.arctan2(y * 2, x - 8))
    c.ground(lake(0.45), (188, 176, 132))
    c.ground(lake(0), WATER, 0.1)
    for k in range(9):  # light on the water
        x, y = 8 + 12.5 * np.cos(k * 2.4), 5.2 * np.sin(k * 2.4)
        c.beam((x - 0.9, y + 0.9, 0.3), (x + 0.9, y - 0.9, 0.3), (92, 140, 156), 0.7)
    for x, r, z, seed in ((4.6, 3.2, 5, 1), (7.6, 4.3, 8, 2), (11, 3.4, 5, 3)):
        mound(c, r, z, (156, 148, 128), (64, 100, 40), seed, at=(x, 0))
    c.box(4.6, 9.0, -1.6, 1.2, 7, 16, wall(WHITE, (10, 14), panes=4, fill=0.25), WHITE)
    c.gable(4.6, 9.0, -1.6, 1.2, 16, 5, TILES, WHITE)
    c.box(9.0, 11.2, -1.3, 0.9, 6, 32, wall(WHITE, (14, 16), (26, 30), panes=1, fill=0.4), WHITE)
    c.body([(32, 1.35), (33, 1.35)], WHITE, sides=4, at=(10.1, -0.2))
    onion(c, 10.1, -0.2, 1.1, 33, (72, 76, 80))
    c.body([(42, 0.3), (50, 0.06)], (72, 76, 80), at=(10.1, -0.2))
    c.box(11.8, 13.6, -2.8, -0.9, 4, 9, wall(PALE, (6, 8), panes=2, fill=0.35), PALE)  # the provost's house
    c.gable(11.8, 13.6, -2.8, -0.9, 9, 4, (176, 100, 60), PALE)
    for k in range(9):  # the stairs
        c.box(11.6 + 0.42 * k, 12.05 + 0.42 * k, 0.6, 1.7, 0, 6.2 - 0.68 * k, (216, 208, 188), (232, 226, 208))
    trees(c, [(3.0, -1.2, 3), (3.4, 1.4, 2.5), (5.2, 2.6, 3), (7.2, 3.2, 3), (9.2, 3.0, 3), (2.4, 0.4, 1.5), (13.6, 2.0, 1), (11.4, 2.6, 2), (14.2, -1.6, 1),
              (4.0, -2.4, 4), (7.0, -3.2, 5)], 5, 0.9)
    c.body([(0.2, 0.5), (1.4, 0.7)], (120, 80, 48), sides=8, at=(18.6, 2.2))  # a pletna under its awning
    c.body([(0.2, 0.4), (1.2, 0.6)], (120, 80, 48), sides=8, at=(17.6, 2.6))
    c.box(17.6, 18.8, 1.9, 2.8, 3, 3.6, (204, 64, 52), (224, 84, 68))
    return c


def noise(shape, sigma, seed):
    """Even noise from 0 to 1 in soft blots."""
    a = gaussian_filter(np.random.default_rng(seed).random(shape), sigma)
    return a.argsort(axis=None).argsort().reshape(shape) / a.size


def predjama():
    """The white castle before the mouth of a cave, at the foot of a high wall of rock."""
    c = Solid(64, 92)
    streaks, bulge = noise((140, 160), (9, 2.5), 31), noise((140, 160), (10, 8), 32)
    s, t = (m.ravel() for m in np.meshgrid(np.linspace(-1, 1, 900), np.linspace(0, 1, 1200)))
    high = 40 + 22 * np.sqrt(1 - s ** 2) + 3 * np.sin(9 * s)
    row, col = (t * 139).astype(int), ((s + 1) / 2 * 159).astype(int)
    k, z = streaks[row, col], t * high
    b = -0.7 - 1.0 * s ** 2 - 1.2 * t + 1.6 * bulge[row, col]  # towards us
    across = 6.4 * s * (1 - 0.12 * t)
    rock = np.array((168, 164, 154)) * (0.70 + 0.5 * k[:, None])
    green = (z > high - 5 * bulge[row, col] - 3) | (k < 0.07)
    rock[green] = np.array((72, 108, 44)) * (0.75 + 0.5 * bulge[row, col][green][:, None])
    cave = (s / 0.36) ** 2 + ((z - 36) / 11) ** 2 < 1 + 0.15 * np.sin(5 * s + z / 4)
    rock[cave] = (40, 36, 42)
    c._add(np.stack([-across + b, across + b, z], 1), np.stack([1 - 0.5 * s, 1 + 0.5 * s, 0.5 + 0 * s], 1), rock)
    mound(c, 7.9, 8, (148, 140, 124), seed=33)
    white, roof = (240, 234, 220), (152, 124, 104)
    for x0, x1, y0, y1, up, along in ((2.6, 5.2, -3.6, 0.4, 19, "y"), (1.4, 4.6, 0.2, 3.4, 23, "x"), (-0.8, 2.4, 3.2, 5.6, 19, "x")):
        c.box(x0, x1, y0, y1, 5, up, wall(white, (8, 10), (12.5, 14.5), (17, 18.5) if up < 20 else (17, 19.5), panes=4, fill=0.35), white)
        c.gable(x0 - 0.2, x1 + 0.2, y0 - 0.2, y1 + 0.2, up, 4, roof, white, along)
    c.box(-3.0, -0.8, 4.2, 6.2, 5, 22, wall(white, (9, 11), (16, 18.5), panes=2, fill=0.35), white)  # the tower at the right end
    c.body([(22, 1.35), (28, 0.1)], roof, sides=4, at=(-1.9, 5.2))
    trees(c, [(7.0, -3.4, 0), (6.9, 0.8, 0), (5.8, 4.2, 0), (2.6, 7.0, 0), (-1.6, 7.4, 0)], 6, 0.8)
    return c


def piran():
    """St George's above the sea: a long white church with red roofs, and a bell tower like that of San Marco in Venice."""
    c, brick = Solid(64, 92), (188, 160, 120)
    c.box(-7.6, 7.6, -7.0, 7.0, 0, 5, lambda z, u, s: np.where(((z % 2.5 < 0.5) & (u * 11 % 1 < 0.7))[:, None], (164, 152, 124), (196, 184, 152)), LAWN)
    c.ground(lambda x, y: (np.abs(x) < 7.2) & (y > 2.4) & (y < 6.4), PAVING, 5.1)
    c.box(-6.8, 2.6, -5.4, -0.6, 5, 19, wall(WHITE, (12, 16), panes=5, fill=0.25), WHITE)
    c.gable(-6.8, 2.6, -5.4, -0.6, 19, 6, TILES, WHITE)
    c.box(-3.6, 1.6, -0.8, 1.6, 5, 13, wall(WHITE, (8, 10.5), panes=3, fill=0.25), WHITE)
    c.gable(-3.6, 1.6, -0.8, 1.6, 13, 3, TILES, WHITE)
    def campanile(z, u, s):
        out = np.tile(np.array(brick, float), (len(z), 1))
        out[(np.abs(u - 0.5) > 0.36) | (z % 4 < 0.6)] = (168, 140, 104)
        out[np.hypot((u - 0.5) * 3 * 2.449, z - 29) < 2.2] = WHITE
        return out
    c.box(2.0, 5.0, 2.0, 5.0, 5, 41, campanile, brick)
    c.box(1.8, 5.2, 1.8, 5.2, 41, 42, WHITE, WHITE)
    c.box(2.1, 4.9, 2.1, 4.9, 42, 49, wall(WHITE, (43, 47.5), panes=4, glass=(80, 72, 68), fill=0.5), WHITE)
    c.box(2.4, 4.6, 2.4, 4.6, 49, 53, wall(brick, panes=1), WHITE)
    c.body([(53, 1.25), (68, 0.1)], (176, 152, 116), sides=4, at=(3.5, 3.5))
    c.body([(68, 0.4), (72, 0.15)], (104, 152, 132), at=(3.5, 3.5))
    c.body([(5, 1.7), (11, 1.7)], wall(WHITE, (7.5, 9.5), panes=1, fill=0.3), sides=8, at=(-4.4, 4.4))  # the baptistery
    c.body([(11, 2.0), (15, 0.4), (17, 0.1)], (184, 116, 80), sides=8, at=(-4.4, 4.4))
    return c


def zagreb():
    """The cathedral: a pale front with two tall openwork spires, and a long green roof behind."""
    c, stone = Solid(64, 116), (228, 216, 184)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7.8, PAVING)
    c.box(-7.2, 3.4, -3.6, 3.6, 0, 17, wall(stone, (4, 13), panes=6, glass=(84, 88, 104), fill=0.3))
    c.gable(-7.2, 3.4, -3.6, 3.6, 17, 11, COPPER, stone)
    for x in np.arange(-7, 3, 1.77):
        c.body([(0, 0.4), (14, 0.35), (18, 0.05)], stone, sides=4, at=(x, 3.9))
    def front(z, u, s):
        out = wall(stone, (18, 25), panes=5, glass=(84, 88, 104), fill=0.5)(z, u, s)
        out[np.abs(u - 0.5) > 0.32] = stone
        out[(np.abs(u - 0.5) < 0.12) & (z < 9 - np.abs(u - 0.5) * 30)] = (76, 60, 52)
        out[np.hypot((u - 0.5) * 14, (z - 14) * 0.8) < 2] = (84, 88, 104)
        return out
    c.box(3.2, 5.6, -5, 5, 0, 28, front, stone)
    c.gable(3.4, 5.7, -1.8, 1.8, 28, 9, stone, stone)
    for y in (-3.6, 3.6):
        c.box(2.8, 6.0, y - 1.6, y + 1.6, 0, 47, wall(stone, (30, 42), panes=2, glass=(96, 88, 84), fill=0.35), stone)
        for dx, dy in ((1.4, 1.4), (1.4, -1.4), (-1.4, 1.4)):
            c.body([(45, 0.4), (51, 0.3), (56, 0.05)], stone, sides=4, at=(4.4 + dx, y + dy))
        c.body([(47, 1.45), (54, 1.25)], wall(stone, (48.5, 53), panes=1, glass=(96, 88, 84), fill=0.4), sides=8, at=(4.4, y))
        c.body([(54, 1.3), (88, 0.08)], lambda z, u, s: np.where((z % 4 < 1.3)[:, None], (160, 148, 124), stone), sides=8, at=(4.4, y))
        c.body([(88, 0.25), (91, 0.1)], GOLD, at=(4.4, y))
    return c


def hochosterwitz():
    """The castle on a steep cone of rock, with gate towers along the winding way up."""
    c, white, roof = Solid(64, 92), (238, 234, 222), (72, 68, 76)
    profile = ((0, 7.9), (8, 7.3), (18, 5.9), (28, 4.5), (33, 3.9))
    blots = noise((40, 160), (2, 2.5), 41)
    def rock(z, u, side):
        k = blots[(z / 34 * 39).astype(int).clip(0, 39), (u * 160).astype(int) % 160]
        return np.where(k[:, None] < 0.68, np.array((72, 108, 44)) * (0.7 + 0.6 * k[:, None]), np.array((192, 184, 164)) * (1.9 - 1.05 * k[:, None]))
    c.body(profile, rock)
    def spot(a, z):
        r = float(np.interp(z, *zip(*profile)))
        return r * np.cos(a), r * np.sin(a)
    turns = ((-1.0, 3), (2.6, 13), (-0.8, 24))
    for (a, z), (b, y) in zip(turns, turns[1:]):  # the wall beside the way, up and back again
        for t in np.linspace(0, 1, 46):
            up = z + (y - z) * t
            c.body([(up - 1, 0.42), (up + 2.4, 0.38)], (220, 212, 192), sides=4, at=spot(a + (b - a) * t, up))
    for a, z in ((-0.5, 4.2), (0.75, 8), (1.9, 11.2), (1.5, 17), (0.2, 20.6)):  # some of the fourteen gates
        x, y = spot(a, z)
        c.box(x - 0.75, x + 0.75, y - 0.75, y + 0.75, z - 1, z + 6, wall(white, (z + 0.5, z + 3.2), panes=1, glass=(72, 60, 52), fill=0.4), white)
        c.body([(z + 6, 0.95), (z + 10, 0.06)], roof, sides=4, at=(x, y))
    c.body([(30, 4.1), (37, 4.0)], lambda z, u, s: np.where(((z % 3 < 0.6) & (u * 4 % 1 < 0.6))[:, None], (188, 180, 160), (216, 208, 188)), sides=8)
    c.body([(37, 4.0), (37.1, 4.0)], LAWN, sides=8)
    for box, along in (((-3.4, 2.2, -3.4, -1.2), "x"), ((-3.4, -1.2, -3.4, 2.6), "y")):
        c.box(*box, 36, 45, wall(white, (38, 40), (41.5, 43.5), panes=5, fill=0.4), white)
        c.gable(*box, 45, 5, roof, white, along)
    for x, y in ((2.6, -2.6), (-2.6, 2.8)):
        tower(c, x, y, 1.0, 33, 46, white, 6, roof, rows=((41.5, 43.5),), panes=5, sides=16)
    c.box(-0.4, 1.8, 0.6, 2.0, 36, 42, wall(white, (38, 40.5), panes=2, fill=0.3), white)  # the church
    c.gable(-0.4, 1.8, 0.6, 2.0, 42, 3.5, roof, white)
    tower(c, 2.4, 1.3, 0.6, 34, 48, white, 10, roof, rows=((44, 46.5),), panes=1)
    return c


def miramare():
    """The white castle on its rock by the sea, with battlements and one tall square tower."""
    c, white = Solid(64, 74), (244, 240, 230)
    c.box(-7.6, 7.6, -7.0, 7.4, 0, 6, lambda z, u, s: np.where((np.sin(u * 61 + z) > 0.4)[:, None], (156, 144, 116), (188, 176, 144)), LAWN)
    c.ground(lambda x, y: (y > 4.6) & (y < 7) & (np.abs(x) < 7.2) | (x > 4.8) & (x < 7.2) & (np.abs(y) < 7), PAVING, 6.1)
    look = wall(white, (8, 10.5), (13, 17), (19.5, 22), panes=5, fill=0.4)
    c.box(-6.6, 4.4, -5.6, 0.2, 6, 24, lambda z, u, s: wall(white, (8, 10.5), (13, 17), (19.5, 22), panes=8 if s else 5, fill=0.4)(z, u, s), (188, 180, 164))
    crown(c, -6.6, 4.4, -5.6, 0.2, 24, white, 1.35)
    c.box(-6.6, -1.4, -0.4, 4.0, 6, 24, look, (188, 180, 164))
    crown(c, -6.6, -1.4, -0.4, 4.0, 24, white, 1.35)
    c.box(1.6, 4.8, -0.4, 2.8, 6, 40, wall(white, (9, 12), (17, 20), (25, 28), (33, 36), panes=1, fill=0.4), white)
    c.box(1.4, 5.0, -0.6, 3.0, 38, 41, white, (200, 192, 176))
    crown(c, 1.4, 5.0, -0.6, 3.0, 41, white, 1.1)
    c.beam((3.2, 1.2, 41), (3.2, 1.2, 53), DARK, 0.8)
    for x, y in ((0, 6.0), (-3.4, 6.0), (6.2, -3.4)):  # flower beds
        c.body([(6, 0.9), (7, 0.7)], (84, 128, 48), at=(x, y))
        c.body([(7, 0.45), (7.8, 0.2)], (212, 72, 80), at=(x, y))
    return c


def sljeme():
    """The tower above Zagreb: terraces like a stack of plates, a great round cabin over them, and a long striped aerial."""
    c, pale = Solid(52, 108), (224, 212, 184)
    c.ground(disc(5.2), PAVING)
    c.body([(0, 4.4), (4, 4.4)], band((206, 198, 180), GLASS, (1.2, 3), panes=18))
    c.body([(4, 4.7), (5, 4.7)], (150, 146, 138))
    c.body([(5, 1.9), (44, 1.6)], pale)
    for z, r in ((19, 3.2), (26, 3.5), (33, 3.5)):
        c.body([(z - 1.8, 1.8), (z, r), (z + 1.2, r)], (212, 200, 172))
        c.body([(z + 1.2, r * 0.97), (z + 2, r * 0.97)], WHITE)
    for x, y, z in ((2.2, 0.6, 22.5), (0.4, 2.2, 29.5), (2.1, 1.0, 29.5), (0.8, 2.1, 22.5)):  # dishes
        c.body([(z - 1.4, 0.7), (z + 1.4, 0.7)], WHITE, at=(x, y))
    c.body([(38, 2.0), (41, 4.2), (49, 4.6)], band(pale, GLASS, (42.4, 44), (46, 48), panes=24))
    c.body([(49, 4.8), (50.2, 4.8)], WHITE)
    c.body([(50.2, 2.6), (54, 2.4)], pale)
    c.body([(54, 1.5), (57, 1.1)], (196, 188, 168))
    c.body([(57, 0.95), (74, 0.8)], hoops(3.4))
    c.body([(74, 0.6), (90, 0.4)], hoops(3.4))
    return c


def dobratsch():
    """The tower on the Dobratsch: a stout white drum with red balconies, and a slim striped tube held by ropes."""
    c, red = Solid(64, 108), (204, 44, 40)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 6.6, GRAVEL)
    for x, y in ((6.6, -1.8), (-1.8, 6.6), (-4.8, -4.8)):
        c.beam((x, y, 0.5), (x * 0.1, y * 0.1, 62), DARK, 0.45)
    c.box(1.4, 6.4, 2.6, 5.6, 0, 4.5, wall(WHITE, (1.5, 3.2), panes=6, fill=0.4), (168, 172, 176))  # the machine house
    c.body([(0, 3.1), (9, 3.1)], band(WHITE, (120, 124, 132), (3.6, 4.4), (6.6, 7.4)))
    c.body([(9, 3.3), (10, 3.3)], (200, 200, 196))
    c.body([(10, 2.4), (29, 2.3)], (240, 240, 236))
    for z in (12.5, 16, 19.5, 23):
        c.body([(z, 3.0), (z + 1, 3.0)], red)
    for x, y, z in ((2.8, 0.8, 15), (0.8, 2.8, 18.4), (2.4, 1.8, 21.8), (1.8, 2.4, 15)):
        c.body([(z - 1.1, 0.55), (z + 1.1, 0.55)], WHITE, at=(x, y))
    c.body([(29, 2.6), (30.4, 2.6)], red)
    c.body([(30.4, 1.6), (33, 1.0)], red)
    c.body([(33, 0.85), (90, 0.6)], hoops(8))
    for z in (47, 63, 75):
        c.body([(z, 1.4), (z + 1, 1.4)], (168, 40, 36))
    return c


def krvavec():
    """The transmitter on Krvavec: a white shaft with round platforms, rising from a white house with one slanting wall."""
    c, white = Solid(64, 88), (240, 238, 230)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 7, GRAVEL)
    for k, z in enumerate(np.arange(0, 15, 0.5)):  # the slanting wall faces the lower left
        c.box(-4.4, 4.6 - 0.12 * k, -4.4, 0.8, z, z + 0.52, (228, 226, 218), (204, 202, 194))
    c.box(-4.4, 2.0, 0.8, 5.2, 0, 7, wall(white, (2, 4.5), panes=5, fill=0.5), (168, 166, 160))
    for z in (10, 13):  # balconies with dishes
        c.box(-3.6, 1.2, 0.8, 2.8, z, z + 0.7, (200, 198, 190), (216, 214, 206))
    for x, z in ((0.6, 12.4), (-1.4, 12.4), (-2.8, 15.6), (0.2, 15.6)):
        c.body([(z - 1.3, 0.6), (z + 1.3, 0.6)], WHITE, at=(x, 2.4))
    c.body([(15, 1.5), (52, 1.1)], lambda z, u, s: np.where((z % 5 < 0.7)[:, None], (196, 194, 188), white), at=(0, -1.8))
    for z, r in ((24, 2.7), (38, 2.4), (50, 1.7)):
        c.body([(z - 1.2, 1.4), (z, r), (z + 1, r)], (150, 148, 142), at=(0, -1.8))
    c.body([(52, 1.15), (62, 1.0)], hoops(3.3), at=(0, -1.8))
    c.body([(54.5, 1.6), (55.5, 1.6)], (150, 148, 142), at=(0, -1.8))
    c.body([(61, 1.5), (63, 1.5), (64, 0.6)], (172, 60, 48), at=(0, -1.8))
    fence(c, 6.8, 7)
    return c


WOOD = (128, 100, 72)


def toplar():
    """The double hayrack: two walls of poles, some full of hay, under one great roof with a boarded gable."""
    c, dark = patch(8, (104, 124, 56), 7.2), (92, 68, 48)
    def rack(z, u, side):
        hay = (np.floor(u * 4) % 2 == 0) & (z > 3)
        out = np.where(hay[:, None], np.where((np.sin(u * 90 + z) > 0)[:, None], (208, 188, 96), (176, 160, 80)), (60, 52, 44)).astype(float)
        out[(z % 2.6 < 0.9) | (u * 4 % 1 < 0.14) | (u > 0.965)] = WOOD
        return out
    def gate(z, u, side):
        out = np.tile(np.array((56, 48, 40), float), (len(z), 1))
        out[(np.abs(u - 0.5) > 0.42) | (z > 9)] = WOOD
        out[(z > 7.4) & (z < 9)] = (156, 124, 88)
        return out
    c.box(-5.6, 5.2, -3.6, 3.6, 0, 13, lambda z, u, s: rack(z, u, s) if s else gate(z, u, s), dark)
    c.gable(-6.6, 6.2, -4.8, 4.8, 11.5, 14, lambda t, u: np.where((t * 6 % 1 < 0.25)[:, None], (136, 72, 52), (176, 96, 64)), (140, 108, 76), "x")
    c.box(6.15, 6.3, -0.6, 0.6, 15, 18, (72, 52, 40), WOOD)
    return c


def kozolec():
    """The single hayrack: one long row of posts and poles under a narrow roof, hung with hay."""
    c = patch(9, (104, 124, 56), 7.0)
    for x in np.arange(-6.6, 6.7, 3.3):
        c.box(x - 0.35, x + 0.35, -0.35, 0.35, 0, 17, (112, 84, 60), WOOD)
    for k, z in enumerate(np.arange(3, 16, 2.2)):
        c.beam((-6.6, 0.4, z), (6.6, 0.4, z), (152, 120, 84), 0.8)
        for b in range(4):
            if (b + 1) % 3:
                c.box(-6.1 + 3.3 * b, -3.8 + 3.3 * b, -0.25, 0.3, z + 0.3, z + 1.8, ((208, 188, 96), (184, 168, 84))[k % 2])
    c.gable(-7.4, 7.4, -1.5, 1.5, 16, 5, lambda t, u: np.where((u * 16 % 1 < 0.2)[:, None], (100, 72, 56), (144, 88, 64)), WOOD)
    return c


def olives(slope):
    """Rows of olive trees, silvery green on red earth."""
    c, z, rng = Solid(64, 60, 18), ground_of(slope), np.random.default_rng(50 + slope)
    specks(c, z, (148, 96, 64), 0.5, rng)
    for i in (-5.2, 0, 5.2):
        for j in (-5.2, 0, 5.2):
            x, y = i + rng.uniform(-0.5, 0.5), j + rng.uniform(-0.5, 0.5)
            up, green = z(x, y), np.array(((132, 148, 104), (116, 136, 92), (148, 160, 116))[rng.integers(3)])
            shade(c, z, x, y, 1.7, (76, 72, 44))
            c.beam((x, y, up), (x + 0.2, y, up + 3.4), (96, 80, 64), 1.3)
            for dx, dy, dz, r in ((-0.6, 0.2, 2.6, 1.15), (0.7, -0.3, 3.0, 1.1), (0.1, 0.5, 4.4, 0.95)):
                c.body([(up + dz, r * 0.5), (up + dz + 1.2, r), (up + dz + 2.8, r * 0.9), (up + dz + 4, r * 0.3)], green, sides=8, at=(x + dx, y + dy))
    return c


def _stones(c, z, rng, n, big=0.75):
    for _ in range(n):
        x, y = rng.uniform(-6.8, 6.8, 2)
        r, up = rng.uniform(0.35, big), z(x, y)
        c.body([(up, r), (up + 1.7 * r, r * 0.9), (up + 2.8 * r, r * 0.4)], np.array(LIME) * rng.uniform(0.9, 1.12), sides=6, at=(x, y), turn=rng.uniform(0, 1))


def karst_rock(slope):
    """Pale limestone that shows through thin grass, and a juniper."""
    c, z, rng = Solid(64, 60, 18), ground_of(slope), np.random.default_rng(70 + slope)
    specks(c, z, (132, 136, 84), 0.45, rng)
    specks(c, z, (188, 184, 168), 0.12, rng)
    _stones(c, z, rng, 26, 1.0)
    for x, y in rng.uniform(-5, 5, (2, 2)):
        shade(c, z, x, y, 0.9, (56, 72, 36))
        c.body([(z(x, y), 0.6), (z(x, y) + 3, 0.7), (z(x, y) + 7, 0.1)], (56, 88, 52), sides=8, at=(x, y))
    return c


def karst_wall(slope):
    """A small field of the Karst between dry stone walls."""
    c, z, rng = Solid(64, 60, 18), ground_of(slope), np.random.default_rng(90 + slope)
    specks(c, z, (132, 136, 84), 0.4, rng)
    _stones(c, z, rng, 7)
    for t in np.arange(-7.4, 7.5, 0.62):
        for x, y in ((t, -7.2), (7.2, t)):  # on two edges, so that neighbours join into a net of fields
            r, up = rng.uniform(0.42, 0.56), z(x, y)
            c.body([(up, r), (up + 2.4 + rng.uniform(0, 0.8), r * 0.85)], np.array(LIME) * rng.uniform(0.82, 1.1), sides=5, at=(x, y), turn=rng.uniform(0, 1))
    return c
