from hearsay.model import Dataset, Play, Player, load, save


def tiny():
    return Dataset(
        players={
            "1": Player("1", "Ann", {"2", "3"}, {10: Play(120, 30), 11: Play(0, 0)}, True),
            "2": Player("2", None, {"1"}, {10: Play(5, 0)}, True),
            "3": Player("3", "Cy", {"1"}, {}, False),
        },
        game_names={10: "Alpha", 11: "Beta"},
    )


def test_round_trip(tmp_path):
    d = tiny()
    save(d, tmp_path / "d.json")
    back = load(tmp_path / "d.json")
    assert back == d
    for p in back.players.values():
        assert all(p.id in back.players[f].friends for f in p.friends)


def test_played_vs_owned():
    d = tiny()
    assert d.owned("1") == {10, 11}
    assert d.played("1") == {10}
