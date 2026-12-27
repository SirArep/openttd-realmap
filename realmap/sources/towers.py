"""Real radio and television towers from OpenStreetMap."""
from __future__ import annotations

import hashlib
import json
import re

import requests

from ..region import Region
from .download import CACHE, HEADERS
from .waterways import URL

ATTRIBUTION = "Radio towers: (c) OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)."
QUERY = ('(nwr["man_made"~"^(mast|tower|communications_tower)$"]["height"~"^[0-9]{3}"];'
         'nwr["man_made"="communications_tower"];'
         'nwr["man_made"~"^(mast|tower)$"]["tower:type"="communication"]["wikidata"];);')
TALLEST = 400  # metres; anything above is the height over the sea, or a slip


def load(region: Region) -> list[dict]:
    """name, lon, lat, metres (0 if unknown), known (has a Wikidata entry) and kind: mast, concrete or lattice."""
    w, s, e, n = region.bounds()
    query = f"[out:json][timeout:50][bbox:{s:.2f},{w:.2f},{n:.2f},{e:.2f}];{QUERY}out tags center;"
    path = CACHE / f"osm/{region.key}-towers-{hashlib.sha1(query.encode()).hexdigest()[:10]}.json"
    if not path.exists():
        r = requests.post(URL, data={"data": query}, headers=HEADERS, timeout=58)
        r.raise_for_status()
        if "remark" in r.json():
            raise RuntimeError(f"OpenStreetMap query failed: {r.json()['remark']}")
        path.write_text(json.dumps(r.json()["elements"]), encoding="utf-8")
    out = []
    for x in json.loads(path.read_text(encoding="utf-8")):
        t, at = x["tags"], x.get("center", x)
        if t["man_made"] != "communications_tower" and t.get("tower:type") != "communication":
            continue  # chimneys, power lines, look-outs
        high = re.match(r"\d+", t.get("height", ""))
        high = int(high[0]) if high else 0
        made = " ".join(t.get(k, "") for k in ("tower:construction", "material"))
        out.append({"name": t.get("name", ""), "lon": at["lon"], "lat": at["lat"], "metres": high if high <= TALLEST else 0,
                    "known": "wikidata" in t,
                    "kind": "mast" if "guyed" in made else "concrete" if "concrete" in made else
                            "lattice" if "lattice" in made and high < 200 else "mast"})
    return out
