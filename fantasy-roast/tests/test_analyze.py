import pytest

from sleeper_roast.analyze import (
    build_awards,
    build_report,
    build_standings,
    build_team_weeks,
    build_transactions,
)


@pytest.fixture
def teams(week2_matchups, rosters, users, players, slots):
    built = build_team_weeks(week2_matchups, rosters, users, players, slots)
    return {team.team_name: team for team in built}


def test_team_names_fall_back_to_display_name(teams):
    # Carol has no team_name in her metadata.
    assert "carol" in teams
    assert teams["carol"].manager == "carol"


def test_scores_and_results(teams):
    assert teams["Team Alpha"].points == 74.0
    assert teams["Team Bravo"].points == 70.0
    assert teams["carol"].points == 112.0
    assert teams["Team Delta"].points == 19.0

    assert teams["Team Alpha"].result == "W"
    assert teams["Team Alpha"].opponent_name == "Team Bravo"
    assert teams["Team Alpha"].margin == 4.0
    assert teams["Team Delta"].result == "L"
    assert teams["Team Delta"].margin == -93.0


def test_optimal_lineup_and_bench_points(teams):
    alpha = teams["Team Alpha"]
    # Swapping benched RB2 (21) in for the flexed TE (4) is the only upgrade.
    assert alpha.optimal_points == 91.0
    assert alpha.points_left_on_bench == 17.0
    assert alpha.efficiency == pytest.approx(81.32, abs=0.01)

    delta = teams["Team Delta"]
    assert delta.optimal_points == 74.0
    assert delta.points_left_on_bench == 55.0


def test_worst_start_sit_finds_the_biggest_miss(teams):
    sit = teams["Team Alpha"].worst_start_sit
    assert sit is not None
    assert sit.benched.player_id == "a_rb2"
    assert sit.started.player_id == "a_te"
    assert sit.slot == "FLEX"
    assert sit.delta == 17.0


def test_no_start_sit_when_the_lineup_was_already_optimal(teams):
    assert teams["carol"].worst_start_sit is None
    assert teams["carol"].efficiency == 100.0


def test_zero_point_starters_are_flagged(teams):
    goose = {line.player_id for line in teams["Team Delta"].zero_starters}
    assert goose == {"d_rb1", "d_te"}
    assert teams["Team Alpha"].zero_starters == []


def test_would_have_won_only_when_the_optimal_lineup_beats_the_opponent(teams):
    # Bravo's 79-point optimal lineup clears Alpha's actual 74.
    assert teams["Team Bravo"].would_have_won is True
    # Delta's optimal 74 still loses to 112.
    assert teams["Team Delta"].would_have_won is False
    # Winners are never credited.
    assert teams["Team Alpha"].would_have_won is False


def test_awards(week2_matchups, rosters, users, players, slots):
    built = build_team_weeks(week2_matchups, rosters, users, players, slots)
    awards = build_awards(built)

    assert awards["highest_score"].team_name == "carol"
    assert awards["lowest_score"].team_name == "Team Delta"
    assert awards["blowout"].team_name == "carol"
    assert awards["nailbiter"].team_name == "Team Alpha"
    assert awards["unlucky_loser"].team_name == "Team Bravo"
    assert awards["lucky_winner"].team_name == "Team Alpha"
    assert awards["most_left_on_bench"].team_name == "Team Delta"
    assert awards["worst_efficiency"].team_name == "Team Delta"
    assert [t.team_name for t in awards["coulda_won"]] == ["Team Bravo"]
    assert [t.team_name for t in awards["goose_eggs"]] == ["Team Delta"]


def test_standings_records_all_play_and_streaks(weekly_matchups, rosters, users):
    rows = {row.team_name: row for row in build_standings(weekly_matchups, rosters, users, 2)}

    assert rows["Team Alpha"].record == "2-0"
    assert rows["Team Delta"].record == "0-2"
    assert rows["carol"].points_for == 192.0
    assert rows["Team Alpha"].points_against == 160.0

    # All-play: beat 3 then 2 of the other three teams.
    assert (rows["Team Alpha"].all_play_wins, rows["Team Alpha"].all_play_losses) == (5, 1)
    assert (rows["Team Delta"].all_play_wins, rows["Team Delta"].all_play_losses) == (0, 6)

    assert rows["carol"].streak == "2W"
    assert rows["Team Bravo"].streak == "2L"
    assert rows["carol"].week_rank == 1
    assert rows["Team Delta"].week_rank == 4


def test_standings_are_sorted_by_wins_then_points(weekly_matchups, rosters, users):
    order = [row.team_name for row in build_standings(weekly_matchups, rosters, users, 2)]
    assert order == ["carol", "Team Alpha", "Team Bravo", "Team Delta"]


def test_transactions_include_faab_and_skip_failed_moves(transactions, rosters, users, players):
    notes = build_transactions(transactions, rosters, users, players)
    assert len(notes) == 2  # the failed free agent claim is dropped

    waiver = notes[0]
    assert waiver.kind == "waiver"
    assert waiver.faab_bid == 27
    assert "Team Delta added A WR2 for $27 FAAB" in waiver.summary
    assert "dropped D TE" in waiver.summary

    trade = notes[1]
    assert trade.kind == "trade"
    assert "Team Alpha gets B RB2" in trade.summary
    assert "Team Bravo gets A TE" in trade.summary
    assert "2026 round 2 pick" in trade.summary


def test_build_report_wires_everything_together(
    league, weekly_matchups, week2_matchups, rosters, users, players, transactions
):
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

    assert report.league_name == "Regret Dynasty"
    assert report.season == "2025"
    assert len(report.teams) == 4
    assert report.top_performers[0][1].points == 30.0
    assert report.worst_starters[0][1].points == 0.0
    assert any("clean 0.0" in note for note in report.notes)
