"""Offline evaluation: hide some of each test user's played games and see which method finds them.

python -m analysis.evaluate data/byu_sample.json results/byu.json
Writes aggregates only (no IDs, names or titles).
"""
import argparse
import json
import math
import random
import sys
import time
import zlib
from collections import Counter
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from hearsay.model import Dataset, load
from hearsay.network import ego_view
from hearsay.recommend import EXPLAINABLE, METHODS, Params, popularity_counts, recommend

K = 10
GRID_AB = (0.1, 0.5, 1, 2)
GRID_RESTART = (0.1, 0.15, 0.3)
ABLATIONS = {"no_recency": {"recency": False}, "no_overlap": {"overlap": False}, "no_position": {"position": False}}


def eligible_users(data: Dataset, min_played: int = 10, min_public_friends: int = 5) -> list[str]:
    def public_friends(p):
        return sum(1 for f in p.friends if f in data.players and data.players[f].public)

    return sorted(u for u, p in data.players.items()
                  if p.public and len(data.played(u)) >= min_played and public_friends(p) >= min_public_friends)


def split(users: list[str], seed: int = 1, validation: float = 0.3) -> tuple[list[str], list[str]]:
    users = sorted(users)
    random.Random(seed).shuffle(users)
    n = round(validation * len(users))
    return users[:n], users[n:]


def hide_games(data: Dataset, user: str, seed: int, share: float = 0.2) -> set[int]:
    games = data.players[user].games
    played = sorted(data.played(user))
    w = np.array([math.log1p(games[a].minutes) for a in played])
    rng = np.random.default_rng([seed, zlib.crc32(user.encode())])  # each user gets their own draw
    pick = rng.choice(len(played), size=max(1, round(share * len(played))), replace=False, p=w / w.sum())
    return {played[i] for i in pick}


def _metrics(recs: list[int], hidden: set[int], k: int) -> tuple[float, float, float]:
    hits = [a in hidden for a in recs[:k]]
    best = min(k, len(hidden))  # recall and NDCG both measured against the most a top-k list can find
    dcg = sum(1 / math.log2(i + 2) for i, h in enumerate(hits) if h)
    idcg = sum(1 / math.log2(i + 2) for i in range(best))
    return float(any(hits)), sum(hits) / best, dcg / idcg


def _run(data, user, configs, k, seed, popularity):
    """One view per (user, hidden set), reused by every config."""
    hidden = hide_games(data, user, seed)
    view = ego_view(data, user, hide=hidden)
    out = []
    for method, params in configs:
        if callable(method):
            recs = list(method(data, view, k))
        else:
            recs = [s.appid for s in recommend(method, data, view, k, params, popularity)]
        out.append((*_metrics(recs, hidden, k), recs))
    return out


_W: dict = {}


def _init(*args):
    _W["args"] = args


def _work(user):
    data, configs, k, seed, popularity = _W["args"]
    return _run(data, user, configs, k, seed, popularity)


def _evaluate(data, users, configs, k=K, seed=1, popularity=None, workers=1, label=""):
    """Per config: per-user hit, recall, ndcg and the recommended lists."""
    args = (data, configs, k, seed, popularity)
    if workers > 1 and len(users) > 1:
        with Pool(workers, initializer=_init, initargs=args) as pool:
            rows = []
            for i, r in enumerate(pool.imap(_work, users, chunksize=4), 1):
                rows.append(r)
                if label and i % 500 == 0:
                    print(f"{label}: {i}/{len(users)} users", file=sys.stderr, flush=True)
    else:
        rows = [_run(data, u, *args[1:]) for u in users]
    return [{"hit": [r[c][0] for r in rows], "recall": [r[c][1] for r in rows],
             "ndcg": [r[c][2] for r in rows], "recommended": [r[c][3] for r in rows]}
            for c in range(len(configs))]


def _popularity(data, users, seed):
    """Play counts with every evaluated user's hidden games taken out."""
    pop = Counter(popularity_counts(data))
    for u in users:
        pop.subtract(hide_games(data, u, seed))
    return {a: n for a, n in pop.items() if n > 0}


def score(method, data, users, params, k=10, seed=1, popularity=None) -> dict:
    if popularity is None:
        popularity = _popularity(data, users, seed)
    r = _evaluate(data, users, [(method, params)], k, seed, popularity)[0]
    return {"hit": r["hit"], "recall": r["recall"], "ndcg": r["ndcg"],
            "coverage": len({a for recs in r["recommended"] for a in recs})}


def bootstrap(values: list[float], n: int = 1000, seed: int = 1) -> tuple[float, float, float]:
    x = np.asarray(values, dtype=float)
    means = x[np.random.default_rng(seed).integers(0, len(x), (n, len(x)))].mean(axis=1)
    return float(x.mean()), float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def _grid():
    pw = [("playtime_weighted", Params(a=a, b=b)) for a in GRID_AB for b in GRID_AB]
    ppr = [("personalized_pagerank", Params(restart=r)) for r in GRID_RESTART]
    return pw + ppr


def _best(configs, results, method):
    """Highest mean NDCG among this method's configs; ties keep grid order."""
    scored = [(np.mean(r["ndcg"]), -i, p) for i, ((m, p), r) in enumerate(zip(configs, results)) if m == method]
    return max(scored, key=lambda t: t[:2])


def _tuned(configs, results) -> Params:
    # a, b only move playtime_weighted and restart only moves pagerank, so per-method argmax = full-grid argmax
    pw, ppr = _best(configs, results, "playtime_weighted")[2], _best(configs, results, "personalized_pagerank")[2]
    return Params(a=pw.a, b=pw.b, restart=ppr.restart)


def tune(data, validation_users, seed=1, popularity=None, workers=1) -> Params:
    if popularity is None:
        popularity = _popularity(data, validation_users, seed)
    configs = _grid()
    return _tuned(configs, _evaluate(data, validation_users, configs, K, seed, popularity, workers))


def _coverage(recs: list[list[int]], n: int = 1000, seed: int = 1) -> dict:
    """Distinct games recommended, with a bootstrap interval over users."""
    ix = {a: i for i, a in enumerate(sorted({a for r in recs for a in r}))}
    mat = np.full((len(recs), max((len(r) for r in recs), default=0)), -1)
    for i, r in enumerate(recs):
        mat[i, :len(r)] = [ix[a] for a in r]
    rng = np.random.default_rng(seed)
    counts = [np.setdiff1d(np.unique(mat[rng.integers(0, len(recs), len(recs))]), [-1]).size for _ in range(n)]
    return {"value": len(ix), "low": float(np.percentile(counts, 2.5)), "high": float(np.percentile(counts, 97.5))}


def _summary(r) -> dict:
    out = {}
    for key, name in (("hit", "hit@10"), ("recall", "recall@10"), ("ndcg", "ndcg@10")):
        m, lo, hi = bootstrap(r[key])
        out[name] = {"mean": m, "low": lo, "high": hi}
    out["coverage"] = _coverage(r["recommended"])
    return out


def evaluate(data: Dataset, min_played=10, min_public_friends=5, seed=1, workers=4) -> dict:
    users = eligible_users(data, min_played, min_public_friends)
    val, test = split(users, seed)
    out = {"eligible": len(users), "validation_size": len(val), "test_size": len(test), "k": K,
           "hidden_share": 0.2, "seed": seed, "min_played": min_played, "min_public_friends": min_public_friends,
           "params": None, "methods": None, "ablations": None, "validation_ndcg@10": None, "live_method": None}
    if not val or not test:
        out["note"] = "too few eligible users to tune and test"
        return out

    popularity = _popularity(data, users, seed)
    base = [(m, Params()) for m in ("global_popularity", "friend_popularity", "course_formula")]
    configs = _grid() + base
    vres = _evaluate(data, val, configs, K, seed, popularity, workers, "validation")
    params = _tuned(configs, vres)
    val_ndcg = {"course_formula": float(np.mean(vres[-1]["ndcg"])),
                "playtime_weighted": float(_best(configs, vres, "playtime_weighted")[0]),
                "personalized_pagerank": float(_best(configs, vres, "personalized_pagerank")[0])}

    tests = [(m, params) for m in METHODS] + [
        ("playtime_weighted", Params(**{**vars(params), **off})) for off in ABLATIONS.values()]
    tres = _evaluate(data, test, tests, K, seed, popularity, workers, "test")
    out.update(
        params=vars(params),
        methods={m: _summary(r) for m, r in zip(METHODS, tres)},
        ablations={name: _summary(r) for name, r in zip(ABLATIONS, tres[len(METHODS):])},
        **{"validation_ndcg@10": val_ndcg},
        live_method=max(EXPLAINABLE, key=lambda m: val_ndcg[m]),
    )
    return out


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("data", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--min-played", type=int, default=10)
    ap.add_argument("--min-public-friends", type=int, default=5)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--workers", type=int, default=4)
    a = ap.parse_args(argv)
    t = time.time()
    out = {"dataset": a.data.name, **evaluate(load(a.data), a.min_played, a.min_public_friends, a.seed, a.workers)}
    out["seconds"] = round(time.time() - t, 1)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"{a.data.name}: {out['eligible']} eligible, live method {out['live_method']}, {out['seconds']} s",
          file=sys.stderr)


if __name__ == "__main__":
    main()
