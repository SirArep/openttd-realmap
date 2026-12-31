"""Small 3D shapes, seen the way the game sees its world.

x and y are tile units (16 to a tile, 0, 0 in its middle), z is pixels upwards. On the screen +x goes
to the lower left, +y to the lower right. Everything is drawn eight times too big and then shrunk.
"""
import numpy as np

K = 8
UP = 2.449  # pixels in z for the length of one tile unit, seen from 30 degrees above
LIGHT = np.array((0.62, -0.30, 0.72)) / np.linalg.norm((0.62, -0.30, 0.72))  # from the left, like the game's houses
ROUND = 48
# The game's houses (OpenGFX) are pixel art: dark lines, a light corner, some grain
LINE, RIDGE, GRAIN = 0.66, 1.12, 0.05
OUTLINE = {(-1, 0): 0.84, (0, -1): 0.9, (0, 1): 0.76, (1, 0): 0.74}


class Solid:
    """A picture of `width` by `height` pixels, with the middle of the tile `below` pixels above its lower edge."""

    def __init__(self, width, height, below=16, tiles=1):
        """tiles: how many long it is, along x; the middle of the next one is at x = 16."""
        self.w, self.h, self.below, self.tiles = width, height, below, tiles
        self.parts = []

    def _add(self, p, normal, colour, lit=True):
        """p: points (n, 3); normal: (n, 3) with z in tile units too; colour: (n, 3) or one."""
        c = np.broadcast_to(np.asarray(colour, float), p.shape).copy()
        if lit:
            n = normal / np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-9)
            c *= (0.56 + 0.54 * np.clip(n @ LIGHT, 0, 1) - 0.12 * np.clip(-n[:, 2], 0, 1))[:, None]
        self.parts.append((p, c, np.array(normal, float) / np.maximum(np.linalg.norm(normal, axis=-1, keepdims=True), 1e-9) * bool(lit)))

    def body(self, profile, colour, sides=ROUND, at=(0, 0), turn=0.0, lit=True):
        """A body around an upright axis, from (z, radius) pairs; closed on top and below.

        sides: 4 with turn 0 makes walls along the tile's edges, radius then goes to the wall.
        colour: one, or a function of (z, u, side); u: 0 to 1 along a side, or around a round body.
        """
        rows = [(profile[0][0], 0), *profile, (profile[-1][0], 0)]
        edge = np.arange(sides) * 2 * np.pi / sides + np.pi / sides + turn
        grow = 1 / np.cos(np.pi / sides)
        for (z0, r0), (z1, r1) in zip(rows, rows[1:]):
            if r0 == r1 == 0:
                continue
            steps = max(int(np.hypot(z1 - z0, 2.9 * (r1 - r0)) * K * 1.6), 1) + 1
            t = np.linspace(0, 1, steps)
            for i in range(sides):
                a, b = edge[i], edge[(i + 1) % sides]
                n_u = max(int(max(r0, r1) * 2 * np.sin(np.pi / sides) * grow * 2.9 * K * 1.6), 1) + 1
                u, v = (m.ravel() for m in np.meshgrid(np.linspace(0, 1, n_u), t))
                r, z = (r0 + (r1 - r0) * v) * grow, z0 + (z1 - z0) * v
                p = np.stack([at[0] + r * (np.cos(a) * (1 - u) + np.cos(b) * u), at[1] + r * (np.sin(a) * (1 - u) + np.sin(b) * u), z], 1)
                m = (a + (b if b > a else b + 2 * np.pi)) / 2
                n = np.array((np.cos(m) * (z1 - z0) / UP, np.sin(m) * (z1 - z0) / UP, r0 - r1))
                c = colour(z, u if sides < ROUND else (i + u) / sides, i) if callable(colour) else colour
                self._add(p, np.broadcast_to(n, p.shape), c, lit)

    def box(self, x0, x1, y0, y1, z0, z1, colour, roof=None):
        """colour: one, or a function of (z, u, side); side 0: the one to the lower left, 1: to the lower right."""
        def grid(a0, a1, b0, b1, ka, kb):
            a, b = np.linspace(a0, a1, int((a1 - a0) * ka * K * 1.6) + 2), np.linspace(b0, b1, int((b1 - b0) * kb * K * 1.6) + 2)
            return (m.ravel() for m in np.meshgrid(a, b))
        for side in (0, 1):
            a, z = grid(*((y0, y1) if side == 0 else (x0, x1)), z0, z1, 2.3, 1)
            p = np.stack([np.full_like(a, x1), a, z] if side == 0 else [a, np.full_like(a, y1), z], 1)
            u = (a - a.min()) / np.ptp(a)
            self._add(p, np.broadcast_to(np.eye(3)[side], p.shape), colour(z, u, side) if callable(colour) else colour)
        x, y = grid(x0, x1, y0, y1, 2.3, 2.3)
        p = np.stack([x, y, np.full_like(x, z1)], 1)
        self._add(p, np.broadcast_to(np.eye(3)[2], p.shape), roof if roof is not None else (150, 146, 138) if callable(colour) else colour)

    def gable(self, x0, x1, y0, y1, z, rise, colour, wall, along="x"):
        """A pitched roof over a box, its ridge along x or y. colour: one, or a function of (height share, u)."""
        def put(a, b, up, normal, c):
            p = np.stack([a, b, z + up * rise] if along == "x" else [b, a, z + up * rise], 1)
            n = np.array(normal if along == "x" else (normal[1], normal[0], normal[2]), float)
            self._add(p, np.broadcast_to(n, p.shape), c)
        (a0, a1), (b0, b1) = ((x0, x1), (y0, y1)) if along == "x" else ((y0, y1), (x0, x1))
        half, mid = (b1 - b0) / 2, (b0 + b1) / 2
        a, t = (m.ravel() for m in np.meshgrid(np.linspace(a0, a1, int((a1 - a0) * 2.3 * K * 1.6) + 2),
                                               np.linspace(0, 1, int((half * 2.3 + rise) * K * 1.6) + 2)))
        for side in (1, -1):
            c = colour(t, (a - a0) / (a1 - a0)) if callable(colour) else colour
            put(a, mid + side * half * (1 - t), t, (0, side * rise / UP, half), c)
        b, t = (m.ravel() for m in np.meshgrid(np.linspace(-1, 1, int(half * 4.6 * K * 1.6) + 2), np.linspace(0, 1, int(rise * K * 1.6) + 2)))
        k = np.abs(b) <= 1 - t
        put(np.full(k.sum(), a1), mid + b[k] * half, t[k], (1, 0, 0), wall)

    def ground(self, inside, colour, z=0.05):
        """Flat ground where inside(x, y)."""
        x, y = (m.ravel() for m in np.meshgrid(np.linspace(-8, 16 * self.tiles - 8, 48 * K * self.tiles), np.linspace(-8, 8, 48 * K)))
        k = inside(x, y)
        c = np.broadcast_to(np.asarray(colour, float), (k.sum(), 3))
        grain = np.random.default_rng(2).choice((0.86, 0.95, 1.0, 1.09), (64, 32 * self.tiles))  # like the game's pavements
        c = c * grain[((y[k] + 8) * 2).astype(int).clip(0, 63), ((x[k] + 8) * 2).astype(int).clip(0, 32 * self.tiles - 1)][:, None]
        self._add(np.stack([x[k], y[k], np.full(k.sum(), z)], 1), np.broadcast_to(np.eye(3)[2], (k.sum(), 3)), c, False)

    def beam(self, a, b, colour, width=0.9, front=0.0):
        """A straight bar or rope; width in pixels. colour: one, or a function of z. front: draw over what is this close."""
        a, b = np.array(a, float), np.array(b, float)
        n = int(max(np.abs(self._screen(np.stack([a, b]))[1] - self._screen(np.stack([a, b]))[0]).max() * K * 1.5, 1)) + 1
        t = np.linspace(0, 1, n)[:, None]
        p = a * (1 - t) + b * t
        c = np.array([colour(z) for z in p[:, 2]], float) if callable(colour) else np.broadcast_to(np.asarray(colour, float), p.shape)
        half = max(width / 2, 1 / K)
        for dx in np.arange(-half, half, 1 / K):
            for dy in np.arange(-half, half, 1 / K):  # shift on the screen without changing the depth
                q = p + np.array((-dx / 4, dx / 4, dy)) + front * np.array((1, 1, 0))
                self.parts.append((q, c))

    def frame(self, profile, step, colour, width=0.9):
        """A steel tower with four legs, from (z, half its width) pairs: legs, rungs and crosses, the far sides darker."""
        zs = np.arange(profile[0][0], profile[-1][0] + 1e-6, step)
        r = np.interp(zs, *zip(*profile))
        corner = np.array(((1, 1), (1, -1), (-1, -1), (-1, 1)))  # nearest first, then left, far, right
        tone = (0.92, 1.05, 0.55, 0.72)
        def shade(f):
            return lambda z: np.clip(np.array(colour(z)) * f, 0, 255)
        for (z0, r0), (z1, r1) in zip(zip(zs, r), zip(zs[1:], r[1:])):
            for i, c in enumerate(corner):
                self.beam((*c * r0, z0), (*c * r1, z1), shade(tone[i]), width)
                if r0 > 0.45:
                    d, f = corner[(i + 1) % 4], (1.0, 0.5, 0.5, 0.78)[i]
                    self.beam((*c * r0, z0), (*d * r0, z0), shade(f), 0.55)
                    if i in (0, 3):  # crosses on the two sides facing us
                        self.beam((*c * r0, z0), (*d * r1, z1), shade(f * 0.9), 0.5)

    def _screen(self, p):
        return np.stack([self.w / 2 + (p[:, 1] - p[:, 0]) * 2, self.h - self.below + p[:, 0] + p[:, 1] - p[:, 2]], 1)

    def picture(self, tile=0):
        """(cover, rgb) in pixels of the game, of what stands on one of its tiles."""
        # loose specks, ropes and bars have no direction, and get no lines
        p, c, normal = (np.concatenate(x) for x in zip(*((*q, np.zeros_like(q[0]))[:3] for q in self.parts)))
        if self.tiles > 1:
            k = np.clip((p[:, 0] + 8) // 16, 0, self.tiles - 1) == tile
            p, c, normal = p[k] - (16 * tile, 0, 0), c[k], normal[k]
        s = np.floor(self._screen(p) * K).astype(int)
        ok = (s >= 0).all(1) & (s[:, 0] < self.w * K) & (s[:, 1] < self.h * K)
        if not ok.all():
            (x0, y0), (x1, y1) = self._screen(p).min(0), self._screen(p).max(0)
            raise ValueError(f"Solid({self.w}, {self.h}) is too small: the drawing runs from {x0:.0f} to {x1:.0f} across and from {y0:.0f} to {y1:.0f} down")
        depth = 0.612 * (p[:, 0] + p[:, 1]) + 0.5 * p[:, 2] / UP
        order = np.argsort(depth, kind="stable")  # nearest last, so that it wins
        front = np.full((self.h * K, self.w * K), -1)
        front[s[order, 1], s[order, 0]] = order
        return self._pixels(front, np.clip(c, 0, 255), normal, depth)

    def _pixels(self, front, c, normal, depth):
        """Shrink like a pixel artist: each pixel shows one thing only, and edges get lines."""
        y, x = np.nonzero(front >= 0)
        at, k = (y // K) * self.w + x // K, front[y, x]
        cover = np.bincount(at, minlength=self.h * self.w) / K ** 2
        # What most of a pixel shows: samples of about the same colour and direction
        facing = np.round(normal[k] * 1.5).astype(int) + 2
        same = np.concatenate([(c[k] / 24).astype(int), facing], 1) @ (16 ** np.arange(6))
        kinds, which = np.unique(at * 16 ** 6 + same, return_inverse=True)
        count = np.bincount(which)
        def mean(v):
            return np.bincount(which, v) / count
        best = np.lexsort((count, kinds // 16 ** 6))
        pixel = (kinds // 16 ** 6)[best]
        last = best[np.append(pixel[1:] != pixel[:-1], True)]
        pixel = kinds[last] // 16 ** 6
        rgb, face, deep = np.zeros((self.h * self.w, 3)), np.zeros((self.h * self.w, 3)), np.full(self.h * self.w, -99.0)
        for i in range(3):
            rgb[pixel, i], face[pixel, i] = mean(c[k, i])[last], mean(normal[k, i])[last]
        deep[pixel] = mean(depth[k])[last]
        shape = self.h, self.w
        cover, rgb, face, deep = cover.reshape(shape), rgb.reshape(*shape, 3), face.reshape(*shape, 3), deep.reshape(shape)
        return cover, np.clip(rgb * self._lines(cover > 0.33, face, deep)[..., None], 0, 255)

    def _lines(self, there, face, deep):
        """How much lighter or darker each pixel gets: dark around what stands in front and at the outline, light on ridges."""
        def beside(a, dy, dx, fill):
            b = np.full_like(a, fill)
            h, w = a.shape[:2]
            b[max(-dy, 0):h - max(dy, 0), max(-dx, 0):w - max(dx, 0)] = a[max(dy, 0):h - max(-dy, 0), max(dx, 0):w - max(-dx, 0)]
            return b
        tone, solid = np.ones(there.shape), np.linalg.norm(face, axis=2) > 0.5
        for dy, dx in ((-1, 0), (0, -1), (0, 1), (1, 0)):
            other, far = beside(there, dy, dx, False), beside(deep, dy, dx, -99.0)
            tone[solid & other & (far - deep > 0.9)] = LINE  # something stands before it
            tone[solid & ~other & (tone == 1)] = OUTLINE[dy, dx]
        right, other = beside(face, 0, 1, 0.0), beside(there, 0, 1, False)
        crease = solid & other & (face[..., 0] > 0.6) & (right[..., 1] > 0.6) & (tone == 1)
        tone[crease] = RIDGE  # the corner between the light and the dark wall
        grain = np.random.default_rng(1).choice((1 - GRAIN, 1.0, 1 + GRAIN), there.shape, p=(0.25, 0.5, 0.25))
        return np.where(solid, tone * grain, 1.0)
