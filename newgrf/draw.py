"""Draw everything in realmap-objects.grf (radio towers, railway land, landmarks, landscape): python newgrf/draw.py, then build it as
docs/how-it-works.md says. With the name of a region it draws that region's own file: python -m realmap drawings <region> does both.

Everything is drawn eight times too big, light from the left like the game's own buildings,
shrunk with hard edges and dark lines like its pixel art (solid.py), and matched to its palette. Most towers are small 3D shapes (solid.py).
"""
import importlib.util
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

import numpy as np
import yaml
from nml.palette import raw_palette_data
from PIL import Image, ImageDraw

import landmarks
import landscape
from solid import Solid

K, HERE = 8, Path(__file__).resolve().parent
GREY, DARK, WHITE, RED = (168, 168, 168), (92, 92, 96), (236, 236, 236), (196, 40, 28)
BEGIN = "// What follows is written by draw.py."
PALETTE = np.array(raw_palette_data[0]).reshape(256, 3)
USABLE = [i for i in range(1, 227) if not 198 <= i <= 205]  # not the animated or the company colours


class Canvas:
    """x is measured from the middle of the mast, y upwards from its foot, in pixels of the game."""

    below = 0

    def __init__(self, width, height):
        self.w, self.h = width, height
        self.img = Image.new("RGBA", (width * K, height * K))
        self.d = ImageDraw.Draw(self.img)

    def at(self, x, y):
        return (self.w / 2 + x) * K, (self.h - y) * K

    def line(self, a, b, colour, width=0.9):
        self.d.line([self.at(*a), self.at(*b)], fill=colour, width=max(1, round(width * K)))

    def body(self, profile, colour):
        """A round body from (y, radius) pairs, shaded in strips. colour: one, or a function of y."""
        for (y0, r0), (y1, r1) in zip(profile, profile[1:]):
            for y in np.arange(y0, y1, 1 / K):
                r = r0 + (r1 - r0) * (y - y0) / max(y1 - y0, 1e-9)
                c = np.array(colour(y) if callable(colour) else colour)
                for x in np.arange(-r, r, 1 / K):
                    light = 1.08 - 0.42 * (x / r + 1) / 2 if r > 0.2 else 1
                    px, py = self.at(x, y)
                    self.d.point((px, py - 1), fill=tuple(np.clip(c * light, 0, 255).astype(int)))

    def lattice(self, profile, step, colour):
        """An open steel frame: legs, rungs and one diagonal per field."""
        def r(y):
            return np.interp(y, *zip(*profile))
        y, top, k = profile[0][0], profile[-1][0], 0
        while y < top:
            z, c = min(y + step, top), colour(y)
            shade = tuple(int(v * 0.72) for v in c)
            self.line((-r(y), y), (-r(z), z), c)
            self.line((r(y), y), (r(z), z), shade)
            if r(y) > 1.2:
                self.line((-r(y), y), (r(y), y), shade, 0.6)
                s = 1 if k % 2 else -1
                self.line((s * r(y), y), (-s * r(z), z), shade, 0.6)
            y, k = z, k + 1

    def sprite(self):
        a = np.asarray(self.img, float).reshape(self.h, K, self.w, K, 4)
        cover = a[..., 3].mean((1, 3)) / 255
        rgb = (a[..., :3] * a[..., 3:]).sum((1, 3)) / np.maximum(a[..., 3:].sum((1, 3)), 1)
        return matched(cover, rgb)


def matched(cover, rgb, least=0.33):
    """A picture in the game's colours."""
    d = rgb[..., None, :] - PALETTE[USABLE]
    light = d.mean(-1, keepdims=True)
    near = (3 * light[..., 0] ** 2 + 2.5 * ((d - light) ** 2).sum(-1)).argmin(-1)  # a wrong tint is worse than a wrong tone
    return np.where(cover > least, np.array(USABLE)[near], 0).astype(np.uint8)


def stripes(size, first=RED):
    return lambda y: first if int(y // size) % 2 == 0 else (WHITE if first == RED else RED)


def band(base, glass, *floors, panes=0, rail=()):
    """Colour for Solid.body: windows between the heights in `floors`, split into panes; lighter railings."""
    def colour(z, u, side):
        c = np.tile(np.array(base, float), (len(z), 1))
        for lo, hi in floors:
            k = (z >= lo) & (z < hi) & ((u * panes % 1 > 0.22) if panes else True)
            c[k] = glass
        for lo, hi in rail:
            c[(z >= lo) & (z < hi)] = WHITE
        return c
    return colour


def hoops(size, first=RED):
    """Red and white rings, for Solid.body."""
    f = stripes(size, first)
    return lambda z, u, side: np.array([f(v) for v in z], float)


GLASS, PAVING, GRAVEL, CONCRETE = (58, 72, 104), (176, 172, 160), (148, 138, 116), (204, 202, 192)


def disc(r, at=(0, 0)):
    return lambda x, y: np.hypot(x - at[0], y - at[1]) < r


def fence(c, r, posts=6):
    for a, b in (((-r, -r), (r, -r)), ((-r, -r), (-r, r)), ((r, -r), (r, r)), ((-r, r), (r, r))):
        a, b = np.array(a), np.array(b)
        c.beam((*a, 1.8), (*b, 1.8), DARK, 0.45)
        for t in np.linspace(0, 1, posts):
            p = a * (1 - t) + b * t
            c.beam((*p, 0), (*p, 2.6), DARK, 0.6)


def hut(c, x, y, w=2.4, d=1.8, h=4.5, wall=(214, 206, 184)):
    def front(z, u, side):
        k = np.tile(np.array(wall, float), (len(z), 1))
        k[(z < 3.4) & (np.abs(u - 0.5) < 0.16)] = (92, 64, 44) if side == 0 else GLASS
        return k
    c.box(x - w / 2, x + w / 2, y - d / 2, y + d / 2, 0, h, front, (124, 116, 108))


def lakihegy():
    """The cigar: four-sided, widest half way up, standing on one point and held by ropes."""
    c = Solid(64, 124)
    c.ground(disc(2.2), PAVING)
    c.body([(0, 1.3), (2, 1.1), (3, 0.5)], CONCRETE)
    c.frame([(3, 0.15), (51, 1.75), (99, 0.15)], 6, stripes(16), 1.0)
    c.body([(99, 0.16), (107, 0.14)], RED)
    for x, y in ((7, 0), (0, 7), (-7, 0), (0, -7)):
        c.box(x - 0.45, x + 0.45, y - 0.45, y + 0.45, 0, 1.6, CONCRETE)
        c.beam((x, y, 1.6), (np.sign(x) * 1.7, np.sign(y) * 1.7, 51), DARK, 0.6)
    hut(c, 4.2, -3.2, 2.4, 2.4)
    return c


def concrete():
    """The Hungarian concrete type, as at Pécs and on Kékes: a stout shaft on a round building, glazed
    floors with an open terrace above, and a thick striped aerial."""
    c = Solid(44, 112)
    c.ground(disc(4.9), PAVING)
    c.body([(0, 3.9), (5, 3.9)], band((214, 208, 192), GLASS, (1.3, 3.7), panes=18))
    c.body([(5, 4.2), (6, 4.2)], (150, 146, 138))
    c.body([(6, 1.9), (54, 1.2)], CONCRETE)
    c.body([(41, 1.4), (45, 3.6), (49, 3.9)], band(CONCRETE, GLASS, (45.6, 48.4), panes=22))
    c.body([(49, 4.2), (50.2, 4.2)], WHITE)  # terrace
    c.body([(50.2, 2.7), (54, 2.7)], band(CONCRETE, GLASS, (51, 53), panes=14))
    c.body([(54, 3.2), (55.2, 3.2)], (226, 224, 214))
    c.body([(55.2, 1.8), (60, 1.8)], band(CONCRETE, DARK, (56.5, 58)))
    c.body([(60, 2.3), (61, 2.3)], (226, 224, 214))
    c.body([(61, 0.95), (77, 0.95)], hoops(5.5))
    c.body([(77, 0.6), (94, 0.5)], hoops(5.5))
    return c


def danube():
    """Donauturm: a very slender shaft that flares at the foot, two open terraces and the two round
    floors that turn, under a striped aerial."""
    c = Solid(52, 116)
    c.ground(disc(5.2), PAVING)
    c.body([(0, 4.2), (4, 4.2)], band((226, 222, 210), GLASS, (0.8, 3.2), panes=20))
    c.body([(4, 4.5), (5, 4.5), (6, 2.3)], (166, 164, 156))
    c.body([(5, 1.9), (10, 1.55), (18, 1.3), (32, 1.12), (66, 0.9)], (222, 220, 212))
    c.body([(56, 1.0), (58.5, 2.9), (59.5, 2.9)], (214, 212, 204))  # lower terrace
    c.body([(59.5, 3.1), (60.4, 3.1)], WHITE)
    c.body([(61, 1.6), (64, 4.0), (67.4, 4.4)], band((224, 222, 214), GLASS, (64.4, 66.8), panes=26))  # café
    c.body([(67.4, 4.8), (68.6, 4.8)], (236, 236, 230))
    c.body([(68.6, 3.6), (72, 3.6)], band((224, 222, 214), GLASS, (69.2, 71.4), panes=22))  # restaurant
    c.body([(72, 4.0), (73, 4.0), (76, 1.0), (79, 0.9)], (190, 188, 182))
    c.body([(79, 0.75), (88, 0.7)], hoops(4))
    c.body([(88, 0.5), (98, 0.4)], hoops(4))
    return c


def kamzik():
    """Kamzík above Bratislava: a square needle, two slim pyramids foot to foot with ribs on the
    corners, widest where the glazed restaurant is."""
    c = Solid(52, 118)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 4.8, PAVING)
    steel = (196, 202, 208)
    c.box(-3.7, 3.7, -3.7, 3.7, 0, 5, lambda z, u, side: np.where(((z > 1.5) & (z < 3.8) & (u * 7 % 1 > 0.3))[:, None], GLASS, (206, 198, 180)), (138, 134, 128))
    c.body([(5, 1.3), (12, 1.0), (22, 1.15), (52, 3.2)], band(steel, GLASS, (40, 41.5), (46.5, 49)), sides=4)
    c.body([(52, 3.45), (53.3, 3.45)], WHITE, sides=4)
    c.body([(53.3, 3.2), (57.3, 3.1)], band(steel, GLASS, (53.8, 56.6), panes=6), sides=4)
    c.body([(57.3, 3.3), (58.3, 3.3), (76, 1.0)], band(steel, (120, 128, 140), (63, 64.2), (69, 70)), sides=4)
    for sx, sy in ((1, 1), (1, -1), (-1, 1)):  # ribs
        for a, b in (((12, 1.05), (22, 1.2)), ((22, 1.2), (52, 3.3)), ((58.3, 3.35), (76, 1.05))):
            c.beam((sx * a[1], sy * a[1], a[0]), (sx * b[1], sy * b[1], b[0]), (238, 240, 240) if sy < 0 or sx == sy else (150, 156, 164), 0.8, 0.15)
    c.body([(76, 0.85), (88, 0.8)], hoops(4.5), sides=4)
    c.body([(88, 0.5), (100, 0.4)], hoops(4.5))
    return c


def lattice():
    """A steel tower on four concrete feet, with drums on its platforms, a hut and a fence."""
    c = Solid(64, 104)
    c.ground(lambda x, y: np.maximum(abs(x), abs(y)) < 6.6, GRAVEL)
    for x in (-3.4, 3.4):
        for y in (-3.4, 3.4):
            c.box(x - 0.6, x + 0.6, y - 0.6, y + 0.6, 0, 1.6, CONCRETE)
    c.frame([(1, 3.4), (25, 1.9), (67, 0.75)], 6, stripes(12), 1.0)
    for z, r in ((37, 2.3), (55, 1.7)):
        c.box(-r, r, -r, r, z, z + 1.1, (150, 150, 152), (112, 112, 114))
    for x, y, z in ((2.0, -0.6, 41), (-0.2, 2.0, 41), (1.5, 0.2, 58.5)):  # drums
        c.body([(z - 2, 0.6), (z + 1.4, 0.6)], WHITE, at=(x, y))
    c.box(-1, 1, -1, 1, 67, 68, (150, 150, 152))
    c.body([(68, 0.35), (86, 0.28)], hoops(6))
    hut(c, 4.6, 0, 2.2, 3.0, 4.2)
    fence(c, 6.6)
    return c


def land(axis=None):
    """A flat tile of old railway land: gravel and weeds, and along x or y the marks of lifted track."""
    a, rng = np.zeros((31, 64), np.uint8), np.random.default_rng({None: 1, "x": 2, "y": 3}[axis])
    for row in range(31):
        half = 2 * (min(row, 30 - row) + 1)
        for col in range(32 - half, 32 + half):
            x, y = ((row + 0.5) / 15.5 - (col - 31.5) / 32) / 2, ((row + 0.5) / 15.5 + (col - 31.5) / 32) / 2
            along, across = (x, y) if axis == "x" else (y, x)
            colour, grain = np.array((136, 128, 112)), rng.random()
            if axis and abs(across - 0.5) < 0.22 and along * 6 % 1 < 0.42 and grain < 0.85:
                colour = np.array((88, 72, 56))  # where the sleepers lay
            elif grain < (0.10 if axis and abs(across - 0.5) < 0.3 else 0.22):
                colour = np.array((72, 100, 44))
            colour = colour * (0.88 + 0.24 * rng.random())
            a[row, col] = USABLE[((colour - PALETTE[USABLE]) ** 2).sum(-1).argmin()]
    return a


def land_x():
    return land("x")


def land_y():
    return land("y")


def szechenyi():
    """Széchenyi-hegy: a guyed mast of 192 m beside the first transmitter, a pale block of 60 m with
    small windows, dark open floors at the top and dishes on the roof."""
    c = Canvas(50, 106)
    c.below = -4
    for x, y, top in ((-24, 9, 80), (-23, 1, 48), (12, 10, 80), (1, 0, 48)):
        c.line((x, y), (-11, top), DARK, 0.4)
    frame = Canvas(50, 106)
    frame.lattice([(4, 1.8), (92, 1.5)], 3, stripes(11))
    frame.line((0, 92), (0, 104), RED, 1.2)
    c.img.alpha_composite(frame.img.transform(frame.img.size, Image.AFFINE, (1, 0, 11 * K, 0, 1, 0)))

    foot, wide, high = (10, 1), 9, 34  # nearest corner, width of each front, height
    def wall(side, u0, u1, z0, z1, colour):  # u: 0 at the nearest corner to 1, z: height
        p = [(foot[0] + side * wide * u, foot[1] + wide * u / 2 + z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
        c.d.polygon([c.at(*q) for q in p], fill=colour)
    wall(-1, 0, 1, 0, high, (232, 228, 214))
    wall(1, 0, 1, 0, high, (168, 164, 152))
    c.d.polygon([c.at(*q) for q in ((10, high + 1), (1, high + 5.5), (10, high + 10), (19, high + 5.5))], fill=(120, 118, 114))
    for side, dark in ((-1, (72, 76, 88)), (1, (56, 58, 68))):
        for u in (0.14, 0.42, 0.70):
            for z in range(3, 22, 4):
                if side < 0 or u == 0.42:
                    wall(side, u, u + 0.15, z, z + 1.7, dark)
            for z in (24, 27.5, 31):
                wall(side, u - 0.03, u + 0.2, z, z + 2.3, (44, 42, 44))
    for x, y, r in ((3, high + 6, 1.7), (7, high + 4, 1.5), (13, high + 4, 1.8), (17, high + 6.5, 1.8), (10, high + 9, 1.4), (18.5, high + 1, 1.4)):
        (a, b), (d, e) = c.at(x - r, y + r), c.at(x + r, y - r)
        c.d.ellipse((a, b, d, e), fill=WHITE, outline=GREY, width=K // 3)
    for x in (5, 9, 15):
        c.line((x, high + 6), (x, high + 13), DARK, 0.7)
    return c


FLAGS = {"tower": "OBJ_FLAG_ONLY_SE, OBJ_FLAG_IRREMOVABLE", "land": "OBJ_FLAG_ONLY_SE, OBJ_FLAG_ALLOW_BRIDGE",
         "landmark": "OBJ_FLAG_ONLY_SE, OBJ_FLAG_IRREMOVABLE",
         "cover": "OBJ_FLAG_ONLY_SE, OBJ_FLAG_ANYTHING_REMOVE, OBJ_FLAG_NO_FOUNDATIONS, OBJ_FLAG_ALLOW_BRIDGE"}  # anything may be built over it
CLASS = {"tower": ("RMTW", "STR_CLASS"), "land": ("RMLD", "STR_CLASS_LAND"), "landmark": ("RMLM", "STR_CLASS_LANDMARKS"), "cover": ("RMLS", "STR_CLASS_LANDSCAPE")}
GRASS = {"tower": "3962", "landmark": "3981", "cover": "3981 + slope_to_sprite_offset(tile_slope)"}  # the game's own
HEAD = """/* {title}. Written by newgrf/draw.py from newgrf/regions/{key}.yaml: change those, not this. */
grf {{
	grfid: "{grfid}";
	name: string(STR_GRF_NAME);
	desc: string(STR_GRF_DESC);
	version: {version};
	min_compatible_version: 1;
}}
"""
NML = """
spriteset(pic_{name}, "{png}") {{
{rects}
}}
spritelayout tile_{name} {{
	ground {{ sprite: {ground}; }}{more}
}}
item(FEAT_OBJECTS, {name}, {number}) {{
	property {{
		class: "{cls[0]}";
		classname: string({cls[1]});
		name: string(STR_{upper});
		climates_available: ALL_CLIMATES;
		size: [{long}, 1];
		build_cost_multiplier: 0;
		remove_cost_multiplier: 0;
		introduction_date: date(1, 1, 1);
		end_of_life_date: 0xFFFFFFFF;
		object_flags: bitmask({flags});
		height: {levels};
		num_views: 1;
		count_per_map256: 0;
	}}
	graphics {{ default: tile_{name}; }}
}}
"""


def nml(number, name, kind, rects, below, height, long, png="objects.png") -> str:
    """One item. rects: its pictures: one, one for each tile, or one for each slope."""
    pic, more = f"pic_{name}", ""
    if kind in ("tower", "landmark"):
        inset = 7 if kind == "tower" and name != "szechenyi" else 3 if name == "szechenyi" else 1
        wide = 16 - 2 * inset
        dx, dy = 1 - rects[0][2] // 2, 16 - 2 * inset + below - height
        more = (f"\n\tbuilding {{ sprite: {pic}{'(relative_x)' if long > 1 else ''}; xoffset: {inset}; yoffset: {inset}; "
                f"xextent: {wide}; yextent: {wide}; zextent: {height - below}; }}")
    else:
        dx, dy = -31, 0
        if kind == "cover":
            dy = 16 + below - height
            more = f"\n\tchildsprite {{ sprite: {pic}{'(slope_to_sprite_offset(tile_slope))' if len(rects) > 1 else ''}; }}"
    return NML.format(name=name, png=png, upper=name.upper(), number=number, ground=GRASS.get(kind, pic), more=more, long=long, cls=CLASS[kind], flags=FLAGS[kind],
                      levels=(height - below + 7) // 8 if kind in ("tower", "landmark") else 0,
                      rects="\n".join(f"\t[{', '.join(map(str, (*r, dx, dy)))}]" for r in rects))


def items():
    """(name, kind, what draws it), by their number in the file."""
    out = [(f.__name__, "land" if f in (land, land_x, land_y) else "tower", f)
           for f in (lakihegy, concrete, danube, kamzik, lattice, land, land_x, land_y, szechenyi)]
    out += [(f.__name__, "landmark", f) for f in landmarks.ALL]
    out += [(f"vines_{a}", "cover", partial(landscape.vines, along=a)) for a in "xy"]
    out += [(f"reeds_{k}", "cover", partial(landscape.reeds, k)) for k in (1, 2, 3)]
    out += [(f"puszta_{k}", "cover", partial(landscape.puszta, k)) for k in (1, 2)]
    return out + [("well", "cover", landscape.well), ("cattle", "cover", landscape.cattle),
                  ("sheep", "cover", landscape.sheep), ("hay", "cover", landscape.hay), ("hut", "cover", landscape.hut)] \
        + [(f.__name__, "landmark", f) for f in landmarks.MORE]  # new things go here, at the end: maps know them by number


def regional(key):
    """The list of a region's own drawings, and the module that draws them."""
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", key):  # what is loaded here is run
        raise ValueError(f"{key!r} is not the key of a region")
    folder = HERE / "regions"
    spec = importlib.util.spec_from_file_location(f"regions_{key.replace('-', '_')}", folder / f"{key}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return yaml.safe_load((folder / f"{key}.yaml").read_text(encoding="utf-8")), module


def listed(key=None):
    """{name: (number, kind, what draws it, is it drawn for each slope)} of the shared file, or of a region's own."""
    if key is None:
        return {name: (k, kind, draw, name.startswith(("vines", "sheep", "hay"))) for k, (name, kind, draw) in enumerate(items())}
    c, module = regional(key)
    return {name: (i["number"], i["kind"], getattr(module, i.get("draw", name)), i.get("slopes", False)) for name, i in c["items"].items()}


def pictures(job):
    """(pictures, pixels below the middle of the tile, tiles long) of an item, or of one of its slopes. job: region or None, name, slope or None."""
    key, name, slope = job
    draw = listed(key)[name][2]
    made = draw() if slope is None else draw(slope)
    if isinstance(made, np.ndarray):
        return [made], 0, 1
    if isinstance(made, Canvas):
        return [made.sprite()], made.below, 1
    try:
        return [matched(*made.picture(t)) for t in range(made.tiles)], made.below, made.tiles
    except ValueError as e:
        raise ValueError(f"{name}: {e}") from None


def write(key=None):
    """The picture and the nml text of the shared file, or of a region's own."""
    wide, rows_in = 1400, listed(key)
    jobs = [(key, name, s) for name, i in rows_in.items() for s in (landscape.SLOPES if i[3] else (None,))]
    made = {}
    with ProcessPoolExecutor() as pool:
        for (_, name, _), (pics, below, long) in zip(jobs, pool.map(pictures, jobs)):
            made[name] = ((made[name][0] if name in made else []) + pics, below, long)
    stem = f"objects-{key}" if key else "objects"
    rows, out, x, y, high = [], [], 1, 1, 0
    for name, (number, kind, _, _) in rows_in.items():
        pics, below, long = made[name]
        rects = []
        for p in pics:
            h, w = p.shape
            if x + w >= wide:
                x, y, high = 1, y + high + 1, 0
            rows.append((x, y, p))
            rects.append((x, y, w, h))
            x, high = x + w + 1, max(high, h)
        out.append(nml(number, name, kind, rects, below, pics[0].shape[0], long, f"{stem}.png"))
    sheet = np.zeros((y + high + 1, wide), np.uint8)
    for x, y, p in rows:
        sheet[y:y + p.shape[0], x:x + p.shape[1]] = p
    picture = Image.fromarray(sheet, "P")
    picture.putpalette(raw_palette_data[0])
    picture.save(HERE / f"{stem}.png")
    text = HERE / f"{stem}.nml"
    if key is None:
        head = text.read_text(encoding="utf-8").split(BEGIN)[0] + BEGIN + "\n"
    else:
        c, _ = regional(key)
        for name, i in c["items"].items():
            if made[name][2] != i.get("long", 1):
                sys.exit(f"{name} is drawn {made[name][2]} tiles long, but {key}.yaml says {i.get('long', 1)}")
        head = HEAD.format(title=c["title"], key=key, grfid=c["grfid"], version=c["version"])
        names = {"GRF_NAME": c["title"], "GRF_DESC": c["about"], "CLASS": "Radio towers", "CLASS_LANDMARKS": "Landmarks", "CLASS_LANDSCAPE": "Landscape",
                 **{name.upper(): i["name"] for name, i in c["items"].items()}}
        folder = HERE / f"lang-{stem}"
        folder.mkdir(exist_ok=True)
        (folder / "english.lng").write_text("##grflangid 0x01\n" + "".join(f"STR_{k:<16}:{' '.join(v.split())}\n" for k, v in names.items()), encoding="utf-8")
    text.write_text(head + "".join(out), encoding="utf-8")


if __name__ == "__main__":
    write(*sys.argv[1:2])
