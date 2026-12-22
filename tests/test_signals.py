import math

import networkx as nx

from hearsay.model import Play, Player
from hearsay.network import EgoView
from hearsay.signals import position, recency, relative_playtime, taste_overlap


def P(games, i="p"):
    return Player(i, None, set(), {a: Play(*g) for a, g in games.items()}, True)


def test_relative_playtime_at_mean_is_one():
    p = P({1: (100, 0), 2: (100, 0)})
    assert math.isclose(relative_playtime(p, 1), 1.0)


def test_relative_playtime_edges():
    p = P({1: (100, 0), 2: (0, 0)})
    assert relative_playtime(p, 2) == 0.0
    assert relative_playtime(p, 99) == 0.0
    assert relative_playtime(P({1: (0, 0)}), 1) == 0.0
    assert relative_playtime(P({}), 1) == 0.0


def test_recency():
    assert recency(Play(100, 0)) == 1.0
    assert recency(Play(100, 100)) == 2.0
    assert recency(Play(0, 0)) == 0.0


def test_taste_overlap():
    a = P({1: (100, 0), 2: (50, 0)})
    assert math.isclose(taste_overlap(a, P({1: (100, 0), 2: (50, 0)})), 1.0)
    assert taste_overlap(a, P({3: (10, 0)})) == 0.0
    assert taste_overlap(a, P({})) == 0.0
    assert taste_overlap(P({}), a) == 0.0
    b = P({1: (10, 0), 3: (70, 0)})
    assert math.isclose(taste_overlap(a, b), taste_overlap(b, a))


def test_taste_overlap_hide_excludes_from_a():
    a = P({1: (100, 0), 2: (50, 0)})
    b = P({1: (100, 0)})
    assert taste_overlap(a, b, hide={1}) == 0.0
    assert taste_overlap(a, b) > 0.0


def test_position():
    g = nx.path_graph(["a", "b", "c"])
    v = EgoView("t", ["a", "b", "c"], g, nx.Graph(), {}, nx.closeness_centrality(g),
                nx.betweenness_centrality(g), {}, {}, {}, {}, {})
    assert 0 <= position(v, "b") <= 1
    assert position(v, "b") > position(v, "a")
    assert position(v, "zzz") == 0.0
