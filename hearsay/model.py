"""Plain data model for a friend network of players and their games."""
import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True)
class Play:
    minutes: int
    recent: int  # minutes in the last two weeks


@dataclass
class Player:
    id: str
    name: str | None
    friends: set[str]
    games: dict[int, Play]
    public: bool


@dataclass
class Dataset:
    players: dict[str, Player]
    game_names: dict[int, str] = field(default_factory=dict)

    def owned(self, player_id: str) -> set[int]:
        return set(self.players[player_id].games)

    def played(self, player_id: str) -> set[int]:
        return {a for a, p in self.players[player_id].games.items() if p.minutes > 0}


def save(data: Dataset, path: Path) -> None:
    out = {
        "players": {
            i: {
                "name": p.name,
                "friends": sorted(p.friends),
                "games": {str(a): [g.minutes, g.recent] for a, g in p.games.items()},
                "public": p.public,
            }
            for i, p in data.players.items()
        },
        "game_names": {str(a): n for a, n in data.game_names.items()},
    }
    Path(path).write_text(json.dumps(out), encoding="utf-8")


def load(path: Path) -> Dataset:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    players = {
        i: Player(
            i,
            p["name"],
            set(p["friends"]),
            {int(a): Play(*g) for a, g in p["games"].items()},
            p["public"],
        )
        for i, p in raw["players"].items()
    }
    return Dataset(players, {int(a): n for a, n in raw["game_names"].items()})
