import logging
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

import app as appmod
from tests.fakes import FakeClient, sid, world

KEY = "SECRETKEY123"


@pytest.fixture
def api(monkeypatch):
    appmod._hits.clear()
    monkeypatch.setenv("STEAM_API_KEY", KEY)
    fake = {"c": world(3, 7)[0]}

    @asynccontextmanager
    async def client(key):
        assert key == KEY
        yield fake["c"]

    monkeypatch.setattr(appmod, "steam_client", client)
    return TestClient(appmod.app), fake


def test_recommend_ok(api):
    tc, _ = api
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 200 and r.json()["counts"]["friends_private"] == 7
    assert r.headers["cache-control"] == "no-store"


def test_errors(api):
    tc, fake = api
    assert tc.post("/api/recommend", json={"profile": "!!"}).status_code == 400
    assert tc.post("/api/recommend", json={"profile": "nobody-here"}).status_code == 404
    fake["c"] = FakeClient({sid(0): None}, {})
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 422 and r.json()["error"].startswith("Your friend list is private, so there is no one to learn from.")
    fake["c"], _ = world(0, 4)
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 422 and "None of your friends share their game details" in r.json()["error"]
    fake["c"], _ = world()
    fake["c"].games[sid(0)] = appmod.SteamError("down")
    assert tc.post("/api/recommend", json={"profile": sid(0)}).status_code == 503


def test_missing_key(api, monkeypatch):
    tc, _ = api
    monkeypatch.delenv("STEAM_API_KEY")
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 503 and r.json()["error"] == "The lookup isn't set up on this server."
    assert tc.get("/api/demo").status_code == 200


def test_rate_limit(api):
    tc, _ = api
    codes = [tc.post("/api/recommend", json={"profile": sid(0)}).status_code for _ in range(11)]
    assert codes[:10] == [200] * 10 and codes[10] == 429
    # a different forwarded address has its own allowance
    assert tc.post("/api/recommend", json={"profile": sid(0)}, headers={"x-forwarded-for": "9.9.9.9, 1.1.1.1"}).status_code == 200


def test_demo(api):
    tc, _ = api
    r = tc.get("/api/demo")
    j = r.json()
    assert r.status_code == 200 and 6 <= len(j["players"]) <= 8
    assert j["suggestions"] and all(s["friends"] for s in j["suggestions"])
    assert len({n["community"] for n in j["network"]["nodes"]}) >= 3
    assert tc.get("/api/demo", params={"player": j["players"][-1]["id"]}).status_code == 200
    assert appmod.DEMO_DEFAULT in [p["id"] for p in j["players"]]
    assert tc.get("/api/demo", params={"player": "1"}).status_code == 400


def test_no_key_or_id_in_output_or_logs(api, caplog):
    tc, fake = api
    caplog.set_level(logging.DEBUG)
    bad = "76561198123456789"
    fake["c"] = FakeClient({}, {})
    outs = [tc.post("/api/recommend", json={"profile": p}) for p in (bad, "https://steamcommunity.com/id/zz%$", sid(0))]
    outs.append(tc.post("/api/recommend", json={"profile": sid(0)}))
    blob = caplog.text + "".join(o.text + str(o.headers) for o in outs)
    assert KEY not in blob and bad not in blob and sid(0) not in blob


def test_body_validation_and_no_profile_in_url(api):
    tc, _ = api
    for body in ({}, {"profile": ""}, {"profile": "x" * 301}, {"profile": 5}):
        r = tc.post("/api/recommend", json=body)
        assert r.status_code == 400 and r.json()["error"].startswith("Paste a Steam profile link")
    assert tc.get("/api/recommend", params={"profile": sid(0)}).status_code == 405
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.request.url.query == b"" and sid(0) not in str(r.request.url)
