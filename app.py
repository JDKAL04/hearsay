"""FastAPI app: live lookup, demo, and the built site."""
import os
import time
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from hearsay import config
from hearsay.demo import demo_network
from hearsay.lookup import NoFriends, NoFriendData, PrivateFriendList, live_lookup, result_json
from hearsay.steam import _MSG, NotFound, SteamClient, SteamError, parse_profile

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
DIST = Path(__file__).parent / "web" / "dist"
LIMIT, WINDOW = 5, 600
DAILY_CAP_MSG = "Hearsay has used its share of Steam lookups for today — try the demo, or come back tomorrow."
DEMO_DEFAULT = "76561190051"  # a well-connected demo player with several friend groups
_hits: dict[str, list[float]] = {}  # shortcut: per-instance memory, so serverless instances don't share it
_daily = [0, 0]  # [UTC day number, live lookups so far that day]; also per instance


@asynccontextmanager
async def steam_client(key: str):
    async with httpx.AsyncClient() as http:
        yield SteamClient(key, http)


def _err(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


class Lookup(BaseModel):
    profile: str = Field(max_length=300)


@app.exception_handler(RequestValidationError)
async def bad_body(request: Request, exc: RequestValidationError):
    return _err(400, _MSG)  # nothing from the input is echoed


@app.middleware("http")
async def no_store(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    if request.url.path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


def _limited(request: Request) -> JSONResponse | None:
    # The per-IP key trusts the first x-forwarded-for entry, which holds only because Vercel
    # overwrites that header at its edge; behind any other proxy a client could spoof it.
    fwd = request.headers.get("x-forwarded-for", "")
    ip = fwd.split(",")[0].strip() or (request.client.host if request.client else "?")
    now = time.monotonic()
    for k in list(_hits):  # drop expired entries so the dict can't grow without bound
        _hits[k] = [t for t in _hits[k] if now - t < WINDOW]
        if not _hits[k]:
            del _hits[k]
    if len(_hits.get(ip, [])) >= LIMIT:
        return _err(429, "That's a lot of lookups. Try again in a few minutes.")
    day = int(time.time() // 86400)
    if _daily[0] != day:
        _daily[:] = [day, 0]
    if _daily[1] >= config.DAILY_LOOKUP_CAP:  # protects the owner's Steam key quota from one heavy user
        return _err(503, DAILY_CAP_MSG)
    _daily[1] += 1
    _hits.setdefault(ip, []).append(now)
    return None


@app.post("/api/recommend")  # POST so the profile stays out of URLs and request logs
async def recommend_live(request: Request, body: Lookup):
    key = os.environ.get("STEAM_API_KEY")
    if not key:
        return _err(503, "The lookup isn't set up on this server.")
    if (limited := _limited(request)) is not None:
        return limited
    try:
        parse_profile(body.profile)
    except ValueError as e:  # parse_profile's sentence only
        return _err(400, str(e))
    try:
        async with steam_client(key) as client:
            data = await live_lookup(client, body.profile)
    except NotFound as e:
        return _err(404, str(e))
    except PrivateFriendList:
        return _err(422, "Your friend list is private, so there is no one to learn from. "
                         "Make it public in Steam's privacy settings, or try the demo.")
    except NoFriends:
        return _err(422, "You have no friends on Steam to learn from yet. Add some, or try the demo.")
    except NoFriendData:
        return _err(422, "None of your friends share their game details, so there is nothing to recommend from yet.")
    except SteamError:
        return _err(503, "Steam isn't answering right now. Try again in a moment.")
    return await run_in_threadpool(result_json, data, next(iter(data.players)), config.LIVE_METHOD, config.PARAMS)


@lru_cache(maxsize=1)
def _demo():
    data = demo_network()
    ok = [i for i, p in data.players.items() if p.public and p.games]
    return data, ok[:: max(1, len(ok) // 7)][:8]


@lru_cache(maxsize=16)
def _demo_result(player: str) -> dict:
    out = result_json(_demo()[0], player, config.LIVE_METHOD, config.PARAMS)
    for s in out["suggestions"]:
        s["url"] = None  # invented games: their appids belong to real store pages
    return out


@app.get("/api/demo")
def demo(player: str | None = None):
    data, ids = _demo()
    if player is None:
        player = DEMO_DEFAULT
    elif player not in ids:
        return _err(400, "Pick one of the demo players.")
    return {**_demo_result(player), "player": player, "players": [{"id": i, "name": data.players[i].name} for i in ids]}


@app.get("/{path:path}")
def site(path: str):
    if path == "api" or path.startswith("api/"):
        return _err(404, "Not found.")
    index = DIST / "index.html"
    if not index.is_file():
        return _err(404, "Not found.")
    f = (DIST / path).resolve()
    if path and f.is_file() and f.is_relative_to(DIST.resolve()):
        if path.startswith("assets/"):  # Vite hashes these names, so they never change
            return FileResponse(f, headers={"Cache-Control": "public, max-age=31536000, immutable"})
        return FileResponse(f)
    return FileResponse(index, headers={"Cache-Control": "no-cache"})  # hashed assets change on each build
