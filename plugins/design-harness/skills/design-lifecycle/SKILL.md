---
name: design-lifecycle
description: Shortcut into the design harness for a product. Give an app or site a design direction, tokens, key screens and a design brief, from its codebase. Invoke with /design-lifecycle, or /design-lifecycle followed by a focus such as "onboarding flow".
---

# Design lifecycle

This is the design harness with the `product-ui` pack. Load the `design-harness` skill (`../design-harness/SKILL.md`) and follow it.

- Pack: `product-ui`. Focus: `$ARGUMENTS`, or the whole product if that's empty. Put the focus in the Intent's "In scope".
- No harness project yet: start one and run a kickoff. Stop for the creative director's approval of the Intent.
- Already one: show its status and route the request.
- An older run left `.design/` or `DESIGN_BRIEF.md`? Treat them as input to check, not as truth. Their contrast figures were estimated, so measure again.
