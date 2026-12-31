"""Rivers and lakes from OpenStreetMap."""
from __future__ import annotations

import hashlib
import json

import numpy as np
import requests
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import Affine
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import dijkstra
from shapely.geometry import LineString, MultiLineString, Point
from shapely.ops import linemerge, polygonize, unary_union

from ..region import Region
from .download import CACHE, HEADERS

ATTRIBUTION = "Rivers and lakes: (c) OpenStreetMap contributors, ODbL (openstreetmap.org/copyright)."
URL = "https://overpass-api.de/api/interpreter"
# Canals are left out: most are drainage ditches. So are flood basins, which are normally dry.
RIVERS = 'relation["waterway"="river"]["name"](if:length()>50000);'
LAKES = ('(relation["natural"="water"]["water"!~"river|canal|stream|oxbow|basin"]["name"](if:length()>{m});'
         'way["natural"="water"]["water"!~"river|canal|stream|oxbow|basin"]["name"](if:length()>{m}););')
FINE = 4  # samples per tile side for lake outlines


def _query(region: Region, what: str, body: str) -> list[dict]:
    """Overpass elements, reduced to what is needed and kept in the cache."""
    w, s, e, n = (f"{v:.2f}" for v in region.bounds())
    box = f"{s},{w},{n},{e}"
    tag = hashlib.sha1((box + body).encode()).hexdigest()[:10]
    path = CACHE / f"osm/{region.key}-{what}-{tag}.json"
    if not path.exists():
        r = requests.post(URL, data={"data": f"[out:json][timeout:100][bbox:{box}];{body}out body geom({box});"},
                          headers=HEADERS, timeout=115)
        r.raise_for_status()
        got = r.json()
        if "remark" in got:  # Overpass reports running out of time this way
            raise RuntimeError(f"OpenStreetMap query failed: {got['remark']}")
        out = []
        for x in got["elements"]:
            lines = [[m.get("role", ""), _runs(m.get("geometry"))] for m in x.get("members", [{**x, "role": ""}])
                     if m.get("type") == "way"]
            out.append({"id": f"osm:{x['type']}/{x['id']}", "name": x["tags"].get("name", ""), "lines": lines, **({"tags": x["tags"]} if "bridge" in x["tags"] else {})})
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(out), encoding="utf-8")
    return json.loads(path.read_text(encoding="utf-8"))


def _runs(geometry) -> list[list]:
    """Unbroken pieces; points outside the requested box come as null."""
    out = [[]]
    for p in geometry or ():
        if p:
            out[-1].append([p["lon"], p["lat"]])
        elif out[-1]:
            out.append([])
    return [r for r in out if len(r) > 1]


def _to_tiles(region: Region):
    project = Transformer.from_crs(4326, region.crs, always_xy=True).transform
    back = ~region.transform

    def convert(run):
        a = np.asarray(run)
        e, n = project(a[:, 0], a[:, 1])
        return np.column_stack((back.a * e + back.b * n + back.c, back.d * e + back.e * n + back.f))
    return convert


def rivers(region: Region) -> list[dict]:
    """Rivers with their lines in tiles (col, row): name, source, km, geometry, arms.

    Arms are side branches that split off far enough to leave an island on the map.
    Besides rivers of at least min_km, "also" and "arms" in region.yaml name shorter ones.
    """
    c = region.config["rivers"]
    named = [*c.get("also", ()), *c.get("arms", ())]
    convert, out = _to_tiles(region), []
    frame = LineString([(0, 0), (region.cols, region.rows)]).envelope
    for x in _query(region, "rivers", RIVERS):
        main = [LineString(convert(run)) for role, runs in x["lines"] if role in ("", "main_stream") for run in runs]
        side = [LineString(convert(run)) for role, runs in x["lines"] if role == "side_stream" for run in runs]
        if not main or x["name"] in c.get("skip", ()):
            continue
        course = _course(main, 4 / region.km)
        km = course.length * region.config["km_per_tile"]
        line = course.intersection(frame).simplify(0.2)
        if line.is_empty or km < c["min_km"]:
            continue
        arms = []
        for g in getattr(_merge(side), "geoms", [_merge(side)]) if side else ():
            g = g.intersection(frame).simplify(0.2)
            if g.length >= 40 and max(line.distance(p) for p in _points(g)) >= 3:
                arms.append(g)
        out.append({"name": x["name"], "source": x["id"], "km": km, "geometry": line, "arms": arms})
    if named:
        body = "(" + "".join(f'way["waterway"~"river|canal"]["name"="{n}"];' for n in named) + ");"
        parts = {}
        for x in _query(region, "named", body):
            parts.setdefault(x["name"], []).extend(LineString(convert(run)) for _, runs in x["lines"] for run in runs)
        for n in named:
            if n not in parts:
                raise ValueError(f"no river called {n} in OpenStreetMap here")
            line = _course(parts[n], 4 / region.km).intersection(frame).simplify(0.2)
            out.append({"name": n, "source": "osm", "km": line.length * region.config["km_per_tile"],
                        "geometry": line, "arms": [], "arm": n in c.get("arms", ())})
    # An arm that is also a river of its own needs no second copy.
    for r in out:
        r["arms"] = [a for a in r["arms"] if not any(
            o is not r and np.mean([o["geometry"].distance(p) for p in _points(a)]) < 1.5 for o in out)]
    return _parents_first(sorted(out, key=lambda r: -r["km"]))


def lines(region: Region, wanted: dict) -> dict[str, LineString]:
    """The course of anything in tiles (col, row): along its own points [[lon, lat], ...], or by its name in OpenStreetMap,
    such as the road on a dike, if it has none."""
    convert, parts = _to_tiles(region), {}
    given = {n: LineString(convert(along)) for n, along in wanted.items() if along}
    names = set(wanted) - set(given)
    for x in _query(region, "lines", "(" + "".join(f'way["name"="{n}"];' for n in sorted(names)) + ");") if names else ():
        parts.setdefault(x["name"], []).extend(LineString(convert(run)) for _, runs in x["lines"] for run in runs)
    if missing := names - set(parts):
        raise ValueError(f"nothing called {', '.join(sorted(missing))} in OpenStreetMap here")
    return given | {n: _course(p, 4 / region.km) for n, p in parts.items()}


def _parents_first(found: list[dict]) -> list[dict]:
    """Every river after the ones it starts from or flows into, so it can be joined to them."""
    ends = [[Point(c) for g in getattr(r["geometry"], "geoms", [r["geometry"]]) for c in (g.coords[0], g.coords[-1])]
            for r in found]
    order, seen = [], set()

    def visit(i):
        if i in seen:
            return
        seen.add(i)
        for j, o in enumerate(found):
            if j not in seen and any(o["geometry"].distance(p) < 3 for p in ends[i]):
                visit(j)
        order.append(found[i])

    for i in range(len(found)):
        visit(i)
    return order


def _course(lines, gap=8) -> LineString:
    """One line from end to end, from pieces that may split around islands or have gaps."""
    joined = unary_union(lines)  # split where lines meet
    pieces = [g for g in getattr(joined, "geoms", [joined]) if g.length > 0]
    ids, edges = {}, {}
    for g in pieces:
        a, b = (ids.setdefault((round(x, 2), round(y, 2)), len(ids)) for x, y in (g.coords[0], g.coords[-1]))
        if a != b and g.length < edges.get((a, b), (np.inf,))[0]:
            edges[a, b] = g.length, list(g.coords)
            edges[b, a] = g.length, list(g.coords)[::-1]
    if not edges:
        return max(pieces, key=lambda g: g.length)
    at = np.array(list(ids))
    loose = np.flatnonzero(np.bincount([a for a, _ in edges], minlength=len(at)) == 1)
    near = np.hypot(*(at[loose][:, None] - at[loose]).transpose(2, 0, 1)) < gap
    for a, b in ((int(loose[i]), int(loose[j])) for i, j in np.argwhere(near)):
        if a != b and (a, b) not in edges:  # a gap
            edges[a, b] = 5 * float(np.hypot(*(at[a] - at[b]))) + 1e-3, [tuple(at[a]), tuple(at[b])]
    keys = np.array(list(edges))
    graph = coo_matrix(([v[0] for v in edges.values()], keys.T), (len(at),) * 2).tocsr()

    def far(i):
        d, prev = dijkstra(graph, indices=i, return_predecessors=True)
        return int(np.where(np.isfinite(d), d, -1).argmax()), prev
    start, _ = far(int(keys[max(range(len(keys)), key=lambda k: len(edges[tuple(keys[k])][1]))][0]))
    k, prev = far(start)
    path = [k]
    while path[-1] != start:
        path.append(int(prev[path[-1]]))
    return LineString([c for a, b in zip(path[::-1], path[-2::-1]) for c in edges[a, b][1]])


def _merge(lines):
    flat = [g for x in lines for g in getattr(x, "geoms", [x])]
    return linemerge(MultiLineString(flat)) if len(flat) > 1 else flat[0]


def _points(g):
    return [g.interpolate(d) for d in np.arange(0, g.length, 2)]


def lakes(region: Region, wet: np.ndarray) -> np.ndarray:
    """Share of each tile (0-1) inside a named lake or reservoir, [row, col].

    wet: share of open water and marsh seen from space. Flood reservoirs, which are mapped as
    lakes but normally dry, show none and are left out.
    """
    convert, shapes = _to_tiles(region), []
    smallest = 14000 * region.config["km_per_tile"]  # outline in metres
    for x in _query(region, "lakes", LAKES.format(m=round(smallest))):
        rings = {role: [LineString(convert(run)) for r, runs in x["lines"] if (r == "inner") == (role == "inner")
                        for run in runs] for role in ("outer", "inner")}
        outer, inner = (unary_union(list(polygonize(unary_union(v)))) if v else None for v in rings.values())
        if outer is not None and not outer.is_empty:
            shape = outer.difference(inner) if inner is not None else outer
            inside = rasterize([shape], wet.shape).astype(bool) if not shape.is_empty else np.zeros(wet.shape, bool)
            if inside.any() and wet[inside].mean() < 0.05:
                continue
            shapes.append(shape)
    fine = rasterize(shapes, (region.rows * FINE, region.cols * FINE), transform=Affine.scale(1 / FINE), dtype="uint8")
    return fine.reshape(region.rows, FINE, region.cols, FINE).mean((1, 3)).astype(np.float32)
