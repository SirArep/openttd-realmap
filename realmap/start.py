"""Start a new region: its region.yaml with sensible numbers for its size, and an empty list of industrial places."""
from __future__ import annotations

import re

from .region import ROOT, Region

SITES = """# Industrial places picked by hand, many of them historical. Accurate to the town, not to the pit.
# These win over sites found in OpenStreetMap. Types: config/industries.yaml. One line each:
# coal_mine:
#   Name: [longitude, latitude]
"""


def new(key: str, name: str, centre, size: int, km: float, population: int = 12000) -> Region:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", key):
        raise ValueError("the region's key may only have small letters, digits and hyphens")
    folder = ROOT / "regions" / key
    if folder.exists():
        raise ValueError(f"{folder} exists already")
    share = (size / 1024) ** 2
    text = (ROOT / "config/region-template.yaml").read_text(encoding="utf-8").format(
        name=name, lon=centre[0], lat=centre[1], size=size, km=km,
        metres=round(30 * (km / 0.5) ** 0.6), river_km=round(90 * km / 0.5 * share ** 0.25, -1).__int__(),
        towns=max(4, round(150 * share)), biggest=max(1500, int(round(population * share ** 0.4, -2))))
    folder.mkdir(parents=True)
    (folder / "region.yaml").write_text(text, encoding="utf-8")
    (folder / "sites.yaml").write_text(SITES, encoding="utf-8")
    return Region.load(key)
