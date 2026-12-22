import asyncio

import pytest

from analysis.own_network import CrawlFailed, crawl, stats
from tests.fakes import FakeClient, sid


class Counting(FakeClient):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.calls = []

    async def friends(self, i):
        self.calls.append(i)
        return await super().friends(i)


def run(client, **kw):
    return asyncio.run(crawl(client, sid(0), **kw))[0]


def tree():
    # owner 0 -> 1,2 ; 1 -> 0,3 ; 2 -> 0,3 ; 3 -> 1,2,4 (hop 2 only knows 4: hop 3, never fetched)
    f = {0: [1, 2], 1: [0, 3], 2: [0, 3], 3: [1, 2, 4]}
    friends = {sid(k): [sid(x) for x in v] for k, v in f.items()}
    games = {sid(0): {1: 10}, sid(1): {1: 5, 2: 0}, sid(2): None, sid(3): {2: 7}, sid(4): {9: 1}}
    return Counting(friends, games)


def test_two_hops_each_player_once_private_stored_not_public():
    c = tree()
    d = run(c)
    assert set(d.players) == {sid(n) for n in range(4)}  # 4 is hop 3
    assert sorted(c.calls) == sorted({sid(n) for n in range(4)})  # once each
    assert not d.players[sid(2)].public and d.players[sid(2)].games == {}
    assert d.players[sid(1)].public and d.players[sid(1)].games[2].minutes == 0
    assert d.players[sid(3)].friends == {sid(1), sid(2)}  # edge to unvisited 4 dropped


def test_private_friend_list_and_failed_calls_do_not_crash():
    from hearsay.steam import SteamError
    c = tree()
    c.friends_of[sid(1)] = None
    c.friends_of[sid(2)] = SteamError("boom")
    d = run(c, max_failed=1.0)
    assert not d.players[sid(2)].public and d.players[sid(2)].games == {}
    assert sid(3) not in d.players  # only reachable through 1 and 2
    assert d.players[sid(1)].friends == {sid(0)}  # symmetric via owner's list


def test_caps():
    c = tree()
    assert len(run(c, max_friends=1).players) == 2  # each keeps only its first friend
    assert len(run(tree(), max_players=3).players) == 3


def test_resume_makes_no_new_calls(tmp_path):
    st = tmp_path / "state.json"
    first = run(tree(), state=st)
    c = tree()
    again = run(c, state=st)
    assert c.calls == []
    assert stats(again) == stats(first)


def test_stats_counts():
    s = stats(run(tree()))
    assert (s["players"], s["public_players"], s["friendship_edges"]) == (4, 3, 4)
    assert (s["plays"], s["played_plays"], s["distinct_games"]) == (4, 3, 2)


def test_failed_fetch_is_counted_and_retried_on_resume(tmp_path):
    from hearsay.steam import SteamError
    st = tmp_path / "state.json"
    c = tree()
    c.friends_of[sid(2)] = SteamError("boom")
    _, failed = asyncio.run(crawl(c, sid(0), state=st, max_failed=1.0))
    assert failed == 1
    c2 = tree()  # Steam recovered
    d, failed = asyncio.run(crawl(c2, sid(0), state=st))
    assert failed == 0 and c2.calls == [sid(2)]  # only the failed one is refetched
    assert d.players[sid(3)].public and sid(3) in d.players[sid(2)].friends


def test_owner_failure_aborts_but_checkpoints(tmp_path):
    from hearsay.steam import SteamError
    c = tree()
    c.friends_of[sid(0)] = SteamError("boom")
    with pytest.raises(CrawlFailed):
        asyncio.run(crawl(c, sid(0), state=tmp_path / "s.json", max_failed=1.0))
    assert (tmp_path / "s.json").exists()


def test_too_many_failures_abort():
    from hearsay.steam import SteamError
    c = tree()
    c.friends_of[sid(2)] = SteamError("boom")
    with pytest.raises(CrawlFailed):
        asyncio.run(crawl(c, sid(0)))
