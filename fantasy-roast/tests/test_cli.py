"""End-to-end CLI coverage against a stubbed Sleeper API (no network)."""

from __future__ import annotations

import pytest

from sleeper_roast import cli


class StubClient:
    def __init__(self, data, **kwargs):
        self.data = data

    def league(self, league_id):
        return self.data["league"]

    def rosters(self, league_id):
        return self.data["rosters"]

    def users(self, league_id):
        return self.data["users"]

    def players(self):
        return self.data["players"]

    def matchups(self, league_id, week):
        return self.data["weekly"].get(week, [])

    def transactions(self, league_id, week):
        return self.data["transactions"]


@pytest.fixture
def stub(monkeypatch, league, rosters, users, players, weekly_matchups, transactions):
    data = {
        "league": league,
        "rosters": rosters,
        "users": users,
        "players": players,
        "weekly": weekly_matchups,
        "transactions": transactions,
    }
    monkeypatch.setattr(cli, "SleeperClient", lambda **kwargs: StubClient(data))
    monkeypatch.setattr(cli, "resolve_week", lambda client, league_id: 2)
    return data


def test_facts_only_skips_the_api_and_prints_the_sheet(stub, capsys):
    exit_code = cli.main(["--league-id", "123", "--facts-only"])
    assert exit_code == 0
    out = capsys.readouterr().out
    assert "Regret Dynasty — 2025 Week 2 fact sheet" in out
    assert "Highest score: **carol**" in out


def test_missing_league_id_is_an_error(monkeypatch, capsys):
    monkeypatch.delenv("SLEEPER_LEAGUE_ID", raising=False)
    assert cli.main(["--facts-only"]) == 2


def test_writes_the_roast_and_the_fact_sheet(stub, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "generate_roast", lambda report, tone, model: "# Week 2\nBrutal.")

    exit_code = cli.main(
        [
            "--league-id",
            "123",
            "--out-dir",
            str(tmp_path),
            "--save-facts",
            "--tone",
            "brutal",
        ]
    )
    assert exit_code == 0

    roast_path = tmp_path / "2025-week-02.md"
    facts_path = tmp_path / "2025-week-02-facts.md"
    assert roast_path.read_text().startswith("# Week 2")
    assert "fact sheet" in facts_path.read_text()
    assert "Brutal." in capsys.readouterr().out


def test_roast_failure_exits_nonzero(stub, monkeypatch, tmp_path):
    def boom(report, tone, model):
        raise cli.RoastError("declined")

    monkeypatch.setattr(cli, "generate_roast", boom)
    assert cli.main(["--league-id", "123", "--out-dir", str(tmp_path)]) == 1


def test_no_matchup_data_exits_nonzero(stub, monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "resolve_week", lambda client, league_id: 9)
    assert cli.main(["--league-id", "123", "--out-dir", str(tmp_path)]) == 1


def test_step_summary_gets_the_roast(stub, monkeypatch, tmp_path):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(cli, "generate_roast", lambda report, tone, model: "# Week 2\nBrutal.")

    assert cli.main(["--league-id", "123", "--out-dir", str(tmp_path)]) == 0
    assert "Brutal." in summary.read_text()
