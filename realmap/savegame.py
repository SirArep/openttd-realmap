"""Read and patch OpenTTD savegames (format: docs/savegame_format.md in OpenTTD).

Chunks are kept as raw bytes, so anything we do not touch is written back
unchanged. Table chunks can be decoded, and fixed-size fields patched in place.
"""
from __future__ import annotations

import lzma
import struct
import zlib
from dataclasses import dataclass, field

import numpy as np

RIFF, ARRAY, SPARSE_ARRAY, TABLE, SPARSE_TABLE = range(5)
_FIXED = {1: "b", 2: "B", 3: "h", 4: "H", 5: "i", 6: "I", 7: "q", 8: "Q", 9: "H"}
_STRING, _STRUCT = 10, 11

# Chunk name -> (tile field, numpy type)
MAP_CHUNKS = {
    "MAPT": ("type", ">u1"), "MAPH": ("height", ">u1"), "MAPO": ("m1", ">u1"),
    "MAP2": ("m2", ">u2"), "M3LO": ("m3", ">u1"), "M3HI": ("m4", ">u1"),
    "MAP5": ("m5", ">u1"), "MAPE": ("m6", ">u1"), "MAP7": ("m7", ">u1"),
    "MAP8": ("m8", ">u2"),
}

# TileType values (src/tile_type.h); stored in the top 4 bits of "type".
TT_CLEAR, TT_RAIL, TT_ROAD, TT_HOUSE, TT_TREES = 0, 1, 2, 3, 4
TT_STATION, TT_WATER, TT_VOID, TT_INDUSTRY, TT_TUNNELBRIDGE, TT_OBJECT = 5, 6, 7, 8, 9, 10
OWNER_NONE, OWNER_WATER = 0x10, 0x11
WATER_SEA, WATER_CANAL, WATER_RIVER = 0, 1, 2


class SavegameError(ValueError):
    pass


def _gamma(buf: bytes, pos: int) -> tuple[int, int]:
    b = buf[pos]
    if b < 0x80:
        return b, pos + 1
    if b < 0xC0:
        n, first = 1, b & 0x3F
    elif b < 0xE0:
        n, first = 2, b & 0x1F
    elif b < 0xF0:
        n, first = 3, b & 0x0F
    elif b < 0xF8:
        n, first = 4, 0
    else:
        raise SavegameError("unsupported gamma value")
    return (first << (8 * n)) | int.from_bytes(buf[pos + 1:pos + 1 + n], "big"), pos + 1 + n


@dataclass
class Chunk:
    name: str
    type: int
    data: bytearray  # everything after the type byte (RIFF: payload only)


@dataclass
class Savegame:
    compression: bytes
    version: bytes  # 4 raw bytes: version and minor
    chunks: list[Chunk] = field(default_factory=list)

    # --- container -------------------------------------------------------
    @classmethod
    def load(cls, path) -> "Savegame":
        with open(path, "rb") as f:
            raw = f.read()
        tag, version, body = raw[:4], raw[4:8], raw[8:]
        if tag == b"OTTN":
            pass
        elif tag == b"OTTZ":
            body = zlib.decompress(body)
        elif tag == b"OTTX":
            body = lzma.decompress(body)
        else:
            raise SavegameError(f"unsupported savegame container {tag!r}")
        return cls(tag, version, _split_chunks(body))

    def body(self) -> bytes:
        out = bytearray()
        for c in self.chunks:
            out += c.name.encode("latin-1")
            if c.type == RIFF:
                n = len(c.data)
                out += bytes([(n >> 24) << 4 | RIFF]) + (n & 0xFFFFFF).to_bytes(3, "big")
            else:
                out.append(c.type)
            out += c.data
        return bytes(out + b"\0\0\0\0")

    def save(self, path) -> None:
        with open(path, "wb") as f:
            f.write(b"OTTZ" + self.version + zlib.compress(self.body(), 6))

    def __getitem__(self, name: str) -> Chunk:
        for c in self.chunks:
            if c.name == name:
                return c
        raise KeyError(name)

    # --- map -------------------------------------------------------------
    @property
    def size(self) -> tuple[int, int]:
        """(size_x, size_y) in tiles."""
        rec = self.table("MAPS")[0]
        return rec["dim_x"], rec["dim_y"]

    def tiles(self) -> dict[str, np.ndarray]:
        """All tile fields as arrays indexed [y, x]. Copies: use set_tiles to write."""
        sx, sy = self.size
        return {f: np.frombuffer(bytes(self[c].data), dt).reshape(sy, sx).copy()
                for c, (f, dt) in MAP_CHUNKS.items()}

    def set_tiles(self, tiles: dict[str, np.ndarray]) -> None:
        for c, (f, dt) in MAP_CHUNKS.items():
            self[c].data = bytearray(tiles[f].astype(dt).tobytes())

    # --- tables ----------------------------------------------------------
    def table(self, name: str) -> dict[int, dict]:
        """Decode a table chunk into {index: {field: value}}."""
        return {i: rec for i, rec, _ in self._records(name)}

    def patch(self, name: str, index: int, key: str, value: int) -> None:
        """Overwrite one top-level fixed-size field."""
        for i, rec, offsets in self._records(name):
            if i == index:
                off, code = offsets[key]
                struct.pack_into(">" + code, self[name].data, off, value)
                return
        raise KeyError((name, index, key))

    def patch_all(self, name: str, key: str, value) -> None:
        """Overwrite one field of every record; value: a function of the record."""
        for _, rec, offsets in list(self._records(name)):
            off, code = offsets[key]
            struct.pack_into(">" + code, self[name].data, off, value(rec))

    def drop(self, name: str, index: int) -> None:
        """Remove one record, leaving the gap the game itself writes for unused numbers."""
        c = self[name]
        if c.type != TABLE:
            raise SavegameError(f"{name} is not a plain table chunk")
        buf = bytes(c.data)
        n, pos = _gamma(buf, 0)
        pos += n - 1
        for i in range(index + 1):
            start = pos
            n, pos = _gamma(buf, pos)
            if n == 0:
                raise KeyError((name, index))
            pos += n - 1
        c.data = bytearray(buf[:start] + b"\x01" + buf[pos:])

    def append(self, name: str, rows: list[dict]) -> None:
        """Add records of fixed-size fields to the end of a table."""
        c = self[name]
        size, pos = _gamma(bytes(c.data), 0)
        fields, _ = _read_header(bytes(c.data), pos)
        if c.type != TABLE or any(t >= _STRING or many for _, t, many, _ in fields):
            raise SavegameError(f"cannot add records to {name}")
        out = bytearray(c.data[:-1])  # without the end marker
        for r in rows:
            rec = struct.pack(">" + "".join(_FIXED[t] for _, t, _, _ in fields), *(r[key] for key, *_ in fields))
            if len(rec) > 126:
                raise SavegameError("record too long")
            out += bytes([len(rec) + 1]) + rec
        c.data = out + b"\0"

    def _records(self, name):
        c = self[name]
        if c.type not in (TABLE, SPARSE_TABLE):
            raise SavegameError(f"{name} is not a table chunk")
        buf = bytes(c.data)
        size, pos = _gamma(buf, 0)
        end = pos + size - 1
        fields, pos = _read_header(buf, pos)
        if pos != end:
            raise SavegameError(f"{name}: header size mismatch")
        idx = -1
        while True:
            size, pos = _gamma(buf, pos)
            if size == 0:
                return
            end = pos + size - 1
            if c.type == SPARSE_TABLE:
                idx, pos = _gamma(buf, pos)
            else:
                idx += 1
            if end > pos:
                offsets: dict = {}
                rec, _ = _read_record(buf, pos, fields, offsets)
                yield idx, rec, offsets
            pos = end


def _split_chunks(body: bytes) -> list[Chunk]:
    chunks, pos = [], 0
    while True:
        tag = body[pos:pos + 4]
        pos += 4
        if tag == b"\0\0\0\0":
            break
        if len(tag) < 4:
            raise SavegameError("unexpected end of savegame")
        m = body[pos]
        pos += 1
        ctype = m & 0xF
        if ctype == RIFF:
            n = (m >> 4) << 24 | int.from_bytes(body[pos:pos + 3], "big")
            pos += 3
            end = pos + n
        elif ctype <= SPARSE_TABLE:
            end = pos
            while True:
                n, end = _gamma(body, end)
                if n == 0:
                    break
                end += n - 1
        else:
            raise SavegameError(f"unknown chunk type {ctype} in {tag!r}")
        chunks.append(Chunk(tag.decode("latin-1"), ctype, bytearray(body[pos:end])))
        pos = end
    if pos != len(body):
        raise SavegameError(f"{len(body) - pos} bytes after the last chunk")
    return chunks


def _read_header(buf, pos):
    fields = []
    while True:
        t = buf[pos]
        pos += 1
        if t == 0:
            break
        n, pos = _gamma(buf, pos)
        fields.append([buf[pos:pos + n].decode(), t & 0xF, bool(t & 0x10), None])
        pos += n
    for f in fields:  # nested struct headers follow, depth first
        if f[1] == _STRUCT:
            f[3], pos = _read_header(buf, pos)
    return fields, pos


def _read_record(buf, pos, fields, offsets=None):
    rec = {}
    for key, t, is_list, sub in fields:
        if t == _STRING:
            n, pos = _gamma(buf, pos)
            rec[key] = buf[pos:pos + n].decode("utf-8", "replace")
            pos += n
        elif t == _STRUCT:
            n, pos = _gamma(buf, pos)
            items = []
            for _ in range(n):
                item, pos = _read_record(buf, pos, sub)
                items.append(item)
            rec[key] = items
        else:
            code = _FIXED[t]
            n = 1
            if is_list:
                n, pos = _gamma(buf, pos)
            elif offsets is not None:
                offsets[key] = (pos, code)
            vals = struct.unpack_from(f">{n}{code}", buf, pos)
            pos += struct.calcsize(f">{n}{code}")
            rec[key] = list(vals) if is_list else vals[0]
    return rec, pos


def merge_towns(save: Savegame, tiles, gone: int, into: int) -> None:
    """Hand everything of one town to another and remove it. Call set_tiles() afterwards.

    Only houses, roads, industries and subsidy offers point at towns on a map without
    companies; the game works out population and size again when loading.
    """
    own = np.isin(tile_types(tiles), (TT_ROAD, TT_HOUSE)) & (tiles["m2"] == gone)
    tiles["m2"][own] = into
    for i, rec in save.table("INDY").items():
        if rec["town"] == gone + 1:  # links are stored as number + 1; 0 means none
            save.patch("INDY", i, "town", into + 1)
    for i in list(save.table("SUBS")):  # offers come and go: no loss
        save.drop("SUBS", i)
    save.drop("CITY", gone)


def tile_types(tiles) -> np.ndarray:
    return tiles["type"] >> 4


def river_mask(tiles) -> np.ndarray:
    return ((tile_types(tiles) == TT_WATER) & ((tiles["m1"] >> 5 & 3) == WATER_RIVER)
            & (tiles["m5"] >> 4 == 0))


def paint_water(tiles, mask, water_class=WATER_RIVER, seed=0) -> None:
    """Turn clear tiles into water, byte for byte like MakeWater() in water_map.h."""
    if not np.all(tile_types(tiles)[mask] == TT_CLEAR):
        raise SavegameError("water can only replace clear tiles")
    rng = np.random.default_rng(seed)
    tiles["type"][mask] = TT_WATER << 4 | tiles["type"][mask] & 0x0F
    tiles["m1"][mask] = water_class << 5 | OWNER_WATER
    tiles["m4"][mask] = rng.integers(0, 256, int(mask.sum()))
    for f in ("m2", "m3", "m5", "m7", "m8"):
        tiles[f][mask] = 0
    tiles["m6"][mask] &= 0x03


def build_locks(tiles, locks) -> None:
    """Locks that belong to nobody, on rivers, like MakeLock() in water_map.h. locks: rows of x, y of the slope, direction up."""
    for x, y, way in locks:
        dx, dy = ((-1, 0), (0, 1), (1, 0), (0, -1))[way]
        for part, i, j in ((0, x, y), (1, x - dx, y - dy), (2, x + dx, y + dy)):  # middle, lower, upper
            if tile_types(tiles)[j, i] != TT_WATER or tiles["m5"][j, i]:
                raise SavegameError(f"no river for a lock at {i}, {j}")
            tiles["m1"][j, i] = WATER_RIVER << 5 | (OWNER_WATER if part else OWNER_NONE)
            tiles["m5"][j, i] = 2 << 4 | part << 2 | way
            for f in ("m2", "m3", "m4", "m7", "m8"):
                tiles[f][j, i] = 0


# First tree type and number of types per climate (src/tree_map.h).
_TREES = {"temperate": (0x00, 12), "arctic": (0x0C, 8), "tropic": (0x1C, 4)}


def plant_trees(tiles, count, climate, seed=0, snow=None) -> int:
    """Put 1-4 grown trees on empty grass or rough land, like MakeTree() in tree_map.h."""
    ground = tiles["m5"] >> 2 & 7
    mask = (count > 0) & (tile_types(tiles) == TT_CLEAR) & (ground <= ROUGH)
    n = int(mask.sum())
    rng = np.random.default_rng(seed)
    first, kinds = _TREES[climate]
    tiles["m2"][mask] = (ground[mask] == ROUGH) << 6 | 3 << 4  # ground type, full density
    if snow is not None:
        white = mask & (snow > 0)
        tiles["m2"][white] = 2 << 6 | (snow[white].astype(np.uint16) - 1) << 4
    tiles["type"][mask] = TT_TREES << 4 | tiles["type"][mask] & 0x0F
    tiles["m1"][mask] = 3 << 5 | OWNER_NONE  # water class "invalid": on land
    tiles["m3"][mask] = first + rng.integers(0, kinds, n)
    tiles["m4"][mask] = 0
    tiles["m5"][mask] = (np.minimum(count[mask], 4) - 1) << 6 | rng.integers(1, 4, n)
    tiles["m6"][mask] &= 0x03
    tiles["m7"][mask] = 0
    tiles["m8"][mask] = 0
    return n


GRASS, ROUGH, ROCKS = 0, 1, 2


def fell_trees(tiles) -> None:
    """Turn inland tree tiles back into grass, like MakeClear() in clear_map.h."""
    mask = (tile_types(tiles) == TT_TREES) & (tiles["m1"] >> 5 & 3 == 3)
    tiles["type"][mask] &= 0x0F
    tiles["m1"][mask] = OWNER_NONE
    for f in ("m2", "m3", "m4", "m6", "m7", "m8"):
        tiles[f][mask] = 0
    tiles["m5"][mask] = GRASS << 2 | 3


def set_ground(tiles, ground, snow=None) -> None:
    """Make all empty land grass, rough or rocks, replacing the game's random mix (ClearGround in clear_map.h)."""
    mask = (tile_types(tiles) == TT_CLEAR) & (tiles["m5"] >> 2 & 7 <= ROCKS)
    tiles["m5"][mask] = ground[mask] << 2 | 3
    if snow is not None:
        # The game draws snow in every climate, but only moves it around in the arctic one,
        # so here it stays where it is put. Values 1-4 are the four snow densities.
        mask &= snow > 0
        tiles["m3"][mask] |= 0x10
        tiles["m5"][mask] = ground[mask] << 2 | snow[mask] - 1
