"""Steam Web API client. The API key travels as a query parameter and is never put in errors."""
import asyncio
import re
from typing import Literal

import httpx

from .model import Play

BASE = "https://api.steampowered.com"
_MSG = "Paste a Steam profile link, a custom URL name or a 17-digit SteamID."
_ID = re.compile(r"\d{17}")
_URL = re.compile(r"(?:^|/)(id|profiles)/([^/?#\s]+)")
_VANITY = re.compile(r"[A-Za-z0-9_-]{2,32}")


class SteamError(Exception):
    pass


class PrivateProfile(SteamError):
    pass


class NotFound(SteamError):
    pass


def parse_profile(text: str) -> tuple[Literal["id", "vanity"], str]:
    text = text.strip()
    if _ID.fullmatch(text):
        return "id", text
    if m := _URL.search(text):
        kind, val = m.groups()
        if kind == "profiles" and _ID.fullmatch(val):
            return "id", val
        if kind == "id" and _VANITY.fullmatch(val):
            return "vanity", val
    elif _VANITY.fullmatch(text):
        return "vanity", text
    raise ValueError(_MSG)


class SteamClient:
    def __init__(self, key: str, http: httpx.AsyncClient, backoff: float = 0.5):
        self._key = key
        self._http = http
        self._backoff = backoff

    async def _get(self, path: str, params: dict, ok: tuple[int, ...] = ()) -> httpx.Response:
        params = {**params, "key": self._key}
        for attempt in range(3):
            try:
                r = await self._http.get(f"{BASE}/{path}", params=params, timeout=10)
            except httpx.HTTPError as e:
                # the exception text can embed the URL, and the URL holds the key
                raise SteamError(f"Steam request failed ({type(e).__name__})") from None
            if r.status_code in ok or r.is_success:
                return r
            if (r.status_code == 429 or r.status_code >= 500) and attempt < 2:
                await asyncio.sleep(self._backoff * 2**attempt)
                continue
            raise SteamError(f"Steam returned HTTP {r.status_code}")

    async def resolve(self, profile: str) -> str:
        kind, value = parse_profile(profile)
        if kind == "id":
            return value
        r = await self._get("ISteamUser/ResolveVanityURL/v1", {"vanityurl": value})
        resp = r.json().get("response", {})
        if resp.get("success") != 1:
            raise NotFound("No Steam profile matches that name.")
        return resp["steamid"]

    async def friends(self, steamid: str) -> list[str] | None:
        r = await self._get(
            "ISteamUser/GetFriendList/v1", {"steamid": steamid, "relationship": "friend"}, ok=(401,)
        )
        if r.status_code == 401:
            return None
        return [f["steamid"] for f in r.json().get("friendslist", {}).get("friends", [])]

    async def owned_games(self, steamid: str) -> tuple[dict[int, Play], dict[int, str]] | None:
        r = await self._get(
            "IPlayerService/GetOwnedGames/v1",
            {"steamid": steamid, "include_appinfo": 1, "include_played_free_games": 1},
        )
        games = r.json().get("response", {}).get("games")
        if games is None:
            return None
        plays = {g["appid"]: Play(g.get("playtime_forever", 0), g.get("playtime_2weeks", 0)) for g in games}
        return plays, {g["appid"]: g["name"] for g in games if "name" in g}

    async def names(self, ids: list[str]) -> dict[str, str]:
        out: dict[str, str] = {}
        for i in range(0, len(ids), 100):
            r = await self._get(
                "ISteamUser/GetPlayerSummaries/v2", {"steamids": ",".join(ids[i : i + 100])}
            )
            for p in r.json().get("response", {}).get("players", []):
                out[p["steamid"]] = p.get("personaname", "")
        return out
