# Drawing landmarks and other objects

All own graphics are in one file, `newgrf/realmap-objects.grf`, drawn by programs: small 3D shapes (`newgrf/solid.py`) seen as
the game sees its world. No pictures of others are used, and it should stay so: the file is given away as CC0. Look at
descriptions and photos to understand a building; do not trace them, and take nothing from other add-ons.

## Choosing

One building per city that people from there would draw from memory, or a castle on a hill that is seen from afar. Prefer
shapes that survive at 60 pixels: twin towers, a dome, a wheel, a clock tower. Spread them over the whole map. Landmarks
cannot be removed by players, which is a reason to be sparing.

## Drawing one

1. Write a function in `newgrf/landmarks.py`. Units: 16 to a tile with 0, 0 in its middle; x runs to the lower left, y to
   the lower right, z is pixels upwards. `Solid(64, 84)` is width and height of the picture. Helpers: `box`, `gable`,
   `body` (round or many-sided), `beam`, `ground`, and in the file `wall` (rows of windows), `tower`, `spire`, `dome`,
   `onion`, `mound`. `eger` and `graz` are short examples to copy from; `parliament` is two tiles long.
2. Exaggerate what makes it special and leave out the rest. A church needs 4 windows, not 40. House doors in the game are
   about 6 pixels high, a two-storey house about 20.
3. Look at it alone, enlarged: `.venv/bin/python newgrf/sheet.py out.png name`.
4. Look at it **in the game, beside the game's own houses**. That is the only judgement that counts: something can look
   good alone and still not belong there.

## The style

The game's graphics (OpenGFX) are pixel art. `solid.py` imitates that: each pixel shows one thing instead of a blend, dark
lines at outlines and under eaves, a light corner where two walls meet, a little grain. The strength (`LINE`, `RIDGE`,
`GRAIN`, `OUTLINE`) was settled with a player: strong enough to match, a bit softer than the original. Leave it unless asked.

- Light comes from the left. Rounded and slanting shapes read as 3D; a flat front does not.
- Small things on open ground (a well, cattle) vanish unless they are larger than life and stand on ground of another
  colour. Put bare soil or darker grass under them.
- Rock under a castle: fine speckles, not large blotches, which look like camouflage.
- Colours are matched to the game's 256. Avoid pale, washed-out ones.

## Adding it to the file

Maps know objects **by their number**, so numbers may never change. New things go at the very end:

1. Add the function to `MORE` in `newgrf/landmarks.py` and its name to `MORE` in `realmap/landmarks.py`, in the same order.
   If it is two tiles long, also to `LONG`.
2. Add `STR_NAME :Name to show` to `newgrf/lang/english.lng`; the key is the function's name in capitals.
3. Raise `version:` in `newgrf/objects.nml` by one. Leave `min_compatible_version`.
4. Build: `cd newgrf && ../.venv/bin/python draw.py && ../.venv/bin/nmlc -c --grf realmap-objects.grf objects.nml`
5. Run the tests: one checks that names and numbers agree.
6. Put it into `landmarks:` of the region and `build` (landmarks stand before the towns grow, so `finish` is not enough).
   Regions that do not use it only need `finish`, which keeps their towns.

The game knows the file by everything in it except the pictures. If only pictures change, all maps and saved games stay
valid. After any other change every map needs `finish` or `build`, and must be handed out together with the new file.

Decoration that covers a tile (a new kind of field, say) goes into `newgrf/landscape.py` as kind `cover`, at the end of
`items()` in `draw.py`, with a rule for where it grows in `realmap/landscape.py`. If it may lie on slopes it needs 19 pictures;
see `vines`.
