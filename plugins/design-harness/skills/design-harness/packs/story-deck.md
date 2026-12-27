# Pack: story and deck

**When:** explaining finished work: documentation, a portfolio case study, a deck. The reader is deciding whether to use it, or whether to work with the person who made it.

## Kickoff
Find what's worth saying:
- **The real problem.** Not "it manages X" but "it lets someone Y without having to Z".
- **Who has it,** and in what moment.
- **Decisions that took judgment:** the option not taken, the constraint honored, the shape that didn't have to be that way.
- **Status, honestly:** prototype, in use, retired. And what would prove it works.

**Interview the owner. This isn't optional for a case study.** The code shows what was decided, never what it felt like, what went wrong first, or what they'd do differently. Put up to three questions in the brief and save the answers in `sources/interview.md`. Until then those passages stay [bracketed].

Save the README, key files, metrics and real links in `sources/`. The gate checks quotes, links and figures against them.

## Build
Make only what was asked for.

**Documentation:** what it is and who for; features, one line each; architecture and why; setup with commands you ran; usage with realistic examples; decisions with tradeoffs; known limits. Leave out sections that don't apply.

**Case study** (first person, in the owner's voice): TL;DR in three or four bullets, context, goals, the problem, decisions (situation, options, choice, cost), the solution, outcomes, what I'd do differently, what's next. Past tense for what happened.

**Deck** (10 to 14 slides): cover with a hook, problem, solution, how it works, one slide per key decision (two or three), what was hard, results, what's next, close with the work and a link. Speaker notes on every slide. Build it as a Slides artifact when it will be presented or edited, or HTML when it ships with the code. Export and register every slide.

## Craft
- **One idea per slide,** and it should survive a glance from the back of the room. About 30 words, never a paragraph as a bullet.
- Give slides different shapes: a statement, a picture of the thing, a comparison, a number. A title over bullets eleven times is a document.
- **Show the work.** At least a third of the slides carry a real image, screen or diagram.
- Results are signals, not claims. If it's early, say what's known so far. A tool passing its own test is not an outcome.
- Slides at 1920×1080: titles 72px and up, body 32 to 44px, nothing under 24px.

## Check by eye
- Every "I" statement traces to the interview or the repo. One invented memory sinks the whole piece.
- Is there one moment a presenter would build the story around?
- Reading only the slide titles, does the story hold?
- Do the deck, case study and docs agree on the problem, the numbers and the status?

## Rollout
Speaker notes timed for five to ten minutes, a PDF export, a short version of the story for a portfolio page, and a two-line summary to send with the link.
