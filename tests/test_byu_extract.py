from analysis.byu_extract import build, rows
from hearsay.model import Play

DUMP = r"""-- MySQL dump
CREATE TABLE `App_ID_Info` (
  `appid` int(10) unsigned NOT NULL,
  `Title` varchar(128) NOT NULL,
  `Price` double NOT NULL,
  PRIMARY KEY (`appid`)
) ENGINE=MyISAM DEFAULT CHARSET=latin1;
INSERT INTO `App_ID_Info` VALUES (10,'Don\'t Starve, Together',9.99),(20,'A (b),(c)',0);
INSERT INTO `App_ID_Info` VALUES (30,'Plain',NULL);
CREATE TABLE `Friends` (
  `steamid_a` bigint(20) unsigned NOT NULL,
  `steamid_b` bigint(20) unsigned NOT NULL,
  `relationship` varchar(64) NOT NULL,
  `friend_since` datetime NOT NULL,
  PRIMARY KEY (`steamid_a`,`steamid_b`)
) ENGINE=MyISAM DEFAULT CHARSET=latin1;
INSERT INTO `Friends` VALUES (1,2,'friend','2012-01-01 00:00:00'),(2,3,'friend','2012-01-01 00:00:00'),(3,4,'friend','2012-01-01 00:00:00');
INSERT INTO `Friends` VALUES (5,6,'friend','2012-01-01 00:00:00'),(4,1,'friend','2012-01-01 00:00:00');
CREATE TABLE `Games_2` (
  `steamid` bigint(20) unsigned NOT NULL,
  `appid` int(10) unsigned NOT NULL,
  `playtime_2weeks` int(10) unsigned DEFAULT NULL,
  `playtime_forever` int(10) unsigned DEFAULT NULL,
  `dateretrieved` datetime NOT NULL,
  PRIMARY KEY (`steamid`,`appid`)
) ENGINE=MyISAM DEFAULT CHARSET=latin1;
INSERT INTO `Games_2` VALUES (1,10,NULL,50,'2014-01-01 00:00:00'),(2,10,NULL,9,'2014-01-01 00:00:00'),(1,30,NULL,0,'2014-01-01 00:00:00');
INSERT INTO `Games_2` VALUES (1,20,5,7,'2014-01-01 00:00:00'),(6,10,NULL,1,'2014-01-01 00:00:00'),(5,20,NULL,3,'2014-01-01 00:00:00');
CREATE TABLE `Other` (
  `x` int(11) NOT NULL
);
INSERT INTO `Other` VALUES (1);
"""

LINES = DUMP.splitlines(keepends=True)


def test_rows_parses_quotes_null_and_numbers():
    got = list(rows(LINES, "App_ID_Info"))
    assert got == [(10, "Don't Starve, Together", 9.99), (20, "A (b),(c)", 0), (30, "Plain", None)]
    assert got[0].Title == "Don't Starve, Together"


def test_rows_column_names_from_create_table():
    g = list(rows(LINES, "Games_2"))
    assert len(g) == 6
    assert g[3].steamid == 1 and g[3].playtime_2weeks == 5 and g[3].playtime_forever == 7
    assert g[0].playtime_2weeks is None
    assert list(rows(LINES, "Missing")) == []


def test_build_four_passes():
    # min_played=2: only user 1 has >= 2 played games (rows not contiguous), so 1 is the only seed
    d = build(lambda: iter(LINES), seeds=5, seed=1, min_played=2, keep_one_in=1)
    assert set(d.players) == {"1", "2", "4"}  # seed 1 plus its friends 2 and 4
    p1 = d.players["1"]
    assert p1.friends == {"2", "4"} and p1.name is None and p1.public
    assert p1.games == {10: Play(50, 0), 20: Play(7, 5), 30: Play(0, 0)}
    assert d.players["2"].friends == {"1"}  # 2-3 dropped: 3 is not kept
    assert d.players["4"].friends == {"1"}
    assert d.players["4"].public is False and d.players["4"].games == {}
    assert d.game_names == {10: "Don't Starve, Together", 20: "A (b),(c)", 30: "Plain"}


def test_build_is_seeded():
    a = build(lambda: iter(LINES), seeds=1, seed=7, min_played=1, keep_one_in=1)
    b = build(lambda: iter(LINES), seeds=1, seed=7, min_played=1, keep_one_in=1)
    assert set(a.players) == set(b.players)


def test_seed_subset_is_a_fixed_fraction_of_users():
    from analysis.byu_extract import _in_subset
    kept = sum(_in_subset(76561197960265728 + i, 1, 100) for i in range(100_000))
    assert 800 < kept < 1200
