"""Render a WeekReport as the compact fact sheet the model roasts from."""

from __future__ import annotations

from .analyze import TeamWeek, WeekReport


def _scoreline(team: TeamWeek) -> str:
    if team.opponent_points is None:
        return f"- **{team.team_name}** ({team.manager}): {team.points} — bye week"
    verb = {"W": "beat", "L": "lost to", "T": "tied"}[team.result]
    return (
        f"- **{team.team_name}** ({team.manager}) {team.points} "
        f"{verb} {team.opponent_name} {team.opponent_points} "
        f"(margin {abs(team.margin or 0):.2f})"
    )


def _team_detail(team: TeamWeek) -> str:
    lines = [
        f"### {team.team_name} — {team.manager}",
        f"- Scored {team.points}; optimal lineup was {team.optimal_points} "
        f"({team.efficiency}% efficiency, {team.points_left_on_bench} left on the bench)",
    ]
    if team.worst_start_sit:
        sit = team.worst_start_sit
        lines.append(
            f"- Worst start/sit: benched {sit.benched.name} ({sit.benched.points}) "
            f"while starting {sit.started.name} ({sit.started.points}) at {sit.slot} "
            f"— cost {sit.delta}"
        )
    if team.zero_starters:
        goose = ", ".join(f"{line.name} ({line.position})" for line in team.zero_starters)
        lines.append(f"- Started for zero points: {goose}")
    if team.would_have_won:
        lines.append("- Would have won this matchup with an optimal lineup")

    top = sorted(team.starters, key=lambda line: -line.points)[:3]
    if top:
        best = ", ".join(f"{line.name} {line.points}" for line in top)
        lines.append(f"- Best starters: {best}")
    low = sorted(
        (line for line in team.starters if line.position in {"QB", "RB", "WR", "TE"}),
        key=lambda line: line.points,
    )[:2]
    if low:
        duds = ", ".join(f"{line.name} {line.points}" for line in low)
        lines.append(f"- Worst starters: {duds}")
    return "\n".join(lines)


def fact_sheet(report: WeekReport) -> str:
    out: list[str] = [
        f"# {report.league_name} — {report.season} Week {report.week} fact sheet",
        "",
        "## Scoreboard",
    ]
    seen: set[int] = set()
    for team in report.teams:
        if team.roster_id in seen:
            continue
        seen.add(team.roster_id)
        if team.opponent_roster_id is not None:
            seen.add(team.opponent_roster_id)
        out.append(_scoreline(team))

    awards = report.awards
    out += ["", "## Week superlatives"]

    def award(label: str, key: str, suffix: str = "") -> None:
        team = awards.get(key)
        if isinstance(team, TeamWeek):
            out.append(f"- {label}: **{team.team_name}** ({team.points}){suffix}")

    award("Highest score", "highest_score")
    award("Lowest score", "lowest_score")
    blowout = awards.get("blowout")
    if isinstance(blowout, TeamWeek):
        out.append(
            f"- Biggest blowout: **{blowout.team_name}** beat {blowout.opponent_name} "
            f"by {blowout.margin}"
        )
    nailbiter = awards.get("nailbiter")
    if isinstance(nailbiter, TeamWeek):
        out.append(
            f"- Closest game: **{nailbiter.team_name}** over {nailbiter.opponent_name} "
            f"by {nailbiter.margin}"
        )
    unlucky = awards.get("unlucky_loser")
    if isinstance(unlucky, TeamWeek):
        out.append(
            f"- Highest-scoring loser: **{unlucky.team_name}** ({unlucky.points}) "
            f"lost to {unlucky.opponent_name} ({unlucky.opponent_points})"
        )
    lucky = awards.get("lucky_winner")
    if isinstance(lucky, TeamWeek):
        out.append(
            f"- Lowest-scoring winner: **{lucky.team_name}** ({lucky.points}) "
            f"still beat {lucky.opponent_name} ({lucky.opponent_points})"
        )
    bench = awards.get("most_left_on_bench")
    if isinstance(bench, TeamWeek):
        out.append(
            f"- Most points left on the bench: **{bench.team_name}** "
            f"({bench.points_left_on_bench})"
        )
    worst_eff = awards.get("worst_efficiency")
    if isinstance(worst_eff, TeamWeek):
        out.append(f"- Worst lineup efficiency: **{worst_eff.team_name}** ({worst_eff.efficiency}%)")
    coulda = awards.get("coulda_won") or []
    if coulda:
        names = ", ".join(t.team_name for t in coulda)
        out.append(f"- Lost despite having a winning lineup on the roster: {names}")

    if report.top_performers:
        out += ["", "## Best individual performances"]
        for team_name, line in report.top_performers:
            out.append(f"- {line.name} ({line.position}, {team_name}): {line.points}")

    if report.worst_starters:
        out += ["", "## Worst starters (skill positions)"]
        for team_name, line in report.worst_starters:
            out.append(f"- {line.name} ({line.position}, {team_name}): {line.points}")

    if report.transactions:
        out += ["", "## Transactions this week"]
        for note in report.transactions:
            out.append(f"- [{note.kind}] {note.summary}")

    if report.notes:
        out += ["", "## Oddities"]
        out += [f"- {note}" for note in report.notes]

    out += ["", "## Standings after this week"]
    out.append("| # | Team | Manager | Record | PF | PA | All-play | Streak | Week rank |")
    out.append("|---|------|---------|--------|----|----|----------|--------|-----------|")
    for index, row in enumerate(report.standings, start=1):
        out.append(
            f"| {index} | {row.team_name} | {row.manager} | {row.record} | "
            f"{row.points_for} | {row.points_against} | "
            f"{row.all_play_wins}-{row.all_play_losses} | {row.streak} | {row.week_rank or '—'} |"
        )

    out += ["", "## Team-by-team detail"]
    for team in sorted(report.teams, key=lambda t: -t.points):
        out.append("")
        out.append(_team_detail(team))

    return "\n".join(out) + "\n"
