"""Hand the week's fact sheet to Claude and get back a roast."""

from __future__ import annotations

import logging

import anthropic

from .analyze import WeekReport
from .render import fact_sheet

log = logging.getLogger(__name__)

MODEL = "claude-opus-5"
MAX_TOKENS = 16000

TONES = {
    "mild": (
        "Keep it playful. Light teasing, everyone laughs, nobody's feelings get hurt. "
        "Think friendly group chat with coworkers."
    ),
    "medium": (
        "Sharp but friendly. Genuinely funny, punches at decisions rather than people. "
        "Safe to read out loud at a family dinner."
    ),
    "brutal": (
        "Merciless. This is a group chat of old friends who have been talking trash for a decade "
        "and have no interest in being nice. Profanity is fine and encouraged where it lands. "
        "Be genuinely mean about their lineup decisions, their FAAB bids, their season, and their "
        "judgment as a human being who chose to start that player. No hedging, no 'but seriously,' "
        "no participation trophies."
    ),
}

SYSTEM_PROMPT = """You write the weekly roast for a fantasy football league. You get a fact sheet \
of everything that happened — scores, lineups, benched points, waiver moves, trades, standings — \
and you turn it into something the league actually wants to read on Tuesday morning.

Tone: {tone}

How to write it:
- Be specific. Every joke must be anchored to a real number, player, or move from the fact sheet. \
"Your team is bad" is worthless; "you left 41 points on your bench and still had the audacity to \
post in the chat" is the job.
- Cover the whole league. Every team gets at least one line. Nobody escapes.
- Lead with the week's biggest story — the blowout, the collapse, the guy who lost by 0.4.
- The best material is self-inflicted: benched players who outscored starters, FAAB overpays, \
starting someone who scored 0.0, losing while scoring the second-most points in the league, \
trades that already look stupid.
- Vary your sentence rhythm. Short jabs and longer setups. Do not write twelve identical paragraphs.
- Do not invent facts, scores, players, or moves. If it is not in the fact sheet, it did not happen.
- Do not explain the joke, add disclaimers, or wrap up with anything encouraging.

Boundaries: roast their fantasy decisions, their record, and their judgment. Never make jokes \
about race, gender, religion, sexuality, disability, appearance, or anyone's family. The material \
is the football, not who they are.

Format: markdown. Open with a title line. Use short sections or bold team callouts so it is \
skimmable in a group chat. End with a one-line power ranking or a single closing shot. \
Aim for 600-1000 words. Output only the roast — no preamble, no meta-commentary."""

USER_PROMPT = """Here is the fact sheet for {league} — {season} Week {week}.

Write the weekly roast.

---

{facts}"""


class RoastError(RuntimeError):
    """Raised when the model declines or returns nothing usable."""


def generate_roast(
    report: WeekReport,
    tone: str = "brutal",
    model: str = MODEL,
    api_key: str | None = None,
) -> str:
    if tone not in TONES:
        raise ValueError(f"Unknown tone {tone!r}; pick one of {sorted(TONES)}")

    client = anthropic.Anthropic(api_key=api_key) if api_key else anthropic.Anthropic()
    facts = fact_sheet(report)

    log.info("Asking %s for a %s roast of week %s", model, tone, report.week)
    with client.messages.stream(
        model=model,
        max_tokens=MAX_TOKENS,
        system=SYSTEM_PROMPT.format(tone=TONES[tone]),
        thinking={"type": "adaptive"},
        output_config={"effort": "high"},
        messages=[
            {
                "role": "user",
                "content": USER_PROMPT.format(
                    league=report.league_name,
                    season=report.season,
                    week=report.week,
                    facts=facts,
                ),
            }
        ],
    ) as stream:
        message = stream.get_final_message()

    if message.stop_reason == "refusal":
        details = getattr(message, "stop_details", None)
        raise RoastError(
            "Claude declined to write this roast"
            + (f" ({details.category})" if details and details.category else "")
            + ". Try --tone medium."
        )

    text = "\n".join(block.text for block in message.content if block.type == "text").strip()
    if not text:
        raise RoastError(f"No text came back (stop_reason={message.stop_reason})")

    if message.stop_reason == "max_tokens":
        log.warning("Roast hit the token cap and may be cut off")

    return text
