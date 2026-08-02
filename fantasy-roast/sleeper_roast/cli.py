"""Command line entry point: fetch a week, build the facts, write the roast."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

from .analyze import build_report
from .render import fact_sheet
from .roast import RoastError, TONES, generate_roast
from .sleeper import SleeperClient, SleeperError, resolve_week

log = logging.getLogger("sleeper_roast")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="sleeper-roast",
        description="Generate a weekly roast for a Sleeper fantasy football league.",
    )
    parser.add_argument(
        "--league-id",
        default=os.environ.get("SLEEPER_LEAGUE_ID"),
        help="Sleeper league ID (or set SLEEPER_LEAGUE_ID).",
    )
    parser.add_argument(
        "--week",
        type=int,
        help="Week to roast. Defaults to the most recently completed week.",
    )
    parser.add_argument(
        "--tone",
        default=os.environ.get("ROAST_TONE", "brutal"),
        choices=sorted(TONES),
        help="How spicy the roast should be (default: brutal).",
    )
    parser.add_argument(
        "--out-dir",
        default=os.environ.get("ROAST_OUT_DIR", "roasts"),
        help="Directory to write the roast markdown into (default: roasts).",
    )
    parser.add_argument(
        "--facts-only",
        action="store_true",
        help="Print the fact sheet and exit without calling the Claude API.",
    )
    parser.add_argument(
        "--save-facts",
        action="store_true",
        help="Also write the fact sheet next to the roast.",
    )
    parser.add_argument(
        "--model",
        default=os.environ.get("ROAST_MODEL", "claude-opus-5"),
        help="Claude model to use (default: claude-opus-5).",
    )
    parser.add_argument(
        "--cache-dir",
        default=os.environ.get("SLEEPER_CACHE_DIR"),
        help="Where to cache the NFL player map (default: ~/.cache/sleeper-roast).",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose logging.")
    return parser.parse_args(argv)


def _write_step_summary(text: str) -> None:
    """Surface the roast in the GitHub Actions run summary, if we're in one."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    try:
        with open(summary_path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")
    except OSError as exc:
        log.warning("Could not write the job summary: %s", exc)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(levelname)s %(message)s",
        stream=sys.stderr,
    )

    if not args.league_id:
        log.error("No league ID. Pass --league-id or set SLEEPER_LEAGUE_ID.")
        return 2

    client = SleeperClient(cache_dir=args.cache_dir)

    try:
        week = args.week or resolve_week(client, args.league_id)
        log.info("Building the week %s report for league %s", week, args.league_id)

        league = client.league(args.league_id)
        rosters = client.rosters(args.league_id)
        users = client.users(args.league_id)
        players = client.players()
        matchups = client.matchups(args.league_id, week)
        transactions = client.transactions(args.league_id, week)
        weekly_matchups = {w: client.matchups(args.league_id, w) for w in range(1, week + 1)}
    except SleeperError as exc:
        log.error("Sleeper API problem: %s", exc)
        return 1

    if not matchups:
        log.error("No matchup data for week %s — nothing to roast.", week)
        return 1

    report = build_report(
        league=league,
        week=week,
        matchups=matchups,
        weekly_matchups=weekly_matchups,
        rosters=rosters,
        users=users,
        players=players,
        transactions=transactions,
    )

    facts = fact_sheet(report)
    if args.facts_only:
        print(facts)
        return 0

    try:
        roast = generate_roast(report, tone=args.tone, model=args.model)
    except RoastError as exc:
        log.error("%s", exc)
        return 1
    except Exception as exc:  # noqa: BLE001 - surface API errors without a stack dump
        log.error("Claude API call failed: %s", exc)
        return 1

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{report.season or 'season'}-week-{week:02d}"
    roast_path = out_dir / f"{stem}.md"
    roast_path.write_text(roast + "\n", encoding="utf-8")
    log.info("Wrote %s", roast_path)

    if args.save_facts:
        facts_path = out_dir / f"{stem}-facts.md"
        facts_path.write_text(facts, encoding="utf-8")
        log.info("Wrote %s", facts_path)

    print(roast)
    _write_step_summary(roast)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
