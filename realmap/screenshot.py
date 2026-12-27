"""Real in-game screenshots, taken without opening a window."""
from __future__ import annotations

import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

from . import savegame as sg
from .engine import BINARY, EngineError, add_on


def take(scenario: Path, work: Path, x: int, y: int, name: str, zoom: int = 0, size="1400x900") -> Path:
    """Screenshot centred on a tile. zoom: 0 is normal size, each step halves it."""
    work = work.resolve()
    (work / "scripts").mkdir(parents=True, exist_ok=True)
    add_on(work)
    (work / "openttd.cfg").write_text(
        '[misc]\ngraphicsset = "OpenGFX"\nlanguage = english.lng\nfullscreen = false\n'
        "[gui]\nautosave_interval = 0\nzoom_min = 2\n[network]\nparticipate_survey = no\n")
    (work / "scripts/game_start.scr").write_text(f"screenshot viewport {name}\n")
    # Aim the camera inside a copy of the save: scrolling from a script takes effect too late.
    save = sg.Savegame.load(scenario)
    w, h = (int(v) << (zoom + 2) for v in size.split("x"))
    level = int(save.tiles()["height"][y, x])
    save.patch("VIEW", 0, "x", (y - x) * 128 - w // 2)
    save.patch("VIEW", 0, "y", (y + x) * 64 - level * 32 - h // 2)
    save.patch("VIEW", 0, "zoom", zoom + 2)
    copy = work / "view.scn"
    save.save(copy)
    out = work / f"screenshot/{name}.png"
    out.unlink(missing_ok=True)
    p = subprocess.Popen([str(BINARY), "-x", "-c", str(work / "openttd.cfg"), "-g", str(copy),
                          "-snull", "-mnull", "-vsdl", "-r", size], cwd=work,
                         env={**os.environ, "SDL_VIDEODRIVER": "dummy"},
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        for _ in range(120):
            time.sleep(0.25)
            if out.exists() and out.stat().st_size and time.time() - out.stat().st_mtime > 0.7:
                return out
            if p.poll() is not None:
                break
        raise EngineError(f"no screenshot: {p.stdout.read()[-1500:] if p.poll() is not None else 'timed out'}")
    finally:
        if p.poll() is None:
            p.kill()  # nothing to save, and it is slow to stop politely
            p.wait(10)


def sheet(scenario: Path, work: Path, spots, zoom: int, out: Path, crop=(790, 560)) -> None:
    """Screenshots of several tiles in one picture, two in a row."""
    def one(k):
        return Image.open(take(scenario, work / str(k), *spots[k], f"look{k}", zoom)).convert("RGB")
    with ThreadPoolExecutor(4) as pool:
        pictures = list(pool.map(one, range(len(spots))))
    (w, h), cols = crop, min(2, len(spots))
    page = Image.new("RGB", (cols * (w + 4), -(-len(spots) // cols) * (h + 4)))
    for k, p in enumerate(pictures):
        x, y = (p.width - w) // 2, (p.height - h) // 2
        page.paste(p.crop((x, y, x + w, y + h)), (k % cols * (w + 4), k // cols * (h + 4)))
    out.parent.mkdir(parents=True, exist_ok=True)
    page.save(out)
