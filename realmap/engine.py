"""Run an unmodified OpenTTD headlessly to turn a build description into a scenario."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from dataclasses import dataclass, field, replace
from collections.abc import Callable
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation, uniform_filter
from PIL import Image

from . import drawings, savegame as sg, towers

ROOT = Path(__file__).resolve().parent.parent
BINARY = ROOT / "vendor/openttd/openttd"
TICKS_PER_YEAR = 365 * 74
CLIMATES = {"temperate": 0, "arctic": 1, "tropic": 2}

# Held still while building; the GameScript puts the player's values back.
BUILD_SETTINGS = {
    "economy.town_growth_rate": 0,
    "difficulty.industry_density": 0,
    "economy.multiple_industry_per_town": 1,
    "game_creation.oil_refinery_limit": 128,  # half the map: refineries may go anywhere
}


class EngineError(RuntimeError):
    pass


@dataclass
class Build:
    """Everything the engine needs. Coordinates are tiles; arrays are [y, x]."""
    heights: np.ndarray
    rivers: np.ndarray
    towns: list[dict] = field(default_factory=list)        # key name x y population city [layout radius]
    industries: list[dict] = field(default_factory=list)   # key type x y [radius late]
    trees: np.ndarray | None = None   # 0-4 per tile
    ground: np.ndarray | None = None  # savegame.GRASS, ROUGH or ROCKS
    snow: np.ndarray | None = None    # 0 none, 1-4 thin to full
    climate: str = "temperate"
    start_year: int = 1950
    seed: int = 1  # another one gives the same map with towns grown differently
    designs: Callable | None = None  # built bridges (Report.bridges) -> their game bridge types
    snow_line: int | None = None
    settings: dict = field(default_factory=dict)  # extra "section.name": value
    towers: list[dict] = field(default_factory=list)  # radio towers: tile design, see towers.choose()
    landmarks: list[dict] = field(default_factory=list)  # famous buildings, see landmarks.place()
    locks: object = ()  # rows of x, y, direction up, see dams.build()
    mouths: bool = False  # keep rivers that slope down to the sea as rivers, where the game would make a beach
    covers: bool = False  # will vineyards and the like be laid over the map later? See landscape.lay()
    land: object = None  # railland.Land: ground that towns must leave to the player
    own: drawings.Own | None = None  # drawings of the region's own

    @property
    def objects(self) -> bool:
        """Does the map need our own file of objects?"""
        return bool(self.towers or self.landmarks or self.covers or self.land)

    @property
    def files(self) -> list[str]:
        """The graphics files the map needs."""
        return drawings.files(self.own) if self.objects else []


@dataclass
class Report:
    towns: dict = field(default_factory=dict)
    industries: dict = field(default_factory=dict)
    bridges: list = field(default_factory=list)  # (x, y, x, y, group): both ends
    no_bridge: list = field(default_factory=list)  # (town, x, y)
    problems: list = field(default_factory=list)  # anything else that went wrong
    halves: list = field(default_factory=list)  # (town to merge, town to keep)
    towers: list = field(default_factory=list)  # those that found a place, with `at`
    done: bool = False
    log: str = ""


def heightmap_image(heights: np.ndarray, peak: int) -> Image.Image:
    """Image that OpenTTD (rotation: clockwise) turns into exactly these heights."""
    grey = np.zeros(peak + 1, np.uint8)
    for v in range(255, 0, -1):  # inverse of 1 + (v - 1) * peak / 255
        level = 1 + (v - 1) * peak // 255
        if level <= peak:
            grey[level] = v
    return Image.fromarray(grey[heights.T])  # image row = X, column = Y


def _config(b: Build, peak: int) -> str:
    sy, sx = b.heights.shape
    s = {
        "misc.graphicsset": '"OpenGFX"', "misc.savegame_format": "zlib",
        "misc.language": "english.lng",
        "gui.autosave_on_exit": "true", "gui.autosave_interval": 0,
        "network.participate_survey": "no",
        "game_creation.map_x": sx.bit_length() - 1, "game_creation.map_y": sy.bit_length() - 1,
        "game_creation.heightmap_rotation": 1, "game_creation.heightmap_height": peak,
        "game_creation.landscape": b.climate, "game_creation.generation_seed": b.seed,
        "game_creation.amount_of_rivers": 0,  # only ours, no random ones
        # Early start: the builder needs up to about 1.5 years and finishes on 1 January.
        "game_creation.starting_year": b.start_year - 2,
        "script.script_max_opcode_till_suspend": 250000,
    }
    if b.snow_line is not None:
        s["game_creation.snow_line_height"] = b.snow_line
    s.update(b.settings)
    sections: dict[str, list[str]] = {}
    for k, v in s.items():
        sec, name = k.split(".", 1)
        sections.setdefault(sec, []).append(f"{name} = {v}")
    if b.files:
        sections["newgrf"] = [f"{f} =" for f in b.files]
    sections["game_scripts"] = ["RealmapBuilder ="]
    return "\n".join(f"[{k}]\n" + "\n".join(v) + "\n" for k, v in sections.items())


def _nut(v) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return json.dumps(v, ensure_ascii=False)
    if isinstance(v, dict):
        return "{" + ", ".join(f"{k} = {_nut(x)}" for k, x in v.items()) + "}"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(map(_nut, v)) + "]"
    return str(int(v))


def _nut_function(name: str, rows: list, arg: str = "") -> str:
    """A function returning all rows, split up to stay within Squirrel's limits."""
    out, parts = [], []
    for i in range(0, len(rows), 100):
        parts.append(f"{name}_{i}")
        body = "\n".join(f"\tr.append({_nut(r)});" for r in rows[i:i + 100])
        out.append(f"function {parts[-1]}(r)\n{{\n{body}\n}}\n")
    calls = "\n".join(f"\t{p}(r);" for p in parts)
    out.append(f"function {name}({arg})\n{{\n\tlocal r = [];\n{calls}\n\treturn r;\n}}\n")
    return "\n".join(out)


def add_on(work: Path) -> None:
    """Put our own graphics files where the game finds them."""
    (work / "newgrf").mkdir(parents=True, exist_ok=True)
    for f in (ROOT / "newgrf").glob("*.grf"):
        shutil.copy(f, work / "newgrf")


def throwaway(b: Build, work: Path) -> sg.Savegame:
    """A tiny map with one town, made by an ordinary game, to take records from."""
    add_on(work)
    flat = Build(np.ones((64, 64), np.uint8), np.zeros((64, 64), bool), climate=b.climate,
                 start_year=b.start_year, seed=b.seed, towers=b.towers, landmarks=b.landmarks, covers=b.covers, land=b.land, own=b.own,
                 settings={**b.settings, "difficulty.number_towns": 4,
                           "game_creation.custom_town_number": 1})
    heightmap_image(flat.heights, 1).save(work / "heightmap.png")
    (work / "openttd.cfg").write_text(_config(flat, 1).split("[game_scripts]")[0])
    run(work, work / "heightmap.png", 1)
    donor = sg.Savegame.load(work / "save/autosave/exit.sav")
    if list(donor.table("CITY")) != [0]:
        raise EngineError("the throwaway map should have exactly one town")
    here = {g["filename"] for g in donor.table("NGRF").values()}
    if refused := [f for f in b.files if f not in here]:
        raise EngineError(f"the game does not accept {', '.join(refused)}")
    return donor


def renew(save: sg.Savegame, work: Path, own: drawings.Own | None = None) -> None:
    """Let a finished map use the present graphics files, which may have more items than those it was built with."""
    donor = throwaway(Build(np.ones((64, 64), np.uint8), np.zeros((64, 64), bool), covers=True, own=own), work)
    old, new = save.table("OBID"), donor.table("OBID")
    if any(new.get(k) != v for k, v in old.items()):
        raise EngineError("the graphics files have changed too much for this map; build it again")
    for name in ("NGRF", "OBID"):
        save[name].data = bytearray(donor[name].data)


def seed_town(b: Build, save: sg.Savegame, work: Path) -> None:
    """Give the map its first town, using a town record from a throwaway map."""
    if not b.towns:
        raise EngineError("a map needs at least one town")
    donor = throwaway(b, work)

    # The scenario editor ignores the add-on graphics in the settings; an ordinary game does not.
    for name in ("NGRF", "OBID"):
        save[name].data = bytearray(donor[name].data)

    t = b.towns[0]
    x, y = t["x"], t["y"]
    save["CITY"].data = bytearray(donor["CITY"].data)
    save.patch("CITY", 0, "xy", y * b.heights.shape[1] + x)
    save.patch("CITY", 0, "larger_town", int(bool(t.get("city"))))
    save.patch("CITY", 0, "layout", t.get("layout", 1))


def town_sites(tiles, towns: list[dict]) -> list[tuple[int, int]]:
    """For each town the nearest flat, empty tile with room to grow around it."""
    h = tiles["height"].astype(int)
    flat = np.zeros(h.shape, bool)
    flat[:-1, :-1] = ((h[:-1, :-1] == h[1:, :-1]) & (h[:-1, :-1] == h[:-1, 1:])
                      & (h[:-1, :-1] == h[1:, 1:]))
    free = flat & np.isin(sg.tile_types(tiles), (sg.TT_CLEAR, sg.TT_TREES))
    free &= ~binary_dilation(sg.tile_types(tiles) == sg.TT_WATER, np.ones((3, 3)), iterations=2)
    room = uniform_filter(free.astype(np.float32), 11)
    inside = np.zeros_like(free)
    inside[13:-13, 13:-13] = True
    out = []
    for t in towns:
        x, y, radius = t["x"], t["y"], t.get("radius", 8)
        if t.get("exact"):  # chosen with care already
            out.append((x, y))
            continue
        x0, y0 = max(x - radius, 0), max(y - radius, 0)
        win = np.s_[y0:y + radius + 1, x0:x + radius + 1]
        jj, ii = np.ogrid[y0:y0 + free[win].shape[0], x0:x0 + free[win].shape[1]]
        away = np.maximum(abs(ii - x), abs(jj - y)) + (abs(ii - x) + abs(jj - y)) / 100
        for share in (0.7, 0.5, 0.35, 0.2, 0):
            ok = free[win] & inside[win] & (room[win] >= share)
            if ok.any():
                j, i = np.unravel_index(np.where(ok, away, np.inf).argmin(), ok.shape)
                out.append((int(i + x0), int(j + y0)))
                break
        else:
            out.append((x, y))  # let the game try, and report the failure
    return out


def _data_nut(b: Build) -> str:
    towns = [{"key": t["key"], "name": t["name"], "x": t["x"], "y": t["y"],
              "population": t["population"], "city": bool(t.get("city", False)),
              "layout": t.get("layout", 1), "radius": t.get("radius", 8),
              "share": round(100 * t.get("share", 0.55)), "front": t.get("front") or {},
              "crossings": [_crossing(c) for c in t.get("crossings", ())]} for t in b.towns]
    inds = [[{"key": i["key"], "type": i["type"], "x": i["x"], "y": i["y"],
              "radius": i.get("radius", 8)} for i in b.industries if bool(i.get("late")) == late]
            for late in (False, True)]
    settings = ", ".join(f'["{k}"] = {v}' for k, v in BUILD_SETTINGS.items())
    return "\n".join([
        "/* Generated by realmap/engine.py. */",
        f"REALMAP_START_YEAR <- {b.start_year};",
        f"REALMAP_BUILD_SETTINGS <- {{{settings}}};",
        _nut_function("RealmapTowns", towns),
        f"function RealmapStreets() {{ return {_nut(b.land.streets if b.land else [])}; }}",
        _nut_function("RealmapIndustriesEarly", inds[0]),
        _nut_function("RealmapIndustriesLate", inds[1]),
        "function RealmapIndustries(late) { return late ? RealmapIndustriesLate() : RealmapIndustriesEarly(); }",
    ])


def _crossing(c: dict) -> dict:
    return {k: c[k] for k in ("x", "y", "water", "line")} | {"group": c.get("group", "")}


def run(work: Path, load: Path, ticks: int, editor=False, timeout=3600) -> str:
    """Run the game on a file for some ticks. It saves to work/save/autosave/exit.sav."""
    if not BINARY.exists():
        raise EngineError(f"{BINARY} is missing; see README.md for setup")
    out = work / "save/autosave/exit.sav"
    out.unlink(missing_ok=True)
    cmd = [str(BINARY), "-x", "-c", str(work / "openttd.cfg"), *(["-e"] if editor else []),
           "-g", str(load), "-snull", "-mnull", f"-vnull:ticks={ticks}", "-d", "script=4"]
    p = subprocess.run(cmd, cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                       text=True, errors="replace", timeout=timeout)
    if p.returncode or not out.exists():
        raise EngineError(f"openttd failed (exit {p.returncode}) on {load}:\n{p.stdout[-3000:]}")
    return p.stdout


def parse_log(log: str) -> Report:
    r = Report(log=log)
    for m in re.finditer(r"\] RM\|(.*)", log):
        f = m[1].strip().split("|")
        if f[0] in ("town", "industry"):
            target = r.towns if f[0] == "town" else r.industries
            target[f[1]] = ({"ok": True, "x": int(f[3]), "y": int(f[4])}
                            if f[2] == "ok" else {"ok": False, "error": f[3]})
        elif f[0] == "population":
            t = r.towns[f[1]]  # a town in two halves reports twice
            t.update(population=t.get("population", 0) + int(f[2]), houses=t.get("houses", 0) + int(f[3]))
        elif f[0] == "setting":
            r.problems.append(": ".join(f[1:]))
        elif f[0] == "bridge":
            r.bridges.append((*map(int, f[1:5]), f[5]))
        elif f[0] == "nobridge":
            r.no_bridge.append((f[1], int(f[2]), int(f[3])))
        elif f[0] == "half":
            r.halves.append((int(f[1]), int(f[2])))
        elif f[0] == "done":
            r.done = True
    return r


def build(b: Build, work: Path, output: Path) -> Report:
    work = work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    peak = max(1, int(b.heights.max()))
    heightmap_image(b.heights, peak).save(work / "heightmap.png")
    (work / "openttd.cfg").write_text(_config(b, peak))
    gs = work / "game/realmap"
    shutil.rmtree(gs, ignore_errors=True)
    shutil.copytree(ROOT / "gamescript", gs)
    add_on(work)

    # 1. Terrain, in the scenario editor.
    (work / "terrain.log").write_text(run(work, work / "heightmap.png", 1, editor=True))
    save = sg.Savegame.load(work / "save/autosave/exit.sav")
    tiles = save.tiles()
    land = sg.tile_types(tiles) != sg.TT_VOID
    wrong = int((tiles["height"] != b.heights)[land].sum())
    if wrong:
        raise EngineError(f"the game changed {wrong} tile heights; the terrain breaks its slope rules")

    if sg.river_mask(tiles).any():
        raise EngineError("the game added rivers of its own")

    # 2. Rivers.
    if b.mouths:  # the game has made a beach of every slope beside the sea
        wet = b.rivers & (sg.tile_types(tiles) == sg.TT_WATER)
        beach = wet & (tiles["m5"] >> 4 & 3 == 1)
        tiles["m5"][wet] = 0  # two more bits may be left of a tree that stood there
        tiles["type"][beach] = tiles["type"][beach] & 0x0F | sg.TT_CLEAR << 4
    rivers = b.rivers & (sg.tile_types(tiles) != sg.TT_WATER) & land
    for f, v in (("type", 0), ("m5", 0)):  # the editor may have grown a stray tree
        tree = rivers & (sg.tile_types(tiles) == sg.TT_TREES)
        tiles[f][tree] = v
    sg.paint_water(tiles, rivers, seed=b.seed)
    sg.build_locks(tiles, b.locks)
    save.set_tiles(tiles)

    # OpenTTD refuses to play a scenario without towns, so plant the first one here.
    b = replace(b, towns=[{**t, "x": x, "y": y} for t, (x, y) in zip(b.towns, town_sites(tiles, b.towns))])
    seed_town(b, save, work / "donor")
    if b.land:
        towers.lay_land(save, tiles, b.land, b.seed)
    pinned = towers.pinned(tiles, b.towers)
    towers.set_down(save, tiles, b.landmarks, b.seed)
    towers.build(save, tiles, pinned, b.seed, b.own)  # before the towns grow over their places
    save.set_tiles(tiles)
    (gs / "data.nut").write_text(_data_nut(b), encoding="utf-8-sig")  # without the marker, names are read as Latin-1
    for i, state in enumerate(np.random.default_rng(b.seed).integers(1, 2**31, 2)):
        save.patch("DATE", 0, f"random_state[{i}]", int(state))  # this, not the seed, decides how towns grow
    save.save(work / "rivers.scn")

    # 3. Towns and industries. After "done" the game is paused, so spare ticks are cheap.
    for years in (3, 8):
        log = run(work, work / "rivers.scn", years * TICKS_PER_YEAR)
        (work / "build.log").write_text(log)
        report = parse_log(log)
        if "RM|start" not in log:
            raise EngineError("the game rejected the prepared map, or the builder script did not start")
        if report.done or "The script died" in log or "Your script made an error" in log:
            break
    if not report.done:
        raise EngineError(f"the builder script did not finish; see {work / 'build.log'}")

    # 4. Forests and rocks, on whatever is still empty. Scripts cannot make either.
    final = sg.Savegame.load(work / "save/autosave/exit.sav")
    extra = len(final.table("INDY")) - sum(i["ok"] for i in report.industries.values())
    if extra:
        raise EngineError(f"the map has {extra:+} industries compared with those built")
    tiles = final.tiles()
    # Bit 7 tells bridges from tunnels, which towns may dig as they like.
    heads = int(((sg.tile_types(tiles) == sg.TT_TUNNELBRIDGE) & (tiles["m5"] & 0x80 > 0)).sum())
    if heads != 2 * len(report.bridges):
        raise EngineError(f"{heads / 2:g} bridges on the map, but {len(report.bridges)} planned")
    if b.designs:
        for (x, y, x2, y2, _), kind in zip(report.bridges, b.designs(report.bridges)):
            for i, j in ((y, x), (y2, x2)):
                tiles["m6"][i, j] = (int(tiles["m6"][i, j]) & ~0x3C) | (kind << 2)
    for half, town in report.halves:
        sg.merge_towns(final, tiles, half, town)
    sg.fell_trees(tiles)  # strays the game grew meanwhile
    if b.ground is not None:
        sg.set_ground(tiles, b.ground, b.snow)
    others = towers.sites(tiles, [t for t in b.towers if not t.get("put")])
    towers.build(final, tiles, others, b.seed, b.own)
    report.towers = pinned + others
    towers.settle(final)
    if b.trees is not None:
        sg.plant_trees(tiles, b.trees, b.climate, seed=b.seed, snow=b.snow)
    final.set_tiles(tiles)

    # 5. Drop the builder script, the company the game made for it, and the pause it left behind.
    # Without a company in the file, the game founds a new one for whoever starts playing.
    final.drop("PLYR", 0)
    final.patch("DATE", 0, "pause_mode", 0)
    final.patch("PATS", 0, "game_creation.starting_year", b.start_year)
    normal = sg.Savegame.load(work / "rivers.scn").table("PATS")[0]
    for key in BUILD_SETTINGS:  # changed only for building
        final.patch("PATS", 0, key, normal[key])
    final["GSDT"].data = bytearray(_EMPTY_GSDT)
    output.parent.mkdir(parents=True, exist_ok=True)
    final.save(output)

    check(final, work, output)
    return report


def check(save: sg.Savegame, work: Path, output: Path) -> None:
    """The game must accept the result: when it does not, it quietly runs another map instead."""
    run(work.resolve(), output.resolve(), 1)
    again = sg.Savegame.load(work / "save/autosave/exit.sav")
    for name in ("CITY", "INDY", "OBJS"):
        if len(again.table(name)) != len(save.table(name)) or again.size != save.size:
            raise EngineError(f"the game does not load {output}; open it with -D to see the reason")


def _table_header(fields) -> bytes:
    h = b"".join(bytes([t, len(k)]) + k.encode() for t, k in fields) + b"\0"
    return bytes([len(h) + 1]) + h


# One record: empty name, empty settings, version -1, "no custom data" byte; then the end marker.
_EMPTY_GSDT = (_table_header([(0x1A, "name"), (0x1A, "settings"), (6, "version")])
               + bytes([8]) + b"\0\0" + b"\xff" * 4 + b"\0" + b"\0")
