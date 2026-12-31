"""Drawings of the Netherlands, after the real ones. x runs to the lower left, y to the lower right; see solid.py."""
import numpy as np

from draw import CONCRETE, PAVING, disc
from landmarks import DARK, GLASS, GOLD, LAWN, PALE, SLATE, TILES, WHITE, flag, onion, spire, wall
from landscape import ground_of, patch, shade, specks
from solid import Solid

BRICK, BROWN, SANDSTONE = (156, 100, 76), (148, 116, 88), (204, 192, 164)
WATER, DITCH, REED = (52, 100, 132), (60, 108, 140), (96, 112, 48)
RED, BLUE = (188, 48, 40), (52, 88, 156)


def square(r=7.7):
    return lambda x, y: np.maximum(abs(x), abs(y)) < r


def domtoren():
    """Three storeys, each smaller than the one below: two square ones of brown brick, and an open eight-sided lantern of pale stone."""
    c = Solid(64, 132)
    c.ground(square(), PAVING)
    c.box(-7.2, 7.2, -7.2, -4.6, 0, 8, wall(BRICK, (3, 6), panes=7, fill=0.4))  # houses at its foot
    c.gable(-7.2, 7.2, -7.2, -4.6, 8, 5, TILES, BRICK)
    c.box(-3.8, 3.8, -3.8, 3.8, 0, 34, wall(BROWN, (4, 13), (17, 31), panes=3, fill=0.42, glass=(84, 68, 60)), SANDSTONE)
    c.body([(33, 4.1), (35.5, 4.1)], SANDSTONE, sides=4)
    c.box(-3.2, 3.2, -3.2, 3.2, 35, 68, wall(BROWN, (39, 50), (52, 65), panes=3, fill=0.45, glass=(84, 68, 60)), SANDSTONE)
    c.body([(67, 3.5), (69.5, 3.5)], SANDSTONE, sides=4)
    for x in (-3, 3):
        for y in (-3, 3):
            spire(c, x, y, 0.45, 69, 77, SANDSTONE)
    c.body([(69, 2.5), (95, 2.4)], lambda z, u, s: np.where(((abs(u - 0.5) < 0.27) & (z > 72) & (z < 92))[:, None], (76, 72, 76), SANDSTONE), sides=8)
    c.body([(95, 2.7), (96.5, 2.7)], SANDSTONE, sides=8)
    c.body([(96.5, 2.2), (104, 0.4), (107, 0.1)], SLATE, sides=8)
    c.beam((0, 0, 106), (0, 0, 112), GOLD, 1.0)
    return c


def westerkerk():
    """A brick church with great pale windows, and the tower that carries the blue imperial crown."""
    c, brick = Solid(64, 104), (140, 84, 68)
    c.ground(square(), PAVING)
    c.box(-7.2, 3.4, -3.6, 3.6, 0, 15, wall(brick, (4, 12), panes=4, glass=(196, 196, 184), fill=0.42, plinth=(1.5, SANDSTONE)))
    c.gable(-7.2, 3.4, -3.6, 3.6, 15, 9, SLATE, brick)
    for x in (-5.4, -0.2):  # the two cross roofs
        c.box(x - 1.5, x + 1.5, 0, 4.4, 0, 16, wall(brick, (4, 14), panes=1, glass=(196, 196, 184), fill=0.5))
        c.gable(x - 1.5, x + 1.5, 0, 4.5, 16, 7, SLATE, SANDSTONE, "y")
    c.box(2.6, 6.8, -2.1, 2.1, 0, 38, wall(brick, (8, 14), (20, 26), panes=1, fill=0.3), SANDSTONE)
    def dial(z, u, side):
        out = np.tile(np.array(brick, float), (len(z), 1))
        far = np.hypot((u - 0.5) * 4.2 * 2.449, z - 33)
        out[far < 3.4], out[far < 2.5] = GOLD, (40, 44, 72)
        return out
    c.box(2.6, 6.85, -2.1, 2.15, 28, 38, dial, SANDSTONE)
    c.body([(38, 2.5), (40, 2.5)], WHITE, sides=4, at=(4.7, 0))
    c.body([(40, 1.75), (52, 1.7)], wall(PALE, (42, 50), panes=2, glass=DARK, fill=0.45), sides=4, at=(4.7, 0))
    c.body([(52, 2.0), (53.5, 2.0)], WHITE, sides=4, at=(4.7, 0))
    c.body([(53.5, 1.35), (62, 1.3)], wall(PALE, (55, 60.5), panes=1, glass=DARK, fill=0.45), sides=4, at=(4.7, 0))
    c.body([(62, 1.6), (63.5, 1.6)], WHITE, sides=4, at=(4.7, 0))
    c.body([(63.5, 1.0), (69, 1.0)], SLATE, sides=8, at=(4.7, 0))
    c.body([(69, 1.75), (71, 1.75)], GOLD, at=(4.7, 0))  # the crown
    c.body([(71, 1.5), (74, 2.0), (77, 1.5), (79, 0.5)], lambda z, u, s: np.where((u * 6 % 1 < 0.22)[:, None], GOLD, BLUE), at=(4.7, 0))
    c.body([(79, 0.6), (81, 0.6), (82, 0.1)], GOLD, at=(4.7, 0))
    c.beam((4.7, 0, 82), (4.7, 0, 88), GOLD, 1.0)
    return c


def stadhuis():
    """A slender grey Gothic hall that stands alone on its square: red and white shutters, a stepped front with pinnacles and a turret."""
    c, grey, ledge = Solid(64, 88), (192, 188, 176), (224, 220, 208)
    c.ground(square(), PAVING)
    def side(z, u, way):
        out = np.tile(np.array(grey, float), (len(z), 1))
        if way == 0:
            for lo, hi in ((9, 15), (17.5, 22)):
                out[(z > lo) & (z < hi) & (np.abs(u * 3 % 1 - 0.5) < 0.3)] = GLASS
            out[(z < 6) & (np.abs(u - 0.5) < 0.12)] = (112, 52, 44)
        else:  # shutters
            for lo, hi in ((3.5, 7.5), (11, 17)):
                row = (z > lo) & (z < hi)
                k = np.abs(u * 6 % 1 - 0.5)
                out[row & (k < 0.17)] = GLASS
                out[row & (k >= 0.17) & (k < 0.40)] = RED
                out[row & (k >= 0.17) & (k < 0.40) & (np.abs(z - (lo + hi) / 2) < 0.9)] = WHITE
        out[(z > 23)] = ledge
        return out
    c.box(-7, 4.6, -3.5, 3.5, 0, 24, side, SLATE)
    c.gable(-7, 4.4, -3.3, 3.3, 24, 17, SLATE, grey)
    for k, half in enumerate((3.5, 2.8, 2.1, 1.4)):  # the stepped front
        c.box(3.9, 4.8, -half, half, 24 + 5 * k, 29 + 5 * k, lambda z, u, s, k=k: np.where(((np.abs(u * (4 - k) % 1 - 0.5) < 0.22) & (z % 5 < 3.8) & (s == 0))[:, None], GLASS, grey), ledge)
        for y in (-half, half):
            spire(c, 4.4, y, 0.35, 27 + 5 * k, 36 + 5 * k, ledge)
    for y in (-3.5, 3.5):
        c.body([(0, 0.7), (33, 0.65)], ledge, sides=8, at=(4.6, y))
        spire(c, 4.6, y, 0.85, 33, 44, SLATE, 8)
    c.body([(43, 1.2), (54, 1.1)], wall(ledge, (45, 52), panes=1, glass=DARK, fill=0.5), sides=8, at=(3.9, 0))
    for a in range(4):
        spire(c, 3.9 + 1.2 * np.cos(a * np.pi / 2), 1.2 * np.sin(a * np.pi / 2), 0.3, 50, 59, ledge)
    spire(c, 3.9, 0, 1.2, 54, 72, SLATE, 8)
    c.beam((3.9, 0, 71), (3.9, 0, 75), GOLD, 1.0)
    for k in range(4):  # the steps
        c.box(4.8, 6.8 - 0.5 * k, -1.8 + 0.3 * k, 1.8 - 0.3 * k, 1.2 * k, 1.2 * (k + 1), ledge)
    return c


def waag():
    """The weigh house on its square full of cheese: a brown front with a painted gable, and a tall pale tower in storeys."""
    c, brown = Solid(64, 98), (172, 128, 92)
    c.ground(square(), PAVING)
    c.box(-6.8, 1.4, -4, 4, 0, 14, wall(brown, (1, 6), (8.5, 12), panes=5, fill=0.45, plinth=(0.8, SANDSTONE)))
    c.gable(-6.8, 1.4, -4, 4, 14, 11, (120, 72, 60), brown)
    for k, half in enumerate((4.2, 3.2, 2.2, 1.2)):
        c.box(0.8, 1.8, -half, half, 14 + 3.6 * k, 17.6 + 3.6 * k, wall(brown, (15, 17), (18.8, 21), panes=3, glass=(200, 160, 72), fill=0.4), SANDSTONE)
    c.box(-4.6, -1.2, -1.7, 1.7, 14, 42, wall(brown, (28, 32), (35, 40), panes=2, fill=0.4, glass=DARK), SANDSTONE)
    def clock(z, u, side):
        out = np.tile(np.array(PALE, float), (len(z), 1))
        far = np.hypot((u - 0.5) * 3.2 * 2.449, z - 46.5)
        out[far < 2.8], out[far < 2.0] = GOLD, (44, 60, 104)
        return out
    c.body([(42, 2.1), (43, 2.1)], WHITE, sides=4, at=(-2.9, 0))
    c.body([(43, 1.6), (50, 1.6)], clock, sides=4, at=(-2.9, 0))
    c.body([(50, 2.0), (51.2, 2.0)], WHITE, sides=8, at=(-2.9, 0))
    c.body([(51.2, 1.3), (59, 1.2)], lambda z, u, s: np.where((abs(u - 0.5) < 0.28)[:, None], (80, 76, 80), PALE), sides=8, at=(-2.9, 0))
    c.body([(59, 1.6), (60, 1.6)], WHITE, sides=8, at=(-2.9, 0))
    onion(c, -2.9, 0, 1.25, 60, (100, 128, 120))
    c.beam((-2.9, 0, 69), (-2.9, 0, 75), GOLD, 1.0)
    for x in (3.4, 5.0, 6.6):  # the cheese
        for y in np.arange(-6.2, 6.6, 1.55):
            c.body([(0, 0.35), (0.9, 0.62), (2.0, 0.55), (2.6, 0.2)], (236, 184, 48), sides=12, at=(x, y))
    return c


def muiderslot():
    """A square castle of brick in its moat, with a round tower on every corner under a pointed slate roof."""
    c, brick = Solid(64, 80), (168, 108, 80)
    c.ground(square(7.95), LAWN)
    c.ground(square(7.5), WATER, 0.1)
    c.box(-5.4, 5.4, -5.4, 5.4, 0, 1.6, (120, 116, 84), LAWN)
    def stones(z, u, side):
        out = np.tile(np.array(brick, float), (len(z), 1))
        out[(z > 14) & (u * 11 % 1 < 0.4)] = np.array(brick) * 0.55
        out[(z > 7) & (z < 10) & (np.abs(u * 4 % 1 - 0.5) < 0.09)] = DARK
        out[(z < 9) & (np.abs(u - 0.5) < 0.09) & (side == 0)] = (64, 48, 40)
        return out
    c.box(-4.4, 4.4, -4.4, 4.4, 0, 16, stones, (140, 132, 112))
    c.box(-4, 3.4, -4.2, -0.8, 14, 23, wall(brick, (17, 20.5), panes=6, fill=0.35))  # the hall
    c.gable(-4, 3.4, -4.2, -0.8, 23, 10, SLATE, brick)
    c.box(3, 5.6, -1.6, 1.6, 0, 21, stones, (140, 132, 112))  # the gatehouse
    c.body([(21, 1.6), (29, 0.1)], SLATE, sides=4, at=(4.2, 0))
    for x, y, top, r in ((-4.4, -4.4, 30, 1.7), (-4.4, 4.4, 27, 1.6), (4.4, -4.4, 27, 1.6), (4.4, 4.4, 30, 1.9)):
        c.body([(0, r + 0.1), (top, r)], wall(brick, (8, 11), (top - 6, top - 3), panes=5, fill=0.16, glass=DARK), at=(x, y))
        c.body([(top, r + 0.3), (top + 1.5, r + 0.3)], np.array(brick) * 0.8, at=(x, y))
        c.body([(top + 1.5, r + 0.3), (top + 17, 0.08)], SLATE, at=(x, y))
        c.beam((x, y, top + 16), (x, y, top + 20), DARK, 0.8)
    c.box(5.6, 7.9, -0.6, 0.6, 0, 1.8, (124, 92, 64))  # the bridge
    return c


def paard():
    """The Horse of Marken: a white house with dark upper boards and a red roof, joined to a round white tower with a red cap."""
    c, white = Solid(64, 82), (244, 242, 236)
    rng = np.random.default_rng(4)
    c.ground(disc(7.6), (96, 112, 52))
    for a in np.linspace(0, 2 * np.pi, 30, endpoint=False):  # the bank of boulders
        r = 7.0 + rng.uniform(-0.3, 0.3)
        c.body([(0, 0.7), (1.4, 0.6), (2.2, 0.25)], np.array((120, 120, 120)) * rng.uniform(0.7, 1.15), sides=7, at=(r * np.cos(a), r * np.sin(a)))
    c.box(-2.6, 4.2, -2.4, 3.2, 0, 9, wall(white, (3, 6.5), panes=3, fill=0.36))
    c.box(-2.7, 4.3, -2.5, 3.3, 9, 16, wall((64, 88, 80), (10.8, 14.2), panes=3, glass=(228, 228, 220), fill=0.3))
    c.gable(-3.0, 4.6, -2.9, 3.7, 16, 9, TILES, (64, 88, 80))
    c.box(-0.6, 0.6, 0, 1, 22, 28, BRICK, DARK)
    c.box(4.2, 6, 0.6, 3, 0, 6, white, TILES)
    c.body([(0, 2.5), (40, 1.75)], wall(white, (22, 25), (31, 34), panes=6, fill=0.18), at=(-4, -2.4))
    c.body([(40, 2.4), (41.5, 2.4)], (112, 112, 116), at=(-4, -2.4))
    c.body([(41.5, 2.45), (43.5, 2.45)], lambda z, u, s: np.where((u * 14 % 1 < 0.35)[:, None], DARK, white), at=(-4, -2.4))
    c.body([(41.5, 1.35), (48, 1.35)], lambda z, u, s: np.where((u * 8 % 1 < 0.2)[:, None], RED, (232, 224, 148)), at=(-4, -2.4))
    c.body([(48, 1.8), (50.5, 1.5), (53.5, 0.4), (55, 0.4), (56.5, 0.1)], RED, at=(-4, -2.4))
    return c


def kootwijk():
    """The cathedral of radio: a tower of pale concrete with long slits for windows, wings in steps, and the pond before it."""
    c, pale = Solid(64, 92), (212, 196, 152)
    c.ground(square(), (112, 116, 68))
    c.ground(lambda x, y: (x > 3.9) & (x < 7.2) & (abs(y) < 5.4), PAVING, 0.1)
    c.ground(lambda x, y: (x > 4.4) & (x < 6.8) & (abs(y) < 4.9), WATER, 0.15)
    c.box(-6.8, 2.2, -6.6, 6.6, 0, 9, wall(pale, (3, 6.5), panes=9, fill=0.34, glass=(92, 84, 76)), pale)
    c.box(-6, 1.4, -5, 5, 9, 24, wall(pale, (12, 21), panes=7, fill=0.26, glass=(92, 84, 76)), pale)
    def slits(z, u, side):
        out = np.tile(np.array(pale, float), (len(z), 1))
        inside = np.abs(u - 0.5) < 0.30
        out[inside & (z > 12) & (z < 44) & (np.abs((u - 0.2) / 0.6 * 4 % 1 - 0.5) < 0.27)] = (84, 76, 72)
        out[inside & (z % 8 < 0.8)] = pale
        out[(z > 47) & (z < 49.5) & (np.abs(u * 5 % 1 - 0.5) < 0.2)] = (84, 76, 72)
        out[(z < 8) & (np.abs(u - 0.5) < 0.12)] = (72, 60, 52)
        return out
    c.box(-4.8, 2.8, -2.9, 2.9, 0, 52, slits, pale)
    c.box(-4.2, 2.2, -2.3, 2.3, 52, 56, pale, pale)
    c.gable(-4.2, 2.2, -2.3, 2.3, 56, 3, (148, 140, 120), pale)
    for y in (-3.3, 3.3):  # buttresses beside the tower
        c.box(-3.4, 2.4, y - 0.5, y + 0.5, 0, 40, pale, pale)
    c.box(2.8, 3.8, -1.4, 1.4, 0, 8.5, wall(pale, (0, 6), panes=1, glass=(72, 60, 52), fill=0.4), pale)
    return c


def batavia():
    """The East Indiaman of 1628 at its berth: a red-brown hull that rises to a high stern, three masts with sails and the flags of the Republic."""
    c = Solid(110, 112, 30, 2)
    c.ground(lambda x, y: (abs(y) < 7.6) & (x > -7.8) & (x < 23.8), WATER)
    c.box(-7.6, 23.6, -7.6, -5.4, 0, 2.4, (136, 108, 76), (168, 144, 108))  # the quay
    for x in np.arange(-6, 23, 4.0):
        c.box(x, x + 0.5, -5.9, -5.4, 2.4, 4.2, DARK, DARK)
    hull = np.arange(-5, 20.6, 0.4)
    for x in hull:  # stern at the back (small x), bow towards the viewer
        t = (x + 5) / 25.4
        half = 2.9 * (1 - max(0, (t - 0.55) / 0.45) ** 2.2) ** 0.75 * (0.82 + 0.18 * min(1, t / 0.15))
        top = 10 + 15 * max(0, 1 - t / 0.42) ** 1.2 + 5 * max(0, (t - 0.72) / 0.28)
        def planks(z, u, side, top=top):
            out = np.tile(np.array((156, 84, 52), float), (len(z), 1))
            out[z < 1.6] = (228, 220, 200)
            out[np.abs(z - 5.2) < 0.45] = (92, 56, 40)
            out[z > top - 2.2] = (72, 104, 84)
            out[np.abs(z - (top - 2.4)) < 0.5] = GOLD
            return out
        c.box(x, x + 0.42, -half, half, 0, top, planks, (176, 140, 96))
    for x in np.arange(-2.5, 14, 2.6):  # guns
        c.beam((x, 2.95, 7.0), (x, 3.3, 7.0), (40, 36, 36), 1.8, 0.5)
    c.beam((19.5, 0, 14), (25.4, 0, 25), (120, 84, 56), 1.6)  # the bowsprit
    for x, high, sails in ((-1.5, 60, ((26, 40),)), (6.5, 80, ((20, 40), (45, 62))), (14, 72, ((19, 37), (42, 57)))):
        c.beam((x, 0, 8), (x, 0, high), (100, 72, 48), 1.7)
        c.body([(sails[-1][1] + 1, 0.4), (sails[-1][1] + 2, 0.9), (sails[-1][1] + 4, 0.9)], (92, 64, 44), at=(x, 0))
        for k, (lo, hi) in enumerate(sails):
            wide = 5.0 - 1.4 * k
            y, q = (m.ravel() for m in np.meshgrid(np.arange(-wide, wide, 0.03), np.arange(lo, hi, 0.08)))  # filled by the wind towards the bow
            rise = np.sin(np.pi * (q - lo) / (hi - lo))
            tone = 0.84 + 0.18 * rise * (0.5 - y / wide / 2) - 0.12 * (np.abs(y / wide * 1.5 % 1 - 0.5) < 0.04)
            c.parts.append((np.stack([x + 0.4 + 1.5 * (1 - (y / wide) ** 2) * rise, y, q], 1), tone[:, None] * np.array((232, 220, 188))))
            c.beam((x + 0.5, -wide - 0.4, hi), (x + 0.5, wide + 0.4, hi), (84, 60, 44), 1.2, 0.3)
        for y in (-2.8, 2.8):
            c.beam((x - 0.8, y, 10), (x, 0, high - 14), (68, 56, 48), 0.5)
        for k, colour in enumerate((RED, WHITE, BLUE)):
            c.beam((x, 0.1, high - 0.6 - 1.5 * k), (x, 3.2, high - 0.6 - 1.5 * k), colour, 1.5)
    return c


def gerbrandy():
    """A stout white concrete shaft with a stack of round galleries, and on it a mast twice as long, held by ropes."""
    c, white = Solid(64, 138), (232, 230, 222)
    c.ground(disc(4.4), PAVING)
    c.box(-6, -2.4, 1.2, 5, 0, 5, wall((204, 196, 176), (1.5, 3.8), panes=5), (128, 124, 116))
    c.body([(0, 1.9), (38, 1.6)], white)
    for k in range(6):
        z = 27 + 3.4 * k
        c.body([(z, 2.7), (z + 1.5, 2.7)], (168, 92, 72) if k % 2 else white)
        c.body([(z + 1.5, 1.8), (z + 3.4, 1.8)], GLASS if k < 5 else white)
    c.body([(47.4, 1.5), (50, 1.2)], white)
    c.body([(50, 0.62), (84, 0.62)], (226, 226, 226))
    c.body([(84, 0.95), (86, 0.95)], (148, 60, 52))
    c.body([(86, 0.55), (108, 0.5)], (226, 226, 226))
    c.body([(108, 0.6), (118, 0.55)], lambda z, u, s: np.where((z // 2.5 % 2 == 0)[:, None], RED, WHITE))
    for x, y in ((7.4, 0), (0, 7.4), (-7.4, 0), (0, -7.4)):
        c.box(x - 0.45, x + 0.45, y - 0.45, y + 0.45, 0, 1.6, CONCRETE)
        for z in (62, 85):
            c.beam((x, y, 1.6), (0, 0, z), (88, 88, 92), 0.5)
    return c


def _mill(way):
    """A thatched eight-sided mill on a green wooden foot, with its great sails, beside a ditch."""
    c = patch(12, (72, 104, 36), 7.4)
    thatch = (156, 136, 104)
    c.ground(lambda x, y: np.abs((y if way else x) + 6.6) < 0.8, DITCH, 0.1)
    c.body([(0, 4.1), (6, 3.7)], wall((52, 92, 64), (2, 4.6), panes=1, glass=(236, 232, 216), fill=0.24), sides=8)
    c.body([(6, 3.9), (15, 2.9), (27, 2.1)], lambda z, u, s: np.where((np.sin(u * 60 + z * 0.8 + s) > 0.55)[:, None], np.array(thatch) * 0.82, thatch), sides=8)
    c.body([(27, 2.4), (30, 2.3), (33, 1.3), (34, 0.2)], (108, 88, 68), sides=12)
    out, hub = 3.0, 30.0
    def at(a, r, off=0.0):  # a point on the wheel; a: angle, r: pixels from the hub, off: pixels beside the arm
        u, v = r * np.cos(a) - off * np.sin(a), r * np.sin(a) + off * np.cos(a)
        return (u / 2.449 * 1.15, out, hub + v) if way else (out, -u / 2.449 * 1.15, hub + v)
    c.beam((0, 0, hub), (0, out, hub) if way else (out, 0, hub), (84, 60, 44), 2.4)
    for a in np.deg2rad((28, 118, 208, 298)):
        c.beam(at(a, 0), at(a, 27), (72, 48, 36), 1.8, 1.0)
        for r in np.arange(6, 27, 2.6):
            c.beam(at(a, r), at(a, r, 4.6), (224, 212, 184), 0.8, 1.0)
        c.beam(at(a, 6, 4.6), at(a, 26.4, 4.6), (224, 212, 184), 0.8, 1.0)
        c.beam(at(a, 6, 2.3), at(a, 26.4, 2.3), (196, 180, 148), 0.7, 1.0)
    c.beam(at(0, -1), at(0, 1), (200, 60, 48), 2.6, 1.2)
    return c


def molen():
    return _mill(0)


def molen_west():
    return _mill(1)


def _bulbs(slope, colours, seed):
    """Long beds of flowers in one or two colours, with green leaves and dark soil between them."""
    c, z, rng = Solid(64, 60, 18), ground_of(slope), np.random.default_rng(seed)
    specks(c, z, (72, 104, 36), 0.55, rng)
    for k, y in enumerate(np.arange(-7, 8, 2.0)):
        colour = np.array(colours[k // 4 % len(colours)])
        for x in np.arange(-7.8, 7.9, 0.42):
            if rng.random() < 0.9:
                py = y + rng.uniform(-0.45, 0.45)
                c.body([(z(x, py) + 0.6, 0.2), (z(x, py) + 1.5, 0.36), (z(x, py) + 2.4, 0.2)], colour * rng.uniform(0.82, 1.1), sides=6, at=(x, py))
    return c


def tulips_red(slope):
    return _bulbs(slope, [(208, 48, 40), (208, 48, 40)], 1)


def tulips_yellow(slope):
    return _bulbs(slope, [(236, 196, 48), (232, 132, 44)], 2)


def tulips_pink(slope):
    return _bulbs(slope, [(212, 104, 148), (148, 84, 164)], 3)


def heath(slope, pine=False):
    """Purple heather with grass between it, and sometimes a pine."""
    c, z, rng = Solid(64, 60, 18), ground_of(slope), np.random.default_rng(40 + pine)
    specks(c, z, (132, 72, 124), 0.34, rng)
    specks(c, z, (92, 96, 48), 0.2, rng)
    for _ in range(60):
        x, y = rng.uniform(-7.4, 7.4, 2)
        colour = np.array(((172, 96, 168), (140, 72, 140), (84, 100, 44))[rng.integers(3)])
        c.body([(z(x, y), 0.4), (z(x, y) + 1.2, 0.55), (z(x, y) + 2.2, 0.2)], colour, sides=6, at=(x, y))
    if pine:
        x, y = 2.6, -2.8
        up = z(x, y)
        shade(c, z, x, y, 1.8, (52, 60, 28))
        c.beam((x, y, up), (x, y, up + 10), (124, 80, 52), 1.6)
        for dx, dy, h, r in ((0, 0, 14, 1.9), (0.9, -0.8, 11, 1.3), (-0.8, 0.9, 11.5, 1.2)):
            c.body([(up + h - 3, r * 0.6), (up + h, r), (up + h + 3, r * 0.4)], (52, 84, 44), sides=10, at=(x + dx, y + dy))
    return c


def heath_pine(slope):
    return heath(slope, True)


def _meadow(seed):
    """Low land between straight ditches, which run on from tile to tile."""
    c, z, rng = Solid(64, 40, 18), ground_of(0), np.random.default_rng(seed)
    specks(c, z, (76, 116, 40), 0.18, rng)
    c.ground(lambda x, y: np.abs(y + 7.0) < 0.95, DITCH, 0.1)
    for x in np.arange(-7.8, 7.9, 0.5):
        if rng.random() < 0.45:
            c.body([(0, 0.2), (1.6 + rng.random(), 0.12)], REED, sides=5, at=(x, -5.9 + rng.uniform(-0.1, 0.2)))
    return c


def sloot():
    return _meadow(7)


def cows():
    """Black and white cows."""
    c, rng = _meadow(8), np.random.default_rng(5)
    for x, y, way in ((-4.6, -2.4, 0), (0.6, 1.6, 1), (4.6, -1.8, 0), (-3.4, 5.2, 1), (5.0, 5.4, 0)):
        a, b = (1.7, 0.8) if way else (0.8, 1.7)
        c.ground(lambda px, py, x=x, y=y, a=a, b=b: (np.abs(px - x) < a + 0.4) & (np.abs(py - y) < b + 0.4), (48, 76, 28), 0.12)
        for sx in (-0.75, 0.75):
            for sy in (-0.75, 0.75):
                c.beam((x + a * sx, y + b * sy, 0), (x + a * sx, y + b * sy, 2.6), (216, 212, 204), 0.9)
        for t in np.linspace(-0.75, 0.75, 6):
            hide = (48, 44, 44) if rng.random() < 0.5 else (244, 242, 236)
            c.body([(2.2, 0.5), (3.2, 0.85), (5.4, 0.85), (6.3, 0.4)], hide, sides=12, at=(x + a * t * way, y + b * t * (1 - way)))
        hx, hy = (x + a + 0.6, y) if way else (x, y + b + 0.6)
        c.body([(3.6, 0.3), (4.8, 0.55), (7.0, 0.5), (7.6, 0.2)], (52, 48, 48), sides=10, at=(hx, hy))
        c.beam((hx + 0.4, hy + 0.4, 4.0), (hx + 0.4, hy + 0.4, 4.8), (228, 192, 180), 1.1)
    return c
