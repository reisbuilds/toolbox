# Pack: brand and social system

**When:** a visual system people without a designer will use every week: social templates, a Canva kit, a client deck.

The full run makes four things, each shown to the creative director before the next: templates, a color board, a Canva kit, a client deck.

## Kickoff
- Read the client's site: what kind of organization, who it talks to, name, mission phrase, programs (with the colors and photos already paired with each), logo colors, history, city.
- **Check for a parent brand** and what the local organization may change.
- **Find the idea they already own,** in their own words. It becomes one or two signature devices: for example, a frame shape for the place and a drawn line for the people.
- If the logo's colors closely match a well-known local team, steer the palette away so posts don't read as fan gear. Otherwise let the logo lead.
- Ask for a marketing or communications plan. If it has content pillars, merge them with the organization's own: keep the names and colors members know, add the plan's definitions.
- Questions worth asking: which templates first; how far the brand can evolve (recommend: keep the logo, evolve the rest); how they'll use it (recommend: mockups, then Canva).
- Verify every date with a search.

## Build: templates
Default set: four feed posts at 1080×1350, an events round-up as post and story (up to five events, a small pillar-color dot each, a legend), and one event story at 1080×1920. Choose the four from what they post most: a gathering, learning or impact, a person, an ask. Mark each one's main audience and write to it.

Each template has one `pillar` setting that switches color and label. Three or four pillars at most.

Build on a Design canvas, or HTML. Export each at full size and register it: `fixed: true`, `min_text_px: 28`.

**House style.** Each of these was a correction once:
- **Warm and familiar, never formal.** Organic, hand-cut shapes. Photos in soft frames shaped by the concept, tilted 2 to 5° like snapshots, with a smaller detail photo overlapping the main one, bordered in the ground color.
- **The signature device on every post,** simple enough to be one SVG.
- **One handwritten note per post,** five words or fewer, 56 to 64px.
- **No interface elements in a graphic layout.** No pills, chips, buttons, cards, boxed labels or hard rules. Set details straight on the page like a magazine: an italic serif line for when, a small sans line for where.
- **Impact numbers:** the figure large in the headline face, a small source line, no box.
- **Headlines** in sentence case, short and warm, in a soft display serif. Default faces: Fraunces (SOFT 100, WONK 1, weight 500), DM Sans, Caveat for the note. Keep the client's own fonts where they fit these jobs.
- **Fixed places** for logo, label, photos, headline, details and footer, so nobody can break the layout by using it.
- **Stories:** keep the top 250px and bottom 340px clear, with a safe-zone guide that toggles and room for the link sticker.

## Build: color, from the logo
- **The logo's own colors, brighter.** Neighbors on the wheel become a pair. One color becomes a tonal range plus a neighbor. Many colors: the two the community owns most. Black or very muted: ask which color they already treat as theirs.
- **A light ground** for temperature contrast (cream against cool, cooler off-white against warm) and **a dark ink** from the logo's darkest color for all small type.
- **One complementary spark,** opposite the main hue, only for the handwritten note and only on the ground. 3:1 there.
- **60 / 30 / 10:** ground; one pillar field and photos; ink, device and spark.
- **Each pillar gets a family:** vibrant field, deep tone for its label, pale tint, accent for the device. The accent is the *other* logo color, so they meet in every post. Families also differ in lightness. Keep associations members already have, and fix any two pillars sharing a color.
- Lead with one pillar per post. Vibrant fields sit behind photos, not type. Pale tints may sit behind type. The note stays on the ground.
- Put all of it in `tokens.json` with approved pairs, and make a **color board**: foundations, a column per pillar, the 60/30/10 bar, the guidelines.

## Build: photos
Ask for the organization's own and test the templates with them.
- Real people over stock. Candid and posed both work. Show buildings when the place is the story.
- Décor brings in stray color; crop tight on faces.
- Main frames need originals 1080px wide or more. Website-sized images fit only the small frames.
- Children: only photos the organization confirms are cleared. People receiving services: only with their consent; otherwise show volunteers, hands and the work.

## Build: Canva kit
A zip with fonts, shapes, reference PNGs and a README. Look for a Canva connector first.

- **Fonts.** Canva has Fraunces but can't set its SOFT axis. Build static files with fontTools `instancer` from `@fontsource-variable/fraunces` (`fraunces-latin-full-{normal,italic}.woff2`): Regular wght 500, Bold 650 (both SOFT 100, WONK 1, opsz 72), Italic 400 (SOFT 100, WONK 0, opsz 36). Set name IDs 1, 2, 3, 4 and 6, `usWeightClass`, `fsSelection` and `macStyle`; name the family "Fraunces Soft [initials]"; include the OFL. For any other font, confirm it's in Canva or licensed for upload.
- **Shapes, per template:** `1-color-shapes.svg` (artboard size, both blobs, so Canva shows two swatches), `2-<photo>-backing.svg`, `3-<photo>-frame.svg` (tight, unrotated), `4-<device>.svg` (artboard size, outlined to a filled polygon with shapely `buffer(3, cap_style=1, join_style=1)`, because Canva recolors fills, not strokes). Convert CSS 8-value radii to cubic arcs with k = 0.5523, scaling down any side over 100%.
- **Prove it:** rebuild each template from the kit's SVGs, render it, and compare with the design.
- **README:** Canva for Nonprofits if they may qualify; the Frame Maker app, since Canva can't make custom frames; a Brand Kit palette per pillar; font upload; build order (background, shapes, backings, frames, device, text); a table per template with X, Y, W×H, rotation, font, size and color for every layer; guidelines for whoever fills it in.

## Check by eye
- Could a volunteer fill this in on a phone and have it still look right?
- Does it look like *them* with the logo covered?
- Is it warm? Anything boxed, stiff or corporate goes back.
- Do the kit, deck and templates match?

## Rollout: the client deck, about 14 slides
Client's ground and ink, dark statement slides in the ink, the system's own faces. Sizes 120 / 72 / 44 / 32 / 24. Build it as a Slides artifact.

1. Cover: the community's own phrase and where it comes from, "A visual language for [Org]", the credit, the device drawn across
2. "You already have the story": name, logo, history, pillars, their site on phones and desktop
3. The challenge
4. The idea and its two devices, with a template
5. From formal to familiar: six principles
6. Color, straight from the logo
7. The pillars: swatch, name, definition, what the color means
8. Four color guidelines anyone can use
9. Type: each face, one job
10. The templates in a row
11. Stories and safe zones
12. Photography: our faces, our places
13. Built to live in Canva
14. Close, warmly, with the credit

After client feedback, the deck recaps *every* point they raised and where it's answered.

Also: a sample package (one real event in every format), staff guidance and caption voice.
