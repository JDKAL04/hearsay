import asyncio

import pytest

from hearsay.config import LIVE_METHOD, PARAMS
from hearsay.lookup import NoFriendData, NoFriends, PrivateFriendList, live_lookup, result_json
from hearsay.steam import SteamError
from tests.fakes import FakeClient, sid, world


def run(c, profile=sid(0)):
    return asyncio.run(live_lookup(c, profile))


def test_private_friend_list():
    with pytest.raises(PrivateFriendList):
        run(FakeClient({sid(0): None}, {}))


def test_ten_friends_seven_private():
    c, ids = world(3, 7)
    data = run(c)
    assert next(iter(data.players)) == sid(0)
    out = result_json(data, sid(0), LIVE_METHOD, PARAMS)
    assert out["counts"]["friends_total"] == 10
    assert out["counts"]["friends_private"] == 7
    assert out["counts"]["friends_used"] == 3
    assert {s["appid"] for s in out["suggestions"]} == {2, 3}
    assert all(s["friends"] and s["url"].endswith(f"/app/{s['appid']}") for s in out["suggestions"])
    assert out["suggestions"][0]["name"].startswith("Game ")
    assert len(out["network"]["nodes"]) == 10 and out["method"] == LIVE_METHOD


def test_all_private():
    c, _ = world(0, 5)
    with pytest.raises(NoFriendData):
        run(c)


def test_friend_errors_count_as_private():
    c, ids = world(3, 0)
    c.games[ids[0]] = SteamError("boom")
    c.friends_of[ids[1]] = SteamError("boom")
    out = result_json(run(c), sid(0), LIVE_METHOD, PARAMS)
    assert out["counts"]["friends_private"] == 2 and out["counts"]["friends_used"] == 1


def test_visitor_owned_games_error_propagates():
    c, _ = world()
    c.games[sid(0)] = SteamError("down")
    with pytest.raises(SteamError):
        run(c)


def test_private_visitor_library_still_recommends():
    c, _ = world(3, 0)
    c.games[sid(0)] = None
    out = result_json(run(c), sid(0), LIVE_METHOD, PARAMS)
    assert out["counts"]["target_library"] == "private" and out["suggestions"]


def test_150_friends_counts():
    c, ids = world(150, 0)
    out = result_json(run(c), sid(0), LIVE_METHOD, PARAMS)
    n = out["counts"]
    assert n["friends_total"] == 150 and n["friends_not_fetched"] == 50
    assert n["friends_total"] == n["friends_used"] + n["friends_private"] + n["friends_not_fetched"]


def test_visitor_with_no_friends():
    with pytest.raises(NoFriends):
        run(FakeClient({sid(0): []}, {sid(0): {1: 5}}))
