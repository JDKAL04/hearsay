"""Extract a friend-network sample from the BYU "Condensing Steam" MySQL dump.

Dataset: O'Neill et al., "Condensing Steam", IMC 2016 (MariaDB 5.5 mysqldump, gzipped).
Streams the gzip several times and never loads it whole:
  1. Games_2: sample `--seeds` users with >= 10 played games (playtime_forever > 0)
  2. Friends: friends of the seeds
  3. Friends: edges among seeds and their friends
  4. Games_2: plays of everyone kept
  5. App_ID_Info: game titles

Columns as dumped (CREATE TABLE statements read from the real file):
  App_ID_Info(appid, Title, Type, Price, Release_Date, Rating, Required_Age, Is_Multiplayer)
  Friends(steamid_a, steamid_b, relationship, friend_since)
  Games_2(steamid, appid, playtime_2weeks, playtime_forever, dateretrieved)
Column positions are always taken from the dump's own CREATE TABLE, not from this list.
Tables are not dumped alphabetically, so each pass scans for its table and stops at its end.
Uncompressed size 172 GB; Friends is 37.7 GB (bytes 8.5M-37.7G), Games_2 39.9 GB (59.4G-99.3G).
Games_2 rows are not grouped by steamid (see sample_seeds).

Usage: python -m analysis.byu_extract steam.sql.gz data/byu_sample.json --seeds 3000 --seed 1
"""
import argparse
import gzip
import logging
import random
import re
from collections import namedtuple
from collections.abc import Callable, Iterable, Iterator
from pathlib import Path

from hearsay.model import Dataset, Play, Player, save

log = logging.getLogger("byu_extract")

_VALUE = r"'(?:[^'\\]|\\.)*'|NULL|[-+0-9.eE]+"
_TUPLE = re.compile(r"\(((?:%s)(?:,(?:%s))*)\)" % (_VALUE, _VALUE))
_FIELD = re.compile(_VALUE)
_ESC = re.compile(r"\\(.)")
_ESC_MAP = {"0": "\0", "n": "\n", "r": "\r", "t": "\t", "Z": "\x1a"}


def _unescape(m: re.Match) -> str:
    return _ESC_MAP.get(m.group(1), m.group(1))


def _value(v: str):
    if v[0] == "'":
        s = v[1:-1]
        return _ESC.sub(_unescape, s) if "\\" in s else s
    if v == "NULL":
        return None
    try:
        return int(v)
    except ValueError:
        return float(v)


def _fast(body: str, n: int) -> list[list[str]] | None:
    """Split by '),(' and ','; None if any quoted string could hold a separator."""
    if "\\" in body:
        return None
    out = []
    for t in body.split("),("):
        f = t.split(",")
        if len(f) != n:
            return None
        for v in f:
            if "'" in v and (len(v) < 2 or v[0] != "'" or v[-1] != "'" or v.count("'") != 2):
                return None
        out.append(f)
    return out


def rows(lines: Iterable[str], table: str) -> Iterator[tuple]:
    """Yield the rows of `table` as namedtuples named by its CREATE TABLE columns."""
    create, insert = f"CREATE TABLE `{table}` (", f"INSERT INTO `{table}` VALUES "
    cols: list[str] | None = None
    row = None
    in_create = seen = False
    for line in lines:
        if in_create:
            m = re.match(r"\s+`([^`]+)`", line)
            if m:
                cols.append(m.group(1))
            elif line.startswith(")"):
                in_create = False
                row = namedtuple(table, cols, rename=True)
        elif line.startswith(insert):
            seen = True
            body = line[len(insert):].rstrip().removesuffix(";")
            fast = _fast(body[1:-1], len(cols))
            if fast is None:
                fast = [_FIELD.findall(m.group(1)) for m in _TUPLE.finditer(body)]
            for f in fast:
                yield tuple.__new__(row, map(_value, f))
        elif line.startswith(create):
            in_create, cols = True, []
        elif seen and (line.startswith("UNLOCK TABLES") or line.startswith("CREATE TABLE")):
            return  # this table is done; skip the rest of the dump


def _progress(it: Iterable, label: str, every: int = 10_000_000) -> Iterator:
    n = 0
    for n, x in enumerate(it, 1):
        if n % every == 0:
            log.info("%s: %d rows", label, n)
        yield x
    log.info("%s: done, %d rows", label, n)


def _in_subset(steamid: int, seed: int, keep_one_in: int) -> bool:
    """Fixed pseudo-random 1-in-n subset of users, independent of their games."""
    h = ((steamid * 0x9E3779B97F4A7C15 + seed) & 0xFFFFFFFFFFFFFFFF) >> 32
    return h % keep_one_in == 0


def sample_seeds(
    lines: Iterable[str], k: int, seed: int, min_played: int = 10, keep_one_in: int = 100
) -> set[int]:
    """Uniformly sample k users with >= min_played played games.

    Games_2 rows are NOT grouped by steamid in the real dump (a 54.6M-row slice held 1.8M
    users in 11.6M runs), so counts need a dict; one over every user would not fit in memory.
    Instead only a hashed 1-in-`keep_one_in` subset of users is counted (exactly), and k
    seeds are drawn at random from the qualifying ones. The subset ignores games, so the
    draw is uniform over all qualifying users.
    """
    counts: dict[int, int] = {}
    for r in _progress(rows(lines, "Games_2"), "pass 1 Games_2"):
        if (r.playtime_forever or 0) > 0 and _in_subset(r.steamid, seed, keep_one_in):
            counts[r.steamid] = counts.get(r.steamid, 0) + 1
    qualifying = sorted(i for i, c in counts.items() if c >= min_played)
    chosen = random.Random(seed).sample(qualifying, min(k, len(qualifying)))
    log.info(
        "pass 1: %d users counted (1 in %d), %d qualifying, %d sampled",
        len(counts), keep_one_in, len(qualifying), len(chosen),
    )
    if len(chosen) < k:
        log.warning("only %d qualifying users in the subset, wanted %d", len(chosen), k)
    return set(chosen)


def build(
    open_lines: Callable[[], Iterable[str]], seeds: int, seed: int, min_played: int = 10,
    keep_one_in: int = 100,
) -> Dataset:
    chosen = sample_seeds(open_lines(), seeds, seed, min_played, keep_one_in)

    keep = set(chosen)
    for r in _progress(rows(open_lines(), "Friends"), "pass 2 Friends"):
        if r.steamid_a in chosen:
            keep.add(r.steamid_b)
        if r.steamid_b in chosen:
            keep.add(r.steamid_a)
    log.info("pass 2: %d players kept", len(keep))

    friends: dict[int, set[str]] = {i: set() for i in keep}
    for r in _progress(rows(open_lines(), "Friends"), "pass 3 Friends"):
        a, b = r.steamid_a, r.steamid_b
        if a != b and a in keep and b in keep:
            friends[a].add(str(b))
            friends[b].add(str(a))

    games: dict[int, dict[int, Play]] = {}
    for r in _progress(rows(open_lines(), "Games_2"), "pass 4 Games_2"):
        if r.steamid in keep:
            games.setdefault(r.steamid, {})[r.appid] = Play(r.playtime_forever or 0, r.playtime_2weeks or 0)

    short = sum(sum(p.minutes > 0 for p in games.get(i, {}).values()) < min_played for i in chosen)
    log.info("pass 4: %d players with games; seeds below %d played games: %d (expect 0)", len(games), min_played, short)
    players = {
        str(i): Player(str(i), None, friends[i], games.get(i, {}), i in games) for i in keep
    }
    wanted = {a for g in games.values() for a in g}
    names = {r.appid: r.Title for r in rows(open_lines(), "App_ID_Info") if r.appid in wanted}
    return Dataset(players, names)


def _gzip_lines(path: Path) -> Callable[[], Iterator[str]]:
    def opener() -> Iterator[str]:
        # latin-1 is a 1:1 byte map, so decoding is free; titles are re-decoded as UTF-8 below
        with gzip.open(path, "rt", encoding="latin-1", newline="\n") as f:
            yield from f

    return opener


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("dump", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--seeds", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    d = build(_gzip_lines(a.dump), a.seeds, a.seed)
    d.game_names = {k: v.encode("latin-1").decode("utf-8", "replace") for k, v in d.game_names.items()}
    a.out.parent.mkdir(parents=True, exist_ok=True)
    save(d, a.out)
    log.info("wrote %s: %d players", a.out, len(d.players))


if __name__ == "__main__":
    main()
