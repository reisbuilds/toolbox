#!/usr/bin/env node
// Renders deliverables and measures what a viewer would actually see.
// Usage: node render.js job.json   (job: {out, items:[{id, target, viewports, states, advance, frame, fixed, pan}]})
//        node render.js --diff pairs.json   (pairs: [[before, after], ...])
//        node render.js --sheets sheets.json   (sheets: {out, shots:[{file, label}]})
// Prints JSON to stdout. Judging pass/fail is harness.py's job, not this file's.
const fs = require('fs'), os = require('os'), path = require('path'), { pathToFileURL, fileURLToPath } = require('url');

function loadPlaywright() {
  for (const m of ['playwright', 'playwright-core', '@playwright/test']) {
    try { return require(m); } catch (e) { /* try the next one */ }
  }
  console.error('NO_BROWSER: Playwright is not installed'); process.exit(3);
}
async function launch() {
  const { chromium } = loadPlaywright();
  const paths = [undefined, process.env.CHROME_PATH, '/opt/pw-browsers/chromium', '/usr/bin/google-chrome', '/usr/bin/chromium'];
  for (const p of paths) {
    if (p !== undefined && (!p || !fs.existsSync(p))) continue;
    try { return await chromium.launch(p ? { executablePath: p } : {}); } catch (e) { /* try the next one */ }
  }
  console.error('NO_BROWSER: no Chromium could be started'); process.exit(3);
}

// Runs in the page.
function measure({ frame, fixed, pan }) {
  // rgb() is read as written. Newer color functions (oklab, oklch, color-mix) are painted on one pixel and read back.
  const dot = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true }), seenColors = new Map();
  const parse = c => {
    if (c.startsWith('rgb')) { const m = c.match(/[\d.]+/g); return { r: +m[0], g: +m[1], b: +m[2], a: m[3] === undefined ? 1 : +m[3] }; }
    if (seenColors.has(c)) return seenColors.get(c);
    let out = null;
    if (/^(oklab|oklch|lab|lch|color|hsl|hwb)\(/.test(c) && CSS.supports('color', c)) {
      dot.clearRect(0, 0, 1, 1); dot.fillStyle = c; dot.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = dot.getImageData(0, 0, 1, 1).data; out = { r, g, b, a: Math.round(a / 2.55) / 100 };
    }
    seenColors.set(c, out); return out;
  };
  const over = (t, b) => { const a = t.a + b.a * (1 - t.a); if (!a) return { r: 0, g: 0, b: 0, a: 0 };
    const f = k => (t[k] * t.a + b[k] * b.a * (1 - t.a)) / a; return { r: f('r'), g: f('g'), b: f('b'), a }; };
  const lum = c => { const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return .2126 * f(c.r) + .7152 * f(c.g) + .0722 * f(c.b); };
  const hex = c => '#' + ['r', 'g', 'b'].map(k => Math.round(c[k]).toString(16).padStart(2, '0')).join('').toUpperCase();
  const label = el => el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (typeof el.className === 'string' && el.className.trim() ? '.' + el.className.trim().split(/\s+/).join('.') : '');
  const opacity = el => { let o = 1; for (let e = el; e; e = e.parentElement) o *= +getComputedStyle(e).opacity; return o; };
  // Text hidden from sight on purpose for screen readers: inside a box of a pixel or less that cuts off its contents.
  const forReaders = el => { for (let e = el; e && e !== document.body; e = e.parentElement) {
    const b = e.getBoundingClientRect(), s = getComputedStyle(e);
    if (b.width <= 1 && b.height <= 1 && /absolute|fixed/.test(s.position) && /hidden|clip/.test(s.overflowX)) return true; } return false; };
  const W = innerWidth, H = innerHeight, issues = [], texts = [], colors = {}, fonts = {}, surface = { away: 0, under: 0, tiny: 0 };
  const cut = (a, b) => [Math.max(a[0], b[0]), Math.max(a[1], b[1]), Math.min(a[2], b[2]), Math.min(a[3], b[3])];
  const area = b => Math.max(0, b[2] - b[0]) * Math.max(0, b[3] - b[1]);
  const boxOf = e => { const b = e.getBoundingClientRect(); return [b.left, b.top, b.right, b.bottom]; };
  const inside = (b, x, y) => x >= b[0] && x <= b[2] && y >= b[1] && y <= b[3];
  const upFrom = (el, want) => { const out = []; for (let e = el; e && e !== document.body && e !== document.documentElement; e = e.parentElement) {
    const o = getComputedStyle(e); if (want.test(o.overflowX) || want.test(o.overflowY)) out.push(e); } return out; };
  // An open modal makes the page behind it inert. That page is its own screen, so only the modal is measured here.
  const native = [...document.querySelectorAll('dialog')].filter(d => d.matches(':modal')).pop();
  const modals = native ? [native] : [...document.querySelectorAll('[data-harness-modal]')];
  const behind = e => modals.length > 0 && !modals.some(d => d.contains(e));
  const scrolled = new Map();
  // Whole lines as a person reads them (inline pieces joined), and which of them are in view before anyone scrolls.
  const lines = new Map(), inView = new Set();
  const lineOf = el => { if (el instanceof SVGElement) return el.closest('text') || el;
    let e = el; while (e.parentElement && /^(inline|contents)$/.test(getComputedStyle(e).display)) e = e.parentElement; return e; };

  const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
  for (let n; (n = walker.nextNode());) {
    const s = n.textContent.replace(/\s+/g, ' ').trim(), el = n.parentElement;
    if (!s || !el || ['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'TITLE'].includes(el.tagName)) continue;
    if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    const r = range.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue;
    if (forReaders(el) || behind(el)) continue;
    const cs = getComputedStyle(el), svg = el instanceof SVGElement, t = { node: el, text: s.slice(0, 90), full: s, el: label(el),
      size: Math.round(parseFloat(cs.fontSize) * 10) / 10, weight: +cs.fontWeight || 400, box: [r.left, r.top, r.right, r.bottom].map(Math.round),
      lines: [...range.getClientRects()].filter(q => q.width > 1).map(q => [q.left, q.top, q.right, q.bottom]),
      disabled: !!el.closest('[disabled],[aria-disabled="true"]') };
    // A label shortened with "…" is only as wide as the box that shortens it. The hidden rest isn't on top of anything.
    const short = upFrom(el, /hidden|clip/).find(e => getComputedStyle(e).textOverflow === 'ellipsis');
    if (short) t.lines = t.lines.map(q => cut(q, boxOf(short)));
    // A surface people drag (a map, a canvas, a board) is bigger than its window on purpose. Only what is in view counts.
    const drags = !!pan && !!el.closest(pan);
    if (drags) {
      const view = upFrom(el, /hidden|clip|auto|scroll/).map(boxOf).reduce(cut, [0, 0, W, H]), q = t.lines[0] || t.box;
      if (!inside(view, (q[0] + q[2]) / 2, (q[1] + q[3]) / 2)) { surface.away++; continue; }
    }
    const scrollers = upFrom(el, /auto|scroll/);
    // Tabs, a header or a sheet lying over the page, on a solid ground.
    t.over = []; for (let e = el; e; e = e.parentElement) if (/sticky|fixed|absolute/.test(getComputedStyle(e).position)) t.over.push(e);
    t.scroller = scrollers[0]; t.shown = t.lines.map(q => scrollers.map(boxOf).reduce(cut, q));
    fonts[cs.fontFamily.split(',')[0].replace(/["']/g, '').trim()] = 1;
    // Clipped or off the canvas?
    if (fixed && (r.left < -2 || r.top < -2 || r.right > W + 2 || r.bottom > H + 2)) issues.push({ kind: 'off-canvas', el: t.el, text: t.text });
    for (let a = drags ? null : el; a && a !== document.documentElement; a = a.parentElement) {
      const as = getComputedStyle(a); if (as.overflowX === 'visible' && as.overflowY === 'visible') continue;
      if (as.textOverflow === 'ellipsis') break;
      const b = a.getBoundingClientRect(), hid = v => v === 'hidden' || v === 'clip';
      if ((hid(as.overflowX) && (r.right > b.right + 2 || r.left < b.left - 2)) || (hid(as.overflowY) && (r.bottom > b.bottom + 2 || r.top < b.top - 2)))
        issues.push({ kind: 'clipped', el: t.el, text: t.text, by: label(a) });
      break;
    }
    // Contrast: composite everything painted behind the middle of the first line.
    const line = range.getClientRects()[0] || r, x = line.left + line.width / 2, y = line.top + line.height / 2;
    let fg = parse(svg ? cs.fill : cs.color);
    scrollTo(0, Math.max(0, y + scrollY - H / 2));
    if (scrollers.length) { // Text further down a scrolling panel: scroll to it, or it can't be measured at all.
      for (const e of scrollers) if (!scrolled.has(e)) scrolled.set(e, [e.scrollLeft, e.scrollTop]);
      for (const e of scrollers) { const q = range.getClientRects()[0] || line, b = boxOf(e), opt = { behavior: 'instant' };
        opt.top = e.scrollTop + (q.top + q.bottom - b[1] - b[3]) / 2;
        if (q.left < b[0] || q.right > b[2]) opt.left = e.scrollLeft + (q.left + q.right - b[0] - b[2]) / 2;
        e.scrollTo(opt); }
    }
    const now = range.getClientRects()[0], y2 = now ? now.top + line.height / 2 : y;
    const stack = document.elementsFromPoint(now ? now.left + now.width / 2 : x, y2), at = stack.indexOf(el);
    // Covered by something opaque? Sample along the first line. Its own button or card is behind it, even with a bigger tap area on top. Open dialogs cover the page on purpose.
    const l2 = range.getClientRects()[0] || line, cover = [.05, .3, .5, .7, .95].map(k => {
      const st = document.elementsFromPoint(l2.left + l2.width * k, l2.top + l2.height / 2), i = st.indexOf(el);
      return (i < 0 ? [] : st.slice(0, i)).find(e => !el.contains(e) && !e.contains(el) && !e.closest('dialog[open],[role=dialog],[aria-modal=true]') && opacity(e) > .5
        && (e.tagName === 'IMG' || (parse(getComputedStyle(e).backgroundColor) || { a: 0 }).a > .5));
    }).find(Boolean);
    if (cover && drags) { surface.under++; t.under = true; } // It slides out from under a panel; whether it matters is for the eye.
    else if (cover) issues.push({ kind: 'covered', el: t.el, text: t.text, by: label(cover) });
    for (const e of scrollers) { const [left, top] = scrolled.get(e); e.scrollTo({ left, top, behavior: 'instant' }); }
    scrollTo(0, 0);
    if (fg && at >= 0 && !(cs.webkitTextFillColor && parse(cs.webkitTextFillColor) && parse(cs.webkitTextFillColor).a === 0)) {
      let layers = [], known = true;
      for (const e of stack.slice(at)) {
        const es = getComputedStyle(e), none = v => v === 'none' || (parse(v) || { a: 1 }).a === 0;
        if (e instanceof SVGElement && e !== el && none(es.fill) && none(es.stroke)) continue; // an invisible hit area
        if (es.backgroundImage !== 'none' || ['IMG', 'VIDEO', 'CANVAS', 'PICTURE', 'IFRAME'].includes(e.tagName) || (e instanceof SVGElement && e !== el && e.tagName !== 'svg')) { known = false; break; }
        const c = parse(es.backgroundColor); if (!c) { known = false; break; }
        if (c.a) { layers.push({ ...c, a: c.a * opacity(e) }); if (layers[layers.length - 1].a >= .999) break; }
      }
      if (known) {
        let bg = { r: 255, g: 255, b: 255, a: 1 };
        for (const l of layers.reverse()) bg = over(l, bg);
        const ink = over({ ...fg, a: fg.a * opacity(el) }, bg), [lo, hi] = [lum(ink), lum(bg)].sort((p, q) => p - q);
        t.fg = hex(fg); t.bg = hex(bg); t.ratio = Math.floor((hi + .05) / (lo + .05) * 100) / 100;
      }
    }
    texts.push(t);
    const whole = lineOf(el), q = t.shown[0] || t.box, mid = (q[1] + q[3]) / 2;
    lines.set(whole, (lines.has(whole) ? lines.get(whole) + ' ' : '') + s);
    if (area(q) > 0 && mid >= 0 && mid <= H && q[0] < W && q[2] > 0) inView.add(whole);
  }
  // Text sitting on other text, compared line by line so a wrapped sentence doesn't collide with its own inline pieces.
  // Text scrolled out of its panel isn't on anything: across panels, only the parts in view are compared.
  const hits = (a, b) => area(cut(a, b)) > .35 * Math.min(area(a), area(b));
  // Text under a solid bar or sheet is hidden, not tangled. Text that can never come out from under it is caught as 'covered' above.
  const solid = e => (parse(getComputedStyle(e).backgroundColor) || { a: 0 }).a >= .9;
  const hides = (a, b) => a.over.some(e => !e.contains(b.node) && solid(e));
  const part = (t, o) => t.scroller === o.scroller ? t.lines : t.shown;
  for (let i = 0; i < texts.length; i++) for (let j = i + 1; j < texts.length; j++)
    if (!texts[i].under && !texts[j].under && !hides(texts[i], texts[j]) && !hides(texts[j], texts[i]) && hits2(texts[i].box, texts[j].box) && part(texts[i], texts[j]).some(a => part(texts[j], texts[i]).some(b => hits(a, b))))
      issues.push({ kind: 'text-overlap', el: texts[i].el, text: texts[i].text, by: texts[j].text });
  function hits2(a, b) { return a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]; }
  for (const t of texts) { delete t.lines; delete t.shown; delete t.scroller; delete t.node; delete t.over; }

  for (const el of document.querySelectorAll('body *')) {
    if (behind(el)) continue;
    if (!el.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    const cs = getComputedStyle(el);
    for (const c of [cs.backgroundColor, cs.color]) { const p = parse(c); if (p && p.a >= .999) colors[hex(p)] = (colors[hex(p)] || 0) + 1; }
    // A sentence whose inline pieces became separate flex/grid columns.
    if (/flex|grid/.test(cs.display)) {
      const words = [...el.childNodes].filter(n => n.nodeType === 3 && n.textContent.trim());
      if (words.length >= 2 && el.children.length) issues.push({ kind: 'broken-sentence', el: label(el), text: el.textContent.replace(/\s+/g, ' ').trim().slice(0, 90) });
    }
    if (el.tagName === 'IMG' && el.complete && !el.naturalWidth) issues.push({ kind: 'missing-image', el: label(el), text: el.getAttribute('src') || '' });
  }
  if (document.documentElement.scrollWidth > W + 2) issues.push({ kind: 'sideways-scroll', el: 'page', text: `${document.documentElement.scrollWidth}px of content in a ${W}px window` });
  const targets = W > 480 ? [] : [...document.querySelectorAll('button,select,textarea,input:not([type=hidden]),[role=button]')]
    .filter(e => e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) && !behind(e) && !(e.closest('label') && e.tagName === 'INPUT'))
    .filter(e => { // Stops on a zoomable surface shrink when people zoom out, so they're counted for the eye instead of failed.
      if (!pan || !e.closest(pan)) return true;
      const b = boxOf(e), v = cut(b, upFrom(e, /hidden|clip|auto|scroll/).map(boxOf).reduce(cut, [0, 0, W, H]));
      if (area(v) > 0 && Math.min(b[2] - b[0], b[3] - b[1]) < 24) surface.tiny++;
      return false; })
    .map(e => { const b = e.getBoundingClientRect(); return [label(e), (e.textContent || e.getAttribute('aria-label') || '').trim().slice(0, 40), Math.round(b.width), Math.round(b.height)]; })
    .filter(t => t[2] > 1 && t[3] > 1);
  const controls = [...document.querySelectorAll('a[href],button,select,textarea,input:not([type=hidden]),[role=button]')].filter(e =>
    e.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true }) && !behind(e)
    && area(upFrom(e, /hidden|clip|auto|scroll/).map(boxOf).reduce(cut, cut(boxOf(e), [0, 0, W, H]))) > 1).length;
  const first = { lines: inView.size, words: [...inView].reduce((n, e) => n + lines.get(e).split(/\s+/).length, 0), controls };
  let frameBox = null;
  if (frame) { const f = [...document.querySelectorAll(frame)].find(e => e.checkVisibility({ checkOpacity: true })); if (f) { const b = f.getBoundingClientRect(); frameBox = [b.width, b.height].map(Math.round); } }
  const seen = new Set();
  return { texts, colors, fonts: Object.keys(fonts), frameBox, targets, first, lines: [...new Set(lines.values())], surface: pan ? surface : null, issues: issues.filter(i => { const k = i.kind + i.el + i.text; return !seen.has(k) && seen.add(k); }) };
}

// Screens are photographed side by side, each in its own window. Most of the time goes on waiting for pages, so four at once is steady and about three times quicker.
const LANES = Math.max(1, Math.min(4, +process.env.HARNESS_LANES || os.cpus().length));
async function side_by_side(jobs, run) {
  const out = []; let next = 0;
  await Promise.all(Array.from({ length: LANES }, async () => { while (next < jobs.length) { const i = next++; out[i] = await run(jobs[i]); } }));
  return out;
}

async function render(job) {
  const browser = await launch();
  fs.mkdirSync(job.out, { recursive: true });
  const all = await side_by_side(job.items.flatMap(it => it.viewports.map(([w, h]) => ({ it, w, h }))), async ({ it, w, h }) => {
    const screens = [];
    const page = await browser.newPage({ viewport: { width: w, height: h }, reducedMotion: 'reduce' });
    const net = [], loaded = new Set();
    page.on('requestfailed', r => net.push({ url: r.url(), type: r.resourceType() }));
    page.on('response', r => { if (r.status() >= 400) net.push({ url: r.url(), type: r.resourceType() }); });
    page.on('requestfinished', r => { if (r.url().startsWith('file:')) loaded.add(fileURLToPath(r.url().split(/[?#]/)[0])); });
    const errors = []; page.on('pageerror', e => errors.push(String(e).slice(0, 200)));
    const url = /^https?:/.test(it.target) ? it.target : pathToFileURL(path.resolve(it.target)).href;
    try { await page.goto(url, { waitUntil: 'load', timeout: 30000 }); }
    catch (e) { screens.push({ id: it.id, name: `${it.id}@${w}x${h}`, fatal: String(e).split('\n')[0] }); await page.close(); return screens; }
    await page.addStyleTag({ content: '*,*::before,*::after{transition:none!important;animation:none!important;caret-color:transparent!important}' }).catch(() => {});
    // Pictures that wait to be scrolled to would be in one photo and missing from the next: ask for them now, and wait.
    await page.evaluate(() => { const late = [...document.querySelectorAll('img[loading=lazy]')].map(i => { i.loading = 'eager'; return i.decode().catch(() => {}); });
      return Promise.race([Promise.all(late), new Promise(r => setTimeout(r, 8000))]); });
    await page.evaluate(() => document.fonts && Promise.race([document.fonts.ready, new Promise(r => setTimeout(r, 5000))]));
    await page.waitForTimeout(it.settle || 150);
    for (let s = 1; s <= (it.states || 1); s++) {
      if (s > 1) { await page.keyboard.press(it.advance || 'ArrowRight'); await page.waitForTimeout(120); }
      const name = `${it.id}@${w}x${h}` + ((it.states || 1) > 1 ? `-${String(s).padStart(2, '0')}` : ''), file = path.join(job.out, name + '.png');
      await page.screenshot({ path: file, fullPage: !it.fixed });
      // Most apps build their own modals: a role=dialog that says so, or that stays touchable while the page is switched off. Noted before the next line switches everything on.
      await page.evaluate(() => { const touch = e => getComputedStyle(e).pointerEvents !== 'none', off = !touch(document.body);
        for (const d of document.querySelectorAll('[role=dialog],[role=alertdialog]'))
          d.toggleAttribute('data-harness-modal', d.checkVisibility({ visibilityProperty: true }) && touch(d) && (off || d.getAttribute('aria-modal') === 'true')); });
      const probe = await page.addStyleTag({ content: '*{pointer-events:auto!important}' });
      const facts = await page.evaluate(measure, { frame: it.frame, fixed: !!it.fixed, pan: it.pan });
      await probe.evaluate(n => n.remove());
      screens.push({ id: it.id, name, file, state: s, ...facts });
    }
    const last = screens[screens.length - 1]; last.net = net; last.errors = errors; last.loaded = [...loaded];
    await page.close();
    return screens;
  });
  await browser.close(); return { screens: all.flat() };
}

async function diff(pairs) {
  const browser = await launch(), pages = [];
  const out = await side_by_side(pairs, async ([a, b]) => {
    const page = pages.pop() || await browser.newPage(), uri = f => 'data:image/png;base64,' + fs.readFileSync(f).toString('base64');
    const r = await page.evaluate(async ([a, b]) => {
      const load = async u => { const i = new Image(); i.src = u; await i.decode(); return i; };
      const [p, q] = [await load(a), await load(b)];
      if (p.width !== q.width || p.height !== q.height) return { changed: 100, note: `size ${p.width}x${p.height} became ${q.width}x${q.height}` };
      const px = i => { const c = new OffscreenCanvas(i.width, i.height).getContext('2d'); c.drawImage(i, 0, 0); return c.getImageData(0, 0, i.width, i.height).data; };
      const x = px(p), y = px(q); let n = 0;
      for (let k = 0; k < x.length; k += 4) if (Math.abs(x[k] - y[k]) + Math.abs(x[k + 1] - y[k + 1]) + Math.abs(x[k + 2] - y[k + 2]) > 30) n++;
      return { changed: Math.round(n / (x.length / 4) * 1e4) / 100 };
    }, [uri(a), uri(b)]);
    pages.push(page); return r;
  });
  await browser.close(); return out;
}

// Every screen that changed, on as few pictures as possible, at a size that can still be read. Opening screens one at a time is the dearest thing an agent does.
async function sheets({ out, shots }) {
  const browser = await launch(), page = await browser.newPage(), made = [];
  const uri = f => 'data:image/png;base64,' + fs.readFileSync(f).toString('base64');
  fs.mkdirSync(out, { recursive: true });
  const W = 1560, H = 1560, GAP = 20, CAP = 26; // Much bigger than this and it's shrunk on the way in.
  const pieces = [];
  for (const s of shots) {
    const [w, h] = await page.evaluate(async u => { const i = new Image(); i.src = u; await i.decode(); return [i.width, i.height]; }, uri(s.file));
    const k = w > 800 ? 770 / w : 1, part = Math.floor((H - CAP - GAP) / k), n = Math.ceil(h / part);
    for (let i = 0; i < n; i++) pieces.push({ ...s, k, w: w * k, y: i * part, h: Math.min(part, h - i * part) * k, full: h * k, label: s.label + (n > 1 ? ` (${i + 1} of ${n})` : '') });
  }
  const pages = []; let now = null;
  for (const p of pieces) { // Left to right in order, then a new row, then a new sheet.
    if (now && now.x + p.w > W) { now.y += now.row + GAP; now.x = 0; now.row = 0; }
    if (!now || now.y + CAP + p.h > H) pages.push(now = { x: 0, y: 0, row: 0, items: [] });
    now.items.push({ ...p, left: now.x, top: now.y }); now.x += p.w + GAP; now.row = Math.max(now.row, p.h + CAP);
  }
  const esc = t => t.replace(/[&<]/g, c => ({ '&': '&amp;', '<': '&lt;' })[c]);
  for (const [i, sheet] of pages.entries()) {
    const w = Math.ceil(Math.max(...sheet.items.map(p => p.left + p.w))), h = Math.ceil(Math.max(...sheet.items.map(p => p.top + CAP + p.h))), file = path.join(out, `sheet-${String(i + 1).padStart(2, '0')}.png`);
    await page.setViewportSize({ width: w, height: h });
    await page.setContent(`<style>body{margin:0;background:#5b5b63;color:#fff;font:600 15px/${CAP}px sans-serif}p{position:absolute;margin:0;white-space:nowrap;overflow:hidden}div{position:absolute;overflow:hidden}img{display:block;position:absolute;left:0}</style>` + sheet.items.map(p =>
      `<p style="left:${p.left}px;top:${p.top}px;width:${p.w}px">${esc(p.label)}</p><div style="left:${p.left}px;top:${p.top + CAP}px;width:${p.w}px;height:${p.h}px"><img src="${uri(p.file)}" style="width:${p.w}px;height:${p.full}px;top:${-p.y * p.k}px"></div>`).join(''));
    await page.evaluate(() => Promise.all([...document.images].map(i => i.decode())));
    await page.screenshot({ path: file }); made.push(file);
  }
  await browser.close(); return made;
}

(async () => {
  const [a, b] = process.argv.slice(2);
  const out = a === '--sheets' ? await sheets(JSON.parse(fs.readFileSync(b))) : a === '--diff' ? await diff(JSON.parse(fs.readFileSync(b))) : await render(JSON.parse(fs.readFileSync(a)));
  process.stdout.write(JSON.stringify(out));
})().catch(e => { console.error(e); process.exit(1); });
