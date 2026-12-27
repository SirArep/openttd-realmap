---
name: openttd-real-map
description: >-
  Makes playable OpenTTD scenarios of real places from open map data: true terrain, rivers and coasts, real towns under
  their local names, industries at real sites, real bridges, main roads, landmarks and landscapes. Use this whenever
  someone wants an OpenTTD (Transport Tycoon) map of a real country, region, island or city area, says things like
  "make me a map of Bavaria" or "can I play OpenTTD in my home county", or wants to change, extend, check, install,
  package or share a map made this way, add a landmark drawing or a NewGRF object to it, or asks why a town, river,
  bridge or industry on it is in the wrong place. Also use it for questions about regions/*/region.yaml or plan.yaml.
---

# OpenTTD maps of real places

The program in this repository (`realmap/`, run from the repository root) turns open map data into an OpenTTD scenario.
It drives an unmodified OpenTTD 16.0 without a window. Your part is what a program cannot do: knowing the area, choosing
what makes it recognisable, looking at the result with a player's eye, and fixing what is off.

If the current folder is not that repository (no `realmap/` and `setup.sh`), ask where it is before anything else.

## The way of working

Get a rough map in front of the person quickly, then improve it in rounds. People know much better what they want once
they see their home town on the wrong side of the river. A first map takes minutes, so do not open with a long
questionnaire.

### 1. Agree on the area

You need the area and little else. Propose the rest and say what you chose:

| | Default | Why |
|---|---|---|
| Size | 1024x1024 at 0.5 km per tile (about 720 km corner to corner) | Room for 150 towns with railways between them. At 1 km per tile, towns crowd each other and favourite small places are missing |
| Smaller area | 512x512 at 0.5 km | A small country; builds in a fifth of the time. Good for a first try |
| North | at the top | The map is then a square standing on its corner, which reads like a printed map |
| Climate, start | temperate, 1950 | Only temperate industries are set up in `config/industries.yaml` |

Ask which places matter to them personally. A village of 2,000 people where someone grew up is worth more on the map
than a town of 40,000 they never heard of, and `towns: always:` puts it there.

### 2. Set up and draft

```bash
./setup.sh                                   # once: Python packages, OpenTTD 16.0, OpenGFX; stays in this folder
.venv/bin/python -m realmap new slovenia --name Slovenia --centre 14.8 46.0 --size 512 --km 0.5
.venv/bin/python -m realmap draft slovenia   # writes regions/slovenia/plan.yaml: towns and industries
```

The first draft of an area downloads its data (minutes); after that everything is cached. If a download fails, wait a
little and try again: OpenStreetMap's server limits how much one asks of it.

### 3. Review the draft as someone who knows the area

This is where a generated map becomes a good one. Read `plan.yaml` and use what you know about the region:

- **Towns.** Is anything important missing, or present that should not be? GeoNames has mistakes: a village with the
  people of a whole municipality, or suburbs as towns. Fix them with `always:`, `skip:` and `names:` in `region.yaml`.
- **Names** as written where the town is (Wien, Košice, Timișoara), unless the person wants otherwise. GeoNames has some
  in English or without accents.
- **Industries.** Write `sites.yaml`: 20 to 60 real places from general knowledge, historical ones included. Mines and
  steelworks that closed long ago make a 1950 map come alive. OpenStreetMap alone gives an odd selection.
- **Character of each part.** A plain that is all farms should be mostly farms, and a small coalfield should not get
  every spare mine. `industries: areas:` does this.
- **Mountains.** The snow, rock and terrain numbers must fit the area; see "Tuning" below.
- **Rivers.** Which one is the big one? Which should be wider? Read what the draft prints about rivers.

Then draft again with `--force`. It replaces `plan.yaml`, so put lasting changes into `region.yaml` and `sites.yaml`,
and edit `plan.yaml` by hand only at the end. Mark industries placed by hand with `why: placed by hand`.

### 4. Build and read the report

```bash
.venv/bin/python -m realmap build slovenia   # ten tries, keeps the best: build/slovenia/slovenia*.scn
```

A large map takes one to two minutes. Up to four maps come out: with main roads or not, and, if `stations:` are set,
with ground reserved for railways or not. Every line that is not a success needs a decision. `references/troubleshooting.md`
says what each one means; the ones to insist on are all towns placed, all industries placed, and **all towns on the main
network**.

Towns grow at random, so every build is a different map. Keep a copy of a map somebody liked (`build/saved/`) before
building again. `realmap finish slovenia` lays only roads and landscape anew and leaves the towns alone; prefer it when
nothing else changed.

Build only the area that was asked for. Trying other areas or variants on the side costs time and downloads, and leaves the
person wondering what they are for.

### 5. Look at it

Numbers do not show an ugly map. Always look before you call it done:

```bash
.venv/bin/python -m realmap look slovenia Trieste Ljubljana "13.84;46.38" --map=-roads --zoom 1
```

Read `build/slovenia/preview.png` first: is the area recognisable at a glance? Then real screenshots of the biggest
cities, the coast, the highest mountains, the widest river, and every place the person cares about. Check:

- Towns on their real side of the river; islands visible; lakes whole.
- Bridges only where there are real ones. A bridge to nowhere looks like a mistake, because it is one.
- No parallel roads side by side, no zigzags.
- Mountains that stand out from forest, and plains that are open.
- Towers and landmarks where they belong **seen from their city**, not by raw coordinates: cities are drawn moved and at
  another size than in reality, so a tower on the hill west of the city must be west of the drawn city.

Tell the person what you found, including what is still wrong.

### 6. Improve in rounds

Take their remarks one round at a time, and commit each working state. When they report something odd ("why is
Székesfehérvár left of Győr?"), look for the cause in the method and not only at that one spot: the same fault is usually
in twenty other places.

Once the basics are right, offer, and do not push, the things that give a map character. Each has its reference:

- **Vineyards, reeds, steppe, mountain pastures** (`landscape:`): cheap and pretty, one setting. Cover the whole map,
  not only the country it is named after.
- **Radio towers** (`towers:`): come by themselves; name the famous ones.
- **Landmarks** (`landmarks:`): own drawings, see `references/drawing.md`. A handful over the whole area. Too many
  cheapen each other.
- **A designed riverfront** for the one city everybody knows, and **ground for stations**: `references/cities.md`.
- **Locks** (`dams:`), so that ships can sail a big river. A minor detail: one or two.

### 7. Hand it over

`realmap package slovenia` makes one zip with the maps, the graphics file, a readme and the licenses. To install or
publish, read `references/sharing.md` first: a running game reads the graphics file, so replacing it then can crash it,
and nothing is ever published without a clear yes.

## What makes such a map good

These were settled in long rounds of playing and correcting. They are defaults to start from; the person in front of you
decides.

- **Playable first, real second.** Real where it is seen, bent where it hurts play. Say where you bent it.
- **Leave the player something to do.** They came to build. Reserve ground for stations instead of building them; no
  prebuilt tracks. Main roads go into a second version of the map, so that nobody has to have them.
- **Open land.** Trees do not spread (`extra_tree_placement: 0`), or in twenty years the plains are a forest. Marsh and
  steppe look different from meadow.
- **Slow, steady towns.** Slow growth, and industries that never close.
- **Recognisable shapes.** People find their way by rivers, lakes, islands and peaks. Get these right before details.
- **Dense enough industry.** 25 per 256x256 tiles, every producer with a customer in reach.
- **No clutter.** What cannot be removed must earn its place. What is only decoration must be something the player can
  build straight over.
- **The whole map deserves care**, not only the country in its name.

## Tuning

`references/region-yaml.md` explains every setting. The ones that most often need another value:

- `terrain: metres_per_level`. 30 makes low hills worth seeing. In high mountains it makes walls that no road or railway
  can climb: use 45 or so, with `smooth: 1.0`. Towns that "stay apart" in the report are the sign.
- `surface:` The tree line and the snow line differ: about 1,350 m for first snow suits the Tatras, 1,700 m the
  south-eastern Alps, less further north. Bare green mountains or a white country both mean these are wrong.
- `rivers: min_km`. Too low gives a tangle of blue lines, too high leaves towns without their river.
- `towns: count` and `spacing`, if names overlap or the map feels empty.

Change one group of numbers at a time and build again; it is quick.

## Good habits

- Work from the repository root. Read `docs/how-it-works.md` before changing code. Run
  `.venv/bin/python -m pytest -q` after changing code, and rebuild an existing region to see that it did not change.
- Commit working states with a message that says what changed for the player. Do not push or publish unasked.
- The data comes from volunteers and public servers: keep the cache, use the generic client name in
  `realmap/sources/download.py`, never put anything personal into a request.
- The OpenTTD project does not accept work made with an LLM. This program lives beside the game and changes nothing in
  it; do not offer its code or graphics to that project.

## References

- `references/region-yaml.md`: every setting of a region, with examples. Read it when editing `region.yaml`.
- `references/cities.md`: designed riverfronts, ground for stations, bridges, hills by hand. For the big cities.
- `references/drawing.md`: how to draw a landmark that fits the game's graphics, and how the graphics file works.
- `references/troubleshooting.md`: messages of draft and build, and problems in the game.
- `references/sharing.md`: installing, the zip, licenses, the online library.
- `regions/hungary/` is a full example with everything in it, `regions/slovenia/` a small one with the sea and high mountains.
