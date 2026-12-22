import networkx as nx

from hearsay.demo import demo_network


def graph(d):
    g = nx.Graph()
    g.add_nodes_from(d.players)
    g.add_edges_from((p.id, f) for p in d.players.values() for f in p.friends)
    return g


def test_demo_is_deterministic():
    assert demo_network(7) == demo_network(7)
    assert demo_network(8) != demo_network(7)


def test_demo_structure():
    d = demo_network(7)
    assert len(d.players) == 60
    for p in d.players.values():
        assert all(p.id in d.players[f].friends for f in p.friends)
        assert p.id not in p.friends
        assert set(p.games) <= set(d.game_names)
        if p.games:
            assert len(d.played(p.id)) >= 5
    assert len(nx.community.louvain_communities(graph(d), seed=1)) >= 3
    assert any(not p.public and not p.games for p in d.players.values())


def test_demo_tastes_cluster():
    d = demo_network(7)
    groups = nx.community.louvain_communities(graph(d), seed=1)
    group_of = {n: i for i, c in enumerate(groups) for n in c}
    ids = [i for i in d.players if d.played(i)]

    def jac(a, b):
        x, y = d.played(a), d.played(b)
        return len(x & y) / len(x | y)

    within = [jac(a, b) for k, a in enumerate(ids) for b in ids[k + 1:] if group_of[a] == group_of[b]]
    across = [jac(a, b) for k, a in enumerate(ids) for b in ids[k + 1:] if group_of[a] != group_of[b]]
    assert sum(within) / len(within) > sum(across) / len(across)


def test_live_config_matches_tuned_results():
    import json
    from pathlib import Path

    from hearsay import config

    byu = json.loads((Path(__file__).parent.parent / "results" / "byu.json").read_text(encoding="utf-8"))
    assert config.LIVE_METHOD == byu["live_method"]
    assert config.PARAMS.restart == byu["params"]["restart"]
