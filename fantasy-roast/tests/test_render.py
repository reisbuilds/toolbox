import pytest

from sleeper_roast.analyze import build_report
from sleeper_roast.render import fact_sheet


@pytest.fixture
def sheet(league, weekly_matchups, week2_matchups, rosters, users, players, transactions):
    report = build_report(
        league=league,
        week=2,
        matchups=week2_matchups,
        weekly_matchups=weekly_matchups,
        rosters=rosters,
        users=users,
        players=players,
        transactions=transactions,
    )
    return fact_sheet(report)


def test_header_and_sections(sheet):
    assert "# Regret Dynasty — 2025 Week 2 fact sheet" in sheet
    for heading in (
        "## Scoreboard",
        "## Week superlatives",
        "## Best individual performances",
        "## Worst starters",
        "## Transactions this week",
        "## Standings after this week",
        "## Team-by-team detail",
    ):
        assert heading in sheet


def test_each_matchup_appears_once(sheet):
    scoreboard = sheet.split("## Week superlatives")[0]
    assert scoreboard.count("beat") + scoreboard.count("lost to") == 2


def test_superlatives_name_the_right_teams(sheet):
    assert "Highest score: **carol** (112.0)" in sheet
    assert "Lowest score: **Team Delta** (19.0)" in sheet
    assert "Most points left on the bench: **Team Delta** (55.0)" in sheet
    assert "Highest-scoring loser: **Team Bravo**" in sheet
    assert "Lost despite having a winning lineup on the roster: Team Bravo" in sheet


def test_team_detail_includes_the_start_sit_miss(sheet):
    assert "Worst start/sit: benched A RB2 (21.0) while starting A TE (4.0) at FLEX" in sheet
    assert "cost 17.0" in sheet


def test_standings_table_is_present(sheet):
    assert "| 1 | carol | carol | 2-0 | 192.0 |" in sheet
    assert "| 4 | Team Delta | dave | 0-2 |" in sheet
