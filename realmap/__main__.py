"""python -m realmap new|draft|resite|build|finish|look|package REGION; see README.md"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import shutil
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.ndimage import binary_dilation

from . import (banks, dams, drawings, engine, industries, landmarks, landscape, package, plan, preview, railland, riverfront, rivers, roads, savegame,
               screenshot, sea, ships, start, terrain, towers)
from .nearby import Nearby
from .region import ROOT, Region
from .sources.download import CACHE
from .sources import bridges, elevation, landcover, mainroads, places, sites, waterways
from .sources import towers as real_towers
from .sources import vineyards


def cached(region: Region, name: str, load, extra=None):
    """Raster layers for one map grid, kept because making them takes most of a build.

    extra: anything else the result depends on.
    """
    grid = json.dumps([region.config[k] for k in ("centre", "size", "km_per_tile", "north")]
                      + ([extra] if extra is not None else []))
    path = CACHE / f"layers/{region.key}-{name}-{hashlib.sha1(grid.encode()).hexdigest()[:10]}.npz"
    if not path.exists():
        data = load(region)
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, **(data if isinstance(data, dict) else {"data": data}))
    with np.load(path) as f:
        return f["data"] if "data" in f else dict(f)


def layers(region: Region, towns: list[dict]):
    """Terrain with rivers, and the towns with their final tiles and bridges.

    Returns metres, cover, heights, water, towns, places for bridges on roads between towns, a
    Nearby, and locks.
    """
    c = region.config
    metres, cover = cached(region, "elevation", elevation.load), cached(region, "landcover", landcover.load, list(landcover.CLASSES))
    found = waterways.rivers(region)
    for line in rivers.doubts(region, metres, cover["water"], found):
        print(f"rivers: {line}")
    room = [(t["tile"], t["population"]) for t in towns]
    spec, gaps, spans = c.get("sea"), [], []
    if spec is not None:
        gaps, spans = ([tuple(map(int, region.to_tile(*at))) for at in (spec.get(k) or {}).values()] for k in ("gaps", "bridges"))
    elif (lost := sea.drowned(metres, cover)) > 0.005:
        print(f"sea: {lost:.0%} of the map is land below sea level and will be under water. Write sea: {{}} into region.yaml to keep it dry")

    def carve(_):
        coast = near = None
        if spec is not None:
            named = waterways.lines(region, {n: along for k in ("dikes", "channels") for n, (_, along) in sea.strips(spec, k).items()})
            coast, dikes = sea.shape(spec, metres, cover, named, gaps)
            near = binary_dilation(coast | dikes, np.ones((3, 3)))
        heights = terrain.make_room(terrain.levels(metres, **c["terrain"], sea=coast), room)
        heights, water, courses = rivers.build(region, heights, metres, cover, found, waterways.lakes(region, cover["water"] + cover["marsh"]), near)
        number = {r["name"]: i for i, r in enumerate(found)}
        steps = {n: {**d, "tile": region.to_tile(*d["at"])} for n, d in (c.get("dams") or {}).items()}
        heights, locks = dams.build(steps, heights, water, courses, metres, number, c["seed"])
        return {"heights": heights, "water": water, "courses": courses, "locks": locks}

    code = [Path(m.__file__).read_text(encoding="utf-8") for m in (terrain, rivers, waterways, dams, sea)]
    land = cached(region, "land", carve, [c["terrain"], c["rivers"], c.get("dams"), room, code, spec])
    real = {r["name"]: banks.real_course(r) for r in found}
    rows, heights, water, fronts = land["courses"], land["heights"], land["water"], {}
    for name, spec in (c.get("riverfronts") or {}).items():
        heights, water, rows, fronts[name] = riverfront.shape(spec, heights, water, rows, {r["name"]: i for i, r in enumerate(found)})
        towns = [{**t, "fixed": tuple(spec["centre"])} if t["name"] == name else t for t in towns]
    drawn = {r["name"]: banks.Course(rows[rows[:, 2] == i, :2]) for i, r in enumerate(found) if (rows[:, 2] == i).sum() > 3}
    wide = {found[int(i)]["name"] for i in np.unique(rows[rows[:, 3] > 0, 2])}
    towns = banks.weigh_banks(towns, real, wide, cover["built"], region.km)
    heights, towns = banks.place_towns(heights, water, towns, real, drawn)
    crossings = bridges.load(region, found)
    given = banks.assign_bridges(crossings, towns, drawn, wide)
    towns = [{**t, "crossings": given.get(i, [])} for i, t in enumerate(towns)]
    for t in towns:
        if t["name"] in fronts:
            banks.use_front(t, fronts[t["name"]], c["riverfronts"][t["name"]]["river"], crossings)
    return metres, cover, heights, water, towns, banks.road_sites(crossings, drawn) + [(*at, banks.DESIGNS["beam"]) for at in gaps + spans], Nearby(towns, cover["built"], real, drawn, wide, water), land["locks"]


def located(region: Region, rows: list[dict]) -> list[dict]:
    out = []
    for r in rows:
        tile = tuple(map(int, region.to_tile(r["lon"], r["lat"])))
        out.append({**r, "tile": tile, "real": (tile[0] + 0.5, tile[1] + 0.5)})
    return out


def stations(region: Region, heights, water, towns):
    """Ground for the player's stations: (heights, railland.Land or None)."""
    specs = region.config.get("stations")
    return railland.shape(specs, heights, water, {t["name"]: t["tile"] for t in towns}, region.config.get("crossings")) if specs else (heights, None)


def cmd_resite(region: Region, args) -> None:
    """Move the industries with a real place to where they belong seen from their towns."""
    p = plan.read(region)
    metres, cover, heights, water, here, _, nearby, _ = layers(region, located(region, p["towns"]))
    _, land = stations(region, heights, water, here)
    rows, moved = industries.resite(region, heights, water, cover, metres, here, sites.load(region),
                                    located(region, p["industries"]), nearby, land and land.all)
    plan.write(region, {**p, "industries": rows})
    for i, tile, real in moved:
        print(f"  {i['type']} {i['name']}: {i['tile']} to {tile}, really at {real}")
    print(f"{plan.path(region)}: {len(moved)} industries moved")


def cmd_draft(region: Region, args) -> None:
    if plan.path(region).exists() and not args.force:
        sys.exit(f"{plan.path(region)} exists; use --force to replace it and lose any edits")
    towns = plan.draft_towns(region, places.load(region))
    here = located(region, towns)
    metres, cover, heights, water, here, _, nearby, _ = layers(region, here)
    _, land = stations(region, heights, water, here)
    inds, far = industries.draft(region, heights, water, cover, metres, here, sites.load(region), nearby, land and land.all)
    plan.write(region, {"towns": towns, "industries": inds})
    counts = ", ".join(f"{n} {k}" for k, n in Counter(i["type"] for i in inds).items())
    print(f"{plan.path(region)}: {len(towns)} towns, {len(inds)} industries ({counts})")
    if far:
        print("  no customer in reach: " + ", ".join(far))


AT_ONCE = 6
TRIES = 10  # towns grow at random, so some maps come out better than others


def flaws(report: engine.Report, b: engine.Build) -> float:
    """How much of the plan did not work out? Missing bridges of big cities weigh most."""
    people = {t["name"]: t["population"] for t in b.towns}
    out = sum(1 + people.get(name, 0) / 3000 for name, _, _ in report.no_bridge)
    out += len(report.problems) / 2 + len(b.towers) - len(report.towers)
    out += 10 * sum(not r["ok"] for r in (*report.towns.values(), *report.industries.values()))
    for t in b.towns:
        out += max(0, 0.9 - report.towns[t["key"]].get("population", 0) / t["population"]) * (1 + t["population"] / 1000)
    return out


def lopsided(scn: Path, towns: list[dict], nearby: Nearby, fronts: dict, least=0.66) -> float:
    """The part of its houses that the main bank of a city with a designed riverfront is short of.

    The town grows over its bridges, and sometimes most of it ends up on the smaller side.
    """
    save, out = savegame.Savegame.load(scn), 0
    t = {k: v.T for k, v in save.tiles().items()}
    house = savegame.tile_types(t) == savegame.TT_HOUSE
    ids = {v["name"]: i for i, v in save.table("CITY").items()}
    for town in towns:
        if town["name"] in fronts and town["name"] in ids:
            side = nearby.drawn[fronts[town["name"]]["river"]].side
            at = np.argwhere(house & (t["m2"] == ids[town["name"]])) + 0.5
            out += max(0, least - (side(at) == side(np.array([town["tile"]], float))[0]).mean())
    return out


def variants(region: Region) -> dict[str, bool]:
    """Maps to make, by the end of their file names: with ground reserved for railways or without."""
    return {"": False, "-rail": True} if region.config.get("stations") else {"": False}


def wanted(region: Region, args) -> dict[str, bool]:
    return {end: reserve for end, reserve in variants(region).items() if args.only in (None, "rail" if reserve else "open")}


def famous(region: Region, heights, water, towns, planned, land, nearby, masts=()):
    """Places for the landmarks, off the streets and plots that are planned already: (landmarks, names of those without a place)."""
    c, taken = region.config, np.zeros(heights.shape, bool)
    if land:
        taken |= land.all
        for x, y, x2, y2 in land.streets:
            taken[min(x, x2):max(x, x2) + 1, min(y, y2):max(y, y2) + 1] = True
    for t in towns:
        front = t.get("front") or {}
        for x, y, x2, y2 in front.get("roads", ()):
            taken[min(x, x2):max(x, x2) + 1, min(y, y2):max(y, y2) + 1] = True
        if "tunnel" in front:
            x, street, near, far = front["tunnel"]
            taken[x, near:street + 1] = taken[x, far - 1:far + 1] = True
        if "park" in t:
            taken |= t["park"]
    for i in planned:
        x, y = i["tile"]
        if i["type"] != "bank":
            taken[max(x - 1, 0):x + terrain.PLOT + 1, max(y - 1, 0):y + terrain.PLOT + 1] = True
    for t in masts:
        if t.get("put"):
            taken[tuple(t["put"])] = True
    return landmarks.place(region, c.get("landmarks") or {}, nearby, heights, water, {t["name"]: t["tile"] for t in towns}, taken, own=drawings.own(c))


def cmd_build(region: Region, args) -> None:
    for end, reserve in wanted(region, args).items():
        build_map(region, end, reserve)


def build_map(region: Region, end: str, reserve: bool) -> None:
    c, p = region.config, plan.read(region)
    mine = drawings.own(c)
    for rule in landscape.rules(c.get("landscape")).values():  # a wrong setting should show before the long part
        landscape.numbers(rule, mine)
    here = located(region, p["towns"])
    metres, cover, heights, water, here, sites_for_bridges, nearby, locks = layers(region, here)
    planned = located(region, p.get("industries", []))
    for spot in (c.get("terrain_by_hand") or {}).values():
        heights = terrain.hill(heights, water, *spot)
    land = None
    if reserve:
        heights, land = stations(region, heights, water, here)
    heights, skipped = terrain.level_plots(
        heights, water, [i["tile"] for i in planned if i["type"] != "bank"], land and land.all)
    masts = towers.choose(region, real_towers.load(region), **(c["towers"] or {}), tile=nearby.tile) if "towers" in c else []
    kept = np.zeros(heights.shape, bool) if land is None else land.all.copy()
    for ind in planned:
        x, y = ind["tile"]
        kept[x:x + terrain.PLOT, y:y + terrain.PLOT] |= ind["type"] != "bank"
    heights = towers.summits(masts, heights, water, kept)
    trees, ground, snow = terrain.surface(metres, heights, cover, seed=c["seed"], **c["surface"])
    for t in here:
        if "park" in t:
            trees[t["park"]], ground[t["park"]] = 3, savegame.GRASS
    towns = [{"key": f"t{i}", "name": t["name"], "x": t["tile"][0], "y": t["tile"][1],
              "population": t["population"], "city": t["city"], "radius": 5, "exact": True, "share": t.get("share", 1.0), "crossings": t["crossings"],
              "front": t.get("front")} for i, t in enumerate(here)]
    inds = []
    for i, ind in enumerate(planned):
        spec = industries.TYPES[ind["type"]]
        inds.append({"key": f"i{i}", "type": spec["id"], "x": ind["tile"][0], "y": ind["tile"][1],
                     "late": spec.get("late", False), "radius": 12, "label": f"{ind['type']} {ind['name']}"})
    b = engine.Build(heights.T, water.T, towns, inds,
                     designs=lambda built: banks.match_designs(built, [c for t in here for c in t["crossings"] + t.get("spans", [])]), trees=trees.T, ground=ground.T, snow=snow.T,
                     climate=c["climate"], start_year=c["start_year"], seed=c["seed"], land=land,
                     settings={"economy.town_min_distance": 10, **c.get("settings", {})})
    b.locks = locks
    b.mouths = "sea" in c
    b.own = mine
    b.landmarks, homeless = famous(region, heights, water, here, planned, land, nearby, masts)
    seen = b.landmarks + [{"at": t["put"], "long": 1} for t in masts if t.get("high") and t.get("put")]
    b.trees = np.where(landmarks.view(seen, trees.shape), 0, trees).T
    if c.get("landscape"):
        b.covers = True
    b.towers = masts
    out = ROOT / "build" / region.key
    scn = out / f"{region.key}{end}.scn"
    bare = out / f"{region.key}{end}-bare.scn"  # without vineyards and the like, which main roads pass through
    works = [out / f"work{end}-{i + 1}" for i in range(TRIES)]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        tries = list(pool.map(lambda i: engine.build(dataclasses.replace(b, seed=b.seed + i), works[i], works[i] / scn.name), range(TRIES)))
    marks = [flaws(r, b) + 25 * lopsided(works[i] / scn.name, here, nearby, c.get("riverfronts") or {}) for i, r in enumerate(tries)]
    best = int(np.argmin(marks))
    report = tries[best]
    shutil.copy(works[best] / scn.name, bare)
    dress(region, bare, scn, cover, water, works[0])
    print(f"flaws in {TRIES} tries: {', '.join(f'{m:.1f}' for m in marks)}; the best one is kept")
    preview.render(savegame.Savegame.load(scn), 1.25).save(out / f"preview{end}.png")
    (out / "ATTRIBUTION.txt").write_text(package.credits() + "\n", encoding="utf-8")

    print(f"{scn}\nhighest level {heights.max()}, water tiles {water.sum()}, "
          f"plots that could not be levelled: {len(skipped)}")
    for kind, rows, result in (("towns", towns, report.towns), ("industries", inds, report.industries)):
        placed = [(r, result[r["key"]]) for r in rows if result[r["key"]]["ok"]]
        moved = max((max(abs(a["x"] - r["x"]), abs(a["y"] - r["y"])) for r, a in placed), default=0)
        print(f"{kind}: {len(placed)}/{len(rows)} placed, moved at most {moved} tiles")
        for r in rows:
            if not result[r["key"]]["ok"]:
                print(f"  not placed: {r.get('label', r.get('name'))} ({result[r['key']]['error']})")
    for p in report.problems:
        print(f"  problem: {p}")
    for t in b.towers:
        if t["tile"] not in {p["tile"] for p in report.towers}:
            print(f"  no room for the radio tower {t['name'] or t['tile']}")
    tiles = savegame.Savegame.load(bare).tiles()
    kinds = savegame.tile_types(tiles)
    homeless += [m["name"] for m in b.landmarks if kinds[m["at"][1], m["at"][0]] != savegame.TT_OBJECT]
    print(f"landmarks: {len(c.get('landmarks') or {}) - len(homeless)}" + (f", no room for {', '.join(homeless)}" if homeless else ""))
    famed = {**{m["name"]: m["at"] for m in b.landmarks if m["name"] not in homeless},
             **{t["name"]: t["at"] for t in report.towers if t["name"] in ((c.get("towers") or {}).get("known") or {})}}
    famed = {n: [int(v) for v in at] for n, at in famed.items()}
    (out / f"places{end}.json").write_text(json.dumps(famed, ensure_ascii=False), encoding="utf-8")  # for look
    if famed:
        print("  at: " + "; ".join(f"{n} {x},{y}" for n, (x, y) in famed.items()))
    gaps = {n: tuple(map(int, region.to_tile(*at))) for n, at in ((c.get("sea") or {}).get("gaps") or {}).items()}
    for line in ships.report(ships.waters(tiles), {n: course.p for n, course in nearby.drawn.items()}, {t["name"]: t["tile"] for t in here}, gaps):
        print(f"ships: {line}")
    print(f"bridges: {len(report.bridges)}, radio towers: {len(report.towers)} of {len(b.towers)}")
    if c.get("roads"):
        add_roads(region, bare, scn, here, sites_for_bridges, cover, water, works[0])
    for name, x, y in report.no_bridge:
        print(f"  no bridge found for {name} near {x},{y}")
    for t in towns:
        got = report.towns[t["key"]].get("population", 0)
        if got < 0.75 * t["population"]:
            print(f"  small: {t['name']} has {got} of {t['population']} people")


def cmd_finish(region: Region, args) -> None:
    """Only the roads and the landscape, on the maps built last: towns grow a little differently in every build."""
    out = ROOT / "build" / region.key
    maps = [out / f"{region.key}{end}-bare.scn" for end in wanted(region, args)]
    for scn in maps:
        if not scn.exists():
            sys.exit(f"{scn} is missing; build it first")
    _, cover, _, water, towns, sites_for_bridges, _, _ = layers(region, located(region, plan.read(region)["towns"]))
    for end, scn in zip(wanted(region, args), maps):
        plain, work = out / f"{region.key}{end}.scn", out / f"work{end}-1"
        save = savegame.Savegame.load(scn)
        engine.renew(save, work / "donor", drawings.own(region.config))
        save.save(scn)
        dress(region, scn, plain, cover, water, work)
        if region.config.get("roads"):
            add_roads(region, scn, plain, towns, sites_for_bridges, cover, water, work)


def dress(region: Region, bare: Path, scn: Path, cover, water, work: Path) -> None:
    """Lay vineyards, reeds, dry steppe, pastures and the region's own landscapes on what is still empty."""
    save, spec, c = savegame.Savegame.load(bare), region.config.get("landscape"), region.config
    if spec:
        places = spec.get("vineyards") or {}
        vines = cached(region, "vineyards", lambda r: vineyards.load(r, places), places)
        tiles = save.tiles()
        rows = landscape.lay(tiles, landscape.choose(region, spec, vines, cover, water, c["seed"]), c["seed"])
        mine, more = drawings.own(c), landscape.rules(spec)
        real = {name: cached(region, f"own-{name}", lambda r, rule=rule: vineyards.load(r, rule["places"], rule["tags"]), [rule["places"], rule["tags"]])
                for name, rule in more.items() if rule["grow"] == "real"}
        metres = cached(region, "elevation", elevation.load) if any({"below", "above"} & set(rule) for rule in more.values()) else None
        added = landscape.lay_own(tiles, spec, landscape.choose_own(region, spec, real, cover, water, metres, c["seed"]), rows, mine, c["seed"])
        towers.cover(save, tiles, rows + [r for some in added.values() for r in some], c["seed"])
        towers.settle(save)
        save.set_tiles(tiles)
        count = Counter("vineyards" if n in landscape.VINES else "reeds" if n in landscape.REEDS else "pasture" if n >= landscape.SHEEP else "steppe" for _, _, n in rows)
        print("landscape: " + ", ".join(f"{n} tiles of {k}" for k, n in [*count.items(), *((name, len(r)) for name, r in added.items())]))
    save.save(scn)
    engine.check(save, work, scn)


def add_roads(region: Region, bare: Path, plain: Path, towns, sites_for_bridges, cover, water, work: Path) -> None:
    """A second scenario: the same map with main roads between the towns."""
    save = savegame.Savegame.load(bare)
    tiles = save.tiles()
    real, at = cached(region, "mainroads", mainroads.load, "ranks"), [t["tile"] for t in towns]
    net = roads.Roads(tiles, real, sites_for_bridges)
    made, failed = roads.connect(net, at, **region.config["roads"], real=roads.real_links(real, at))
    spare = net.simplify()
    size = save.size[0]
    roads.paint(tiles, net, {i: (r["xy"] % size, r["xy"] // size) for i, r in save.table("CITY").items()})
    save.set_tiles(tiles)
    scn = plain.with_name(f"{plain.stem}-roads.scn")
    with_roads = work / "roads.scn"
    save.save(with_roads)
    dress(region, with_roads, scn, cover, water, work)
    group = roads.groups(roads.Roads(savegame.Savegame.load(scn).tiles(), real), at)  # what was really saved
    print(f"{scn}\nroads: {len(made)} links, {spare} spare stretches left out, {int(net.new.sum())} tiles, {len(net.built)} new bridges")
    print(f"  towns on the main network: {max(map(len, group))} of {len(towns)}")
    for g in sorted(group, key=len)[:-1]:
        print("  apart: " + ", ".join(towns[i]["name"] for i in g))


def cmd_look(region: Region, args) -> None:
    """One picture with real screenshots of several places, side by side."""
    scn = ROOT / "build" / region.key / f"{region.key}{args.map}.scn"
    save = savegame.Savegame.load(scn)
    towns = {t["name"]: (t["xy"] % save.size[0], t["xy"] // save.size[0]) for t in save.table("CITY").values()}
    famed = scn.parent / f"places{args.map.removesuffix('-roads')}.json"
    famed = json.loads(famed.read_text(encoding="utf-8")) if famed.exists() else {}
    spots = []
    for text in args.places:  # a town, a landmark or famous tower, "x,y" in tiles, or "lon;lat"
        if text in towns:
            spots.append(towns[text])
        elif text in famed:
            spots.append(tuple(famed[text]))
        elif ";" in text:
            spots.append(tuple(map(int, region.to_tile(*map(float, text.split(";"))))))
        elif text.replace(",", "").isdigit() and text.count(",") == 1:
            spots.append(tuple(map(int, text.split(","))))
        else:
            sys.exit(f"no town, landmark or famous tower called {text}; or give x,y in tiles or lon;lat in degrees")
    out = Path(args.out or scn.parent / "look.png").resolve()
    screenshot.sheet(scn, scn.parent / "look", spots, args.zoom, out)
    print("\n".join([f"{out}", *(f"  {t}: tile {x},{y}" for t, (x, y) in zip(args.places, spots))]))


def cmd_new(_, args) -> None:
    region = start.new(args.key, args.name or args.key.title(), args.centre, args.size, args.km)
    w, s, e, n = region.bounds()
    print(f"{region.dir / 'region.yaml'}\n{args.size * args.km * 2 ** 0.5:.0f} km from corner to corner: {w:.1f} to {e:.1f} east, {s:.1f} to {n:.1f} north")
    print("The map is a square standing on its corner, so the corners of that box are not on it.")


def cmd_drawings(region: Region, args) -> None:
    """Start the region's own drawings; from the second time on, draw them and make the graphics file."""
    key = region.config.get("drawings") or region.key
    if not (drawings.lists() / f"{key}.yaml").exists():
        for path in drawings.start(key, region.config["name"]):
            print(path)
        print(f"Fill both, then run this again. {region.dir / 'region.yaml'} uses them now.")
        return
    print(drawings.make(key))


def main() -> None:
    a = argparse.ArgumentParser(prog="realmap")
    sub = a.add_subparsers(required=True)
    s = sub.add_parser("package")
    s.add_argument("region")
    s.add_argument("--library", action="store_true", help="also make the packages for the online library, from publish/")
    s.set_defaults(run=lambda region, args: package.make(region, args.library))
    s = sub.add_parser("new")
    s.add_argument("key", help="short name for files, like hungary")
    s.add_argument("--name", help="name to show")
    s.add_argument("--centre", nargs=2, type=float, required=True, metavar=("LON", "LAT"))
    s.add_argument("--size", type=int, default=1024, help="tiles along a side: 256, 512, 1024, 2048")
    s.add_argument("--km", type=float, default=0.5, help="kilometres per tile")
    s.set_defaults(run=cmd_new, region=None)
    s = sub.add_parser("look")
    s.add_argument("region")
    s.add_argument("places", nargs="+", help='towns, landmarks and famous towers by name, tiles "x,y", or "lon;lat"')
    s.add_argument("--map", default="", choices=("", "-roads", "-rail", "-rail-roads"))
    s.add_argument("--zoom", type=int, default=0, help="0 normal size, 1 half, 2 a quarter")
    s.add_argument("--out", help="picture to write, ending in .png")
    s.set_defaults(run=cmd_look)
    for name, f in (("drawings", cmd_drawings), ("draft", cmd_draft), ("resite", cmd_resite), ("build", cmd_build), ("finish", cmd_finish)):
        s = sub.add_parser(name)
        s.add_argument("region")
        s.set_defaults(run=f)
        if name in ("build", "finish"):
            s.add_argument("--only", choices=("open", "rail"), help="without or with ground reserved for railways; default: both")
        if name == "draft":
            s.add_argument("--force", action="store_true")
    args = a.parse_args()
    args.run(args.region and Region.load(args.region), args)


if __name__ == "__main__":
    main()
