"""Make a zip for friends, and the packages for OpenTTD's online content library from publish/. Uploads nothing."""
from __future__ import annotations

import shutil
import textwrap
import zipfile
from pathlib import Path

import yaml

from . import drawings, plan, savegame
from .region import ROOT, Region
from .sources import bridges, elevation, landcover, mainroads, places, sites, waterways
from .sources import towers as real_towers
from .sources import vineyards

SOURCES = (elevation, landcover, waterways, bridges, places, sites, mainroads, real_towers, vineyards)
LIMITS = {"name": 31, "version": 15, "description": 511}  # bytes, from bananas-api


def credits() -> str:
    """One line per source: "Rivers and lakes, bridges: (c) OpenStreetMap ..."."""
    whose: dict[str, list[str]] = {}
    for line in "\n".join(s.ATTRIBUTION for s in SOURCES).splitlines():
        what, source = line.split(": ", 1)
        whose.setdefault(source, []).append(what)
    return "\n".join(f"{', '.join([w[0], *(x[0].lower() + x[1:] for x in w[1:])])}: {s}" for s, w in whose.items())


def about(region: Region, land: bool) -> str:
    """The part of the readmes that all have in common: the region's own about.txt, or a short list.

    Not that of the region it is based on, which counts other towns and landmarks.

    land: say what the ground kept for railways is (land.txt).
    """
    text = region.dir / "about.txt"
    if not text.exists():
        return _summary(region)
    more = region.file("land.txt")
    return text.read_text(encoding="utf-8").replace("{land}", more.read_text(encoding="utf-8") if land and more.exists() else "")


def _summary(region: Region) -> str:
    c, p = region.config, plan.read(region)
    rows = ["Terrain, rivers and lakes from satellite and map data.",
            f"{len(p['towns'])} real towns, and {len(p['industries'])} industries, many at real or historical sites.",
            "Bridges only where there is a road bridge today."]
    if c.get("landmarks"):
        rows.append(f"Landmarks, which cannot be removed: {', '.join(c['landmarks'])}.")
    famous = [name for name, t in ((c.get("towers") or {}).get("known") or {}).items()]
    if famous:
        rows.append(f"Radio towers drawn after the real ones: {', '.join(famous)}.")
    if c.get("landscape"):
        rows.append("Vineyards, reeds or pastures where the real ones are. You can build straight over them.")
        if more := ", ".join(c["landscape"].get("own") or {}):
            rows.append(f"Typical of the region, in the places known for it: {more}. You can build over these too.")
    rows += [f"Starts in {c['start_year']}. It is a game map: towns are smaller than the real ones, and many are missing."]
    return "What is on it\n-------------\n" + "\n".join(
        textwrap.fill(r, 96, initial_indent="  - ", subsequent_indent="    ") for r in rows) + "\n"


def make(region: Region, library: bool = False) -> None:
    """The zip for friends; with library, also the packages for the online library, which are written for Hungary."""
    if not library:
        out = ROOT / "build" / region.key
        print(share(region, out))
        return
    packages = yaml.safe_load((ROOT / "publish/packages.yaml").read_text(encoding="utf-8"))
    out = ROOT / "build/publish"
    shutil.rmtree(out, ignore_errors=True)
    prints = {}  # package -> what the library knows its content by
    sheet = ["What to enter on https://bananas.openttd.org/manager, in this order.", ""]
    for key, p in packages.items():
        for field, most in LIMITS.items():
            if len(p[field].encode()) > most:
                raise ValueError(f"{key}: {field} is {len(p[field].encode())} bytes long, at most {most} are allowed")
        texts = ROOT / "publish" / p.get("texts", key)
        fill = {"name": p["name"], "version": p["version"], "line": "=" * len(f"{p['name']} {p['version']}"),
                "variant": p.get("variant", ""), "about": about(region, p.get("land", False))}
        content = {f.name: _fill(f.read_text(encoding="utf-8"), fill).encode() for f in texts.glob("*.txt")}
        if (p["license"] == "Custom") != ("license.txt" in content):
            raise ValueError(f"{key}: license.txt goes with the license Custom, and only with that")
        for name, path in p["files"].items():
            path = (ROOT / "build" / region.key / path).resolve()
            content[name] = path.read_bytes()
            if name.endswith(".scn"):
                grfs = savegame.Savegame.load(path).table("NGRF").values()
                prints[key] = {g["filename"]: bytes(g["ident.md5sum"]).hex() for g in grfs}
        folder = out / key
        folder.mkdir(parents=True)
        for name, data in content.items():
            (folder / name).write_bytes(data)
        with zipfile.ZipFile(out / f"{key}-{p['version']}.zip", "w", zipfile.ZIP_DEFLATED) as z:
            for name in sorted(content):
                z.write(folder / name, name)
        needs = ", ".join(f"{packages[n]['name']} {packages[n]['version']}" for n in p.get("needs", ())) or "none"
        sheet += [f"{p['type']}: {key}-{p['version']}.zip", f"  Name:          {p['name']}", f"  Version:       {p['version']}",
                  f"  License:       {p['license']}", f"  Dependencies:  {needs}"]
        if key in prints:
            for f in drawings.files(drawings.own(region.config)):
                sheet.append(f"                 ({f}: fingerprint must begin with {prints[key][f][:8]})")
        sheet += [f"  Compatibility: OpenTTD {p['compatibility']}", f"  Regions:       {', '.join(p['regions']) or 'none'}",
                  f"  Tags:          {', '.join(p['tags'])}", "  Description:", textwrap.indent(p["description"], "    "), ""]
    share(region, out)
    (out / "LISTING.txt").write_text("\n".join(sheet), encoding="utf-8")
    print("\n".join(str(f) for f in sorted(out.iterdir()) if f.is_file()))


def maps(region: Region) -> dict[str, str]:
    """What the finished maps are called -> their files in build/, without the ending."""
    title = f"{region.config['name']} {region.rows}x{region.cols}"
    ends = {"": "", " with roads": "-roads", " with rail land": "-rail", " with roads and rail land": "-rail-roads"}
    out = {title + words: region.key + end for words, end in ends.items()}
    return {name: file for name, file in out.items() if (ROOT / "build" / region.key / f"{file}.scn").exists()}


def share(region: Region, out) -> Path:
    """One zip with all maps and the graphics files they need, laid out like OpenTTD's own folder, to hand to friends."""
    names, title = maps(region), region.config["name"]
    if not names:
        raise ValueError(f"no finished maps of {region.key}; build them first")
    wide = max(map(len, names)) + 4
    table = "\n".join([" " * (wide + 2) + "main roads   rail land"] + [
        "  " + name.ljust(wide) + f"   {'yes' if 'roads' in file else 'no '}          {'yes' if '-rail' in file else 'no'}" for name, file in names.items()])
    grfs = drawings.files(drawings.own(region.config))
    texts = {"title": title, "grfs": " and ".join(f'"{f}"' for f in grfs), "are": "are" if len(grfs) > 1 else "is", "line": "=" * len(f"{title} for OpenTTD"), "table": table, "about": about(region, True),
             "km": f"{region.km:g} km", "north": "North is at the top of the screen." if region.config["north"] == "top" else "North is at the upper right."}
    files = {**{f"scenario/{name}.scn": ROOT / "build" / region.key / f"{file}.scn" for name, file in names.items()},
             **{f"newgrf/{f}": ROOT / "newgrf" / f for f in grfs}}
    path = out / f"{title} for OpenTTD.zip"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, file in files.items():
            z.write(file, name)
        for name, text in ((f"{title} readme.txt", "share/readme.txt"), (f"{title} license.txt", "hungary/license.txt")):
            text = _fill((ROOT / "publish" / text).read_text(encoding="utf-8"), texts)
            z.writestr(name, text.replace("\n", "\r\n").encode("utf-8-sig"))  # as Windows editors like it
    return path


def _fill(text: str, fill: dict) -> str:
    for k, v in fill.items():
        text = text.replace("{" + k + "}", v)
    wrapped = "\n".join(textwrap.fill(line, 96, initial_indent="  - ", subsequent_indent="    ", break_long_words=False)
                        for line in credits().splitlines())
    return text.replace("{credits}", wrapped)


if __name__ == "__main__":  # the license that goes with the map data (.github/workflows/release.yml)
    print(_fill((ROOT / "publish/map-data/license.txt").read_text(encoding="utf-8"), {}), end="")
