import json
import random

import pytest

from analysis.evaluate import bootstrap, eligible_users, hide_games, leave_own_out, main, score, split, tune
from hearsay.demo import demo_network
from hearsay.model import Dataset, Play, Player, save
from hearsay.network import ego_view
from hearsay.recommend import Params, popularity_counts
from hearsay.signals import taste_overlap


@pytest.fixture(scope="module")
def demo():
    return demo_network()


@pytest.fixture(scope="module")
def users(demo):
    return eligible_users(demo, min_played=5, min_public_friends=2)


def test_eligible_and_split(demo, users):
    assert users and all(len(demo.played(u)) >= 5 for u in users)
    val, test = split(users)
    assert sorted(val + test) == sorted(users) and not set(val) & set(test)
    assert len(val) == round(0.3 * len(users))
    assert split(users) == split(users)


def test_hidden_games_leave_the_view(demo, users):
    for u in users[:10]:
        hidden = hide_games(demo, u, seed=1)
        assert hidden and hidden <= demo.played(u)
        assert hide_games(demo, u, seed=1) == hidden
        v = ego_view(demo, u, hide=hidden)
        assert not {f"g:{a}" for a in hidden} & set(v.mixed[u])


def test_perfect_method_scores_one(demo, users):
    def oracle(data, view, k):
        return sorted(view.hide)[:k]

    out = score(oracle, demo, users, Params())
    assert set(out["hit"]) == {1.0} and set(out["recall"]) == {1.0}
    assert out["ndcg"] == pytest.approx([1.0] * len(users))


def test_random_is_worse_than_friend_popularity(demo, users):
    catalogue = sorted({a for p in demo.players.values() for a in p.games})

    def rand(data, view, k):
        rng = random.Random(view.target)
        pool = [a for a in catalogue if a not in data.owned(view.target) - view.hide]
        return rng.sample(pool, min(k, len(pool)))

    mean = lambda xs: sum(xs) / len(xs)  # noqa: E731
    assert mean(score(rand, demo, users, Params())["ndcg"]) < mean(
        score("friend_popularity", demo, users, Params())["ndcg"])


def test_bootstrap():
    assert bootstrap([2.5] * 30) == (2.5, 2.5, 2.5)
    xs = [float(i % 7) for i in range(50)]
    assert bootstrap(xs, seed=3) == bootstrap(xs, seed=3)
    m, lo, hi = bootstrap(xs)
    assert lo <= m <= hi


def test_same_seed_same_output(demo, users):
    a = score("playtime_weighted", demo, users, Params())
    b = score("playtime_weighted", demo, users, Params())
    assert a == b
    assert tune(demo, users[:8]) == tune(demo, users[:8])


def test_cli_with_too_few_users(tmp_path):
    p = {i: Player(i, None, {"b"} if i == "a" else {"a"}, {1: Play(5, 0)}, True) for i in "ab"}
    save(Dataset(p), tmp_path / "d.json")
    main([str(tmp_path / "d.json"), str(tmp_path / "out.json")])
    out = json.loads((tmp_path / "out.json").read_text())
    assert out["eligible"] == 0 and out["validation_size"] == 0 and out["test_size"] == 0
    assert out["methods"] is None and out["live_method"] is None and out["note"]


def test_cli_on_demo(tmp_path):
    save(demo_network(), tmp_path / "d.json")
    main([str(tmp_path / "d.json"), str(tmp_path / "out.json"), "--min-played", "5", "--min-public-friends", "2",
          "--workers", "1"])
    out = json.loads((tmp_path / "out.json").read_text())
    assert out["live_method"] in ("course_formula", "playtime_weighted", "personalized_pagerank")
    m = out["methods"]["friend_popularity"]
    assert set(m) == {"hit@10", "recall@10", "ndcg@10", "coverage"}
    assert m["ndcg@10"]["low"] <= m["ndcg@10"]["mean"] <= m["ndcg@10"]["high"]
    assert set(out["ablations"]) == {"no_recency", "no_overlap", "no_position"}
    assert set(out["params"]) >= {"a", "b", "restart"}
    assert out["grid"]["b"] == [0.1, 0.5, 1, 2, 4, 8]
    assert (tmp_path / "out.json").read_text().endswith("}\n")


def test_leave_own_out_drops_only_the_targets_play(demo, users):
    u = users[0]
    hidden = hide_games(demo, u, seed=1)
    full = popularity_counts(demo)
    pop = leave_own_out(full, hidden)
    assert all(pop[a] == full[a] - 1 for a in hidden)
    assert all(pop[a] == n for a, n in full.items() if a not in hidden)
    others = Dataset({i: p for i, p in demo.players.items() if i != u})
    assert all(pop[a] == popularity_counts(others).get(a, 0) + (a in demo.played(u) - hidden) for a in full)


def test_taste_overlap_moves_when_a_game_is_hidden(demo, users):
    moved = 0
    for u in users[:10]:
        hidden = hide_games(demo, u, seed=1)
        me = demo.players[u]
        for f in demo.players[u].friends:
            shared = demo.played(f) & hidden
            if shared:
                assert taste_overlap(me, demo.players[f], hidden) != taste_overlap(me, demo.players[f])
                moved += 1
    assert moved
