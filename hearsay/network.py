"""Ego network of a target player: friends-only graph and the course-style mixed graph."""
import math
from dataclasses import dataclass

import networkx as nx

from .model import Dataset


@dataclass
class EgoView:
    target: str
    friends: list[str]
    social: nx.Graph
    mixed: nx.Graph
    degree: dict[str, float]
    closeness: dict[str, float]
    betweenness: dict[str, float]
    community: dict[str, int]
    mixed_degree: dict[str, float]
    mixed_closeness: dict[str, float]
    mixed_betweenness: dict[str, float]
    mixed_community: dict[str, int]
    hide: frozenset[int] = frozenset()


def _measures(g: nx.Graph, users: set[str], exact: bool = True):
    if not users:
        return {}, {}, {}, {}
    comm = {}
    for i, c in enumerate(nx.community.louvain_communities(g, seed=1)):
        comm.update({n: i for n in c})
    if exact:
        clo = nx.closeness_centrality(g)
        bet = nx.betweenness_centrality(g, normalized=True)
    else:  # shortcut: sampled betweenness (k=100 sources), exact is minutes at live scale
        clo = {n: nx.closeness_centrality(g, u=n) for n in users}
        bet = nx.betweenness_centrality(g, k=min(100, len(g)), seed=1, normalized=True)
    deg = nx.degree_centrality(g)
    return (
        {n: deg[n] for n in users},
        {n: clo[n] for n in users},
        {n: bet[n] for n in users},
        {n: comm[n] for n in users},
    )


def ego_view(data: Dataset, target: str, max_friends: int = 100, hide: set[int] = frozenset()) -> EgoView:
    hide = frozenset(hide)
    pool = [f for f in data.players[target].friends if f in data.players]
    total = lambda f: sum(p.minutes for p in data.players[f].games.values())  # noqa: E731
    friends = sorted(pool, key=lambda f: (-total(f), f))[:max_friends]
    keep = set(friends)

    social = nx.Graph()
    social.add_nodes_from(friends)
    mixed = nx.Graph()
    mixed.add_nodes_from([target, *friends])
    for f in friends:
        mixed.add_edge(target, f, w=1.0)
        for o in data.players[f].friends & keep:
            social.add_edge(f, o)
            mixed.add_edge(f, o, w=1.0)
    for u in [target, *friends]:
        for appid, play in data.players[u].games.items():
            if play.minutes > 0 and not (u == target and appid in hide):
                mixed.add_edge(u, f"g:{appid}", w=math.log1p(play.minutes))

    s = _measures(social, set(friends))
    m = _measures(mixed, {target, *friends}, exact=False)
    return EgoView(target, friends, social, mixed, *s, *m, hide=hide)
