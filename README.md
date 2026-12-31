# openttd-realmap

Makes playable [OpenTTD](https://www.openttd.org) scenarios of real places from open map data: real terrain, rivers and coasts, real towns
under their local names, industries at real and historical sites, bridges where there are real ones.

Each region also gets what people know it by, drawn after the real ones: its **landmarks**, its **radio towers** and its **typical
landscapes**. With an AI agent and the skill in this repository, you only name the area; the agent proposes and draws them, and you decide.

It drives an unmodified OpenTTD 16.0; the finished maps need nothing but the game and one or two small graphics files.

![Budapest: the Danube with its bridges, Margit-sziget, the Parliament and the castle](docs/budapest.webp)

## Download

The finished maps are on the [releases page](https://github.com/SirArep/openttd-realmap/releases/latest), one zip for each. A readme inside
says how to install them.

## Examples

### Hungary

`hungary`, 1024x1024 tiles at 0.5 km: 158 towns, 458 industries, famous buildings, vineyards and steppe. `hungary-512` is the same
area at 1 km per tile.

![The whole map of Hungary](docs/hungary.webp)

### Slovenia

`slovenia`, 512x512 tiles at 0.5 km: 42 towns between the Alps and the Adriatic, 8 landmarks, 15 radio
towers, vineyards, hayracks, olive groves and karst. A smaller example, to start from.

![The whole map of Slovenia](docs/slovenia.webp)

Drawn for this map: Bled, Predjama, Zagreb Cathedral, Miramare; Hochosterwitz and the towers on Sljeme, Dobratsch and Krvavec;
karst, olive groves, hayracks, and Ljubljana Castle:

![Landmarks, radio towers and landscapes of Slovenia](docs/slovenia-drawings.webp)

Ljubljana with its castle, the Sava to the north and hayracks to the south:

![Ljubljana](docs/ljubljana.webp)

Piran on its headland, with St George's Church:

![Piran and the coast](docs/piran.webp)

Triglav and the Julian Alps:

![Triglav and the Julian Alps](docs/triglav.webp)

## Make a map of your own area

With [Claude Code](https://claude.com/claude-code): open it in this folder and say, for example, "make me an OpenTTD map of Bavaria". The skill in
`.claude/skills/openttd-real-map/` tells it how: which choices make a good map, which landmarks,
towers and landscapes to draw, what to check, and how to improve it with you. If you do not want the drawings, say so.

By hand, on Linux or WSL (the finished maps run everywhere):

    ./setup.sh
    .venv/bin/python -m realmap new slovenia --name Slovenia --centre 14.8 46.0 --size 512
    .venv/bin/python -m realmap draft slovenia     # writes regions/slovenia/plan.yaml: check and edit it
    .venv/bin/python -m realmap drawings slovenia  # optional: own landmarks, towers and landscapes
    .venv/bin/python -m realmap build slovenia     # writes build/slovenia/*.scn and preview.png
    .venv/bin/python -m realmap look slovenia Ljubljana Trieste    # screenshots
    .venv/bin/python -m realmap package slovenia   # a zip with maps, graphics files and readme

`region.yaml` holds the settings, explained in `.claude/skills/openttd-real-map/references/region-yaml.md`.

Building a map fetches open data for its area from public servers and keeps it in `cache/`. Please leave the cache in
place, so that nothing is downloaded twice.

## Contributing

Bug reports, wrong places on a map and pull requests are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).

## More

- [How it works](docs/how-it-works.md): how the program decides, how a map is built, tests, packages.
- [All settings of a region](.claude/skills/openttd-real-map/references/region-yaml.md)
- [Drawing landmarks, radio towers and landscapes](.claude/skills/openttd-real-map/references/drawing.md)
- [Troubleshooting](.claude/skills/openttd-real-map/references/troubleshooting.md)

## About

The program, its drawings and its texts were made with an AI assistant (Claude Code), directed and play-tested by a person.
This is an independent project, not part of OpenTTD and not endorsed by it. Please do not send anything from
here to the OpenTTD project: it does not accept work made with an LLM.

## Licenses

| What | License |
|---|---|
| The program and everything not named below | [GPL-2.0](LICENSE), version 2 only, like OpenTTD |
| The drawings: `newgrf/objects*.png` and `newgrf/realmap-objects*.grf` | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| `regions/*/plan.yaml`, `docs/hungary.webp`, `docs/slovenia.webp`, the maps you make, and the pre-release `map-data` (its other sources: see its `LICENSE.txt`) | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/), because they contain OpenStreetMap data |

Copyright (C) 2026 SirArep.

The other pictures in `docs/` show the game with the [OpenGFX](https://github.com/OpenTTD/OpenGFX) graphics (GPL-2.0). `setup.sh` downloads OpenTTD and OpenGFX from
their own site; they are not part of this repository.

### Data

- (c) [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL: rivers, lakes, bridges, industry sites, radio towers, vineyards, olive groves
- [GeoNames](https://www.geonames.org), CC BY 4.0: towns
- Copernicus DEM GLO-90: elevation. Produced using Copernicus WorldDEM-90 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space
  GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved
- (c) ESA WorldCover project 2021, contains modified Copernicus Sentinel data (2021) processed by the ESA WorldCover
  consortium, CC BY 4.0: land cover
- [Wikidata](https://www.wikidata.org), CC0: bridge types
- [Natural Earth](https://www.naturalearthdata.com), public domain: main roads

All of it is changed for the game: simplified, moved and combined.

## No warranty

The program, its drawings, its texts and the maps made with it are provided **as is**, without warranty of any
kind. You use them at your own risk. The authors accept no responsibility for how or where they are used, or
for any damage or loss that comes from using them, as far as the law allows.

This is a summary and adds no terms of its own: see sections 11 and 12 of the [GPL-2.0](LICENSE) and the
disclaimers in [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/legalcode) and
[ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/).
