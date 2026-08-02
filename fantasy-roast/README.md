# fantasy-roast

Auto-generates a weekly roast for a [Sleeper](https://sleeper.com) fantasy football
league. It pulls the week's results, lineups, and transactions from Sleeper's public
API, computes everything worth making fun of, and hands that fact sheet to Claude to
write the roast.

Runs every Tuesday morning on GitHub Actions and commits the result to `roasts/`.

---

## What it actually finds

The roast is only as good as the material, so most of the code is the analysis, not
the prompt. For every team, every week:

| Fact | How it's computed |
|---|---|
| **Optimal lineup** | Best legal starting lineup from everyone on the roster, solved exactly (see below) |
| **Points left on the bench** | Optimal total minus what they actually scored |
| **Lineup efficiency** | Actual / optimal, as a percentage |
| **Worst start/sit** | The benched player who most outscored a starter they were eligible to replace |
| **Goose eggs** | Starters who scored exactly 0.0 — usually a bye week or an inactive nobody noticed |
| **"You had the win on your bench"** | Lost the matchup, but the optimal lineup would have won it |
| **Luck** | Highest-scoring loser, lowest-scoring winner, and a season-long all-play record |
| **Transactions** | Waiver adds with the FAAB bid attached, drops, and trades including draft picks |
| **Streaks & standings** | Record, points for/against, current streak, and this week's scoring rank |
| **Oddities** | e.g. a kicker outscoring three of the team's skill-position starters |

**Optimal lineup solving.** Assigning players to starting slots is a transversal
matroid, so greedy-by-score is provably optimal *if* you test each addition with an
augmenting-path search rather than just filling slots in order. `lineup.py` does that
— it correctly bumps a WR out of the FLEX and into the WR slot to make room for an
RB, which a naive fill-in-order pass gets wrong. FLEX, SUPER_FLEX, REC_FLEX, WRRB_FLEX
and IDP slots are all handled from the league's own `roster_positions`.

---

## Setup

### 1. Find your league ID

It's in the URL when you open your league on the web:

```
https://sleeper.com/leagues/1234567890123456789/team
                            ^^^^^^^^^^^^^^^^^^^ this
```

### 2. Run it locally

```bash
cd fantasy-roast
pip install -r requirements.txt

export SLEEPER_LEAGUE_ID=1234567890123456789
export ANTHROPIC_API_KEY=sk-ant-...

# See the raw material without spending a token
python -m sleeper_roast --facts-only

# Write the roast
python -m sleeper_roast
```

The roast goes to `roasts/<season>-week-<NN>.md` and to stdout.

### 3. Turn on the weekly run

The workflow lives at [`.github/workflows/weekly-roast.yml`](../.github/workflows/weekly-roast.yml).
In the repo's **Settings → Secrets and variables → Actions**, add:

| Kind | Name | Value |
|---|---|---|
| Secret | `ANTHROPIC_API_KEY` | Your Anthropic API key |
| Variable | `SLEEPER_LEAGUE_ID` | Your league ID |

It fires Tuesdays at 15:00 UTC (10am ET in winter, 11am during daylight time), skips
itself outside September–January, and commits the new roast file back to the repo. You
can also trigger it by hand from the Actions tab and pick a specific week or tone.

To move the time, edit the `cron` line — it's UTC, so subtract 5 hours for ET in
winter and 4 in the fall.

---

## Options

```
--league-id ID     Sleeper league ID (or SLEEPER_LEAGUE_ID)
--week N           Week to roast (default: most recently completed week)
--tone TONE        mild | medium | brutal   (default: brutal)
--out-dir DIR      Where to write the markdown (default: roasts)
--facts-only       Print the fact sheet and exit — no API call, no cost
--save-facts       Write the fact sheet alongside the roast
--model ID         Claude model (default: claude-opus-5)
--cache-dir DIR    Where to cache the NFL player map
-v, --verbose      Verbose logging
```

**Tones.** `brutal` is the default: profanity allowed, group-chat-of-old-friends
energy. `medium` is sharp but safe for a mixed league. `mild` is light ribbing. In all
three, the prompt keeps the material on football decisions — it will not make jokes
about race, gender, religion, sexuality, disability, appearance, or anyone's family.

**Week selection.** Sleeper rolls its `week` counter forward on Tuesday morning, so
"the current week" is ambiguous exactly when this runs. The default checks whether the
current week has any scores yet and steps back one week if it doesn't. Pass `--week`
to override.

---

## Delivery

Sleeper's API is **read-only** — there is no endpoint for posting into league chat, so
the roast can't be pushed there automatically. As configured, you get it three ways:

1. Committed to `roasts/` in the repo
2. Rendered in the Actions run summary — open the run and copy it straight out
3. Printed to stdout when you run it locally

Copy-pasting into Sleeper takes about five seconds. If you'd rather it post itself,
adding a Discord, Slack, or GroupMe webhook is a few lines in `cli.py` — say the word.

---

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

31 tests, no network access required — `tests/conftest.py` builds a four-team,
two-week synthetic league and every expected value in the assertions is hand-derived
from it. That covers the lineup solver, the analysis, the fact-sheet rendering, and
the CLI (with a stubbed API client).

```
sleeper_roast/
  sleeper.py   Read-only Sleeper client: retries, backoff, disk-cached player map
  lineup.py    Optimal-lineup solver
  analyze.py   Raw payloads -> the week's facts
  render.py    Facts -> the markdown fact sheet the model reads
  roast.py     Fact sheet -> Claude -> roast
  cli.py       Argument parsing and orchestration
```

## Notes and limitations

- Sleeper has no public projections endpoint, so "bust of the week" is measured
  against what the rest of the league actually scored, not against a projection.
- Optimal-lineup math assumes you'd never be forced to start a player with negative
  points. If your kicker room is a disaster, the optimal number is a hair generous.
- The `/players/nfl` payload is ~5MB. It's cached on disk for 24 hours and in the
  Actions cache between runs.
- The league's own `roster_positions` drives slot eligibility, so superflex, 2QB, and
  IDP leagues work without configuration.
