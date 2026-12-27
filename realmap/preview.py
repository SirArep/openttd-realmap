"""Draw a scenario from above, turned like in the game but without its squashed height."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import savegame as sg

FONT = sg.__file__.replace("realmap/savegame.py", "vendor/openttd/baseset/OpenTTD-Sans.ttf")


def render(save: sg.Savegame, scale: float = 4) -> Image.Image:
    t = save.tiles()
    types, h = sg.tile_types(t), t["height"].astype(float)
    top = max(h.max(), 1)
    low, high = np.array([96, 140, 72.0]), np.array([196, 170, 130.0])
    rgb = low + (high - low) * (h / top)[..., None] ** 0.8
    gy, gx = np.gradient(h)
    shade = np.clip(1 + 0.16 * (gx + gy), 0.6, 1.35)
    rgb *= shade[..., None]
    for tt, col in ((sg.TT_TREES, (44, 92, 44)), (sg.TT_WATER, (58, 96, 160)),
                    (sg.TT_ROAD, (90, 90, 90)), (sg.TT_HOUSE, (190, 60, 50)),
                    (sg.TT_INDUSTRY, (240, 200, 40)), (sg.TT_VOID, (0, 0, 0))):
        rgb[types == tt] = col
    ground = np.where(types == sg.TT_CLEAR, t["m5"] >> 2 & 7, 0)
    rgb[ground == sg.ROCKS] = rgb[ground == sg.ROCKS] * 0.2 + 118
    rgb[ground == sg.ROUGH] *= (0.92, 0.84, 0.8)
    snow = (types == sg.TT_CLEAR) & (t["m3"] & 0x10 > 0)
    rgb[snow] = (rgb * 0.15 + 205)[snow] * shade[snow][:, None]
    trees = types == sg.TT_TREES
    rgb[trees] = (rgb * shade[..., None])[trees]
    rgb[sg.river_mask(t)] = (90, 150, 230)
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8).transpose(1, 0, 2))
    sx, sy = save.size
    k = scale / 2 ** 0.5  # screen pixels right and down per tile step
    size = round((sx + sy) * k), round((sx + sy) * k)
    # Inverse of: right = (y - x + sx) * k, down = (x + y) * k
    i = 1 / (2 * k)
    img = img.transform(size, Image.AFFINE, (i, i, -sx / 2, -i, i, sx / 2), Image.BICUBIC,
                        fillcolor=(20, 20, 20))
    d, font = ImageDraw.Draw(img), ImageFont.truetype(FONT, 14)
    for town in save.table("CITY").values():
        y, x = divmod(town["xy"], sx)
        d.text(((y - x + sx) * k, (x + y) * k - 12), town["name"], font=font, fill="white",
               stroke_width=2, stroke_fill="black", anchor="ms")
    return img
