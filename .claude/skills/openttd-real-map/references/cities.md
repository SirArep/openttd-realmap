# The big cities

Read this when the general method gives a city that people would not recognise. It is hand work, in tiles of the finished
map, and holds only for that region, size and scale. Do it for the one or two cities everybody will look at.

First build the map and look at the city from close up, with a real map beside it in your mind: which bank is bigger, where
is the hill, which bridges follow each other, where are the main stations?

## What happens by itself

Towns stand on their real bank. Those on a wide river are founded as two halves, sized by the built-up land on each side,
and merged. Bridges come from OpenStreetMap, up to one per 2,500 people. Real places near a city (towers, power
stations) are moved with it (`realmap/nearby.py`).

## Designed riverfront

A river that zigzags over the tiles leaves no place for a row of bridges. `riverfronts:` turns it into an even band:

```yaml
riverfronts:
  Budapest:
    river: Danube
    start: [538, 448]        # first row (x) and its first water tile (y)
    end: [564, 470]          # the band runs along x and shifts in y
    width: 4
    island: [540, 545]       # rows of an island in the middle; optional
    arm: {name: ..., row: 566, to: 482}   # a side arm that starts below the last bridge; optional
    bridges: {Margit híd: 546, Széchenyi lánchíd: 549}   # name as in OpenStreetMap: its row
    centre: [553, 471]       # the main half of the city
    other: [548, 447]        # the other half
    share: 0.9               # of the people live in the main half
    tunnel: {bridge: Széchenyi lánchíd, mouths: [445, 443]}   # y of both ends, near one first; optional
```

- Bridges at least three rows apart, so that a block of houses fits between them.
- Towns grow over their bridges, so give the main half more than its real share, and check the houses on each bank.
- The program prefers builds where the main half stays the bigger one.
- `tunnel:` builds a road tunnel straight on from a bridge. It needs a hill of `terrain_by_hand` above it, with a long top:
  the ground must be equally high at both mouths, and rise by one level over the whole width of the tile there.

## Ground for stations

Players want their big terminus where the real one is, and find the place built over. `stations:` keeps it free: a yard for
the platforms, a throat for the switches, and a way out of the city, covered with grey "railway land". The yard is level,
the way out follows the land gently. Towns cannot build on it; players clear it for nothing. This makes the `-rail` maps.

```yaml
stations:                    # tiles counted from the town's centre
  Budapest Keleti: {town: Budapest, along: y, tracks: [-3, 2], from: 8, to: 39, streets: [23], beside: [-4, 3]}
crossings:                   # strips to both banks where the player can build a railway bridge
  Déli összekötő híd: {town: Budapest, along: y, tracks: [10, 11], from: -17, to: 27, streets: [-10, 9, 18]}
```

`along`: the direction of the tracks. `tracks`: first and last, across. `from`: the closed end of the platforms, `to`: end
of the way out. `streets`: where streets cross the way out. `beside`: streets along the yard. `up: 1`, for crossings only:
one level higher, where the ground rises anyway; needless earthworks look bad.

`tunnel: [17, 20]` on a station: the two ends of a tunnel that the player can build on the way out. The ground on top stays
free. It needs a hill of `terrain_by_hand` with a long top, at least as wide as the two tracks and one tile more on each side.

People know their hills and tunnels. Compare the real height and length with the map before drawing them: most city
tunnels are shorter than one tile, so make them as short as the hill allows (three or four tiles), and the hill no higher
than it is.

Only reserve. Building the tracks, stations or railway bridges is the player's game. Two to four stations in the biggest
city and one or two in the next ones are enough.

If a station and an industry or tower want the same ground, run `realmap resite <region>`: it moves the industries with a
real place and leaves those marked `why: placed by hand`.
