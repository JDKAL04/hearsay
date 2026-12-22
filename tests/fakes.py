import asyncio

from hearsay.model import Play
from hearsay.steam import NotFound, SteamError, parse_profile


def sid(n: int) -> str:
    return f"7656119{n:010d}"


class FakeClient:
    """friends_of: id -> list | None; games: id -> {appid: minutes} | None | Exception."""

    def __init__(self, friends_of, games, vanity=None, delays=None):
        self.friends_of, self.games, self.vanity = friends_of, games, vanity or {}
        self.delays = delays or {}  # id -> seconds slept in owned_games

    async def resolve(self, profile):
        kind, val = parse_profile(profile)
        if kind == "id":
            return val
        if val in self.vanity:
            return self.vanity[val]
        raise NotFound("No Steam profile matches that name.")

    async def friends(self, i):
        v = self.friends_of.get(i, [])
        if isinstance(v, Exception):
            raise v
        return v

    async def owned_games(self, i):
        await asyncio.sleep(self.delays.get(i, 0))
        v = self.games.get(i)
        if isinstance(v, Exception):
            raise v
        if v is None:
            return None
        return {a: Play(m, 0) for a, m in v.items()}, {a: f"Game {a}" for a in v}

    async def names(self, ids):
        return {i: f"Friend{i[-2:]}" for i in ids}


def world(public=3, private=7, mine=None, mine_games=None):
    """Visitor sid(0) with `public`+`private` friends; the public ones play games 1-3."""
    ids = [sid(n) for n in range(1, public + private + 1)]
    games = {sid(0): mine_games if mine_games is not None else {1: 100}}
    for n, f in enumerate(ids):
        games[f] = {1: 300, 2 + n % 2: 600, 3: 50} if n < public else None
    return FakeClient({sid(0): ids, **{f: [sid(0)] for f in ids}}, games), ids
