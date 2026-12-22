"""The five recommenders. Each returns ranked games with the friends that explain them."""
import math
from collections import Counter
from dataclasses import dataclass, field

import numpy as np

from .model import Dataset
from .network import EgoView
from .signals import position, recency, taste_overlap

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


@dataclass(frozen=True)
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
    """Power iteration on view.mixed (edge lists); restarts and dangling mass go to the target."""
    nodes = sorted(view.mixed)
    ix = {n: i for i, n in enumerate(nodes)}
    n = len(nodes)
    e = [(ix[u], ix[v], d["w"]) for u, v, d in view.mixed.edges(data=True)]
    u, v, w = (np.array(c, dtype=float) for c in zip(*e)) if e else (np.zeros(0),) * 3
    src = np.concatenate([u, v]).astype(int)
    dst = np.concatenate([v, u]).astype(int)
    w = np.concatenate([w, w])
    out = np.bincount(src, weights=w, minlength=n)
    dangling = out == 0
    share = w / np.where(dangling, 1.0, out)[src]
    p = np.zeros(n)
    p[ix[view.target]] = 1.0
    x = p.copy()
    for _ in range(200):
        walk = np.bincount(dst, weights=x[src] * share, minlength=n)
        nx_ = (1 - restart) * (walk + x[dangling].sum() * p) + restart * p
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
    k = max(k, 0)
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

    # per-friend terms, computed once
    if method == "personalized_pagerank":
        rank = personalized_pagerank(view, params.restart)
        weight = lambda a, f: rank.get(f, 0.0)  # noqa: E731
    elif method == "course_formula":
        fixed = {f: (view.mixed_closeness[f] + 0.7 * view.mixed_degree[f] + view.mixed_betweenness[f]
                     + (1 if view.mixed_community[f] == view.mixed_community[me] else 0)) for f in view.friends}
        weight = lambda a, f: fixed[f]  # noqa: E731
    else:
        me_p = data.players[me]
        fixed, mean_log = {}, {}
        for f in view.friends:
            p = data.players[f]
            logs = [math.log1p(g.minutes) for g in p.games.values() if g.minutes > 0]
            mean_log[f] = sum(logs) / len(logs) if logs else 1.0
            fixed[f] = ((params.a + taste_overlap(me_p, p, view.hide)) ** params.overlap
                        * (params.b + position(view, f)) ** params.position)

        def weight(a, f):
            g = data.players[f].games[a]
            return math.log1p(g.minutes) / mean_log[f] * (recency(g) if params.recency else 1) * fixed[f]

    scores, reasons = {}, {}
    for a, fs in players.items():
        reasons[a] = [FriendReason(f, data.players[f].games[a].minutes, data.players[f].games[a].recent, weight(a, f))
                      for f in fs]
        scores[a] = rank.get(f"g:{a}", 0.0) if method == "personalized_pagerank" else sum(r.weight for r in reasons[a])
    return _top(scores, reasons, k)
