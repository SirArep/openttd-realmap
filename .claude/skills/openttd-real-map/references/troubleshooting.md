# When something is off

## Messages of `draft` and `build`

| Message | Meaning and what to do |
|---|---|
| `towns: 40/42 placed` | The land is too steep or wet there. Raise `smooth` or `metres_per_level`, or drop the town |
| `apart: Villach` | No road can reach it. Usually terrain too steep: `metres_per_level: 45`, `smooth: 1.0`. Next, too few bridges on a river around it. A town behind an estuary or at the edge, whose real road leaves the map, stays apart: move the centre, `skip:` it, or accept it and say so |
| `river system near ... does not reach the map edge` | Normal where a river ends in the sea, a lake or underground. Otherwise `skip:` it or lower `min_km` |
| `sea: 36% of the map is land below sea level` | It will be under water. Write `sea: {}` into `region.yaml`; see "Sea" in `region-yaml.md` |
| `rivers: X is wide and falls 170 m` | It would lie in a trench, as wide rivers are drawn level. `wide_from: 2`, and `two_wide:` from where the valley gets flat. Harmless for a short river at the edge |
| `rivers: X is a part of Y` | OpenStreetMap lists a section once more. `skip: [X]` |
| `no room for X on its real side of the river` | It was put on the other bank. Look at it. A tiny stream does not matter; a big river does |
| `no such place in the region` | Name in `always:` as GeoNames writes it, or it is off the map. Try it without accents, or in English |
| `no river called X` | OpenStreetMap writes it differently, often in two languages |
| `no bridge found for X` | The town has no spot for a real bridge. One or two on a large map are normal |
| `bridge to nowhere removed` | Good: tidied up |
| `no room for the radio tower X` | Fine, unless it is a famous one. Then give it a `tile:` |
| `plots that could not be levelled` | Industries that may be missing. Move them in `plan.yaml` |
| `no customer in reach` | Raise `longest_haul` or add a customer |
| `settings that mean nothing: known (it belongs under towers:)` | A slip of the pen, or too little space before the line. Nothing would read it |
| `ships: 59659 tiles of water in one piece: Lek; Amsterdam ...` | Ships reach all the rivers and towns named in one line. If a port and the sea are in two lines, something closes the way: a slope without a lock (`dams:`), a beach, or a strait too thin for the data (`sea: channels:`) |
| `ships: X is closed` | A gap in a dike with a beach or land across it. Move its point by a tile or two |
| `flaws in 10 tries` | Lower is better. Only compare builds of the same region |

## The map looks wrong

- **Everything is turned or mirrored:** compare three towns with a real map. x runs south-west and y south-east.
- **Towns on the wrong bank, missing islands or lakes:** `rivers:` (`arms`, `two_wide`), then `realmap/banks.py`.
- **A lake where there is none:** a flood reservoir that is normally dry; the land cover decides.
- **An industry or tower inside the city, or on the wrong side of it:** places near a city follow the drawn city. Run
  `resite`, or set `tile:`.
- **A landmark or tower is missing:** the report names it after "no room for". Give it `high: true` on a mountain, move `at:` a
  little, or set `tile:`. If it is there but hidden, look for trees, tall houses or a town name in front of it ("In a city" in
  `drawing.md`). `look` finds it by its name.
- **Few tiles of a landscape:** its places are wooded, too high for `below:`, or OpenStreetMap does not have it there.
- **Too much forest or a grey-green mountain range:** `surface:`.

## Building fails

- Everything runs in `build/<region>/work-N/`; the log of the game is there. Without a window OpenTTD hides load errors and
  quietly plays its title screen instead. Load the file with `-D 127.0.0.1:<port>` to see the message.
- `the game does not accept realmap-objects.grf` (or the region's own file): rebuild the file, and use nml 0.9 or newer.
- `... .grf is missing: python -m realmap drawings ...`: the region has drawings of its own that are not made yet. Run that command.
- `... has changed too much for this map; build it again`: a number changed in the graphics file. If that was not intended,
  see "Changing a file later" in `drawing.md`.
- Building needs Linux on x86-64 or WSL. Finished maps run everywhere.

## In the game

- **"Missing files" or `realmap-objects...grf` unknown:** a region with drawings of its own needs two files. One is not in the `newgrf` folder, or the game was running when it
  was copied there. OpenTTD looks for add-ons only when it starts, so **restart it**.
- **A new version of the map shows no change:** a saved game keeps its old map. Start a new one from Play Scenario.
- **An older game cannot open the map:** it needs OpenTTD 16.0 or newer.
