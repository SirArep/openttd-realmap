"""plan.yaml: the editable list of what goes on the map."""
from __future__ import annotations

import yaml

from .region import Region

EDGE = 14  # the game wants 12 tiles between a town and the map edge


def draft_towns(region: Region, found: list[dict]) -> list[dict]:
    """Biggest places first, each keeping its distance from those already chosen.

    Places under `always` ({name: game population}) come on top of that, whatever their size;
    those under `skip` are left out.
    """
    c = region.config["towns"]
    top = max((p["people"] for p in found), default=1) or 1

    found = [p for p in found if p["name"] not in (c.get("skip") or ())]
    always = c.get("always") or {}
    unknown = set(always) - {p["name"] for p in found}
    if unknown:
        raise ValueError(f"no such place in the region: {', '.join(sorted(unknown))}")

    def population(p):
        if p["name"] in always:
            return always[p["name"]]
        return max(100, int(round(c["biggest"] * (p["people"] / top) ** c["exponent"], -1)))

    def room(p):  # tiles a town is likely to spread from its centre
        return population(p) ** 0.5 / 6

    chosen, names = [], set()
    for p in sorted(found, key=lambda p: -p["people"]):
        x, y = map(int, region.to_tile(p["lon"], p["lat"]))
        name = p["name"][:31]
        if not (EDGE <= x < region.rows - EDGE and EDGE <= y < region.cols - EDGE) or name in names:
            continue
        if any(abs(x - t["x"]) + abs(y - t["y"]) < c["spacing"] + room(t) for t in chosen):
            continue
        names.add(name)
        chosen.append({**p, "name": name, "x": x, "y": y})
        if len(chosen) == c["count"]:
            break
    for name in set(always) - names:  # last, so that they push nobody out
        p = max((p for p in found if p["name"] == name), key=lambda p: p["people"])
        chosen.append(dict(p))
    local = c.get("names") or {}
    return [{"name": local.get(t["name"], t["name"]), "lon": t["lon"], "lat": t["lat"], "population": population(t),
             "city": t["people"] >= c["city_from"], "people": t["people"], "country": t["country"],
             "source": t["source"]} for t in chosen]


def path(region: Region):
    return region.dir / "plan.yaml"


def write(region: Region, plan: dict) -> None:
    lines = ["# What goes on the map. Edit freely, then run: python -m realmap build " + region.key]
    for kind, rows in plan.items():
        lines.append(f"{kind}:")
        lines += ["- " + yaml.safe_dump(r, allow_unicode=True, sort_keys=False, width=10**6,
                                        default_flow_style=True).strip() for r in rows]
    path(region).write_text("\n".join(lines) + "\n", encoding="utf-8")


def read(region: Region) -> dict:
    return yaml.safe_load(path(region).read_text(encoding="utf-8"))
