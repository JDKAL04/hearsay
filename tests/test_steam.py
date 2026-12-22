import asyncio
import logging

import httpx
import pytest

from hearsay.model import Play
from hearsay.steam import NotFound, SteamClient, SteamError, parse_profile

KEY = "SECRETKEY123"


def run(handler, call):
    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await call(SteamClient(KEY, http, backoff=0))

    return asyncio.run(go())


@pytest.mark.parametrize("text,want", [
    ("https://steamcommunity.com/id/gaben/", ("vanity", "gaben")),
    ("https://steamcommunity.com/profiles/76561197960287930", ("id", "76561197960287930")),
    ("76561197960287930", ("id", "76561197960287930")),
    ("  gaben ", ("vanity", "gaben")),
])
def test_parse_profile(text, want):
    assert parse_profile(text) == want


@pytest.mark.parametrize("text", ["hello world!", ""])
def test_parse_profile_rejects(text):
    with pytest.raises(ValueError, match="Paste a Steam profile link"):
        parse_profile(text)


def test_resolve_vanity_and_id():
    def h(req):
        assert req.url.params["vanityurl"] == "gaben"
        assert req.url.params["key"] == KEY
        return httpx.Response(200, json={"response": {"success": 1, "steamid": "76561197960287930"}})

    assert run(h, lambda c: c.resolve("gaben")) == "76561197960287930"
    assert run(h, lambda c: c.resolve("76561197960287930")) == "76561197960287930"


def test_resolve_not_found():
    h = lambda r: httpx.Response(200, json={"response": {"success": 42, "message": "No match"}})
    with pytest.raises(NotFound):
        run(h, lambda c: c.resolve("nobody"))


def test_friends_ok_and_private():
    ok = lambda r: httpx.Response(200, json={"friendslist": {"friends": [{"steamid": "1"}, {"steamid": "2"}]}})
    assert run(ok, lambda c: c.friends("9")) == ["1", "2"]
    assert run(lambda r: httpx.Response(401), lambda c: c.friends("9")) is None


def test_owned_games():
    body = {"response": {"games": [
        {"appid": 10, "name": "A", "playtime_forever": 5, "playtime_2weeks": 2},
        {"appid": 20, "name": "B", "playtime_forever": 0},
    ]}}
    plays, names = run(lambda r: httpx.Response(200, json=body), lambda c: c.owned_games("9"))
    assert plays == {10: Play(5, 2), 20: Play(0, 0)}
    assert names == {10: "A", 20: "B"}


def test_owned_games_private():
    h = lambda r: httpx.Response(200, json={"response": {}})
    assert run(h, lambda c: c.owned_games("9")) is None


def test_names_batches_of_100():
    calls = []

    def h(req):
        ids = req.url.params["steamids"].split(",")
        calls.append(len(ids))
        return httpx.Response(200, json={"response": {"players": [
            {"steamid": i, "personaname": "n" + i} for i in ids]}})

    out = run(h, lambda c: c.names([str(i) for i in range(250)]))
    assert calls == [100, 100, 50]
    assert out["7"] == "n7" and len(out) == 250


def test_retry_then_success():
    n = []

    def h(req):
        n.append(1)
        if len(n) == 1:
            return httpx.Response(429)
        return httpx.Response(200, json={"friendslist": {"friends": []}})

    assert run(h, lambda c: c.friends("9")) == []
    assert len(n) == 2


def test_server_errors_hide_key():
    n = []

    def h(req):
        n.append(1)
        return httpx.Response(500)

    with pytest.raises(SteamError) as e:
        run(h, lambda c: c.friends("9"))
    assert len(n) == 3
    assert KEY not in str(e.value) and KEY not in repr(e.value)


def test_network_error_hides_key():
    def h(req):
        raise httpx.ConnectError("boom " + str(req.url))

    with pytest.raises(SteamError) as e:
        run(h, lambda c: c.friends("9"))
    assert KEY not in str(e.value)


def test_network_error_context_clean():
    def h(req):
        raise httpx.ConnectError("boom " + str(req.url))

    with pytest.raises(SteamError) as e:
        run(h, lambda c: c.friends("9"))
    assert e.value.__cause__ is None and e.value.__context__ is None
    assert KEY not in str(e.value) and KEY not in repr(e.value)


def test_key_not_logged(caplog):
    caplog.set_level(logging.DEBUG)
    caplog.set_level(logging.DEBUG, logger="httpx")
    h = lambda r: httpx.Response(200, json={"friendslist": {"friends": []}})
    run(h, lambda c: c.friends("9"))
    assert KEY not in caplog.text
    assert all(KEY not in r.getMessage() for r in caplog.records)


@pytest.mark.parametrize("call", [
    lambda c: c.resolve("gaben"), lambda c: c.friends("9"),
    lambda c: c.owned_games("9"), lambda c: c.names(["1"]),
])
def test_non_json_raises_steam_error(call):
    with pytest.raises(SteamError):
        run(lambda r: httpx.Response(200, text="<html>nope"), call)


@pytest.mark.parametrize("call,body", [
    (lambda c: c.resolve("gaben"), {"response": {"success": 1}}),
    (lambda c: c.friends("9"), {"friendslist": {"friends": [{}]}}),
    (lambda c: c.owned_games("9"), {"response": {"games": [{"name": "x"}]}}),
    (lambda c: c.names(["1"]), {"response": {"players": [{}]}}),
    (lambda c: c.friends("9"), []),
])
def test_missing_fields_raise_steam_error(call, body):
    with pytest.raises(SteamError):
        run(lambda r: httpx.Response(200, json=body), call)


def test_retry_after_honoured(monkeypatch):
    delays = []

    async def fake_sleep(d):
        delays.append(d)

    monkeypatch.setattr("hearsay.steam.asyncio.sleep", fake_sleep)
    n = []

    def h(req):
        n.append(1)
        if len(n) == 1:
            return httpx.Response(429, headers={"Retry-After": "99"})
        return httpx.Response(200, json={"friendslist": {"friends": []}})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(h)) as http:
            return await SteamClient(KEY, http).friends("9")  # default backoff

    assert asyncio.run(go()) == []
    assert delays == [5]


def test_id_regex_ascii_only():
    with pytest.raises(ValueError):
        parse_profile("\u0661" * 17)


def test_odd_retry_after_cannot_raise(monkeypatch):
    async def fake_sleep(d):
        pass

    monkeypatch.setattr("hearsay.steam.asyncio.sleep", fake_sleep)
    n = []

    def h(req):
        n.append(1)
        if len(n) == 1:
            return httpx.Response(429, headers={"Retry-After": b"\xb2"})  # str.isdigit() is True, int() raises
        return httpx.Response(200, json={"friendslist": {"friends": []}})

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(h)) as http:
            return await SteamClient(KEY, http).friends("9")

    assert asyncio.run(go()) == []
