"""Mines, wells, power plants and works from OpenStreetMap, including closed ones."""
from __future__ import annotations

import json
import re

import requests

from ..region import Region
from .download import CACHE, HEADERS

ATTRIBUTION = "Industry sites: (c) OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)."
URL = "https://overpass-api.de/api/interpreter"
QUERY = """[out:json][timeout:50][bbox:{s:.2f},{w:.2f},{n:.2f},{e:.2f}];(
nwr["power"="plant"]["plant:source"~"coal|nuclear|oil"];
nwr["industrial"~"^(mine|steelmaking|steel_mill|refinery|oil_refinery|coal_mine|ironworks|sawmill)$"];
nwr["man_made"="mineshaft"];nwr["historic"~"^(mine|mine_shaft)$"];nwr["man_made"="petroleum_well"];
nwr["product"~"^(steel|iron|petrol)"];nwr["resource"~"coal|lignite|iron"];);out center tags;"""
VOLCANIC = re.compile(r"ande[zs]it|ba[zs]alt|riolit|rhyolit|granit", re.I)
COAL = re.compile(r"coal|lignite|węgl|szén|kohle|uhel|uhoľ", re.I)


def _tiny(t: dict) -> bool:
    """Trial tunnels: short, or in volcanic rock, which holds no coal."""
    digits = re.match(r"[\d.]+", t.get("length", ""))
    return t.get("man_made") == "adit" and bool(digits and float(digits[0]) < 500 or VOLCANIC.search(t.get("rock", "")))


def _type(t: dict) -> str | None:
    made, ind, name = t.get("man_made"), t.get("industrial", ""), t.get("name", "")
    mine = made in ("mineshaft", "adit") or ind in ("mine", "coal_mine") or t.get("historic") in ("mine", "mine_shaft")
    if made == "petroleum_well":
        return "oil_wells"
    if t.get("power") == "plant":
        # A teaching reactor counts as a nuclear plant, too, but nobody writes down its megawatts.
        small = t.get("plant:source") == "nuclear" and "W" not in t.get("plant:output:electricity", "")
        return None if small else "power_station"
    if "iron" in t.get("resource", ""):
        return "iron_ore_mine"
    if COAL.search(t.get("resource", "")) or mine and COAL.search(name) or ind == "coal_mine":
        return None if _tiny(t) else "coal_mine"
    if ind in ("steelmaking", "steel_mill", "ironworks") or {"steel", "iron"} & set(t.get("product", "").split(";")):
        return "steel_mill"
    if ind == "oil_refinery" or t.get("product", "").startswith("petrol"):
        return "oil_refinery"
    return "sawmill" if ind == "sawmill" else None


def load(region: Region) -> list[dict]:
    w, s, e, n = region.bounds()
    query = QUERY.format(w=w, s=s, e=e, n=n)
    path = CACHE / f"osm/{region.key}-{w:.2f}_{s:.2f}_{e:.2f}_{n:.2f}.json"
    if not path.exists():
        r = requests.post(URL, data={"data": query}, headers=HEADERS, timeout=58)
        r.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(r.text, encoding="utf-8")
    out = []
    for x in json.loads(path.read_text(encoding="utf-8"))["elements"]:
        kind, at = _type(x.get("tags", {})), x.get("center", x)
        if kind and "lat" in at:
            out.append({"type": kind, "lon": at["lon"], "lat": at["lat"], "name": x["tags"].get("name", ""),
                        "source": f"osm:{x['type']}/{x['id']}"})
    return out
