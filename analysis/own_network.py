"""Crawl the owner's Steam network two hops out: friend lists and libraries.

Usage: python -m analysis.own_network   (reads STEAM_API_KEY and OWNER_STEAMID from .env)
Writes data/own_network.json (git-ignored), data/own_network_state.json (resume checkpoint),
data/own_network.log, and results/own_network_stats.json (aggregate counts only).
"""
import asyncio
import json
import logging
import statistics
import sys
from pathlib import Path

import httpx

from hearsay.model import Dataset, Play, Player, save
from hearsay.steam import SteamClient, SteamError

log = logging.getLogger("own_network")

MAX_FRIENDS = 150
MAX_PLAYERS = 20_000
CONCURRENCY = 8
HOPS = 2
CHECKPOINT_EVERY = 500
MAX_FAILED = 0.05


class CrawlFailed(Exception):
    pass


def _load_cache(path: Path | None) -> dict:
    return json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else {}


async def crawl(
    client, owner: str, max_friends: int = MAX_FRIENDS, max_players: int = MAX_PLAYERS,
    concurrency: int = CONCURRENCY, state: Path | None = None, max_failed: float = MAX_FAILED,
) -> tuple[Dataset, int]:
    """Breadth-first, each player fetched once. `state` makes the crawl resumable:
    fetched players are checkpointed there and replayed without network on the next run.
    Returns (dataset, failed fetch count). Raises CrawlFailed if the owner's own fetch fails or
    more than `max_failed` of the players fail (those are stored as private, so the data would lie)."""
    cache: dict = _load_cache(state)  # id -> {"f": friend ids | None, "g": {appid: [min, recent]} | None}
    names: dict[int, str] = {int(a): n for a, n in cache.pop("_names", {}).items()}
    sem = asyncio.Semaphore(concurrency)
    fetched = 0
    failed: set[str] = set()

    def checkpoint():
        if state:
            tmp = state.with_suffix(".tmp")
            tmp.write_text(json.dumps({**cache, "_names": names}), encoding="utf-8")
            tmp.replace(state)

    async def fetch(pid: str):
        nonlocal fetched
        if pid in cache:
            return
        async with sem:
            try:
                fr = await client.friends(pid)
                got = await client.owned_games(pid)
            except SteamError:
                failed.add(pid)  # stored as private, but not checkpointed: a resume retries it
                return
        if got:
            names.update(got[1])
        cache[pid] = {"f": fr[:max_friends] if fr is not None else None,
                      "g": {a: [p.minutes, p.recent] for a, p in got[0].items()} if got else None}
        fetched += 1
        if fetched % CHECKPOINT_EVERY == 0:
            checkpoint()
            log.info("fetched %d new players (%d known)", fetched, len(cache))

    seen = {owner}
    frontier = [owner]
    try:
        for hop in range(HOPS + 1):
            await asyncio.gather(*(fetch(p) for p in frontier))
            log.info("hop %d done: %d players", hop, len(seen))
            if hop == HOPS:
                break
            nxt = []
            for p in frontier:
                for f in (cache.get(p) or {}).get("f") or []:
                    if f not in seen and len(seen) < max_players:
                        seen.add(f)
                        nxt.append(f)
            frontier = nxt
    finally:
        checkpoint()  # also on Ctrl-C or a crash
    if owner in failed:
        raise CrawlFailed("The owner's own friends or library could not be fetched.")
    if failed:
        log.warning("%d of %d fetches failed (stored as private, retried on resume)", len(failed), len(seen))
    if len(failed) > max_failed * len(seen):
        raise CrawlFailed(f"{len(failed)} of {len(seen)} fetches failed; rerun to resume.")

    players = {}
    for p in seen:
        v = cache.get(p) or {"f": None, "g": None}
        games = v["g"]
        players[p] = Player(
            p, None, {f for f in v["f"] or [] if f in seen},
            {int(a): Play(*g) for a, g in (games or {}).items()}, games is not None,
        )
    for p in list(players.values()):
        for f in p.friends:
            players[f].friends.add(p.id)
    return Dataset(players, names), len(failed)


def stats(data: Dataset, failed: int = 0) -> dict:
    pub = [p for p in data.players.values() if p.public]
    plays = sum(len(p.games) for p in pub)
    return {
        "source": f"owner's own Steam network, {HOPS} hops, {MAX_FRIENDS} friends per player, {MAX_PLAYERS} players max",
        "players": len(data.players),
        "failed_fetches": failed,
        "public_players": len(pub),
        "friendship_edges": sum(len(p.friends) for p in data.players.values()) // 2,
        "plays": plays,
        "played_plays": sum(1 for p in pub for g in p.games.values() if g.minutes > 0),
        "distinct_games": len({a for p in pub for a in p.games}),
        "median_friends": statistics.median(len(p.friends) for p in data.players.values()),
        "median_games_public": statistics.median(len(p.games) for p in pub) if pub else 0,
    }


def _env(path: Path) -> dict[str, str]:
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        k, sep, v = line.partition("=")
        if sep and not k.lstrip().startswith("#"):
            out[k.strip()] = v.strip().strip("\"'")
    return out


async def main() -> None:
    env = _env(Path(".env"))
    out = Path("data")
    out.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(message)s",
        handlers=[logging.FileHandler(out / "own_network.log", encoding="utf-8"), logging.StreamHandler(sys.stdout)],
    )
    async with httpx.AsyncClient(limits=httpx.Limits(max_connections=CONCURRENCY)) as http:
        try:
            data, failed = await crawl(SteamClient(env["STEAM_API_KEY"], http), env["OWNER_STEAMID"], state=out / "own_network_state.json")
        except CrawlFailed as e:
            log.error("aborted, nothing written: %s", e)
            sys.exit(1)
    save(data, out / "own_network.json")
    s = stats(data, failed)
    Path("results").mkdir(exist_ok=True)
    Path("results/own_network_stats.json").write_text(json.dumps(s, indent=2) + "\n", encoding="utf-8")
    log.info("done: %s", s)


if __name__ == "__main__":
    asyncio.run(main())
