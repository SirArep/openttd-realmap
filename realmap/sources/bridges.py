"""Real road bridges over the map's rivers, from OpenStreetMap, and how they are built, from Wikidata."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import requests
from shapely.geometry import LineString

from ..region import Region
from .download import CACHE, HEADERS
from .waterways import _query, _to_tiles

ATTRIBUTION = ("Bridges: (c) OpenStreetMap contributors, ODbL (openstreetmap.org/copyright).\n"
               "Bridge types: Wikidata (wikidata.org), CC0.")
QUERY = ('way["bridge"]["bridge"!="no"]["highway"~"^(motorway|trunk|primary|secondary|tertiary)$"]'
         '(if:length()>60);')
WIKIDATA = "https://query.wikidata.org/sparql"
# Words in a Wikidata type or an OpenStreetMap tag -> structure. The first that fits wins.
STRUCTURES = [("chain", "chain"), ("suspension", "suspension"), ("cable-stayed", "cable-stayed"), ("extradosed", "cable-stayed"),
              ("arch", "arch"), ("cantilever", "cantilever"), ("truss", "truss"),
              ("girder", "beam"), ("beam", "beam"), ("concrete", "beam")]
NOT_ROAD = ("destroyed", "wooden", "former", "pontoon", "footbridge", "pedestrian", "pipeline", "proposed", "dam", "weir", "ferry",
            "torso", "tunnel", "level crossing")


def structure(words: str) -> str | None:
    return next((s for w, s in STRUCTURES if w in words), None)


def _wikidata(region: Region) -> list[dict]:
    """Bridges with a known structure: name, lon, lat, structure."""
    w, s, e, n = region.bounds()
    query = f'''SELECT ?b ?bLabel ?c ?tLabel WHERE {{
      SERVICE wikibase:box {{ ?b wdt:P625 ?c.
        bd:serviceParam wikibase:cornerSouthWest "Point({w:.2f} {s:.2f})"^^geo:wktLiteral;
                        wikibase:cornerNorthEast "Point({e:.2f} {n:.2f})"^^geo:wktLiteral. }}
      ?b wdt:P177 []; wdt:P31 ?t.
      SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en,hu,de,sk". }} }}'''
    path = CACHE / f"wikidata/{region.key}-bridges-{hashlib.sha1(query.encode()).hexdigest()[:10]}.json"
    if not path.exists():
        r = requests.get(WIKIDATA, params={"query": query, "format": "json"}, headers=HEADERS, timeout=100)
        r.raise_for_status()
        rows = [{k: v["value"] for k, v in x.items()} for x in r.json()["results"]["bindings"]]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(rows), encoding="utf-8")
    found: dict[str, dict] = {}
    for x in json.loads(path.read_text(encoding="utf-8")):
        b = found.setdefault(x["b"], {"name": x["bLabel"], "at": x["c"][6:-1].split(), "words": ""})
        b["words"] += x["tLabel"].lower() + "; "
    out = []
    for b in found.values():
        kind = structure(b["words"])
        rail_only = "railway bridge" in b["words"] and "road" not in b["words"]
        if kind and not rail_only and not any(k in b["words"] for k in NOT_ROAD):
            out.append({"name": b["name"], "lon": float(b["at"][0]), "lat": float(b["at"][1]), "structure": kind})
    return out


def load(region: Region, rivers: list[dict]) -> list[dict]:
    """Crossings: river, real position in tiles (x, y), name and structure (None if unknown).

    Parallel lanes count once. `bridges:` in region.yaml corrects structures by name.
    """
    convert, out = _to_tiles(region), []
    ways = [(LineString(convert(run)), x["tags"]) for x in _query(region, "bridges", QUERY) for _, runs in x["lines"] for run in runs]
    mids = np.array([s.interpolate(0.5, normalized=True).coords[0] for s, _ in ways])
    known = _wikidata(region)
    spots = convert([(k["lon"], k["lat"]) for k in known])
    tile = 0.5 / region.km  # the distances below are in half kilometres
    fixes = region.config.get("bridges") or {}
    for r in rivers:
        g, seen = r["geometry"], []
        w, s, e, n = g.bounds
        near = (mids[:, 0] > w - 2) & (mids[:, 0] < e + 2) & (mids[:, 1] > s - 2) & (mids[:, 1] < n + 2)
        for k in np.flatnonzero(near):
            if g.distance(ways[k][0]) >= 0.3 * tile:
                continue
            tags = ways[k][1]
            same = next((b for b in seen if np.hypot(*(mids[k] - b["mid"])) <= 1.5 * tile), None)
            if same is None:
                same = {"mid": mids[k], "names": [], "tag": None}
                seen.append(same)
            same["names"] += [tags[t] for t in ("bridge:name", "name") if t in tags]
            same["tag"] = same["tag"] or structure(tags.get("bridge:structure", ""))
        for b in seen:
            d = np.hypot(*(spots - b["mid"]).T)
            i = int(d.argmin())
            wiki = known[i] if d[i] <= 0.8 * tile else None
            names = b["names"] + ([wiki["name"]] if wiki else [])
            fixed = next((fixes[v] for v in names if v in fixes), None)
            out.append({"river": r["name"], "at": (float(b["mid"][1]), float(b["mid"][0])), "name": names[0] if names else "",
                        "structure": fixed or (wiki and wiki["structure"]) or b["tag"]})
    return out
