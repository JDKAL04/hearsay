"""Made-up friend network: invented players and invented game titles, no real people."""
import numpy as np

from .model import Dataset, Play, Player

GENRES = {
    "Dungeon crawlers": [
        "Gloamtrench Vaults", "Sootmire Descent", "Wickerbone Crypt", "Ashmoth Delve", "Runeslag Depths",
        "Cindergrue Keep", "Murkwhistle Halls", "Lanternrot", "Bonequill Barrow", "Gravelmaw Pit",
        "Tallowdark", "Ossuary of Brindlewick", "Hexmoss Undercroft", "Rustvein Catacomb", "Dimlark Warrens",
        "Skullfern Stair", "Grottowick", "Nethercandle", "Crumbleshard Tombs", "Vaultmother",
    ],
    "Space sims": [
        "Driftquay Haulers", "Parsecwhale", "Orbitine Freightworks", "Starbrine Cartel", "Ionmarrow Run",
        "Tetherwisp", "Halcyquark Reach", "Voidtallow Depot", "Comethatch", "Kelvinmoth Station",
        "Solwrack Tithe", "Nebulith Pilots", "Gravquill Armada", "Ventrisk Outpost", "Quasarnook",
        "Plinthstar Frontier", "Thrustbramble", "Lumenkeel Meridian", "Darkspindle Freight", "Zenovask Dock",
    ],
    "Farming and cozy": [
        "Puddleworth Farm", "Mossbiscuit Hollow", "Teacozy Tidepools", "Honeyquill Acres", "Turnipwhistle",
        "Quiltmeadow Valley", "Pumpkinmoot", "Cobblecrumb Bakery", "Fernpudding", "Orchardnook Sundays",
        "Brambledew Market", "Sproutkettle", "Duckwaddle Diaries", "Marigoldmere Mill", "Stitchsprout Lane",
        "Willowfuzz", "Lavenderloaf Ledger", "Hearthmuffin Hamlet", "Dewbonnet Dairy", "Snailbarrow Cottage",
    ],
    "Competitive shooters": [
        "Fragwhistle", "Breachmallow 9", "Crossgrit Arena", "Vectorrook", "Siegeplume",
        "Rapidmoss Rush", "Hardpointle", "Corridorgrim", "Ricochetwink", "Strikebramble",
        "Bunkerquill Clash", "Dropwhisk Tactics", "Neonsprocket", "Scopesmudge", "Laststand Gnarl",
        "Fragfoundling", "Longshotter League", "Raidkettle Zero", "Flashmorrow", "Sightgrinder",
    ],
}

# Made-up display names; ids are the only real identifier.
FIRST = ["Moss", "Ember", "Quill", "Tarn", "Juniper", "Cobalt", "Wren", "Sable", "Indigo", "Fable",
         "Birch", "Onyx", "Marlow", "Pixel", "Rook", "Sorrel", "Thistle", "Vesper", "Zephyr", "Lark"]
LAST = ["Fox", "Hollow", "Drift", "Vale", "Spark", "Finch", "Marsh", "Pike", "Glen", "Thorn"]


def demo_network(seed: int = 7, players: int = 60) -> Dataset:
    rng = np.random.default_rng(seed)
    genres = list(GENRES)
    games = [g for names in GENRES.values() for g in names]
    game_names = {1000 + i: n for i, n in enumerate(games)}
    by_genre = {
        genre: [1000 + i for i, n in enumerate(games) if n in names]
        for genre, names in GENRES.items()
    }

    # Four groups of different sizes (roughly 37 / 27 / 20 / 16 percent).
    sizes = np.round(np.array([0.37, 0.27, 0.20, 0.16]) * players).astype(int)
    sizes[0] += players - sizes.sum()
    group = np.repeat(np.arange(4), sizes)
    ids = [str(76561190000 + i) for i in range(players)]

    friends: dict[str, set[str]] = {i: set() for i in ids}

    def link(a: int, b: int) -> None:
        if a != b:
            friends[ids[a]].add(ids[b])
            friends[ids[b]].add(ids[a])

    for a in range(players):
        for b in range(a + 1, players):
            if rng.random() < (0.5 if group[a] == group[b] else 0.0):
                link(a, b)
    for _ in range(max(3, players // 12)):  # a few bridges between groups
        a, b = rng.choice(players, 2, replace=False)
        link(int(a), int(b))
    for hub in rng.choice(players, 2, replace=False):  # two very central players
        for other in rng.choice(players, players // 3, replace=False):
            link(int(hub), int(other))

    hidden = set(rng.choice(players, max(1, players // 15), replace=False).tolist())
    out: dict[str, Player] = {}
    for n, pid in enumerate(ids):
        name = f"{FIRST[int(rng.integers(len(FIRST)))]}{LAST[int(rng.integers(len(LAST)))]}{n}"
        library: dict[int, Play] = {}
        if n not in hidden:
            home, other = by_genre[genres[group[n]]], [a for g in genres if g != genres[group[n]] for a in by_genre[g]]
            picks = {int(a) for a in rng.choice(home, int(rng.integers(8, 15)), replace=False)}
            picks |= {int(a) for a in rng.choice(other, int(rng.integers(1, 4)), replace=False)}
            for appid in sorted(picks):
                if rng.random() < 0.1:  # owned but never launched
                    library[appid] = Play(0, 0)
                    continue
                minutes = int(rng.lognormal(5.5, 1.3)) + 1
                recent = min(minutes, int(rng.lognormal(4.0, 1.0)) + 1) if rng.random() < 1 / 3 else 0
                library[appid] = Play(minutes, recent)
        out[pid] = Player(pid, name, friends[pid], library, n not in hidden)
    return Dataset(out, game_names)
