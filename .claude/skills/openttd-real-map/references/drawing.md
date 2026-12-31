# Drawing landmarks, radio towers and landscapes

Each region has a graphics file of its own, drawn by programs: small 3D shapes (`newgrf/solid.py`) seen as the game sees its
world. No pictures of others are used, and it should stay so: the files are given away as CC0. Look at descriptions and photos
to understand a building; do not trace them, and take nothing from other add-ons.

Contents: [The region's own file](#the-regions-own-file), [Landmarks](#landmarks), [Radio towers](#radio-towers),
[Landscapes](#landscapes), [The style](#the-style), [Changing a file later](#changing-a-file-later),
[The shared file](#the-shared-file)

## The region's own file

`python -m realmap drawings <region>` does everything:

1. **The first time** it writes `newgrf/regions/<key>.yaml` (the list) and `<key>.py` (the drawings, with an example of each kind),
   gives the file an ID at random, and adds `drawings: <key>` to `region.yaml`.
2. Fill both. An item in the list has a `number`, a `kind` (`landmark`, `tower`, `cover`) and the `name` that players see; the function
   of the same name in the `.py` draws it. `long: 2` is for a landmark of two tiles, `slopes: true` for a cover that may lie on slopes.
3. **From then on** it draws everything and makes `newgrf/realmap-objects-<key>.grf`. The generated files are committed too.
4. Look at the pictures enlarged: `.venv/bin/python newgrf/sheet.py out.png <key>`, or `<key>:name` for single ones.
5. Use the names as `design:` in `region.yaml`, and `build`. Landmarks and towers stand before the towns grow, so `finish` is not
   enough for them; for landscapes it is.
6. `look` at **each one in the game, beside the game's own houses**. That is the only judgement that counts. Something can look good
   alone and still not belong there, stand behind trees, or not be there at all.

Quickest way: copy from `newgrf/regions/slovenia.py`, which has seven landmarks, three towers and five covers.

**How to study a building.** Read its Wikipedia article for height, shape, material and colour, and look at the article's picture (one
polite request for all of them: `action=query&prop=pageimages&titles=A|B|C`). Write down the three things that make it special
before drawing. If you cannot find out how something looks, say so, and use a ready design or leave it out. Do not make it up.

## Landmarks

One building per big city that people from there would draw from memory, and castles or churches between them that are seen from afar.
5 to 8 on 512x512 tiles, 15 to 20 on 1024x1024, over the whole map and not only the country in its name. Players cannot remove them,
and too many cheapen each other. Prefer shapes that survive at 60 pixels: twin towers, a dome, a wheel, a clock tower, a rock.

- Units: 16 to a tile with 0, 0 in its middle; x runs to the lower left, y to the lower right, z is pixels upwards. `Solid(64, 84)` is
  width and height of the picture. Shapes: `box`, `gable`, `body` (round or many-sided), `beam`, `ground`. Helpers in
  `newgrf/landmarks.py`: `wall` (rows of windows), `tower`, `spire`, `dome`, `onion`, `mound`, `rampart`, `flag`.
- Exaggerate what makes it special and leave out the rest. A church needs 4 windows, not 40. House doors in the game are about 6 pixels
  high, a two-storey house about 20.
- The viewer sees the lower left and the lower right side. Turn the famous front that way, whatever its real direction.
- **A castle on a rock** is a cone (`body` with a falling radius) with small towers on it. Straight sides look like a cake.
- **A cliff** is a curved wall towards the viewer (`predjama`), not a round pillar. A cave is a dark patch on it.
- **An island in a lake too small for the map** can bring its lake along (`bled`, two tiles long).
- **In a city the name can cover it**, as the name hangs over the centre. `tile:` 3 or 4 more than the centre in both x and y puts it just
  in front; the ground there must be level, or the build says so.
- `high: true` for castles on hills. By the sea nothing is needed: the program keeps landmarks above the water.

## Radio towers

OpenStreetMap gives all masts from 60 m by itself, with the game's plain mast. Name the 2 to 5 that people know by sight, usually above
the big city or on the famous mountain, under `towers: known:`.

- **Ready designs** are often enough: `lattice` (a red and white steel tower), `concrete` (a needle with a cabin), `danube` (slim, with a
  revolving restaurant), `mast`. Draw only those with a shape of their own.
- **What to look for:** how high the cabin or the platforms sit, how many there are, whether the aerial is striped, whether ropes hold it.
  These four make it recognisable. A picture 85 to 105 pixels high fits towers of 150 m and more.
- Helpers in `newgrf/draw.py`: `band` (a wall with rows of windows), `hoops` (red and white stripes), `disc`, `fence`.
- `high: true` puts it on the summit, levels one tile there and keeps the trees in front away. Use it for every tower on a mountain.
- Check the position: OpenStreetMap, or `prop=coordinates` of the article. Do not type coordinates from memory.

## Landscapes

What would a traveller remember of the land itself? Take 1 to 3. They are decoration that players build straight over, so they never
stand in the way. Three ways to grow, set under `landscape: own:` (`region-yaml.md`):

| `grow` | For | Examples |
|---|---|---|
| `real` | what OpenStreetMap maps as areas | olive groves, orchards, hop gardens, tea |
| `patches` | open land of one kind | lavender, heath, tulip fields, pale karst, salt pans |
| `scattered` | single things in fields and meadows | hayracks, windmills, wells, cattle |

- Draw two or three variants, or the repetition shows. Shared designs (`sheep`, `hay`, `hut`, `vines_x`, `vines_y`) can be mixed in.
- Give it ground of another colour. Small things on the game's grass vanish unless they are larger than life.
- For slopes the function takes the slope and is called for all 19; `ground_of(slope)` gives the height at x, y. `specks` colours the ground,
  `shade` puts a shadow, `patch` is an uneven piece of level ground. Things without `slopes: true` need level tiles, of which
  mountains have few.
- **Walls or hedges along two edges of the tile** join with those of the neighbours into a net of fields. Through the middle they make
  crosses.
- If the report shows few tiles, look at why before drawing more: the area is wooded, or OpenStreetMap does not have them. Say so instead of
  covering land that is something else.

## The style

The game's graphics (OpenGFX) are pixel art. `solid.py` imitates that: each pixel shows one thing instead of a blend, dark
lines at outlines and under eaves, a light corner where two walls meet, a little grain. The strength (`LINE`, `RIDGE`,
`GRAIN`, `OUTLINE`) was settled with a player: strong enough to match, a bit softer than the original. Leave it unless asked.

- Light comes from the left. Rounded and slanting shapes read as 3D; a flat front does not.
- Small things on open ground (a well, cattle) vanish unless they are larger than life and stand on ground of another
  colour. Put bare soil or darker grass under them.
- Rock under a castle: fine speckles, not large blotches, which look like camouflage.
- Colours are matched to the game's 256. Avoid pale, washed-out ones.

## Changing a file later

Maps know objects **by their number**, so a number may never change or be used again, and the ID stays for ever.

The game knows a file by everything in it except the pictures. If only pictures change, all maps and saved games stay valid. After any
other change (a new item, another name) every map of the region needs `build`, or `finish`, which keeps its towns. Once a map has been given away,
also raise `version:` in the list by one, and hand out maps and file together.

## The shared file

`newgrf/realmap-objects.grf` holds what is of use to many regions: ready towers, vineyards, reeds, steppe, pastures, railway land, and the
landmarks of Hungary and around it. Put new things into the region's own file instead. Two people who both add to the shared one would
use the same numbers. If something really is for everybody:

1. A landmark: its function goes at the end of `MORE` in `newgrf/landmarks.py`, its name at the end of `MORE` in `realmap/landmarks.py`, and to
   `LONG` if it is two tiles long. A cover goes at the end of `items()` in `newgrf/draw.py`, with its number in `SHARED` in `realmap/landscape.py`.
2. Add `STR_NAME :Name to show` to `newgrf/lang/english.lng`; the key is the function's name in capitals.
3. Raise `version:` in `newgrf/objects.nml` by one. Leave `min_compatible_version`.
4. Build: `cd newgrf && ../.venv/bin/python draw.py && ../.venv/bin/nmlc -c --grf realmap-objects.grf objects.nml`
5. Run the tests: they check that names and numbers agree.
