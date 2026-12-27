# Pack: product UI

**When:** an app, site, dashboard or design system. The work is screens with states, and people will build from it.

## Kickoff
- From the code: genre, platform, existing components, routes, and any theme or tokens already in use. **Extend what exists.** Propose replacing it only if the brief says so.
- Maturity: greenfield, emerging (patterns but no system) or established. It decides how much to define.
- Three to five core flows, each named by what the person is trying to get done.
- Four to six tone words, each with what it rules out ("calm: no badges competing for attention").
- Five to eight references from shipping products in the same genre. Try Mobbin's `search_screens` if that connector is on, then web search. For each: navigation, main action, density, card or list, type contrast. End with three specific moves worth borrowing.

## Build
**Prove it on one screen before specifying a system.** A thousand lines of spec that nobody has seen rendered is not a design.

1. `tokens.json`: palette with semantic names (ink, ground, accent, success…), fonts, and **every approved text and background pair**. If a color can't carry small text, don't pair it as small.
2. **The key screen** of the most important flow, as working HTML or in the project's own framework, with real content.
3. After approval, the remaining flows and their states.
4. `system.md` beside them: type scale, spacing (4px base), radii, elevation, and each component with variants, states and the token names it uses. Write it from what was built, so the two can't disagree.

**States:** for every view with data: empty, loading, error, success, partial. Make each reachable by URL (`?state=empty`) and register it, so it's rendered and checked.

Register pages at desktop and phone sizes.

## Craft
- One primary action per view, labeled with what it does ("Copy command", not "Get started").
- Accent color only for what's interactive or active. Status is never color alone: icon and label too.
- Every type size, space and radius comes from the scale.
- Errors sit next to what went wrong and say how to recover.
- Tap targets 44px on phones. Visible keyboard focus. Respect reduced motion.
- Motion explains a change. If it explains nothing, cut it.

## Check by eye
- Could someone finish the core flow without help?
- Does it look like *this* product, or like any dark dashboard with an indigo accent?
- Do empty and error states help, or just exist?
- Does the phone layout have its own logic, or is it the desktop one squeezed?

## Rollout
- `DESIGN_BRIEF.md`: the Intent, the philosophy in three or four sentences, tokens, components, at least five decisions each with why and what it cost, and open items. Short enough to be read.
- Tokens in the project's format (CSS variables, Tailwind theme, native).
- A build order: tokens, primitives, one full flow, the rest.
