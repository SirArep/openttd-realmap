"""Cached downloads. The client name is generic: no personal details are sent."""
from __future__ import annotations

from pathlib import Path

import requests

CACHE = Path(__file__).resolve().parent.parent.parent / "cache"
HEADERS = {"User-Agent": "openttd-realmap/0.1"}


def fetch(url: str, name: str) -> Path | None:
    """Download once into cache/name. None if the server says it does not exist."""
    path = CACHE / name
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, headers=HEADERS, timeout=60, stream=True) as r:
        if r.status_code == 404:
            return None
        r.raise_for_status()
        tmp = path.with_name(path.name + ".part")
        with open(tmp, "wb") as f:
            for block in r.iter_content(1 << 20):
                f.write(block)
    tmp.rename(path)
    return path
