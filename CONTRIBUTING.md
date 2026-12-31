# Contributing

Issues and pull requests are welcome.

## Reporting

Open an [issue](https://github.com/SirArep/openttd-realmap/issues/new/choose). For something wrong on a map,
name the region and the place, and add a screenshot if you can. Report security problems as described in
[SECURITY.md](SECURITY.md), not in an issue.

## Changing something

Building and testing need Linux on x86-64, or WSL on Windows.

    ./setup.sh                    # Python packages, OpenTTD 16.0 and OpenGFX, all inside this folder
    .venv/bin/python -m pytest    # the tests

Fork the repository, make a branch and open a pull request against `main`. Tests run on every pull request;
for outside contributors they start after the maintainer has approved the run. Only the maintainer approves
and merges.

- How the program works is in [docs/how-it-works.md](docs/how-it-works.md).
- After a change to the drawings in `newgrf/`, commit the rebuilt `objects.png`, `objects.nml` and
  `realmap-objects.grf` too. Drawings for one region go into its own file: `python -m realmap drawings <region>`,
  and commit all it makes. The commands, and when `version` must go up, are in
  [docs/how-it-works.md](docs/how-it-works.md).
- Building a map downloads open data into `cache/`. Keep it, so that the public servers are not asked twice.
- Do not send anything from here to the OpenTTD project: it does not accept work made with an LLM.

## Licenses

By contributing you agree that your work is published under the license that the
[README](README.md#licenses) gives for that kind of file, and you confirm that you have the right to do so.
