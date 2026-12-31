"""Drawings of a region's own: landmarks, radio towers and landscapes that no other map has.

`drawings: slovenia` in region.yaml switches on newgrf/realmap-objects-slovenia.grf. Its list is newgrf/regions/slovenia.yaml, its
drawings are in newgrf/regions/slovenia.py. Each region's file has an ID of its own, so that maps by different people can be
played side by side. What many regions can use is in the shared file, realmap-objects.grf.
"""
from __future__ import annotations

import re
import secrets
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .region import ROOT, check_key, check_name

SHARED = "realmap-objects.grf"
SHARED_ID = int.from_bytes(b"RMT\x01", "little")  # as the game writes it into saves
KINDS = ("landmark", "tower", "cover")

LIST = r"""# Drawings of {name}: python -m realmap drawings {key}   (how: .claude/skills/openttd-real-map/references/drawing.md)
# Each item is drawn by the function of the same name in {key}.py.
# number: maps know an item by it. Never change one, and never use it twice.
# kind: landmark, tower (radio) or cover (landscape that anything can be built over). name: what players see.
# long: 2 for a landmark of two tiles. slopes: true for a cover that may lie on slopes; its function then takes the slope.
title: Realmap Objects {name}
about: >-
  Landmarks, radio towers and landscapes of {name}, for the maps of openttd-realmap.
grfid: '{grfid}'   # made at random, so that no two files clash; never change it
version: 1   # one more after every change to anything but the pictures, once a map has been given away
items:
  # castle: {{number: 0, kind: landmark, name: The Castle}}
"""
CODE = '''"""Drawings of {name}, after the real ones. x runs to the lower left, y to the lower right; see solid.py."""
import numpy as np

from draw import CONCRETE, GRAVEL, band, disc, fence, hoops  # for radio towers
from landmarks import *  # noqa: F403: the colours, and wall, tower, spire, dome, onion, mound, rampart, flag
from landscape import *  # noqa: F403
from solid import Solid


# def castle():
#     """What makes it special, in one line."""
#     c = Solid(64, 80)
#     mound(c, 7.9, 6)
#     c.box(-4, 4, -3, 3, 5, 18, wall(PALE, (8, 11), (13, 16), panes=5), TILES)
#     tower(c, 4, 3, 1.5, 5, 28, PALE, 8, TILES, rows=((23, 26),))
#     return c


# def tv_tower():
#     c = Solid(48, 108)
#     c.ground(disc(5), PAVING)
#     c.body([(0, 2), (50, 1.4)], CONCRETE)
#     c.body([(50, 1.8), (53, 4), (59, 4)], band(PALE, GLASS, (55, 57)))
#     c.body([(59, 0.9), (84, 0.5)], hoops(4))
#     return c


# def olives(slope):  # a cover with slopes: true
#     c, z, rng = Solid(64, 60, 18), ground_of(slope), np.random.default_rng(slope)
#     specks(c, z, (148, 96, 64), 0.5, rng)
#     for x in (-5, 0, 5):
#         for y in (-5, 0, 5):
#             c.body([(z(x, y) + 2, 1), (z(x, y) + 5, 1.6), (z(x, y) + 8, 0.5)], (132, 148, 104), at=(x, y))
#     return c
'''


@dataclass(frozen=True)
class Own:
    """The file of one region."""
    key: str
    id: int
    items: dict = field(default_factory=dict)  # name: {number, kind, name[, long, slopes]}

    @property
    def file(self) -> str:
        return f"realmap-objects-{self.key}.grf"

    def number(self, name: str) -> tuple[int, int]:
        """How a map is told to use this item: (ID of the file, number in it). Items of the shared file go by their number alone."""
        return self.id, self.items[name]["number"]


def id_bytes(text: str) -> bytes:
    r"""An ID as nml and our lists write it: letters, or \ and two hexadecimal digits."""
    out = b"".join(bytes([int(h, 16)]) if h else c.encode("ascii") for h, c in re.findall(r"\\([0-9A-Fa-f]{2})|([ -\[\]-~])", text))
    if len(out) != 4 or out[0] == 0xFF:
        raise ValueError(f"grfid must be four bytes, like 'R\\3F\\A2\\1C', not {text!r}")
    return out


def lists(root: Path | None = None) -> Path:
    return (root or ROOT) / "newgrf/regions"


def read(key: str, root: Path | None = None) -> dict:
    """The list of a region's drawings, checked."""
    c = yaml.safe_load((lists(root) / f"{check_key(key)}.yaml").read_text(encoding="utf-8"))
    c["items"] = c.get("items") or {}
    id_bytes(c["grfid"])
    numbers = [i["number"] for i in c["items"].values()]
    if len(set(numbers)) < len(numbers):
        raise ValueError(f"{key}.yaml uses a number twice")
    for name, i in c["items"].items():
        if i["kind"] not in KINDS:
            raise ValueError(f"{key}.yaml: {name} is of the kind {i['kind']}, but there are only {', '.join(KINDS)}")
    return c


def own(config: dict) -> Own | None:
    """The drawings that a region.yaml names, if any."""
    key = config.get("drawings")
    if not key:
        return None
    c = read(key)
    out = Own(key, int.from_bytes(id_bytes(c["grfid"]), "little"), c["items"])
    if not (ROOT / "newgrf" / out.file).exists():
        raise ValueError(f"newgrf/{out.file} is missing: python -m realmap drawings {key}")
    return out


def files(mine: Own | None) -> list[str]:
    """The graphics files that a map needs, in the order in which the game loads them."""
    return [SHARED] + ([mine.file] if mine else [])


def start(key: str, name: str, root: Path | None = None) -> list[Path]:
    """An empty list and an empty file of drawings, and the switch in region.yaml."""
    check_key(key)
    check_name(name)  # it goes into a program
    root = root or ROOT
    folder = lists(root)
    made = {folder / f"{key}.yaml": LIST, folder / f"{key}.py": CODE}
    if any(p.exists() for p in made):
        raise ValueError(f"{folder / key}.* exists already")
    folder.mkdir(parents=True, exist_ok=True)
    grfid = b"RM"
    while grfid[1:2] == b"M":  # those that begin with RM are ours for everybody
        grfid = b"R" + secrets.token_bytes(3)
    for path, text in made.items():
        path.write_text(text.format(name=name, key=key, grfid="R" + "".join(f"\\{b:02X}" for b in grfid[1:])), encoding="utf-8")
    settings = root / "regions" / key / "region.yaml"
    text = settings.read_text(encoding="utf-8")
    if not re.search(r"^drawings:", text, re.M):
        settings.write_text(text.rstrip("\n") + f"\ndrawings: {key}  # own landmarks, towers and landscapes: newgrf/regions/{key}.yaml\n", encoding="utf-8")
    return list(made)


def make(key: str) -> Path:
    """Draw everything in the list, and compile the graphics file."""
    if not read(key)["items"]:
        raise ValueError(f"nothing to draw yet: fill newgrf/regions/{key}.yaml and {key}.py first")
    here = ROOT / "newgrf"
    subprocess.run([sys.executable, "draw.py", key], cwd=here, check=True)
    out = here / Own(key, 0).file
    subprocess.run([sys.executable, "-c", "from nml.main import run; run()", "-c", "-l", f"lang-objects-{key}", "--grf", out.name, f"objects-{key}.nml"],
                   cwd=here, check=True)
    return out
