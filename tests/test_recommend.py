import warnings

import pytest

from hearsay.model import Dataset, Play, Player
from hearsay.network import ego_view
from hearsay.recommend import EXPLAINABLE, METHODS, Params, popularity_counts, recommend


def world():
    """T owns 1,2 (and 3 unplayed); friends A-E play various games 10..14."""
    links = {"T": "ABCDE", "A": "TBCD", "B": "TAC", "C": "TAB", "D": "TA", "E": "T"}
    games = {
        "T": {1: Play(100, 0), 2: Play(50, 0), 3: Play(0, 0)},
        "A": {1: Play(100, 0), 10: Play(300, 30), 11: Play(60, 0), 3: Play(20, 0)},
        "B": {10: Play(120, 0), 12: Play(200, 0)},
        "C": {10: Play(90, 0), 13: Play(10, 0)},
        "D": {12: Play(40, 0), 14: Play(0, 0)},
        "E": {2: Play(500, 0)},
    }
    return Dataset({i: Player(i, i, set(f), games[i], True) for i, f in links.items()})


@pytest.mark.parametrize("method", METHODS)
def test_basic_contract(method):
    d = world()
    v = ego_view(d, "T")
    out = recommend(method, d, v, k=3)
    assert 0 < len(out) <= 3
    scores = [s.score for s in out]
    assert scores == sorted(scores, reverse=True)
    assert not {s.appid for s in out} & {1, 2, 3}


def test_hidden_game_is_candidate():
    d = world()
    v = ego_view(d, "T", hide={1})
    ids = {s.appid for s in recommend("friend_popularity", d, v, k=50)}
    assert 1 in ids and 2 not in ids and 3 not in ids


def test_friend_popularity_counts_friends():
    d = world()
    out = recommend("friend_popularity", d, ego_view(d, "T"), k=10)
    assert out[0].appid == 10 and out[0].score == 3
    assert next(s for s in out if s.appid == 13).score == 1
    assert 14 not in {s.appid for s in out}  # zero minutes is not played


def test_global_popularity_uses_counts():
    d = world()
    pop = popularity_counts(d)
    assert pop[10] == 3 and 14 not in pop
    out = recommend("global_popularity", d, ego_view(d, "T"), k=2)
    assert out[0].appid == 10 and out[0].friends == []


def test_overlap_boosts_similar_friend():
    # X and Y play game 9 identically; X shares T's taste, Y shares none
    mk = lambda i, g: Player(i, i, {"T"} if i != "T" else {"X", "Y"}, g, True)  # noqa: E731
    d = Dataset({
        "T": mk("T", {1: Play(100, 0)}),
        "X": mk("X", {1: Play(100, 0), 9: Play(100, 0), 20: Play(1, 0)}),
        "Y": mk("Y", {2: Play(100, 0), 8: Play(100, 0), 20: Play(1, 0)}),
    })
    # same hours, so game 9 (X) vs game 8 (Y)
    v = ego_view(d, "T")
    on = {s.appid: s.score for s in recommend("playtime_weighted", d, v, k=10, params=Params(a=0.1))}
    assert on[9] > on[8]
    off = {s.appid: s.score for s in recommend("playtime_weighted", d, v, k=10, params=Params(a=0.1, overlap=False))}
    assert off[9] == pytest.approx(off[8])


def test_course_formula_literal():
    # Literals computed independently with networkx on a hand-built mixed graph (see report):
    # game 10 = sum over A,B,C of closeness + 0.7*degree + betweenness (no friend shares T's community)
    d = world()
    out = {x.appid: x for x in recommend("course_formula", d, ego_view(d, "T"), k=20)}
    assert out[10].score == pytest.approx(3.780330, abs=1e-6)
    assert out[11].score == pytest.approx(1.638384, abs=1e-6)  # A alone
    assert {r.friend for r in out[10].friends} == set("ABC")
    assert sum(r.weight for r in out[10].friends) == pytest.approx(3.780330, abs=1e-6)


def test_playtime_weighted_literal():
    # Independent route: per-friend terms from plain math/networkx on the friends-only graph.
    d = world()
    out = {x.appid: x for x in recommend("playtime_weighted", d, ego_view(d, "T"), k=20)}
    assert out[10].score == pytest.approx(2.826445, abs=1e-6)
    w = {r.friend: r.weight for r in out[10].friends}
    assert w["A"] == pytest.approx(1.945357, abs=1e-6)
    assert w["B"] == pytest.approx(0.370995, abs=1e-6)
    assert w["C"] == pytest.approx(0.510093, abs=1e-6)


@pytest.mark.slow_timing
def test_speed_100_friends_300_games():
    import random
    import time

    rnd = random.Random(0)
    ids = ["T"] + [f"p{i}" for i in range(100)]
    games = lambda: {a: Play(rnd.randint(1, 500), rnd.randint(0, 20)) for a in rnd.sample(range(4000), 300)}  # noqa: E731
    d = Dataset({i: Player(i, i, set(ids) - {i} if i == "T" else {"T"}, games(), True) for i in ids})
    v = ego_view(d, "T")
    v.mixed_degree  # the lazy mixed measures are view-building cost, timed in test_network
    for m in METHODS:
        t = time.time()
        assert recommend(m, d, v, k=10)
        assert time.time() - t < 3, m


def test_k_zero_and_frozen_params():
    d = world()
    assert recommend("friend_popularity", d, ego_view(d, "T"), k=-1) == []
    with pytest.raises(Exception):
        Params().a = 1


@pytest.mark.parametrize("method", EXPLAINABLE)
def test_explainable_have_reasons(method):
    d = world()
    out = recommend(method, d, ego_view(d, "T"), k=10)
    for s in out:
        assert s.friends
        w = [r.weight for r in s.friends]
        assert w == sorted(w, reverse=True)


@pytest.mark.parametrize("method", METHODS)
def test_target_without_played_games(method):
    d = world()
    d.players["T"].games = {3: Play(0, 0)}
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        v = ego_view(d, "T")
        out = recommend(method, d, v, k=5)
    assert out


def test_ppr_matches_networkx():
    pytest.importorskip("scipy")
    import networkx as nx

    from hearsay.demo import demo_network
    from hearsay.recommend import personalized_pagerank

    d = demo_network()
    target = sorted(d.players)[0]
    v = ego_view(d, target)
    mine = personalized_pagerank(v, 0.15)
    ref = nx.pagerank(v.mixed, alpha=0.85, personalization={target: 1}, weight="w", tol=1e-10, max_iter=1000)
    assert set(mine) == set(ref)
    assert max(abs(mine[n] - ref[n]) for n in ref) < 1e-6
