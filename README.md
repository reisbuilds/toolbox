# toolbox

Reusable Claude Code skills for designing and presenting work.

## Design harness

One studio process for every design project. You're the creative director. It routes each request to a small team, keeps track of what was asked, and won't bring work to review until measured checks pass.

```
your request
   │
   ▼
orchestrator ── picks a route ── logs each ask in your words
   │
   ├─ Thought Partner   the why: research, intent, brief, two or three directions
   ├─ YOU CHOOSE        on bigger rounds, before anything is built
   ├─ Maker             builds exactly the brief
   ├─ GATE              scripts measure the rendered result
   ├─ Verifier          fresh eyes judge what scripts can't
   └─ Amplifier         one bolder move; after approval, carries it outward
   │
   ▼
your review ── approve, or send notes for the next round
```

### Install

```
/plugin install design-harness --marketplace reisbuilds/toolbox
```

Needs Python 3 and Node. The rendered checks also need Playwright with Chromium. Without it the gate says INCOMPLETE, never PASS.

### Use

Just describe the work: "Start a design project for this app", "Here are the client's notes from today", "Audit this landing page". Or start with a shortcut:

| Command | Starts |
|---|---|
| `/design-harness` | anything |
| `/design-lifecycle [focus]` | product UI: direction, tokens, key screens, brief |
| `/project-showcase [focus]` | documentation, case study or deck |

### Routes

| Route | When | Team |
|---|---|---|
| quick | one small, clear change | orchestrator |
| light | up to three clear notes | Maker, Verifier |
| full | more notes, or a change of direction | everyone |
| feedback | notes from a client call | everyone; every point gets mapped |
| kickoff | a new project | Thought Partner, Amplifier. You approve the intent. |
| rollout | the work is approved | Amplifier, Verifier |
| audit | judging existing work | Verifier; nothing changes |

On a `full` round or a kickoff, it stops after the brief and asks you to pick a direction. Smaller rounds skip that. You can mix options, ask for others, or change your mind until review.

### Craft packs

| Pack | For |
|---|---|
| `product-ui` | apps, sites, dashboards, design systems |
| `brand-social` | visual systems, social templates, Canva kits, client decks |
| `story-deck` | documentation, case studies, decks |

New kind of work? Copy a pack in `packs/` and change it. The process stays the same.

Anything particular to one client, audience or community belongs in that project's own rules (`CLAUDE.md` or Claude project instructions). The harness reads those first, and they win over the studio file and the packs.

### What the gate measures

Contrast as rendered, clipped, covered, overlapping and off-canvas text, sentences broken by layout, slides that don't match in size, type size, tap targets, missing images, script errors, fonts and colors outside the system, changes nobody asked for, and quotes, links and figures that aren't in your sources.

It can't tell you if the work is any good. That's what the Verifier and you are for.

It also counts what only a person can judge. How much is on the first screen, beside the last version, so the creative director can say if it's crowded. And every new line of copy, so someone reads it out loud.

### Each project keeps

```
design/
  project.md      intent, asks ledger, decisions, deliverables, round log
  tokens.json     palette, fonts, approved color pairs
  harness.json    what gets checked, and any waivers
  sources/        what quotes, links and figures are checked against
  rounds/01/      brief, change list, gate report, verdict, before and after renders
```

**Keep client projects out of public repos, including this one.**

### Change it

| To change | Edit |
|---|---|
| taste, voice, credit | [`studio.md`](plugins/design-harness/skills/design-harness/studio.md) |
| how one kind of work is done | [`packs/`](plugins/design-harness/skills/design-harness/packs) |
| what each role does | [`roles/`](plugins/design-harness/skills/design-harness/roles) |
| what's measured or blocked | [`scripts/`](plugins/design-harness/skills/design-harness/scripts), then `python3 plugins/design-harness/tests/run.py` |

Raise `version` in `plugin.json` with each change so installed copies update.

## Older output

`.design/` and `DESIGN_BRIEF.md` were made by the first version of these skills and describe that version. Their contrast figures were estimated, and several are wrong.
