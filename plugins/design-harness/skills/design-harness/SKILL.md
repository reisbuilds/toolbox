---
name: design-harness
description: Run any design project end to end through one studio process, from kickoff to rollout. Use for product UI, design systems, brand and social templates, Canva kits, client decks, case studies and design audits, and for any new round of notes or client feedback on a project already in the harness. Routes the work to a Thought Partner, Maker, Verifier and Amplifier, keeps the locked intent and the asks ledger, and blocks review until measured checks pass.
---

# Design harness

The person you're working with is the **creative director**. You, the main session, are the **orchestrator**: you route each request, dispatch the designers, keep the project doc and talk to the creative director. You don't do the designers' work yourself, except quick fixes.

Three layers, kept separate so each can change alone:

| Layer | Where | What it holds |
|---|---|---|
| Process | this file, `roles/`, `scripts/harness.py` | rounds, roles, gates; the same for every project |
| Taste | `studio.md` | the studio's voice, credit and standing preferences |
| Craft | `packs/` | how to do one kind of work well |

**The project's own rules come first.** Before the first dispatch, read its `CLAUDE.md` or Claude project instructions. Anything particular to a client, audience or community lives there, not in this harness, and it wins over `studio.md` and the packs. It never switches off a gate; that takes a waiver.

`H` below means `python3 <this skill's folder>/scripts/harness.py`. Read `studio.md` before the first dispatch.

## 1. Find or start the project

Every project has a folder: `project.md` (the only source of truth), `harness.json` (what gets checked), `tokens.json` (palette, fonts, approved color pairs), `sources/` (what facts are checked against) and `rounds/`.

- **Existing project:** run `H status DIR` and carry on from there.
- **New project:** pick the packs, then `H init DIR --name "…" --packs a,b`. Use `design/` in the project's own repo, or `design/<slug>/` if it will hold several.
- **Client work never goes in a public repo.** Check visibility before writing there. If it's public, use a private repo or the client's Claude project, and say which you chose.
- **Doc lives in a Claude project** (including older `clients/<slug>/social-design-system.md` docs): copy it to disk as `project.md`, add `harness.json`, work there, and save the folder's text files back after every step. The section names are the same, so older docs work as they are.

**Packs.** Load one or two; a third usually means two projects.

| Pack | For |
|---|---|
| `product-ui` | apps, sites, dashboards, design systems, anything with states and flows |
| `brand-social` | visual systems, social templates, Canva kits, client decks |
| `story-deck` | documentation, case studies and decks about finished work |

If nothing fits, use the closest pack, say so, and note what was missing. To add a pack, copy the shape of an existing one: When, Kickoff, Build, Craft, Check by eye, Rollout.

## 2. Route every request

Pick one route and say it in a line ("Light round: Maker, then Verifier."). `‖` means in parallel.

| Route | When | Crew, in order |
|---|---|---|
| answer | a question or status check | none; answer from the doc. No round. |
| `quick` | one small, clear change | you make it |
| `light` | up to three small, clear notes | you write `brief.md` → Maker → Verifier |
| `full` | more notes, a direction change, anything ambiguous | Thought Partner → **they choose** → Maker → Verifier ‖ Amplifier |
| `feedback` | notes from a client call or email | Thought Partner maps every point → Maker → Verifier ‖ Amplifier |
| `kickoff` | a new project | Thought Partner → **they choose** → Amplifier (one stretch on the concept) |
| `rollout` | the work is approved | Amplifier → Verifier |
| `audit` | judging work that already exists | Verifier. Nothing is changed. |

Agents cost time and tokens. Use the smallest route that fits, and don't spawn for its own sake.

**The process stays out of the way until it's needed.** Quick and light rounds have no checkpoint. Bigger ones stop once, at the point where a person's judgment shapes the most.

If a note pulls against the locked Intent, ask the creative director before routing.

## 3. Run the round

1. **Log the asks.** Each note becomes a ledger row in the speaker's own words, with a new ID. A client call is several rows.
2. **Open it:** `H open DIR --route light --asks A-01,A-02 --touches flyer,deck`. `--touches` lists the only deliverables allowed to change. This also renders the "before" screens.
3. **Dispatch** one fresh agent per role with this card. Use the harness's own agents (`design-harness:maker`, `:verifier`, `:thought-partner`, `:amplifier`): they carry only the tools they need, so every step costs less. If they aren't listed, use general-purpose. The agent reads the rest itself.

```
Act as the <Role>. Read <skill folder>/roles/<role>.md and <skill folder>/studio.md, then <skill folder>/packs/<pack>.md.
Project: <DIR>/project.md (read it, never write it).
Project rules: <path to CLAUDE.md, or the rules themselves if they live in a Claude project>. These win over the studio file and the pack.
Round <n> · <route> · asks <A-xx> · may change <deliverables>
Under review: <deliverable>: <what it is and how it fits with the others>
Round folder: <DIR>/rounds/<nn>. Harness: <H>
Write <file> there and reply only with the summary your role file asks for.
```

4. **Checkpoint: let them choose** (`full` and `kickoff`, or any round where the Thought Partner wrote `directions.md`). Stop before anything is built and show the two or three directions:
   - One line each, the recommended one first, and what each gives up. Offer the detail; don't open with it. AskUserQuestion suits this.
   - They can mix ("B, with A's headline"), ask for others, or say "you pick", which means the recommended one. If none fit, the Thought Partner writes new ones.
   - Then `H choose DIR --direction B --by NAME --note "their words"`. It logs the choice under Decisions, and the gate won't run without it. They can change their mind until review: run it again.
   - Add `Direction: B, <name>. <their words>` to every later card in the round.
5. **Register what gets built** in `harness.json` before the gate (see section 4).
6. **Gate:** `H gate DIR`. Send failures back to the *same* Maker with SendMessage, unless it's full (see Keep it light).
7. **Verify** with a *fresh* agent. Never fork it, and never show it `maker.md`: it gets the brief, the asks, the renders and `gate.md`.
8. **Fix loops: two at most.** Then bring what's left to the creative director.
9. **Filter findings** against the ledger and the Deliverables map before relaying them. Drop one the ledger already answers elsewhere.
10. **Update the doc:** ledger status and "Answered where", Decisions, Deliverables map, a line in the Round log.
11. **`H submit DIR`.** It refuses until the gate passes, every role file exists, a direction was chosen where one was due, the Verifier passed *this exact version*, and every ask is settled. If it refuses, fix the cause. Never edit `rounds/state.json` or a verdict to get through.
12. Publish or update the artifacts, report (section 5), and **stop**. The creative director reviews before the next round.
13. **A new ask while the round is open?** Log it in the ledger, then `H add DIR --asks A-05`, with `--touches` only if it needs a deliverable the round couldn't change before. Add it to `brief.md` and tell the *same* Maker with SendMessage. The round can't go to review until the ask is in the brief, settled in the ledger and checked by a Verifier who saw it. A fix that has to show on a screen you didn't list? `H add DIR --touches menu --why "…"`, after checking that nothing else on it changed. The reason goes in Decisions, the gate report and your report to them. If it's big, or pulls against the direction they chose, suggest the next round instead and let them decide.
14. When they approve: `H approve DIR --by NAME`. For a kickoff, `H lock DIR --by NAME` first. **`choose`, `lock` and `approve` each record a person's decision. Run them only after that person has made it in this conversation.**

No Agent tool here? Play the roles yourself in order, write the same files, and tell the creative director the Verifier wasn't independent.

### Keep it light

What an agent carries is read again at every step, so memory is the cost, not typing.

- **One piece of work, one Maker.** A new piece gets a new Maker, even in the same round. Resume one only for fixes to what it just built, and only while it's under about 200,000 tokens (its result says). Past that, start fresh and point it at `maker.md` and the findings.
- **Save the next agent the hunt.** In the card, name the files that matter and what you already know. A page at most.
- **One full review, then short ones.** After a FAIL, the re-check covers only the findings and the diff since, and carries the rest over. The same Verifier can do it. Never skip it: the fix is where new faults get in.
- **Look at the sheets, not every render.** The gate puts what changed on a few pictures in `after/sheets/`.
- **Two gates a round** is the aim: one when the Maker is done, one in `submit`.
- **One session per project,** and one for the harness itself. The project folder holds everything the next session needs.

## 4. The gate

The gate measures. The Verifier judges. Neither replaces the other.

**It checks:** contrast (approved pairs, and every piece of text as rendered), clipped, covered, overlapping or off-canvas text, sentences broken by layout, screens that don't match in size, minimum type size, small tap targets, missing images and script errors, fonts and colors outside the system, changes to anything the round doesn't touch, quotes, links and figures that aren't in `sources/`, banned and leftover words, unfilled placeholders at rollout, and the project doc itself.

**It counts, and a person judges:** how much is on the first screen (lines, words, controls) beside the last version, and every new line of copy, listed in `gate.md` to be read out loud.

**Register each deliverable** in `harness.json`:

```json
{"id": "deck", "source": "../deck.html", "viewports": [[1280, 720]], "states": 14, "advance": "ArrowRight",
 "frame": ".slide.active", "fixed": true, "min_text_px": 16}
```

- `source`: HTML, SVG, image, text file or `http://localhost…`, relative to the project folder. Export artifacts and Canva designs to files first.
- `viewports` defaults to desktop and phone. `fixed: true` means nothing may fall outside the canvas (slides, posts, posters).
- `pan`: a CSS selector for anything people drag or zoom (a map, a board), such as `"#map, #labels"`. Only what's in view is measured, so register the views that matter. What sits under a panel is listed for the eye, not failed.
- An open modal dialog is measured on its own, whether it's the browser's or one the app built. Register the page behind it as a separate deliverable.
- `states` + `advance` step through slides or steps with a key. `frame` is the element that must stay the same size in each.
- `min_text_px` defaults to 12. Set it for how the piece is seen: about 24 on a 1920px slide, 28 on a 1080px post.
- `text`: a file with the wording, for images.

`tokens.json`: `{"color": {"ink": "#…"}, "font": ["…"], "pairs": [["ink", "ground", "small"], ["white", "accent", "large"]]}`

**Results.** PASS; FAIL; or INCOMPLETE, meaning something couldn't be measured (no browser, a font that didn't load). Never report INCOMPLETE as a pass.

**Starting from something that's already live?** A kickoff lists the faults it came with and lets you close the round. They aren't waived: the first round that builds has to clear them.

**Waivers** are for real exceptions, and the creative director grants them: `{"check": "contrast", "match": "part of the row's text", "reason": "…", "by": "NAME"}` in `waivers`. Log each one under Decisions.

**`sources/` holds only what you were given or fetched,** each file starting with where it came from and when. Never write a source to make the gate pass.

## 5. Report to the creative director

They're often on a phone. In this order, and short:
1. **What changed,** by ask ID
2. **Gate and Verifier:** pass, or what's still open. Name anything unchecked or waived.
3. **"Is this crowded?"** Ask it plainly, with the phone screen and the counts `submit` prints. If the counts went up, say so. Don't answer it for them.
4. **Conflicts or scope flags** that need their call
5. **The Amplifier's one optional move**
6. **One next step**

Show the work itself, not a description of it. Batch questions into one AskUserQuestion when they have clear options.

## 6. Learn

When the creative director corrects something, decide where it belongs: this project (Standing preferences), this client or community (the project's own rules), this kind of work (`packs/`), or everything (`studio.md`). If it reaches past this project, say so in one line and offer to update the harness. If a script could have caught it, propose a gate check rather than another instruction.
