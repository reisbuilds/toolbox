"""A small synthetic league with hand-checked numbers.

Roster: QB / RB / WR / FLEX / K / DEF plus two bench spots. Four teams, two
weeks. Every expected value in the tests is derived by hand from this fixture.
"""

from __future__ import annotations

import pytest

SLOTS = ["QB", "RB", "WR", "FLEX", "K", "DEF"]
ROSTER_POSITIONS = SLOTS + ["BN", "BN"]

# team key -> (player suffix, position)
_TEMPLATE = [
    ("qb", "QB"),
    ("rb1", "RB"),
    ("rb2", "RB"),
    ("wr1", "WR"),
    ("wr2", "WR"),
    ("te", "TE"),
    ("k", "K"),
    ("def", "DEF"),
]

TEAM_KEYS = ["a", "b", "c", "d"]


def _build_players() -> dict[str, dict]:
    players: dict[str, dict] = {}
    for team in TEAM_KEYS:
        for suffix, position in _TEMPLATE:
            player_id = f"{team}_{suffix}"
            players[player_id] = {
                "first_name": team.upper(),
                "last_name": suffix.upper(),
                "position": position,
                "team": f"NF{team.upper()}",
                "fantasy_positions": [position],
            }
    return players


PLAYERS = _build_players()

# Week 2 scores. Starters are listed in SLOTS order; the rest sit on the bench.
WEEK2_SCORES: dict[str, dict[str, float]] = {
    "a": {"qb": 25, "rb1": 12, "wr1": 18, "te": 4, "k": 9, "def": 6, "rb2": 21, "wr2": 3},
    "b": {"qb": 20, "rb1": 15, "wr1": 14, "wr2": 11, "k": 5, "def": 5, "rb2": 20, "te": 1},
    "c": {"qb": 30, "rb1": 20, "wr1": 25, "te": 15, "k": 10, "def": 12, "rb2": 1, "wr2": 0},
    "d": {"qb": 8, "rb1": 0, "wr1": 6, "te": 0, "k": 3, "def": 2, "rb2": 30, "wr2": 25},
}

# Which suffix fills the FLEX slot for each team in week 2.
WEEK2_FLEX = {"a": "te", "b": "wr2", "c": "te", "d": "te"}

WEEK1_TOTALS = {"a": 100.0, "b": 90.0, "c": 80.0, "d": 70.0}

ROSTER_ID = {"a": 1, "b": 2, "c": 3, "d": 4}
MATCHUP_ID = {"a": 1, "b": 1, "c": 2, "d": 2}


def _week2_entry(team: str) -> dict:
    scores = WEEK2_SCORES[team]
    flex = WEEK2_FLEX[team]
    starter_suffixes = ["qb", "rb1", "wr1", flex, "k", "def"]
    starters = [f"{team}_{suffix}" for suffix in starter_suffixes]
    starters_points = [float(scores[suffix]) for suffix in starter_suffixes]
    all_players = [f"{team}_{suffix}" for suffix, _pos in _TEMPLATE]
    players_points = {f"{team}_{suffix}": float(value) for suffix, value in scores.items()}
    return {
        "roster_id": ROSTER_ID[team],
        "matchup_id": MATCHUP_ID[team],
        "points": round(sum(starters_points), 2),
        "starters": starters,
        "starters_points": starters_points,
        "players": all_players,
        "players_points": players_points,
    }


@pytest.fixture
def slots() -> list[str]:
    return list(SLOTS)


@pytest.fixture
def players() -> dict[str, dict]:
    return PLAYERS


@pytest.fixture
def league() -> dict:
    return {
        "name": "Regret Dynasty",
        "season": "2025",
        "roster_positions": list(ROSTER_POSITIONS),
    }


@pytest.fixture
def users() -> list[dict]:
    return [
        {"user_id": "u1", "display_name": "alice", "metadata": {"team_name": "Team Alpha"}},
        {"user_id": "u2", "display_name": "bob", "metadata": {"team_name": "Team Bravo"}},
        {"user_id": "u3", "display_name": "carol", "metadata": {}},
        {"user_id": "u4", "display_name": "dave", "metadata": {"team_name": "Team Delta"}},
    ]


@pytest.fixture
def rosters() -> list[dict]:
    return [
        {"roster_id": 1, "owner_id": "u1"},
        {"roster_id": 2, "owner_id": "u2"},
        {"roster_id": 3, "owner_id": "u3"},
        {"roster_id": 4, "owner_id": "u4"},
    ]


@pytest.fixture
def week2_matchups() -> list[dict]:
    return [_week2_entry(team) for team in TEAM_KEYS]


@pytest.fixture
def week1_matchups() -> list[dict]:
    return [
        {
            "roster_id": ROSTER_ID[team],
            "matchup_id": MATCHUP_ID[team],
            "points": WEEK1_TOTALS[team],
            "starters": [],
            "starters_points": [],
            "players": [],
            "players_points": {},
        }
        for team in TEAM_KEYS
    ]


@pytest.fixture
def weekly_matchups(week1_matchups, week2_matchups) -> dict[int, list[dict]]:
    return {1: week1_matchups, 2: week2_matchups}


@pytest.fixture
def transactions() -> list[dict]:
    return [
        {
            "type": "waiver",
            "status": "complete",
            "roster_ids": [4],
            "adds": {"a_wr2": 4},
            "drops": {"d_te": 4},
            "settings": {"waiver_bid": 27},
        },
        {
            "type": "trade",
            "status": "complete",
            "roster_ids": [1, 2],
            "adds": {"b_rb2": 1, "a_te": 2},
            "drops": {"b_rb2": 2, "a_te": 1},
            "draft_picks": [{"season": "2026", "round": 2, "owner_id": 2}],
        },
        {
            "type": "free_agent",
            "status": "failed",
            "roster_ids": [3],
            "adds": {"c_wr2": 3},
        },
    ]
