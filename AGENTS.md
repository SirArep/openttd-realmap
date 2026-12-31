# Guidance for AI agents

Makes playable OpenTTD scenarios of real places from open map data.

## Layout

| Path | What |
|---|---|
| `realmap/` | the program, run as `python -m realmap` |
| `gamescript/` | builds towns and industries inside OpenTTD |
| `newgrf/` | the drawings and the graphics file made from them |
| `regions/<name>/` | one map's settings (`region.yaml`), plan and hand-picked sites |
| `config/` | industries and the template for a new region |
| `tests/` | pytest; `test_engine.py` runs the real game |
| `docs/how-it-works.md` | how the program decides and how a map is built |

To make or change a map, follow `.claude/skills/openttd-real-map/SKILL.md`.

## Setup and test

    ./setup.sh                    # Linux x86-64 or WSL
    .venv/bin/python -m pytest

Run the tests before saying that a change works.

## Rules

- Keep `cache/`. It holds downloads from public servers that should not be asked twice.
- Do not commit `build/`, `cache/`, `vendor/` or `.venv/`.
- After a change to the drawings, rebuild and commit the graphics file (`docs/how-it-works.md`).
- Do not upload or publish packages or maps. `package` only writes files. Only `.github/workflows/release.yml` publishes, when the
  maintainer pushes a version tag: do not push one unasked.
- Do not send anything from here to the OpenTTD project: it does not accept work made with an LLM.
- Contributions and licenses: `CONTRIBUTING.md`.
