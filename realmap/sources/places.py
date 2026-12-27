"""Towns from GeoNames (cities1000: every place with over 1000 people)."""
from __future__ import annotations

import csv
import io
import zipfile

from ..region import Region
from .download import fetch

ATTRIBUTION = "Towns: GeoNames (geonames.org), CC BY 4.0."
URL = "https://download.geonames.org/export/dump/cities1000.zip"


def load(region: Region) -> list[dict]:
    w, s, e, n = region.bounds()
    known = {}
    with zipfile.ZipFile(fetch(URL, "geonames/cities1000.zip")) as z:
        text = io.TextIOWrapper(z.open("cities1000.txt"), encoding="utf-8")
        for f in csv.reader(text, delimiter="\t", quoting=csv.QUOTE_NONE):
            lat, lon = float(f[4]), float(f[5])
            # PPLX is a district of a larger place; PPLH, PPLQ, PPLW no longer exist.
            if w < lon < e and s < lat < n and f[7] not in ("PPLX", "PPLH", "PPLQ", "PPLW"):
                place = {"name": f[1], "lon": lon, "lat": lat, "country": f[8],
                         "people": int(f[14]), "source": f"geonames:{f[0]}"}
                # Some places are listed twice, once in the wrong spot (Komárno): the same name and
                # people. The entry with more names in other languages is the one that is looked after.
                same = known.setdefault((f[1], f[8], f[14]) if place["people"] else f[0], [place, -1])
                if len(f[3]) > same[1]:
                    same[:] = place, len(f[3])
    return [place for place, _ in known.values()]
