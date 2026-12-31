# Settings of a region

`regions/<key>/region.yaml`. `realmap new` writes one with sensible numbers. A region may say `based_on: hungary` and list
only what differs. Set a group to `null` there to switch it off.

Coordinates are always `[longitude, latitude]`, east and north positive. Tiles are `[x, y]` where **x runs to the lower
left (south-west) and y to the lower right (south-east)** on a map with north at the top.

Contents: [Map](#map), [Terrain](#terrain), [Sea](#sea), [Surface](#surface), [Rivers](#rivers), [Dams](#dams), [Bridges](#bridges),
[Towns](#towns), [Industries](#industries), [Landscape](#landscape), [Landmarks and towers](#landmarks-and-towers),
[Roads](#roads), [Game settings](#game-settings), [Other files](#other-files)

## Map

- `centre`, `size` (a power of two from 64 to 4096, both sides alike is best), `km_per_tile`.
- `north: top` covers a square standing on its corner, so the corners of the longitude and latitude box are not on the
  map. `north: upper right` covers an upright rectangle, but the map then looks turned by 45 degrees.
- `seed`: another one gives another map. `start_year`, `climate`.

## Terrain

- `metres_per_level`: height of one step. 30 for hills and plains, 45 for high mountains at 0.5 km per tile. With larger
  tiles use more (about 45 for 1 km), to keep slopes alike.
- `smooth`: blurs the terrain by so many tiles. 0.6 keeps shapes, 1.0 gives more building land.
- `max_level`: up to 255 in the game. 90 levels of 30 m are 2,700 m, which is plenty; with fewer metres per level, or high Alps on
  the map, raise it, or the peaks are cut off flat.
- `terrain_by_hand: {Name: [x, y, level]}` raises a small hill that is too narrow for the data, such as the one with the
  castle or the transmitter. `[x, y, level, x2, y2]` gives it a long top. Check it against the real height first: level 1
  is the lowest land of the map, and each level is `metres_per_level` higher.

- `lowest`: metres of level 1; everything below is level 1 too. Without it, the lowest land decides. In flat country the data sees
  woods and houses as hills: a `lowest` of 0 and `smooth: 1.5` keep the plains level.

Sea is where the elevation data says 0 or less. The sea and islands need no setting, unless land lies below sea level.

## Sea

For land below sea level, as in the Netherlands. `draft` says so if a region needs it. With `sea: {}`, the land cover decides what is
water, and only open water that is joined to the sea becomes sea. All land lies at least one level higher, and the game never floods it.
`regions/netherlands/` has all of this:

- `dikes: {Markerwaarddijk: 2}`: a strip of land through the water, so many tiles wide, too thin for the data. The name is that of its
  road in OpenStreetMap; or give points: `{wide: 2, along: [[lon, lat], ...]}`.
- `gaps: {Houtribsluizen: [lon, lat]}`: where ships pass a dike. Main roads get a bridge there. The water must be
  open on both sides, as a beach across it closes the way; the build report says so (`ships: ... is closed`). Then move the point by a tile or two.
- `channels: {Noordzeekanaal: 3}`: dug at sea level, so that ships get in without locks. Given like the dikes. Also for narrow straits.
- `bridges: {Hollandse Brug: [lon, lat]}`: where main roads may cross the sea, up to 7 tiles of water. Elsewhere they only cross rivers.

Canals are not among the rivers by themselves: name them under `rivers: also:`. A wide one that meets the sea lies at sea level from end to end.

## Surface

- `trees_from`: share of a tile that must be forest. Higher means more open land.
- `rough_from`, `outcrops_from`, `rocks_from`, `rocks_full`, `snow_from`, `snow_full`: metres above the sea. Set
  `rocks_from` near the real tree line and `snow_full` where peaks are white for much of the year. Snow is what makes
  mountains stand out; rocks alone look green from afar.

## Rivers

From OpenStreetMap, which knows rivers by their local name (`Tisza`, `Сава-Sava`). A name that does not exist gives an
error.

- `min_km`: shorter rivers are left out. 90 for a large map, 60 for 512 tiles. Rivers under 50 km and canals are never found by
  themselves: name them under `also:`, or under `arms:` if they run close beside a bigger one.
- `wide_from`: share of open water along a river from which it is drawn three tiles wide. **A wide river lies level from end to
  end**, at the height of its lowest place, and pulls lakes on its way down with it. Right for the Danube in Hungary, wrong for the Rhine
  between Lake Constance and Mannheim, which would run in a trench. `draft` and `build` say so (`... is wide and falls ...`). Then
  set `wide_from: 2`, so that no river gets wide by itself, and widen the lower part with `two_wide:`.
- `two_wide: {Tisza: [21.41, 48.12]}`: two tiles wide from there to its mouth. For the second river of the country,
  or for the lower part of one that falls far: `{Rhein: [7.80, 48.52]}`, from above Strasbourg on. That part is drawn level, too, so start where the
  valley gets flat; one of the `dams:` gives one level more. Narrow parts slope as they should.
- `also: [Name]`: shorter ones wanted anyway. `skip: [Name]`: those that end in nothing,
  and parts of a river that OpenStreetMap lists once more under a name of their own (`Oberrhein` beside `Rhein`); `draft` names them.
- `arms: [Name]`: a side arm kept apart, so that the island between shows.

A map with too many rivers is tiresome to build on. If in doubt leave the small ones out.

## Dams

`dams: {Bős: {river: Danube, at: [17.54, 47.88]}}`, listed from the mouth upwards. A river may only drop where a lock
stands, because ships cannot climb. Without a dam a broad river lies level from end to end, which is fine for ships. Two
on a large map are enough.

## Bridges

Bridges stand only where OpenStreetMap has a road bridge today, and look like the real one if Wikidata or this list knows
its type: `bridges: {Margit híd: arch}`. Words: `beam`, `arch`, `suspension`, `cable-stayed`, `chain`, `cantilever`,
`truss`, `wooden`. Name the famous ones; the rest are plain concrete.

## Towns

- `count`, `spacing` (tiles), `biggest` (people in the game's largest city), `exponent` (0.6; lower makes small towns
  closer in size to big ones), `city_from` (real people; cities grow twice as fast).
- `always: {Village: 250}`: on the map whatever its size, with this many people in the game.
- `biggest` is for the largest city around, even if it is under `skip:`. Without that city, raise the number until the next ones fit.
- `skip: [Name]`: leave out. `names: {Vienna: Wien}`: rename; other settings use the new name.

For the largest city, 12,000 on 1024 tiles and 7,000 on 512 look right. Much more and it swallows its surroundings.

## Industries

- `density`: per 256x256 tiles. The game's own levels are 10, 25, 55, 80. 25 plays well with real sites.
- `longest_haul`: tiles within which every producer must find a customer.
- `mix`: share of each type. Change it to fit the land: more oil in Romania, more coal in Silesia.
- `areas`: for parts with a character of their own.
  `Great Plain: {box: [west, south, east, north], below: 145, least: {farm: 50}, most: {coal_mine: 3}, extra: {farm: 35}}`.
  `below` limits it to land under so many metres; `extra` comes on top of the mix, so that nothing else makes room.

## Landscape

Objects laid on empty land after everything else. The player can build straight over all of them.

- `vineyards: {Tokaj: [21.35, 48.22, 18]}`: longitude, latitude, km around it. The vineyards themselves are real ones from
  OpenStreetMap; the name only says where to look. `vineyard_tiles: [least, most]` for each place, `vineyard_from`: share
  of a tile.
- `reeds_from`: share of marsh in the land cover from which reeds grow. Needs no places.
- `puszta: {Hortobágy: [...]}`: dry grassland with sweep wells and grey cattle. A Hungarian picture; use it for steppe.
- `pastures: {Podhale: [...]}`: flocks of sheep, hay stacks and huts on open grass. For mountains and hills.

### Landscapes of the region's own

`own:` lays what `newgrf/regions/<key>.py` draws (see `drawing.md`). A new landscape needs a drawing and these settings, no code:

```yaml
landscape:
  own:
    hayracks:                       # any name; the build report and the readme show it
      designs: [toplar, kozolec, kozolec]  # one is picked at random; twice = twice as often. Shared ones too: sheep, hay, hut, vines_x...
      grow: scattered
      apart: 6                      # tiles between two of them
      land: [grass, crop]           # land cover they stand on: grass, crop, bare, marsh, tree, built
      below: 800                    # metres; above: works too
      places: {Bohinj: [13.95, 46.30, 12]}  # longitude, latitude, km around it
    olive groves:
      designs: [olives]
      grow: real
      tags: [{landuse: orchard, trees: olive_trees}, {landuse: orchard, crop: olive}]  # OpenStreetMap; one set of tags or several
      tiles: [0, 90]                # at least and at most for each place, the densest first
      places: {Istria: [13.65, 45.32, 14]}
    karst:
      designs: [karst_rock, karst_wall]
      grow: patches
      share: 0.45                   # of the land in the middle of a place; thins out towards its edge
      places: {Kras: [13.88, 45.76, 11]}
```

- `real`: where OpenStreetMap has it. Also `from`: share of a tile. For groves, orchards, hop gardens.
- `patches`: wide patches on open land. For heath, lavender, rocky ground, tulip fields.
- `scattered`: single things some tiles apart. For hayracks, windmills, wells, flocks.

A design without `slopes: true` in its list needs level ground.

## Landmarks and towers

- `landmarks: {Name: {at: [lon, lat], design: spis, high: true}}`. `high` looks for the highest place around; `tile: [x, y]`
  puts it by hand, as in a city whose name or houses hide it (`drawing.md`). Designs are those of the region's own file and, for everybody, those in `realmap/landmarks.py`. Each is one
  real building, so use them only for that one.
- `towers: {least: 60, apart: 10, known: {Name: {at: [...], design: concrete}}}`. All others come from OpenStreetMap by
  height. Designs: `mast` (the game's own), `lattice`, `concrete`, `danube` (a slim tower with a revolving restaurant),
  `lakihegy`, `kamzik`, `szechenyi`, and towers of the region's own file. `high: true` puts one on the top of its mountain and
  levels the ground there; use it for every tower on a peak. Write `towers: {}` for the defaults and leave it out for none.
- `drawings: slovenia` switches on the graphics file of the region's own, `newgrf/realmap-objects-slovenia.grf`. `realmap drawings`
  writes this line. A design is looked up there first, then in the shared file. To leave everything of this out, remove
  `landmarks:`, `towers: known:` and `landscape: own:`.

## Roads

`roads: {detour: 1.8, detour_real: 1.4}` makes the second map, with main roads. Higher numbers mean fewer roads. They follow
real main roads (Natural Earth) in long straight steps, belong to nobody, and can be removed.

## Game settings

`settings:` takes any setting of OpenTTD by its name in `openttd.cfg`. Keep `extra_tree_placement: 0`,
`town_growth_rate: 1` and `industry_density: 1` unless asked.

## Other files

- `sites.yaml`: `type: {Name: [lon, lat]}`; types as in `config/industries.yaml`. They win over sites from OpenStreetMap.
- `plan.yaml`: written by `draft`; the final list that `build` uses. May be edited.
- `about.txt`, `land.txt`: optional text for the readme in the zip. Without it a short list is written.
