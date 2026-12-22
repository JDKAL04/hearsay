import logging
import time
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient

import app as appmod
from tests.fakes import FakeClient, sid, world

KEY = "SECRETKEY123"


@pytest.fixture
def api(monkeypatch):
    appmod._hits.clear()
    appmod._daily[:] = [0, 0]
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
    assert r.json()["suggestions"] and all(s["url"].startswith("https://store.steampowered.com/app/") for s in r.json()["suggestions"])
    assert r.headers["cache-control"] == "no-store"


def test_errors(api, monkeypatch):
    tc, fake = api
    monkeypatch.setattr(appmod, "LIMIT", 99)  # this test makes more calls than one IP is allowed
    assert tc.post("/api/recommend", json={"profile": "!!"}).status_code == 400
    assert tc.post("/api/recommend", json={"profile": "nobody-here"}).status_code == 404
    fake["c"] = FakeClient({sid(0): None}, {})
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 422 and r.json()["error"].startswith("Your friend list is private, so there is no one to learn from.")
    fake["c"], _ = world(0, 4)
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 422 and "None of your friends share their game details" in r.json()["error"]
    fake["c"] = FakeClient({sid(0): []}, {sid(0): {1: 5}})
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 422 and "no friends" in r.json()["error"] and "None of" not in r.json()["error"]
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
    codes = [tc.post("/api/recommend", json={"profile": sid(0)}).status_code for _ in range(6)]
    assert appmod.LIMIT == 5 and codes == [200] * 5 + [429]
    # a different forwarded address has its own allowance
    assert tc.post("/api/recommend", json={"profile": sid(0)}, headers={"x-forwarded-for": "9.9.9.9, 1.1.1.1"}).status_code == 200


def test_demo(api):
    tc, _ = api
    r = tc.get("/api/demo")
    j = r.json()
    assert r.status_code == 200 and 6 <= len(j["players"]) <= 8
    assert j["suggestions"] and all(s["friends"] for s in j["suggestions"])
    assert all(s["url"] is None for s in j["suggestions"])  # invented games: no link to a real store page
    assert len({n["community"] for n in j["network"]["nodes"]}) >= 3
    assert tc.get("/api/demo", params={"player": j["players"][-1]["id"]}).status_code == 200
    assert appmod.DEMO_DEFAULT in [p["id"] for p in j["players"]] and j["player"] == appmod.DEMO_DEFAULT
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
    assert tc.get("/api/recommend", params={"profile": sid(0)}).status_code == 404
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.request.url.query == b"" and sid(0) not in str(r.request.url)


def test_privacy_on_success(api, caplog):
    tc, _ = api
    caplog.set_level(logging.DEBUG)
    text = f"https://steamcommunity.com/profiles/{sid(0)}"
    r = tc.post("/api/recommend", json={"profile": text})
    assert r.status_code == 200
    blob = caplog.text + r.text + str(r.headers)
    assert KEY not in blob and text not in blob and sid(0) not in blob


def test_all_friend_calls_failed_is_503(api):
    tc, fake = api
    c, ids = world(3, 0)
    for f in ids:
        c.games[f] = appmod.SteamError("down")
    fake["c"] = c
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 503 and "Steam" in r.json()["error"]


@pytest.mark.slow_timing
def test_slow_visitor_is_503(api, monkeypatch):
    tc, fake = api
    monkeypatch.setattr(appmod.config, "VISITOR_BUDGET", 0.05)
    fake["c"], _ = world()
    fake["c"].delays[sid(0)] = 0.5
    t = time.monotonic()
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 503 and time.monotonic() - t < 0.4


@pytest.mark.slow_timing
def test_slow_friends_skipped_not_fatal(api, monkeypatch):
    tc, fake = api
    monkeypatch.setattr(appmod.config, "FRIEND_BUDGET", 0.1)
    c, ids = world(5, 0)
    c.delays.update({ids[3]: 2, ids[4]: 2})
    fake["c"] = c
    t = time.monotonic()
    r = tc.post("/api/recommend", json={"profile": sid(0)})
    assert r.status_code == 200 and time.monotonic() - t < 1.5
    n = r.json()["counts"]
    assert (n["friends_used"], n["friends_private"]) == (3, 2)


def test_rate_limiter_drops_expired_keys(api):
    tc, _ = api
    appmod._hits["8.8.8.8"] = [time.monotonic() - appmod.WINDOW - 1]
    tc.post("/api/recommend", json={"profile": sid(0)})
    assert "8.8.8.8" not in appmod._hits


def test_static_fallback(api, tmp_path, monkeypatch):
    tc, _ = api
    monkeypatch.setattr(appmod, "DIST", tmp_path)
    assert tc.get("/").status_code == 404  # no index.html yet
    (tmp_path / "index.html").write_text("<p>hi</p>")
    (tmp_path / "api.js").write_text("x")
    page = tc.get("/some/page")
    assert page.text == "<p>hi</p>" and page.headers["cache-control"] == "no-cache"
    assert tc.get("/api.js").text == "x"
    for p in ("/api/nope", "/api", "/api/recommend"):
        r = tc.get(p)
        assert r.status_code == 404 and r.json() == {"error": "Not found."}
    assert tc.get("/../app.py").text == "<p>hi</p>"


def test_daily_cap(api, monkeypatch):
    tc, _ = api
    monkeypatch.setattr(appmod.config, "DAILY_LOOKUP_CAP", 2)
    hdr = lambda n: {"x-forwarded-for": f"7.7.7.{n}"}  # noqa: E731  distinct IPs, so only the global cap can trip
    codes = [tc.post("/api/recommend", json={"profile": sid(0)}, headers=hdr(n)).status_code for n in range(3)]
    assert codes == [200, 200, 503]
    r = tc.post("/api/recommend", json={"profile": sid(0)}, headers=hdr(9))
    assert r.json()["error"] == appmod.DAILY_CAP_MSG and "try the demo" in r.json()["error"]
    assert tc.get("/api/demo").status_code == 200  # the demo never spends Steam calls
    appmod._daily[0] -= 1  # a new day resets the count
    assert tc.post("/api/recommend", json={"profile": sid(0)}, headers=hdr(10)).status_code == 200


def test_ip_limited_requests_do_not_spend_daily_cap(api):
    tc, _ = api
    for _ in range(8):
        tc.post("/api/recommend", json={"profile": sid(0)})
    assert appmod._daily[1] == appmod.LIMIT


def test_security_headers_and_no_openapi(api):
    tc, _ = api
    for r in (tc.get("/api/demo"), tc.get("/nowhere")):
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["referrer-policy"] == "strict-origin-when-cross-origin"
        assert r.headers["x-frame-options"] == "DENY"
    assert "openapi" not in tc.get("/openapi.json").text  # falls through to the site, no schema


def test_hashed_assets_are_immutable(api, tmp_path, monkeypatch):
    tc, _ = api
    monkeypatch.setattr(appmod, "DIST", tmp_path)
    (tmp_path / "index.html").write_text("<p>hi</p>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app-abc.js").write_text("x")
    (tmp_path / "favicon.svg").write_text("y")
    assert tc.get("/assets/app-abc.js").headers["cache-control"] == "public, max-age=31536000, immutable"
    assert "immutable" not in tc.get("/favicon.svg").headers.get("cache-control", "")
    assert tc.get("/").headers["cache-control"] == "no-cache"
