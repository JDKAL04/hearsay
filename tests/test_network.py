import pytest
from hearsay.model import Dataset, Play, Player
from hearsay.network import ego_view


def make(minutes=None):
    minutes = minutes or {}
    links = {"T": "ABCDE", "A": "TBCD", "B": "TAC", "C": "TAB", "D": "TA", "E": "T", "F": ""}
    players = {
        i: Player(i, i, set(f), {1: Play(minutes.get(i, 10), 0), 2: Play(5, 0)}, True)
        for i, f in links.items()
    }
    return Dataset(players)


def test_social_graph_and_measures():
    v = ego_view(make(), "T")
    assert set(v.social.nodes) == set("ABCDE")
    assert {frozenset(e) for e in v.social.edges} == {frozenset(p) for p in ["AB", "AC", "BC", "AD"]}
    assert "T" not in v.social
    assert v.betweenness["A"] > v.betweenness["B"]
    assert v.degree["E"] == 0
    assert v.community["B"] == v.community["C"] != v.community["E"]  # modularity prefers {A,D},{B,C}


def test_hide_only_affects_mixed():
    v = ego_view(make(), "T", hide={1})
    assert not v.mixed.has_edge("T", "g:1") and v.mixed.has_edge("T", "g:2")
    assert v.mixed.has_edge("A", "g:1")
    assert v.hide == frozenset({1})
    assert v.mixed["T"]["A"]["w"] == 1.0 and v.mixed["T"]["g:2"]["w"] > 1.0
    assert set(v.mixed_degree) == set("TABCDE")


def test_max_friends_keeps_most_played():
    v = ego_view(make({"A": 1, "B": 500, "C": 300, "D": 2}), "T", max_friends=2)
    assert v.friends == ["B", "C"] and set(v.social.nodes) == {"B", "C"}


def test_no_friends():
    v = ego_view(make(), "F")
    assert v.friends == [] and v.community == {} and v.degree == {}


def test_zero_minute_game_not_in_mixed():
    d = make()
    d.players["A"].games[99] = Play(0, 0)
    v = ego_view(d, "T")
    assert "g:99" not in v.mixed


@pytest.mark.slow_timing
def test_mixed_measures_are_fast():
    import time

    import numpy as np

    rng = np.random.default_rng(0)
    ids = [f"p{i}" for i in range(101)]
    players = {
        i: Player(i, i, set(ids) - {i} if i == "p0" else {"p0"}, {
            int(a): Play(int(rng.integers(1, 500)), 0) for a in rng.choice(4000, 200, replace=False)
        }, True)
        for i in ids
    }
    t = time.time()
    v = ego_view(Dataset(players), "p0")
    v.mixed_closeness  # lazy: time the first use too
    assert time.time() - t < 5
    users = set(ids)
    assert set(v.mixed_closeness) == users and set(v.mixed_betweenness) == users


def test_mixed_measures_are_lazy():
    v = ego_view(make(), "T", hide={1})
    assert "mixed_degree" not in vars(v)
    assert set(v.mixed_community) == set("TABCDE")
    assert {"mixed_degree", "mixed_closeness", "mixed_betweenness", "mixed_community"} <= set(vars(v))
