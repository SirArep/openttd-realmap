# Installing, sharing, publishing

## Installing on the person's computer

Two folders inside OpenTTD's own data folder: the maps go to `scenario/`, the graphics files to `newgrf/`:
`newgrf/realmap-objects.grf` always, and `newgrf/realmap-objects-<key>.grf` if `region.yaml` has `drawings: <key>`.

- Windows: `Documents\OpenTTD`, often inside `OneDrive`. From WSL: `/mnt/c/Users/<name>/...`
- macOS: `Documents/OpenTTD`. Linux: `~/.local/share/openttd`.

Rules that prevent trouble:

- **Not while the game runs.** It reads the graphics files while playing. Check first (`tasklist.exe` from WSL, `pgrep openttd`),
  ask the person to close it, or wait in the background until it is closed.
- Touch only files this program made. Before replacing one, compare it with the copy you installed last; if it differs, ask.
- Good plain names ("Slovenia 512x512 with roads.scn"), and replace old versions instead of piling them up. Say so.
- Do not open `private.cfg` or `secrets.cfg` there.
- Maps and graphics files belong together: install all of them, then tell the person to restart the game.

## A region from somebody else

`newgrf/regions/<key>.py` is a program: read it before running `realmap drawings <key>`. The YAML files are only settings.

## For friends

`.venv/bin/python -m realmap package <region>` writes `build/<region>/<Name> for OpenTTD.zip` with maps, graphics files, readme and
license. Unpack it to a new folder and load the maps from there before handing it out. Text for the readme: `about.txt`
in the region's folder.

## On GitHub

A pushed tag like `v1.0` builds all regions anew and publishes one zip for each (`docs/how-it-works.md`, Releases). Pushing one is
publishing: only on a clear request.

## Licenses

- **Maps:** ODbL, because they contain OpenStreetMap data. Free to share, also commercially; sources must be named, and
  changed versions keep the license. The zip includes all credits (GeoNames, ESA WorldCover, Copernicus, Natural Earth).
  A new data source needs its `ATTRIBUTION` in its module and a place in `SOURCES` in `realmap/package.py`.
- **Graphics files:** CC0, own drawings.
- **Program:** GPL-2.0 (`LICENSE`). This does not extend to the maps made with it.
- Say openly that an AI assistant helped.

## The online library (BaNaNaS)

Only on a clear request, and the person uploads with their own account. Check the library's current rules first, including
those on AI-made content. `realmap package <region> --library` makes one zip per package from `publish/packages.yaml`, and
`LISTING.txt` with what to enter for each. The texts there are written for Hungary; write your own for another region.
A region's own graphics file is a package of its own and needs an entry in `publish/packages.yaml`.
The graphics files go first, since the maps name it as a dependency and need exactly the file they were built with.
Uploads cannot be taken back, so go through the listing with the person before anything is sent.
