"""Live lookup of a visitor's friend network, and the JSON the site draws from."""
import asyncio

from . import config
from .model import Dataset, Player
from .network import ego_view
from .recommend import Params, recommend
from .steam import SteamClient, SteamError

CONCURRENCY = 16


class PrivateFriendList(Exception):
    pass


class NoFriends(Exception):
    pass


class NoFriendData(Exception):
    pass


async def _within(coro, seconds: float):
    try:
        return await asyncio.wait_for(coro, seconds)
    except asyncio.TimeoutError:
        raise SteamError("Steam took too long to answer.") from None


async def live_lookup(client: SteamClient, profile: str, max_friends: int = 100) -> Dataset:
    """The visitor comes first in `players`. Errors from the visitor's own calls propagate.

    Friends still unanswered when config.FRIEND_BUDGET runs out are skipped and counted
    in `friends_private` (public=False), like friends whose calls fail.
    """

    async def mine_calls():
        target = await client.resolve(profile)
        ids = await client.friends(target)
        if ids is None:
            raise PrivateFriendList
        if not ids:
            raise NoFriends
        return target, ids, await client.owned_games(target)  # None: private, or owns nothing

    target, ids, mine = await _within(mine_calls(), config.VISITOR_BUDGET)
    sem = asyncio.Semaphore(CONCURRENCY)

    async def one(fid: str):
        async with sem:
            try:
                got = await client.owned_games(fid)
                fr = await client.friends(fid) if got else None
            except SteamError:
                return fid, None, set(), True
            return fid, got, set(fr or []), False

    # shortcut: first max_friends of Steam's list, not the most active ones; rank by playtime needs every library
    kept_ids = ids[:max_friends]
    tasks = {f: asyncio.ensure_future(one(f)) for f in kept_ids}
    _, pending = await asyncio.wait(tasks.values(), timeout=config.FRIEND_BUDGET) if tasks else (None, set())
    for t in pending:
        t.cancel()
    await asyncio.gather(*pending, return_exceptions=True)
    fetched = [t.result() if t not in pending else (f, None, set(), True) for f, t in tasks.items()]

    players = {target: Player(target, None, set(ids), mine[0] if mine else {}, mine is not None and bool(mine[0]))}
    names = dict(mine[1]) if mine else {}
    for fid, got, fr, _ in fetched:
        players[fid] = Player(fid, None, fr, got[0] if got else {}, got is not None)
        if got:
            names.update(got[1])
    kept = set(kept_ids)
    for f in kept:
        for o in players[f].friends & kept:
            players[o].friends.add(f)
    try:
        label = await _within(client.names(sorted(kept)), config.NAMES_BUDGET)
    except SteamError:
        label = {}
    for f in kept:
        players[f].name = label.get(f) or None
    if fetched and all(failed for *_, failed in fetched):
        raise SteamError("Steam stopped answering during the lookup.")
    if not any(players[f].public for f in kept):
        raise NoFriendData
    return Dataset(players, names)


def _hours(minutes: int) -> float:
    return round(minutes / 60, 1)


def result_json(data: Dataset, target: str, method: str, params: Params) -> dict:
    view = ego_view(data, target)
    name = lambda f: data.players[f].name or "A friend"  # noqa: E731
    suggestions = [
        {
            "appid": s.appid,
            "name": data.game_names.get(s.appid, f"App {s.appid}"),
            "score": s.score,
            "url": f"https://store.steampowered.com/app/{s.appid}",
            "friends": [
                {"name": name(r.friend), "hours": _hours(r.minutes), "recent_hours": _hours(r.recent)}
                for r in sorted(s.friends, key=lambda r: -r.weight)
            ],
        }
        for s in recommend(method, data, view, 10, params)
    ]
    nodes = [
        {
            "id": f, "name": name(f), "public": data.players[f].public,
            "degree": view.degree[f], "closeness": view.closeness[f],
            "betweenness": view.betweenness[f], "community": view.community[f],
        }
        for f in view.friends
    ]
    pool = [data.players[f] for f in data.players[target].friends if f in data.players]
    total = len(data.players[target].friends)
    # friends_total = friends_used + friends_private + friends_not_fetched
    counts = {
        "friends_total": total,
        "friends_not_fetched": total - len(pool),
        "friends_used": sum(data.players[f].public for f in view.friends),
        "friends_private": sum(not p.public for p in pool),
    }
    if not data.players[target].public:
        counts["target_library"] = "private"
    return {
        "suggestions": suggestions,
        "network": {"nodes": nodes, "edges": [list(e) for e in view.social.edges]},
        "counts": counts,
        "method": method,
    }
