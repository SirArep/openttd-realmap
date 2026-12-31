# How it works

Details for changing the program or a region by hand. All settings of `region.yaml` are listed in
[region-yaml.md](../.claude/skills/openttd-real-map/references/region-yaml.md).

## How it decides

`regions/<name>/sites.yaml` lists hand-picked industrial places, many historical. `draft`
adds sites from OpenStreetMap, farms and forests from land cover, and customers for every
producer within `longest_haul`, up to about `density` industries per 256x256 tiles, then writes it all to `plan.yaml` for review. Industries
are protected from closing, as the game removes works that nobody serves for five years.

Rivers and lakes come from OpenStreetMap. `rivers:` in region.yaml sets the shortest river
kept, extra ones by name, and side arms to keep apart so that islands show. Marsh becomes rough
ground with pools. Big towns on a wide river are founded as two halves and merged in the save.

`sea:` is for land below sea level (`realmap/sea.py`): the land cover and not the height says what is sea, so polders stay dry one level
above it. It also draws dikes and digs channels that are too thin for the data.

`areas:` under `industries:` sets the least and most of each type in a part of the map: the Great
Plain is mostly farms, and Tatabánya and Dorog do not get every spare coal mine.
`extra:` there adds industries on top of the mix, so nothing else has to make room.
`roads:` makes a second scenario, `<region>-roads.scn`: the same map with main roads between the
towns. They follow real main roads (Natural Earth) where that is not much longer, share one road where
routes run together, keep straight so that railways can cross, and belong to nobody, so players can
remove them. New bridges go only near real ones. Higher `detour` numbers mean fewer roads.
Motorway routes come first and stay within 12 tiles of the real road, in long straight steps.
Where roads end up side by side or go two ways round a field, the spare one is removed again; a
motorway only if the other road runs close to it.
`python -m realmap finish <region>` lays only the landscape and the roads again, on the maps built last.
`two_wide:` under `rivers:` makes a river two tiles wide from a place down to its mouth. Flood
reservoirs that satellites see dry are not drawn as lakes.
`towers:` places real radio and television towers (OpenStreetMap). The game has one design; six more
come from `newgrf/realmap-objects.grf`, which players put into the `newgrf` folder next to their
`scenario` folder. Without it they see the game's own mast instead. To change them, edit
`newgrf/draw.py` and run, in `newgrf/`: `../.venv/bin/python draw.py` and
`../.venv/bin/nmlc -c --grf realmap-objects.grf objects.nml`.
A region can have a file of its own beside it (`drawings:` in region.yaml): its list and drawings are in `newgrf/regions/`, and
`python -m realmap drawings <region>` makes `newgrf/realmap-objects-<region>.grf` (`realmap/drawings.py`). Each file has its own ID, so
regions never get in each other's way. Players need both files. How to draw: `.claude/skills/openttd-real-map/references/drawing.md`.
Landmarks of the shared file are in `newgrf/landmarks.py`, vineyards, reeds and steppe in `newgrf/landscape.py`. `draw.py` also writes
the items into `objects.nml`. Most things are small 3D shapes (`newgrf/solid.py`), projected the way the game looks at its world.
The game knows the file by everything except its pictures: as long as only those change, finished maps
and saved games keep working. Any other change to `objects.nml` needs new maps, and a higher `version`.
`landmarks:` names famous buildings and where they are; they are set down before the towns grow (`realmap/landmarks.py`).
A tower marked `high: true` stands on its mountain top, where one tile is levelled for it.
`landscape:` lays vineyards (OpenStreetMap), reeds (marsh in the land cover), dry steppe and pastures on what is empty at the
end, after the main roads (`realmap/landscape.py`). Landscapes of the region's own (`own:`) come after these: at real areas from OpenStreetMap, in patches,
or scattered. Anything can be built over them. `<map>-bare.scn` is the map without them.
`dams:` lets a big river rise by one level at a real dam, with one lock (`realmap/dams.py`). Ships cannot climb a river
anywhere else, so without a dam broad rivers stay level from end to end.
`build` makes four maps, for two switches: with main roads (`-roads`) or not, and with ground reserved for
railways (`-rail`) or not. `--only open` or `--only rail` builds half of them; both can run side by side.
`stations:` keeps ground free for the player's stations in big cities (Budapest, Wien, Kraków): a yard, room
for switches and a way out, covered with "railway land" from the same file. Towns cannot build on
it, players clear it for nothing. The yard is level; the way out follows the land, one level a tile at most and never
two slopes in a row. `tunnel:` leaves room for the player's tunnel under a hill. `crossings:` does the same for strips to the banks of a river, where
players can build railway bridges. All its numbers count from the town's centre.
Cities are drawn moved and at another size than they have, so real towers and industries near one are
placed as seen from it (`realmap/nearby.py`): same direction, inside or outside of it, same bank.
`python -m realmap resite <region>` does this for the industries in an existing plan.yaml; those
marked `why: placed by hand` stay. `terrain_by_hand:` raises small hills, with a pointed or a long top.
`names:` under `towns:` replaces GeoNames spellings, so that places abroad have their local names.
`always:` under `towns:` in region.yaml names small places that must be on the map.
`riverfronts:` holds hand-designed rivers through a city, so far for Budapest: an even Danube
with its seven bridges, Margit-sziget and the Alagút, a road tunnel on from the Lánchíd (`realmap/riverfront.py`).
Towns stay on their real side of each river (`realmap/banks.py`), and big ones spread over both
banks like the real built-up land. Bridges look like the real ones where Wikidata, OpenStreetMap
or `bridges:` in region.yaml knows the type; the rest are plain concrete. Bridges are built only where
OpenStreetMap has a road bridge today, up to one per 2500 people in a town; the script removes
any others that towns add while the map is built. Narrow rivers are crossed straight, and a bridge that
ends in a field gets a few houses there, or goes. In play, towns may still build their own.

North is at the top in the game. OpenTTD draws every map as a diamond, so the
covered area is a square standing on its corner. `north: upper right` in
region.yaml covers an upright rectangle instead.

Towns grow at random, so `build` makes ten maps at once and keeps the one with the fewest flaws
(missing bridges, small towns, Buda bigger than Pest). Every build is different, so keep a copy of a
map you like.

## How a map is built (`realmap/engine.py`)

1. OpenTTD loads a heightmap headlessly in the scenario editor and saves it.
2. Python writes the rivers and a first town into that save. (Scripts cannot
   build rivers, and OpenTTD refuses to play a scenario without a town.)
3. OpenTTD loads it again; the GameScript in `gamescript/` places and grows the
   towns and builds the industries.
4. Python adds forests, then removes the builder script.

Settings that nothing reads stop every command with a message; a new one goes into `SETTINGS` in `realmap/region.py` too. `realmap/ships.py`
finds which waters of the finished map are joined for ships.

## Packages

`python -m realmap package <region>` makes the zip for friends. `python -m realmap package hungary --library` puts one zip file per package into `build/publish/`, with `LISTING.txt`: what
to enter for each in OpenTTD's online content library. The texts are in `publish/`. It uploads nothing.
Graphics file and maps belong together: a map asks for exactly the file it was built with.

## Releases

    git tag v1.0 && git push origin v1.0

A pushed tag that starts with `v` makes GitHub build every region that has a `plan.yaml` and put one zip for each, like
`slovenia-v1.0.zip`, on the release page (`.github/workflows/release.yml`). It publishes only if all regions were built; if one
failed, choose **Re-run failed jobs**. **Actions > Release > Run workflow** builds the zips without a release, to try them first.

Towns grow at random, so these are not the maps in your `build/`. The report of each build is on the page of the run.

The map data comes from the pre-release `map-data`, so do not delete it. What is missing there, as for a new region, is downloaded
from the public servers and added to it.

## Test

    .venv/bin/python -m pytest

Good to know when debugging: with the null video driver, OpenTTD hides load
errors and silently runs its title-screen game instead. Load the file with
`-D 127.0.0.1:<port>` to see the message.
