"""Vineyards, reeds and dry steppe: thin covers for a tile of the game's own grass, which shows through."""
import numpy as np
from scipy.ndimage import gaussian_filter

from solid import Solid

# Corners that are higher, by the game's order of ground pictures: bits west 1, south 2, east 4, north 8.
SLOPES = [*range(15), 29, 23, 27, 30]  # the last four are steep: 16 more, for the one corner that is two levels up


def ground_of(slope):
    """Height in pixels at x, y (-8 to 8) of a tile with this slope."""
    w, s, e, n = (8.0 * (slope >> k & 1) for k in range(4))
    if slope & 16:
        low = [w, s, e, n].index(0)
        high = (low + 2) % 4
        w, s, e, n = (v + 8 * (k == high) for k, v in enumerate((w, s, e, n)))
    def z(x, y):
        u, v = (x + 8) / 16, (y + 8) / 16  # north is 0, 0; west 1, 0; east 0, 1
        return n * (1 - u) * (1 - v) + w * u * (1 - v) + e * (1 - u) * v + s * u * v
    return z


def specks(c, z, colour, share, rng, step=0.25):
    """Specks of a colour lying on the ground."""
    x, y = (m.ravel() for m in np.meshgrid(*[np.arange(-7.9, 7.95, step)] * 2))
    k = rng.random(len(x)) < share
    x, y = x[k], y[k]
    tone = (0.86 + 0.28 * rng.random(len(x)))[:, None] * np.array(colour)
    for dx in np.arange(-step, step, 1 / 20):
        for dy in np.arange(-step, step, 1 / 20):
            c.parts.append((np.stack([(x + dx).clip(-7.99, 7.99), (y + dy).clip(-7.99, 7.99), z(x, y) + 0.05], 1), tone))


def vines(slope, along, seed=0):
    """Rows of vines along x or y, on bare soil."""
    c, z, rng = Solid(64, 60, 18), ground_of(slope), np.random.default_rng(seed + slope)
    specks(c, z, (132, 108, 76), 0.6, rng)
    for row in np.arange(-6.6, 7.6, 2.64):
        for t in np.arange(-7.6, 7.8, 0.8):
            x, y = (t, row) if along == "x" else (row, t)
            green = np.array(((76, 124, 40), (96, 144, 48), (60, 104, 36))[rng.integers(3)])
            c.body([(z(x, y), 0.45), (z(x, y) + 1.6, 0.62), (z(x, y) + 3.0, 0.3)], green, sides=6, at=(x, y))
    return c


def reeds(seed):
    """Wet ground with clumps of reed."""
    c, z, rng = Solid(64, 50, 18), ground_of(0), np.random.default_rng(seed)
    specks(c, z, (92, 100, 56), 0.7, rng)
    for _ in range(3):
        x, y = rng.uniform(-6, 6, 2)
        c.ground(lambda px, py, x=x, y=y: np.hypot(px - x, (py - y) * 1.3) < 1.5, (72, 100, 124), 0.1)
    for _ in range(210):
        x, y = rng.uniform(-7.6, 7.6, 2)
        tone = np.array(((140, 144, 72), (112, 128, 56), (168, 160, 92), (92, 116, 48))[rng.integers(4)])
        high = rng.uniform(2.5, 5.5)
        c.beam((x, y, 0), (x + rng.uniform(-0.3, 0.3), y + rng.uniform(-0.3, 0.3), high), tone, 0.6)
        if rng.random() < 0.2:
            c.beam((x, y, high), (x, y, high + 1.2), (124, 92, 56), 0.8)
    return c


def puszta(seed):
    """Dry grass."""
    c, z, rng = Solid(64, 40, 18), ground_of(0), np.random.default_rng(seed)
    x, y = (m.ravel() for m in np.meshgrid(*[np.arange(-7.95, 7.98, 0.06)] * 2))
    a = gaussian_filter(rng.random((64, 64)), 1.0, mode="wrap")
    a = (a.argsort(axis=None).argsort().reshape(a.shape) / a.size)[((x + 8) * 4).astype(int).clip(0, 63), ((y + 8) * 4).astype(int).clip(0, 63)]
    for lo, hi, colour in ((0.4, 0.84, (120, 120, 64)), (0.84, 1.01, (148, 148, 100))):
        k = (a >= lo) & (a < hi)
        c.parts.append((np.stack([x[k], y[k], 0 * x[k]], 1), np.tile(np.array(colour, float), (k.sum(), 1))))
    return c


def patch(seed, colour, reach=6.6):
    """Bare or trodden ground with a ragged edge, so that what stands on it is seen."""
    c, rng = Solid(64, 74, 18), np.random.default_rng(seed)
    x, y = (m.ravel() for m in np.meshgrid(*[np.arange(-7.95, 7.98, 0.06)] * 2))
    a = gaussian_filter(rng.random((64, 64)), 2.0, mode="wrap")
    a = ((a - a.min()) / np.ptp(a))[((x + 8) * 4).astype(int).clip(0, 63), ((y + 8) * 4).astype(int).clip(0, 63)]
    k = np.hypot(x, y) < reach + 2.6 * (a - 0.5)
    c.parts.append((np.stack([x[k], y[k], 0 * x[k]], 1), (0.9 + 0.2 * a[k])[:, None] * np.array(colour)))
    return c


def well():
    """A sweep well with its long pole, a trough, and a herdsman's white hut with a thatched roof."""
    c, wood = patch(5, (148, 124, 84)), (76, 48, 28)
    c.beam((1.5, -2.4, 0), (1.5, -2.4, 21), wood, 2.4)  # the forked post
    c.beam((1.5, -2.4, 20), (1.5, -3.2, 25), wood, 1.6)
    c.beam((1.5, -2.4, 20), (1.5, -1.6, 25), wood, 1.6)
    c.beam((1.5, -7.6, 9), (1.5, 4.6, 42), wood, 1.9)  # the sweep
    c.beam((1.5, -7.6, 7), (1.5, -6.9, 10), (60, 56, 56), 3.6)
    c.beam((1.5, 4.5, 42), (1.5, 4.5, 6), (52, 40, 32), 0.9)
    c.box(0, 3, 3, 6, 0, 6, (240, 236, 224), (32, 44, 72))
    c.box(4.8, 6.4, 0.4, 7, 0, 3, (112, 72, 44), (88, 148, 196))
    def front(z, u, side):
        k = np.tile(np.array((244, 240, 228), float), (len(z), 1))
        k[(z < 6) & (np.abs(u - (0.5 if side == 0 else 0.3)) < (0.13 if side == 0 else 0.09))] = (92, 56, 32)
        k[(z > 3) & (z < 6) & (np.abs(u - 0.72) < 0.08) & (side == 1)] = (56, 68, 92)
        return k
    c.box(-6.6, -2.2, -2.2, 6, 0, 8, front)
    c.gable(-7.1, -1.7, -2.8, 6.6, 8, 9, lambda t, u: np.where((t * 5 % 1 < 0.25)[:, None], (120, 120, 64), (148, 148, 100)), (244, 240, 228), "y")
    return c


def cattle():
    """A herd of grey cattle with long horns, on green grass."""
    c, rng = patch(6, (72, 104, 40), 7.4), np.random.default_rng(3)
    for x, y, way in ((-4.6, -4.2, 0), (-1.2, 2.2, 1), (3.0, -4.6, 0), (4.6, 4.0, 1), (-5.4, 5.0, 0)):
        grey = np.array(((244, 242, 236), (224, 222, 214), (252, 252, 248))[rng.integers(3)])
        a, b = (2.0, 0.85) if way else (0.85, 2.0)
        c.ground(lambda px, py, x=x, y=y, a=a, b=b: (np.abs(px - x) < a + 0.5) & (np.abs(py - y) < b + 0.5), (44, 72, 28), 0.1)
        for sx in (-0.8, 0.8):
            for sy in (-0.8, 0.8):
                c.beam((x + a * sx, y + b * sy, 0), (x + a * sx, y + b * sy, 3), (104, 100, 96), 0.9)
        for t in np.linspace(-0.75, 0.75, 7):  # a barrel, higher at the shoulders
            c.body([(2.6, 0.55), (3.6, 0.95), (6.0 + t, 0.95), (7.2 + t, 0.45)], grey, sides=12, at=(x + (a * t if way else 0), y + (0 if way else b * t)))
        hx, hy = (x + a + 0.7, y) if way else (x, y + b + 0.7)
        c.body([(4.4, 0.3), (5.6, 0.62), (8.2, 0.62), (9.0, 0.3)], grey * 0.8, sides=10, at=(hx, hy))
        c.beam((hx + 0.45, hy + 0.45, 4.6), (hx + 0.45, hy + 0.45, 5.4), (48, 44, 44), 1.2)  # muzzle
        dx, dy = (0.35, 1.7) if way else (1.7, 0.35)
        for s in (-1, 1):  # horns: out and up
            c.beam((hx + s * dx * 0.8, hy + s * dy * 0.8, 9.6), (hx, hy, 8.8), (60, 52, 48), 0.9, 0.5)
            c.beam((hx + s * dx, hy + s * dy, 13), (hx + s * dx * 0.8, hy + s * dy * 0.8, 9.6), (60, 52, 48), 0.9, 0.5)
    return c


def shade(c, z, x, y, reach, colour):
    """A dark spot on sloping ground."""
    a, r = (m.ravel() for m in np.meshgrid(np.arange(0, 2 * np.pi, 0.03), np.arange(0, reach, 0.05)))
    px, py = (x + r * np.cos(a)).clip(-7.99, 7.99), (y + r * np.sin(a)).clip(-7.99, 7.99)
    c.parts.append((np.stack([px, py, z(px, py) + 0.05], 1), np.broadcast_to(np.array(colour, float), (len(px), 3))))


def sheep(slope):
    """A flock of sheep, one of them black."""
    c, z = Solid(64, 60, 18), ground_of(slope)
    flock = ((-5.6, -3.0, 1), (-2.4, -5.4, 0), (-1.6, -0.6, 1), (2.0, -3.4, 1), (5.4, -1.0, 0), (1.6, 2.2, 0), (-4.8, 3.0, 1), (-1.4, 5.6, 0), (4.6, 5.0, 1))
    for k, (x, y, way) in enumerate(flock):
        wool, up = ((72, 64, 60) if k == 5 else (248, 244, 232)), z(x, y)
        shade(c, z, x, y, 1.6, (44, 72, 28))
        for t in (-0.6, 0, 0.6):
            c.body([(up + 1.0, 0.5), (up + 2.0, 1.0), (up + 3.6, 1.0), (up + 4.8, 0.45)], wool, sides=12, at=(x + t * way, y + t * (1 - way)))
        hx, hy = x + 1.8 * way, y + 1.8 * (1 - way)
        c.body([(up + 2.6, 0.3), (up + 3.4, 0.55), (up + 4.8, 0.4)], (52, 44, 40), sides=10, at=(hx, hy))
    return c


def hay(slope):
    """Hay stacks around poles, as in the Carpathians."""
    c, z = Solid(64, 60, 18), ground_of(slope)
    for x, y, big in ((-3.6, -3.4, 1.0), (3.8, -2.4, 0.85), (-0.4, 4.0, 1.1)):
        up = z(x, y)
        shade(c, z, x, y, 2.9 * big, (64, 84, 32))
        def straw(h, u, side):
            return np.where((np.sin(u * 83 + h * 0.7) > 0.3)[:, None], (212, 192, 100), (176, 160, 84))
        c.body([(up, 1.7 * big), (up + 4 * big, 2.2 * big), (up + 9 * big, 1.5 * big), (up + 13 * big, 0.3)], straw, at=(x, y))
        c.beam((x, y, up + 12 * big), (x, y, up + 16.5 * big), (84, 56, 36), 1.0)
    return c


def hut():
    """A shepherd's log hut with a steep shingle roof, and its fold."""
    c = patch(7, (124, 112, 68), 6.8)
    def logs(z, u, side):
        k = np.where((z % 2 < 0.6)[:, None], (72, 44, 28), (132, 88, 52)).astype(float)
        k[(z < 6) & (np.abs(u - 0.5) < 0.14) & (side == 0)] = (44, 28, 24)
        return k
    c.box(-6.4, -0.6, -4.4, 3.0, 0, 7, logs)
    c.gable(-7.2, 0.2, -5.0, 3.6, 7, 12, lambda t, u: np.where((t * 6 % 1 < 0.25)[:, None], (92, 84, 80), (136, 124, 116)), (116, 76, 44), "y")
    for a, b in (((2.6, -6.4), (6.8, -6.4)), ((6.8, -6.4), (6.8, 6.4)), ((6.8, 6.4), (-3.0, 6.4))):
        n = int(np.hypot(b[0] - a[0], b[1] - a[1]) / 2.1)
        for t in np.linspace(0, 1, n + 1):
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            c.beam((x, y, 0), (x, y, 4), (100, 68, 44), 0.9)
        c.beam((*a, 2.8), (*b, 2.8), (156, 116, 76), 0.8)
    return c
