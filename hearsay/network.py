"""Ego network of a target player: friends-only graph and the course-style mixed graph."""
import math
from dataclasses import dataclass

import networkx as nx

from .model import Dataset


_MIXED = ("mixed_degree", "mixed_closeness", "mixed_betweenness", "mixed_community")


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
    mixed_degree: dict[str, float] | None = None
    mixed_closeness: dict[str, float] | None = None
    mixed_betweenness: dict[str, float] | None = None
    mixed_community: dict[str, int] | None = None
    hide: frozenset[int] = frozenset()

    def __post_init__(self):
        for n in _MIXED:
            if getattr(self, n) is None:
                delattr(self, n)  # the mixed measures are slow; __getattr__ computes them on first use

    # note: the dataclass __eq__ and __repr__ read every field, so they trigger the lazy mixed computation
    def __getattr__(self, name):
        if name not in _MIXED:
            raise AttributeError(name)
        for n, m in zip(_MIXED, _measures(self.mixed, {self.target, *self.friends}, exact=False)):
            setattr(self, n, m)
        return self.__dict__[name]


for _n in _MIXED:
    delattr(EgoView, _n)  # drop the class-level None defaults so a missing value reaches __getattr__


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
        for o in sorted(data.players[f].friends & keep):  # set order varies per process; Louvain depends on it
            social.add_edge(f, o)
            mixed.add_edge(f, o, w=1.0)
    for u in [target, *friends]:
        for appid, play in data.players[u].games.items():
            if play.minutes > 0 and not (u == target and appid in hide):
                mixed.add_edge(u, f"g:{appid}", w=math.log1p(play.minutes))

    s = _measures(social, set(friends))
    return EgoView(target, friends, social, mixed, *s, hide=hide)
