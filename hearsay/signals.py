"""Per-friend signals: how much a friend plays a game, how recently, how alike they are, how central."""
import math

from .model import Play, Player


def relative_playtime(player: Player, appid: int) -> float:
    play = player.games.get(appid)
    if play is None or play.minutes <= 0:
        return 0.0
    logs = [math.log1p(g.minutes) for g in player.games.values() if g.minutes > 0]
    return math.log1p(play.minutes) / (sum(logs) / len(logs))


def recency(play: Play) -> float:
    if play.minutes <= 0:
        return 0.0
    return 1.0 + math.log1p(play.recent) / math.log1p(play.minutes)


def taste_overlap(a: Player, b: Player, hide: set[int] = frozenset()) -> float:
    va = {k: math.log1p(p.minutes) for k, p in a.games.items() if p.minutes > 0 and k not in hide}
    vb = {k: math.log1p(p.minutes) for k, p in b.games.items() if p.minutes > 0}
    na = math.sqrt(sum(x * x for x in va.values()))
    nb = math.sqrt(sum(x * x for x in vb.values()))
    if not na or not nb:
        return 0.0
    return sum(x * vb.get(k, 0.0) for k, x in va.items()) / (na * nb)


def position(view, friend: str) -> float:
    return (view.closeness.get(friend, 0.0) + view.betweenness.get(friend, 0.0)) / 2
