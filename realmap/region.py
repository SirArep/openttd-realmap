"""Region settings, and conversion between real places and map tiles.

The game draws tile X towards the lower left and tile Y towards the lower right.
Rasters are [row, col] = [x, y]; arrays for the engine are [y, x], so a raster
becomes an engine array by transposing it.

With "north: top" the raster is turned by 45 degrees against the real world: X
runs south-west and Y south-east, which the game's view turns back, so north
ends up at the top and west on the left. With "north: upper right" X runs south
and Y east.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import yaml
from pyproj import CRS, Transformer
from affine import Affine

ROOT = Path(__file__).resolve().parent.parent


@lru_cache
def _transformer(a, b) -> Transformer:
    return Transformer.from_crs(a, b, always_xy=True)  # slow to make, quick to use


# Degrees the raster is turned (negative = clockwise)
_TURN = {"top": -45, "upper right": 0}


def check_key(key) -> str:
    """The short name of a region or of its drawings. It becomes part of paths, so it may not lead anywhere else."""
    if not isinstance(key, str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", key):
        raise ValueError(f"a region's key may only have small letters, digits and hyphens, not {key!r}")
    return key


def check_name(name) -> str:
    """The name to show. It goes into file names and into the text of new files, so nothing that ends either."""
    if not isinstance(name, str) or not name.strip() or not name.isprintable() or set(name) & set('"\\/<>:|?*'):
        raise ValueError(f'a region\'s name must be one line of text without " \\ / < > : | ? *, not {name!r}')
    return name


_PLACE = {"at", "design", "high", "tile"}
# Every setting there is; None: anything goes, as names of places or settings of the game. "*" is any name.
SETTINGS = {
    **dict.fromkeys(("name", "based_on", "centre", "size", "km_per_tile", "north", "climate", "start_year", "seed", "drawings",
                     "settings", "bridges", "riverfronts", "terrain_by_hand")),
    "terrain": dict.fromkeys(("metres_per_level", "lowest", "smooth", "max_level")),
    "sea": dict.fromkeys(("dikes", "gaps", "channels", "bridges")),
    "rivers": dict.fromkeys(("min_km", "wide_from", "two_wide", "also", "arms", "skip")),
    "dams": {"*": dict.fromkeys(("river", "at"))},
    "surface": dict.fromkeys(("trees_from", "most_trees", "rough_from", "outcrops_from", "rocks_from", "rocks_full", "snow_from", "snow_full")),
    "towns": dict.fromkeys(("count", "spacing", "biggest", "exponent", "city_from", "always", "skip", "names")),
    "industries": {**dict.fromkeys(("density", "longest_haul", "mix")), "areas": {"*": dict.fromkeys(("box", "below", "least", "most", "extra"))}},
    "landscape": dict.fromkeys(("vineyards", "vineyard_from", "vineyard_tiles", "reeds_from", "puszta", "pastures", "own")),
    "landmarks": {"*": dict.fromkeys(_PLACE)},
    "towers": {"least": None, "apart": None, "known": {"*": dict.fromkeys(_PLACE)}},
    "roads": dict.fromkeys(("detour", "detour_real")),
    **dict.fromkeys(("stations", "crossings"), {"*": dict.fromkeys(("town", "along", "tracks", "from", "to", "streets", "beside", "tunnel", "up"))}),
}


def unknown(config, known=SETTINGS, path="") -> list[str]:
    """Settings that nothing would read, such as one with a slip of the pen or with too little space before it."""
    out = []
    if known is None or not isinstance(config, dict):
        return out
    for k, v in config.items():
        if k not in known and "*" not in known:
            homes = [g for g, s in SETTINGS.items() if g != path[:-2] and s and "*" not in s and k in s]
            out.append(f"{path}{k}" + (f" (it belongs under {' or '.join(f'{g}:' for g in homes)})" if homes else ""))
        else:
            out += unknown(v, known.get(k, known.get("*")), f"{path}{k}: ")
    return out


def _merged(path: Path) -> dict:
    """Settings of a region. With "based_on: <region>" they only change those of the other one."""
    c = yaml.safe_load(path.read_text(encoding="utf-8"))
    if "based_on" not in c:
        return c

    def over(old, new):
        if not (isinstance(old, dict) and isinstance(new, dict)):
            return new
        return {**old, **{k: over(old.get(k), v) for k, v in new.items()}}
    return over(_merged(path.parent.parent / check_key(c["based_on"]) / "region.yaml"), c)


@dataclass
class Region:
    key: str
    config: dict

    @classmethod
    def load(cls, key: str) -> "Region":
        path = ROOT / "regions" / check_key(key) / "region.yaml"
        r = cls(key, _merged(path))
        check_name(r.config.get("name"))
        if wrong := unknown(r.config):
            raise ValueError(f"{path} has settings that mean nothing: {'; '.join(wrong)}. Look at the spelling and at the space before them")
        for n in r.config["size"]:
            if n not in (64, 128, 256, 512, 1024, 2048, 4096):
                raise ValueError(f"map side {n} is not a power of two from 64 to 4096")
        if r.config.setdefault("north", "top") not in _TURN:
            raise ValueError(f"north must be one of {list(_TURN)}")
        return r

    @property
    def dir(self) -> Path:
        return ROOT / "regions" / self.key

    def file(self, name: str) -> Path:
        """A file of this region, or of the one it is based on."""
        mine = self.dir / name
        return mine if mine.exists() or "based_on" not in self.config else ROOT / "regions" / self.config["based_on"] / name

    @property
    def km(self) -> float:
        return self.config["km_per_tile"]

    @property
    def cols(self) -> int:
        return self.config["size"][0]

    @property
    def rows(self) -> int:
        return self.config["size"][1]

    @property
    def _proj(self) -> str:
        lon, lat = self.config["centre"]
        return f"+proj=laea +lat_0={lat} +lon_0={lon} +datum=WGS84 +units=m"

    @property
    def crs(self) -> CRS:
        return CRS.from_proj4(self._proj)

    @property
    def transform(self):
        m = self.config["km_per_tile"] * 1000
        return (Affine.rotation(_TURN[self.config["north"]]) @ Affine.scale(m, -m)
                @ Affine.translation(-self.cols / 2, -self.rows / 2))

    def to_tile(self, lon, lat):
        """Longitude and latitude to tile (x, y). Works on numbers and arrays."""
        e, n = _transformer(4326, self._proj).transform(lon, lat)
        col, row = ~self.transform @ (np.asarray(e), np.asarray(n))
        return np.floor(row).astype(int), np.floor(col).astype(int)

    def to_lonlat(self, x, y):
        e, n = self.transform @ (np.asarray(y) + 0.5, np.asarray(x) + 0.5)
        return _transformer(self._proj, 4326).transform(e, n)

    def bounds(self) -> tuple[float, float, float, float]:
        """West, south, east, north in degrees, covering every tile."""
        r, c = np.arange(self.rows), np.arange(self.cols)
        x = np.concatenate([r, r, np.zeros_like(c), np.full_like(c, self.rows - 1)])
        y = np.concatenate([np.zeros_like(r), np.full_like(r, self.cols - 1), c, c])
        lon, lat = self.to_lonlat(x, y)
        return lon.min() - .05, lat.min() - .05, lon.max() + .05, lat.max() + .05
