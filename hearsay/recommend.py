"""The five recommenders. Each returns ranked games with the friends that explain them."""
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from .model import Dataset
from .network import EgoView
from .signals import position, recency, relative_playtime, taste_overlap

METHODS = ("global_popularity", "friend_popularity", "course_formula", "playtime_weighted", "personalized_pagerank")
EXPLAINABLE = ("course_formula", "playtime_weighted", "personalized_pagerank")


@dataclass
class FriendReason:
    friend: str
    minutes: int
    recent: int
    weight: float


@dataclass
class Suggestion:
    appid: int
    score: float
    friends: list[FriendReason] = field(default_factory=list)


@dataclass
class Params:
    a: float = 0.5
    b: float = 0.5
    recency: bool = True
    overlap: bool = True
    position: bool = True
    restart: float = 0.15


def popularity_counts(data: Dataset) -> dict[int, int]:
    return dict(Counter(a for p in data.players.values() for a, g in p.games.items() if g.minutes > 0))


def personalized_pagerank(view: EgoView, restart: float) -> dict[str, float]:
    """Power iteration on view.mixed; restarts (and dangling mass) go to the target."""
    nodes = sorted(view.mixed)
    ix = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    w = np.zeros((n, n))
    for u, v, d in view.mixed.edges(data=True):
        w[ix[u], ix[v]] = w[ix[v], ix[u]] = d["w"]
    out = w.sum(axis=1)
    dangling = out == 0
    p = np.zeros(n)
    p[ix[view.target]] = 1.0
    trans = w / np.where(dangling, 1.0, out)[:, None]  # row-stochastic
    x = p.copy()
    for _ in range(200):
        nx_ = (1 - restart) * (x @ trans + x[dangling].sum() * p) + restart * p
        done = np.abs(nx_ - x).sum() < 1e-10
        x = nx_
        if done:
            break
    return dict(zip(nodes, x.tolist()))


def _top(scores: dict[int, float], reasons: dict[int, list[FriendReason]], k: int) -> list[Suggestion]:
    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))[:k]
    return [
        Suggestion(a, s, sorted(reasons.get(a, []), key=lambda r: (-r.weight, r.friend)))
        for a, s in ranked
    ]


def recommend(method: str, data: Dataset, view: EgoView, k: int = 10, params: Params = Params(),
              popularity: dict[int, int] | None = None) -> list[Suggestion]:
    if method not in METHODS:
        raise ValueError(f"unknown method {method!r}")
    me = view.target
    owned = data.owned(me) - view.hide  # hidden games are what the evaluation tries to find
    if method == "global_popularity":
        pop = popularity if popularity is not None else popularity_counts(data)
        return _top({a: float(n) for a, n in pop.items() if a not in owned}, {}, k)

    # candidate -> friends who played it
    players: dict[int, list[str]] = {}
    for f in view.friends:
        for a, g in data.players[f].games.items():
            if g.minutes > 0 and a not in owned:
                players.setdefault(a, []).append(f)
    if method == "friend_popularity":
        return _top({a: float(len(fs)) for a, fs in players.items()}, {}, k)

    me_p = data.players[me]
    if method == "personalized_pagerank":
        rank = personalized_pagerank(view, params.restart)
        weight = lambda a, f: rank.get(f, 0.0)  # noqa: E731
        total = lambda a, fs: rank.get(f"g:{a}", 0.0)  # noqa: E731
    else:
        if method == "course_formula":
            def weight(a, f):
                return (view.mixed_closeness[f] + 0.7 * view.mixed_degree[f] + view.mixed_betweenness[f]
                        + (1 if view.mixed_community[f] == view.mixed_community[me] else 0))
        else:
            def weight(a, f):
                p = data.players[f]
                return (relative_playtime(p, a)
                        * (recency(p.games[a]) if params.recency else 1)
                        * (params.a + taste_overlap(me_p, p, view.hide)) ** params.overlap
                        * (params.b + position(view, f)) ** params.position)
        total = lambda a, fs: sum(weight(a, f) for f in fs)  # noqa: E731

    scores, reasons = {}, {}
    for a, fs in players.items():
        scores[a] = total(a, fs)
        reasons[a] = [FriendReason(f, data.players[f].games[a].minutes, data.players[f].games[a].recent, weight(a, f))
                      for f in fs]
    return _top(scores, reasons, k)
