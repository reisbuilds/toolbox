"""Turn raw Sleeper payloads into the roastable facts of a single week."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

from .lineup import best_lineup, slot_accepts, starting_slots

log = logging.getLogger(__name__)

EMPTY_SLOT_IDS = {"0", "", None}


def r2(value: float) -> float:
    return round(float(value), 2)


# --------------------------------------------------------------- data model


@dataclass
class PlayerLine:
    player_id: str
    name: str
    position: str
    nfl_team: str
    points: float
    slot: str | None = None
    started: bool = False


@dataclass
class StartSit:
    slot: str
    benched: PlayerLine
    started: PlayerLine

    @property
    def delta(self) -> float:
        return r2(self.benched.points - self.started.points)


@dataclass
class TeamWeek:
    roster_id: int
    team_name: str
    manager: str
    points: float
    opponent_roster_id: int | None = None
    opponent_name: str | None = None
    opponent_points: float | None = None
    result: str = "BYE"  # W / L / T / BYE
    starters: list[PlayerLine] = field(default_factory=list)
    bench: list[PlayerLine] = field(default_factory=list)
    optimal_points: float = 0.0
    points_left_on_bench: float = 0.0
    efficiency: float = 0.0
    zero_starters: list[PlayerLine] = field(default_factory=list)
    worst_start_sit: StartSit | None = None
    would_have_won: bool = False

    @property
    def margin(self) -> float | None:
        if self.opponent_points is None:
            return None
        return r2(self.points - self.opponent_points)


@dataclass
class SeasonRow:
    roster_id: int
    team_name: str
    manager: str
    wins: int = 0
    losses: int = 0
    ties: int = 0
    points_for: float = 0.0
    points_against: float = 0.0
    all_play_wins: int = 0
    all_play_losses: int = 0
    streak: str = ""
    week_rank: int = 0

    @property
    def record(self) -> str:
        base = f"{self.wins}-{self.losses}"
        return f"{base}-{self.ties}" if self.ties else base


@dataclass
class TransactionNote:
    kind: str  # waiver / free_agent / trade
    teams: list[str]
    summary: str
    faab_bid: int | None = None


@dataclass
class WeekReport:
    league_name: str
    season: str
    week: int
    teams: list[TeamWeek]
    standings: list[SeasonRow]
    transactions: list[TransactionNote]
    awards: dict[str, Any]
    top_performers: list[tuple[str, PlayerLine]]
    worst_starters: list[tuple[str, PlayerLine]]
    notes: list[str]


# ------------------------------------------------------------------ helpers


def player_name(player_id: str, players: dict[str, dict[str, Any]]) -> str:
    entry = players.get(player_id)
    if not entry:
        return f"Player {player_id}"
    full = entry.get("full_name")
    if full:
        return full
    first, last = entry.get("first_name") or "", entry.get("last_name") or ""
    name = f"{first} {last}".strip()
    return name or f"Player {player_id}"


def player_positions(player_id: str, players: dict[str, dict[str, Any]]) -> frozenset[str]:
    entry = players.get(player_id) or {}
    positions = entry.get("fantasy_positions") or []
    if not positions and entry.get("position"):
        positions = [entry["position"]]
    return frozenset(positions)


def _line(
    player_id: str,
    points: float,
    players: dict[str, dict[str, Any]],
    slot: str | None,
    started: bool,
) -> PlayerLine:
    entry = players.get(player_id) or {}
    return PlayerLine(
        player_id=player_id,
        name=player_name(player_id, players),
        position=entry.get("position") or "?",
        nfl_team=entry.get("team") or "FA",
        points=r2(points),
        slot=slot,
        started=started,
    )


def _team_label(roster: dict[str, Any], user: dict[str, Any] | None) -> tuple[str, str]:
    manager = (user or {}).get("display_name") or f"Roster {roster.get('roster_id')}"
    metadata = (user or {}).get("metadata") or {}
    team_name = metadata.get("team_name") or manager
    return team_name, manager


# ------------------------------------------------------------- week builder


def build_team_weeks(
    matchups: list[dict[str, Any]],
    rosters: list[dict[str, Any]],
    users: list[dict[str, Any]],
    players: dict[str, dict[str, Any]],
    slots: list[str],
) -> list[TeamWeek]:
    users_by_id = {u["user_id"]: u for u in users}
    roster_by_id = {r["roster_id"]: r for r in rosters}

    teams: dict[int, TeamWeek] = {}
    for entry in matchups:
        roster_id = entry["roster_id"]
        roster = roster_by_id.get(roster_id, {"roster_id": roster_id})
        team_name, manager = _team_label(roster, users_by_id.get(roster.get("owner_id")))

        points_map: dict[str, float] = entry.get("players_points") or {}
        starter_ids: list[str] = entry.get("starters") or []
        starter_points: list[float] = entry.get("starters_points") or []
        all_ids: list[str] = entry.get("players") or list(points_map)

        starters: list[PlayerLine] = []
        for index, player_id in enumerate(starter_ids):
            if player_id in EMPTY_SLOT_IDS:
                continue
            if index < len(starter_points):
                points = starter_points[index]
            else:
                points = points_map.get(player_id, 0.0)
            slot = slots[index] if index < len(slots) else "FLEX"
            starters.append(_line(player_id, points, players, slot, started=True))

        started_ids = {line.player_id for line in starters}
        bench = [
            _line(pid, points_map.get(pid, 0.0), players, None, started=False)
            for pid in all_ids
            if pid not in started_ids and pid not in EMPTY_SLOT_IDS
        ]
        bench.sort(key=lambda line: -line.points)

        candidates = [
            (pid, points_map.get(pid, 0.0), player_positions(pid, players))
            for pid in all_ids
            if pid not in EMPTY_SLOT_IDS
        ]
        optimal, _assignment = best_lineup(slots, candidates)

        actual = r2(entry.get("custom_points") or entry.get("points") or 0.0)
        teams[roster_id] = TeamWeek(
            roster_id=roster_id,
            team_name=team_name,
            manager=manager,
            points=actual,
            starters=starters,
            bench=bench,
            optimal_points=optimal,
            points_left_on_bench=r2(max(0.0, optimal - actual)),
            efficiency=r2(100 * actual / optimal) if optimal > 0 else 0.0,
            zero_starters=[line for line in starters if line.points == 0],
            worst_start_sit=_worst_start_sit(starters, bench, players),
        )

    _attach_opponents(matchups, teams)
    for team in teams.values():
        if team.opponent_points is not None:
            team.would_have_won = (
                team.result != "W" and team.optimal_points > team.opponent_points
            )
    return sorted(teams.values(), key=lambda t: -t.points)


def _worst_start_sit(
    starters: list[PlayerLine],
    bench: list[PlayerLine],
    players: dict[str, dict[str, Any]],
) -> StartSit | None:
    worst: StartSit | None = None
    for started in starters:
        slot = started.slot or "FLEX"
        for benched in bench:
            if not slot_accepts(slot, player_positions(benched.player_id, players)):
                continue
            candidate = StartSit(slot=slot, benched=benched, started=started)
            if candidate.delta <= 0:
                continue
            if worst is None or candidate.delta > worst.delta:
                worst = candidate
    return worst


def _attach_opponents(matchups: list[dict[str, Any]], teams: dict[int, TeamWeek]) -> None:
    by_matchup: dict[Any, list[int]] = {}
    for entry in matchups:
        matchup_id = entry.get("matchup_id")
        if matchup_id is None:
            continue
        by_matchup.setdefault(matchup_id, []).append(entry["roster_id"])

    for roster_ids in by_matchup.values():
        if len(roster_ids) != 2:
            continue
        left, right = (teams.get(rid) for rid in roster_ids)
        if left is None or right is None:
            continue
        for team, opponent in ((left, right), (right, left)):
            team.opponent_roster_id = opponent.roster_id
            team.opponent_name = opponent.team_name
            team.opponent_points = opponent.points
            if team.points > opponent.points:
                team.result = "W"
            elif team.points < opponent.points:
                team.result = "L"
            else:
                team.result = "T"


# ------------------------------------------------------------ season context


def build_standings(
    weekly_matchups: dict[int, list[dict[str, Any]]],
    rosters: list[dict[str, Any]],
    users: list[dict[str, Any]],
    current_week: int,
) -> list[SeasonRow]:
    users_by_id = {u["user_id"]: u for u in users}
    rows: dict[int, SeasonRow] = {}
    for roster in rosters:
        team_name, manager = _team_label(roster, users_by_id.get(roster.get("owner_id")))
        rows[roster["roster_id"]] = SeasonRow(
            roster_id=roster["roster_id"], team_name=team_name, manager=manager
        )

    results: dict[int, list[str]] = {rid: [] for rid in rows}

    for week in sorted(weekly_matchups):
        entries = weekly_matchups[week]
        points = {
            e["roster_id"]: r2(e.get("custom_points") or e.get("points") or 0.0)
            for e in entries
        }
        if not any(points.values()):
            continue

        # All-play: how you'd have done against every other team that week.
        for roster_id, score in points.items():
            row = rows.get(roster_id)
            if row is None:
                continue
            row.all_play_wins += sum(1 for other, s in points.items() if other != roster_id and score > s)
            row.all_play_losses += sum(1 for other, s in points.items() if other != roster_id and score < s)

        by_matchup: dict[Any, list[int]] = {}
        for entry in entries:
            if entry.get("matchup_id") is not None:
                by_matchup.setdefault(entry["matchup_id"], []).append(entry["roster_id"])

        for roster_ids in by_matchup.values():
            if len(roster_ids) != 2:
                continue
            a, b = roster_ids
            pa, pb = points.get(a, 0.0), points.get(b, 0.0)
            for me, them, mine, theirs in ((a, b, pa, pb), (b, a, pb, pa)):
                row = rows.get(me)
                if row is None:
                    continue
                row.points_for = r2(row.points_for + mine)
                row.points_against = r2(row.points_against + theirs)
                if mine > theirs:
                    row.wins += 1
                    results[me].append("W")
                elif mine < theirs:
                    row.losses += 1
                    results[me].append("L")
                else:
                    row.ties += 1
                    results[me].append("T")

        if week == current_week:
            ranked = sorted(points.items(), key=lambda kv: -kv[1])
            for rank, (roster_id, _score) in enumerate(ranked, start=1):
                if roster_id in rows:
                    rows[roster_id].week_rank = rank

    for roster_id, sequence in results.items():
        rows[roster_id].streak = _streak(sequence)

    return sorted(rows.values(), key=lambda r: (-r.wins, -r.points_for))


def _streak(sequence: list[str]) -> str:
    if not sequence:
        return "—"
    last = sequence[-1]
    count = 0
    for result in reversed(sequence):
        if result != last:
            break
        count += 1
    return f"{count}{last}"


# ------------------------------------------------------------- transactions


def build_transactions(
    raw: list[dict[str, Any]],
    rosters: list[dict[str, Any]],
    users: list[dict[str, Any]],
    players: dict[str, dict[str, Any]],
) -> list[TransactionNote]:
    users_by_id = {u["user_id"]: u for u in users}
    names: dict[int, str] = {}
    for roster in rosters:
        team_name, _manager = _team_label(roster, users_by_id.get(roster.get("owner_id")))
        names[roster["roster_id"]] = team_name

    notes: list[TransactionNote] = []
    for item in raw:
        if item.get("status") != "complete":
            continue
        kind = item.get("type") or "unknown"
        adds = item.get("adds") or {}
        drops = item.get("drops") or {}
        teams = [names.get(rid, f"Roster {rid}") for rid in item.get("roster_ids") or []]
        bid = (item.get("settings") or {}).get("waiver_bid")

        if kind == "trade":
            legs: list[str] = []
            for player_id, roster_id in adds.items():
                legs.append(f"{names.get(roster_id, roster_id)} gets {player_name(player_id, players)}")
            for pick in item.get("draft_picks") or []:
                owner = names.get(pick.get("owner_id"), pick.get("owner_id"))
                legs.append(f"{owner} gets a {pick.get('season')} round {pick.get('round')} pick")
            summary = "; ".join(legs) if legs else "a trade nobody can explain"
        else:
            parts = []
            for player_id, roster_id in adds.items():
                who = names.get(roster_id, f"Roster {roster_id}")
                cost = f" for ${bid} FAAB" if bid else ""
                parts.append(f"{who} added {player_name(player_id, players)}{cost}")
            for player_id, roster_id in drops.items():
                who = names.get(roster_id, f"Roster {roster_id}")
                parts.append(f"{who} dropped {player_name(player_id, players)}")
            summary = "; ".join(parts) or "an empty move"

        notes.append(TransactionNote(kind=kind, teams=teams, summary=summary, faab_bid=bid))
    return notes


# ------------------------------------------------------------------- awards


def build_awards(teams: list[TeamWeek]) -> dict[str, Any]:
    awards: dict[str, Any] = {}
    if not teams:
        return awards

    played = [t for t in teams if t.opponent_points is not None]
    awards["highest_score"] = max(teams, key=lambda t: t.points)
    awards["lowest_score"] = min(teams, key=lambda t: t.points)

    if played:
        awards["blowout"] = max(played, key=lambda t: t.margin or 0)
        awards["nailbiter"] = min(
            (t for t in played if (t.margin or 0) > 0),
            key=lambda t: t.margin or 0,
            default=None,
        )
        losers = [t for t in played if t.result == "L"]
        winners = [t for t in played if t.result == "W"]
        if losers:
            awards["unlucky_loser"] = max(losers, key=lambda t: t.points)
        if winners:
            awards["lucky_winner"] = min(winners, key=lambda t: t.points)

    awards["most_left_on_bench"] = max(teams, key=lambda t: t.points_left_on_bench)
    awards["worst_efficiency"] = min(teams, key=lambda t: t.efficiency)
    awards["best_efficiency"] = max(teams, key=lambda t: t.efficiency)
    awards["coulda_won"] = [t for t in teams if t.would_have_won]
    awards["goose_eggs"] = [t for t in teams if t.zero_starters]
    return awards


def build_notes(teams: list[TeamWeek]) -> list[str]:
    """Small, specific oddities worth a jab."""
    notes: list[str] = []
    for team in teams:
        kickers = [line for line in team.starters if line.position == "K"]
        others = [line for line in team.starters if line.position not in {"K", "DEF"}]
        if kickers and others:
            kicker = max(kickers, key=lambda line: line.points)
            beaten = [line for line in others if line.points < kicker.points]
            if len(beaten) >= 3:
                notes.append(
                    f"{team.team_name}'s kicker ({kicker.name}, {kicker.points}) outscored "
                    f"{len(beaten)} of their non-kicker starters."
                )
        if team.zero_starters:
            names = ", ".join(line.name for line in team.zero_starters)
            notes.append(f"{team.team_name} started {names} for a clean 0.0.")
        if team.efficiency and team.efficiency < 75:
            notes.append(
                f"{team.team_name} captured only {team.efficiency}% of their possible points."
            )
    return notes


def top_and_bottom(teams: list[TeamWeek], limit: int = 5) -> tuple[list, list]:
    all_starters = [(team.team_name, line) for team in teams for line in team.starters]
    best = sorted(all_starters, key=lambda pair: -pair[1].points)[:limit]
    skill = [
        pair for pair in all_starters if pair[1].position in {"QB", "RB", "WR", "TE"}
    ]
    worst = sorted(skill, key=lambda pair: pair[1].points)[:limit]
    return best, worst


# ---------------------------------------------------------------- top level


def build_report(
    league: dict[str, Any],
    week: int,
    matchups: list[dict[str, Any]],
    weekly_matchups: dict[int, list[dict[str, Any]]],
    rosters: list[dict[str, Any]],
    users: list[dict[str, Any]],
    players: dict[str, dict[str, Any]],
    transactions: list[dict[str, Any]],
) -> WeekReport:
    slots = starting_slots(league.get("roster_positions") or [])
    teams = build_team_weeks(matchups, rosters, users, players, slots)
    best, worst = top_and_bottom(teams)
    return WeekReport(
        league_name=league.get("name") or "The League",
        season=str(league.get("season") or ""),
        week=week,
        teams=teams,
        standings=build_standings(weekly_matchups, rosters, users, week),
        transactions=build_transactions(transactions, rosters, users, players),
        awards=build_awards(teams),
        top_performers=best,
        worst_starters=worst,
        notes=build_notes(teams),
    )
