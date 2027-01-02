#!/usr/bin/env python3
"""Design harness: project state, rounds and gates. Standard library only.

  harness.py init    DIR --name "Client" [--packs product-ui,story-deck]
  harness.py status  DIR
  harness.py open    DIR --route light --asks A-01,A-02 [--touches deck,flyer]
  harness.py add     DIR --asks A-05 [--touches card]     an ask that arrives while the round is open
  harness.py add     DIR --touches menu --why "…"         a screen this round has to change after all
  harness.py choose  DIR --direction B --by NAME [--note "their words"]   the creative director's pick
  harness.py gate    DIR              run every check; write gate.md in the round folder
  harness.py submit  DIR              gate + required files + verdict; then "in review"
  harness.py lock    DIR --by NAME    lock the Intent, once the creative director approves it
  harness.py approve DIR --by NAME    close the round, once the creative director approves it

Exit codes: 0 pass, 1 fail, 2 incomplete (something could not be checked).
"""
import argparse, datetime, hashlib, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
# Files each route must leave in the round folder before the work goes to review.
ROUTES = {
    "quick": [],
    "light": ["brief.md", "maker.md", "verifier.md"],
    "full": ["brief.md", "directions.md", "maker.md", "verifier.md", "amplifier.md"],
    "feedback": ["brief.md", "maker.md", "verifier.md", "amplifier.md"],
    "kickoff": ["brief.md", "directions.md", "amplifier.md"],
    "rollout": ["amplifier.md", "verifier.md"],
    "audit": ["verifier.md"],
}
BUILDS = {"quick", "light", "full", "feedback", "rollout", "audit"}
SECTIONS = ["Round state", "Intent", "Asks ledger", "Decisions", "Standing preferences", "Deliverables map"]
INTENT = ["Goal", "Audience", "Problem", "Idea", "Success", "In scope", "Out of scope", "People"]
STATUSES = ["open", "in progress", "done", "declined", "parked"]
COLS = ["ID", "Date", "From", "Their words", "Status", "Answered where", "Verified"]
BANNED = ["lorem ipsum", "leverage", "seamless", "synergy", "synergistic", "holistic", "scalable solution",
          "best-in-class", "cutting-edge", "game-changing", "elevate your", "unlock the power"]
LEFTOVER = r"\b(TODO|TBD|FIXME|XXX)\b"
# Wording that describes the file instead of telling a visitor what's in it.
FILE_TALK = (r"\b(?:(?:has|with|there'?s|there is) no (?:sound|audio)|\d+[- ]second (?:\w+ )?(?:video|tour|version|demo|clip|animation|loop)"
             r"|(?:this|the) (?:image|picture|screenshot|video|gif|animation|diagram|illustration) (?:above |below )?(?:shows|depicts|illustrates))\b")


class Stop(Exception):
    pass


def today():
    return datetime.date.today().isoformat()


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:12]


# ---------- project.md ----------
class Doc:
    def __init__(self, folder):
        self.path = Path(folder) / "project.md"
        if not self.path.exists():
            raise Stop(f"No project.md in {folder}. Run init first.")
        self.text = self.path.read_text()

    def section(self, name):
        m = re.search(rf"^## {name}\b[^\n]*\n(.*?)(?=^## |\Z)", self.text, re.M | re.S)
        return m.group(1) if m else None

    def replace(self, name, body, heading=None):
        def sub(m):
            return (heading or m.group(1)) + "\n" + body.strip("\n") + "\n\n"
        self.text = re.sub(rf"^(## {name}\b[^\n]*)\n(.*?)(?=^## |\Z)", sub, self.text, count=1, flags=re.M | re.S)

    def save(self):
        self.path.write_text(self.text)

    @property
    def locked(self):
        return bool(re.search(r"^## Intent \(locked", self.text, re.M))

    def intent(self):
        body, out = self.section("Intent") or "", {}
        for f in INTENT:
            m = re.search(rf"^- (?:The )?{f}[^:\n]*:[ \t]*(.*(?:\n  +.*)*)", body, re.M | re.I)
            out[f] = m.group(1).strip() if m else None
        return out

    def intent_hash(self):
        return hashlib.sha256(re.sub(r"\s+", " ", self.section("Intent") or "").encode()).hexdigest()[:12]

    def asks(self):
        """Ledger rows. Raises on a malformed table instead of quietly reading less."""
        rows = [l for l in (self.section("Asks ledger") or "").splitlines() if l.strip().startswith("|")]
        if not rows:
            raise Stop("Asks ledger has no table.")
        split = lambda l: [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", l.strip())[1:-1]]
        if split(rows[0]) != COLS:
            raise Stop(f"Asks ledger columns must be: {' | '.join(COLS)}")
        out = []
        for l in rows[2:]:
            c = split(l)
            if len(c) != len(COLS):
                raise Stop(f"Asks ledger row has {len(c)} cells, needs {len(COLS)}: {l.strip()[:80]}")
            if any(c):
                out.append(dict(zip(COLS, c)))
        return out

    def write_asks(self, rows):
        esc = lambda v: v.replace("|", "\\|")
        table = ["| " + " | ".join(COLS) + " |", "|" + "---|" * len(COLS)]
        table += ["| " + " | ".join(esc(r[c]) for c in COLS) + " |" for r in rows]
        rest = [l for l in (self.section("Asks ledger") or "").splitlines() if not l.strip().startswith("|")]
        self.replace("Asks ledger", "\n".join(table + rest))

    def lint(self):
        bad = [f"Section missing: ## {s}" for s in SECTIONS if self.section(s) is None]
        if bad:
            return bad
        if self.locked:
            for f, v in self.intent().items():
                if not v or re.fullmatch(r"\[.*\]", v, re.S):
                    bad.append(f"Intent is locked but '{f}' is empty")
        seen = set()
        for r in self.asks():
            i = r["ID"]
            if not re.fullmatch(r"A-\d{2,}", i):
                bad.append(f"Ask ID '{i}' should look like A-01")
            if i in seen:
                bad.append(f"{i} appears twice in the ledger")
            seen.add(i)
            st = r["Status"].lower()
            word = next((s for s in STATUSES if st.startswith(s)), None)
            if not word:
                bad.append(f"{i}: status '{r['Status']}' is not one of {', '.join(STATUSES)}")
            if word in ("declined", "parked") and len(st) <= len(word) + 2:
                bad.append(f"{i}: {word} needs a reason, e.g. \"{word} (separate pitch)\"")
            if word == "done" and not r["Answered where"]:
                bad.append(f"{i}: done, but 'Answered where' is empty")
            if not r["Their words"]:
                bad.append(f"{i}: 'Their words' is empty")
        return bad


# ---------- project folder ----------
class Project:
    def __init__(self, folder):
        self.dir = Path(folder).resolve()
        self.doc = Doc(self.dir)
        self.cfg = json.loads((self.dir / "harness.json").read_text())
        self.state_file = self.dir / "rounds" / "state.json"
        if self.state_file.exists():
            self.state = json.loads(self.state_file.read_text())
        else:  # new project, or an older doc brought in: carry on from its round number
            m = re.search(r"Round (\d+)", self.doc.section("Round state") or "")
            self.state = {"round": int(m.group(1)) if m else 0, "status": "closed"}

    def save_state(self):
        self.state_file.parent.mkdir(exist_ok=True)
        self.state_file.write_text(json.dumps(self.state, indent=2) + "\n")
        s = self.state
        crew = [f.split(".")[0].replace("brief", "thought partner") for f in ROUTES[s["route"]] if f != "directions.md"] or ["orchestrator"]
        self.doc.replace("Round state", f"Round {s['round']} · {s['route']} · asks [{', '.join(s['asks']) or 'none'}] · "
                                        f"crew [{', '.join(crew)}] · {s['status']}")
        self.doc.save()

    @property
    def round_dir(self):
        return self.dir / "rounds" / f"{self.state['round']:02d}"

    def directions(self):
        """The options in directions.md, as {"A": "name"}. None if the file isn't there."""
        f = self.round_dir / "directions.md"
        if not f.exists():
            return None
        found = re.findall(r"^## ([A-Z])[:.] *(\S.*)$", f.read_text(), re.M)
        if not 2 <= len(found) <= 3 or len({k for k, _ in found}) != len(found):
            raise Stop("directions.md needs two or three options, each under its own heading like '## A: Name'.")
        return {k: v.strip() for k, v in found}

    def awaiting_choice(self):
        """Why the round can't go on until a person picks a direction, or None. Small rounds never ask."""
        options, choice = self.directions(), self.state.get("choice")
        if options is None:
            return "directions.md is missing: write two or three directions" if "directions.md" in ROUTES[self.state["route"]] else None
        if not choice:
            return "no direction has been chosen; show the creative director the options"
        if choice["options"] != file_hash(self.round_dir / "directions.md"):
            return "directions.md changed after the choice; ask again"
        return None

    @property
    def deliverables(self):
        return self.cfg.get("deliverables", [])

    def target(self, d):
        s = d["source"]
        return s if re.match(r"https?:", s) else str((self.dir / s).resolve())

    def kind(self, d):
        s = d["source"].lower()
        if re.match(r"https?:", s) or s.endswith((".html", ".htm", ".svg")):
            return "page"
        return "image" if s.endswith((".png", ".jpg", ".jpeg", ".webp")) else "text"

    def exists(self, d):
        t = self.target(d)
        return t.startswith("http") or Path(t).exists()


def node(args_json, flag=None):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(args_json, f)
    cmd = ["node", str(HERE / "render.js")] + ([flag] if flag else []) + [f.name]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    except FileNotFoundError:
        return None, "Node.js is not installed"
    except subprocess.TimeoutExpired:
        return None, "rendering took longer than 10 minutes"
    finally:
        Path(f.name).unlink(missing_ok=True)
    if p.returncode:
        return None, (p.stderr.strip().splitlines() or ["renderer failed"])[0]
    return json.loads(p.stdout), None


def render(project, out):
    items = [{"id": d["id"], "target": project.target(d), "viewports": d.get("viewports", [[1440, 900], [390, 844]]),
              "states": d.get("states", 1), "advance": d.get("advance"), "frame": d.get("frame"),
              "fixed": d.get("fixed", False), "pan": d.get("pan"), "settle": d.get("settle")}
             for d in project.deliverables if project.kind(d) == "page" and project.exists(d)]
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    for d in project.deliverables:
        if project.kind(d) == "image" and project.exists(d):
            shutil.copy(project.target(d), out / (d["id"] + Path(d["source"]).suffix))
    if not items:
        return [], None
    data, err = node({"out": str(out), "items": items})
    return (data or {}).get("screens", []), err


# ---------- checks ----------
def luminance(h):
    h = h.lstrip("#")
    h = "".join(c * 2 for c in h) if len(h) == 3 else h
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = [f(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4)]
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    lo, hi = sorted([luminance(a), luminance(b)])
    return int((hi + .05) / (lo + .05) * 100) / 100  # round down: 4.499 is not 4.5


def plain(s):
    s = s.translate(str.maketrans("“”‘’\u00a0–—", "\"\"'' --"))
    return re.sub(r"\s+", " ", s).strip().lower()


class Report:
    def __init__(self):
        self.rows, self.changed, self.sheets = [], {}, []

    def add(self, level, check, where, what, key=None):
        """Rows sharing a key are the same problem seen on several screens; they merge into one."""
        for r in self.rows if key else []:
            if r.get("key") == [level, check, *map(str, key)]:
                r["also"].append(where)
                return
        self.rows.append({"level": level, "check": check, "where": where, "what": what,
                          **({"key": [level, check, *map(str, key)], "also": []} if key else {})})

    def finish(self):
        for r in self.rows:
            r.pop("key", None)
            also = list(dict.fromkeys(r.pop("also", [])))
            if also:
                r["where"] += f" and {len(also)} more"
                r["screens"] = also

    def waive(self, waivers):
        for r in self.rows:
            for w in waivers:
                if r["level"] in ("fail", "unchecked") and w.get("by") and w.get("reason") and w.get("match") \
                        and w.get("check") == r["check"] and w["match"] in f"{r['where']} {r['what']}":
                    r["level"], r["what"] = "waived", f"{r['what']} (waived by {w['by']}: {w['reason']})"

    def failed(self, name):
        return any(r["level"] == "fail" and (r["where"] == name or name in r.get("also", [])) for r in self.rows)

    def count(self, level):
        return sum(r["level"] == level for r in self.rows)

    @property
    def result(self):
        return "FAIL" if self.count("fail") else "INCOMPLETE" if self.count("unchecked") else "PASS"


def check_tokens(p, rep):
    f = p.dir / p.cfg.get("tokens", "tokens.json")
    if not f.exists():
        rep.add("warn", "tokens", f.name, "no token file, so palette and fonts were not compared")
        return None
    t = json.loads(f.read_text())
    colors = t.get("color", {})
    for fg, bg, size in t.get("pairs", []):
        if fg not in colors or bg not in colors:
            rep.add("fail", "tokens", f"{fg} on {bg}", "pair names a color that is not in the palette")
            continue
        need, got = (3 if size == "large" else 4.5), contrast(colors[fg], colors[bg])
        rep.add("pass" if got >= need else "fail", "contrast", f"{fg} on {bg}", f"{got}:1, needs {need}:1 for {size} type")
    if colors and not t.get("pairs"):
        rep.add("fail", "tokens", f.name, "palette has no approved pairs; list which color may sit on which")
    return t


def check_screens(p, screens, tokens, rep):
    by_id = {d["id"]: d for d in p.deliverables}
    fontset = {x.lower() for x in (tokens or {}).get("font", [])}
    palette = {c.upper() for c in (tokens or {}).get("color", {}).values()}
    frames, used_fonts, stray = {}, {}, {}
    for s in screens:
        d, name = by_id[s["id"]], s["name"]
        if s.get("fatal"):
            rep.add("fail", "render", name, s["fatal"])
            continue
        for i in s["issues"]:
            by = f", by {i['by']}" if i["kind"] in ("clipped", "covered") else f", under \"{i['by']}\"" if i["kind"] == "text-overlap" else ""
            rep.add("fail", "layout", name, f"{i['kind']}: {i['el']} \"{i['text']}\"{by}", (s["id"], i["kind"], i["el"], i["text"]))
        small, low, unknown, floor = {}, {}, 0, d.get("min_text_px", 12)
        for t in s["texts"]:
            if t["size"] < floor:
                small.setdefault((t["el"], t["size"]), t)
            if "ratio" not in t:
                unknown += 1
            elif not t["disabled"]:
                need = 3 if t["size"] >= 24 or (t["size"] >= 18.66 and t["weight"] >= 700) else 4.5
                if t["ratio"] < need:
                    low.setdefault((t["el"], t["fg"], t["bg"]), (t, need))
        for (el, size), t in small.items():
            rep.add("fail", "type size", name, f"{el} \"{t['text'][:50]}\" is {size}px, floor is {floor}px", (s["id"], el, size))
        for (el, fg, bg), (t, need) in low.items():
            rep.add("fail", "contrast", name, f"{el} \"{t['text'][:50]}\" {fg} on {bg} is {t['ratio']}:1, needs {need}:1", (s["id"], el, fg, bg))
        if unknown:
            rep.add("look", "contrast", name, f"{unknown} piece(s) of text over a photo, gradient or shape; judge by eye")
        moved = s.get("surface") or {}
        if moved.get("under"):
            rep.add("look", "layout", name, f"{moved['under']} label(s) on the movable surface sit under a panel or control; judge by eye")
        if moved.get("tiny"):
            rep.add("look", "tap target", name, f"{moved['tiny']} target(s) on the movable surface are under 24px at this zoom; can a finger still pick one?")
        if moved.get("away"):
            rep.add("look", "layout", name, f"{moved['away']} label(s) on the movable surface are out of view here and weren't measured")
        for el, text, bw, bh in s["targets"]:
            if d.get("fixed") or min(bw, bh) >= 44:
                continue
            tiny = min(bw, bh) < 24
            rep.add("fail" if tiny else "warn", "tap target", name, f"{el} \"{text}\" is {bw}x{bh}px on a phone, "
                    + ("minimum is 24" if tiny else "44 is comfortable"), (s["id"], el, bw, bh))
        if s.get("frameBox"):
            frames.setdefault((s["id"], name.split("@")[1].split("-")[0]), {}).setdefault(tuple(s["frameBox"]), []).append(name)
        elif d.get("frame"):
            rep.add("fail", "layout", name, f"nothing visible matches frame '{d['frame']}'")
        for f in s["fonts"]:
            used_fonts.setdefault(s["id"], set()).add(f)
        for c in s["colors"]:
            if palette and c not in palette and c not in ("#000000", "#FFFFFF"):
                stray.setdefault(s["id"], set()).add(c)
        for e in s.get("errors", []):
            rep.add("fail", "render", name, f"script error: {e}")
        for n in s.get("net", []):
            if n["type"] in ("font", "stylesheet") and n["url"].startswith("http"):
                rep.add("unchecked", "fonts", name, f"could not load {n['url'][:90]}; text was measured in a fallback font", (n["url"],))
            else:
                rep.add("fail", "render", name, f"missing {n['type']}: {n['url'][-90:]}")
        if not rep.failed(name):
            rep.add("pass", "render", name, "no layout, size or contrast problems measured")
    for (i, size), boxes in frames.items():
        if len(boxes) > 1:
            common = max(boxes, key=lambda b: len(boxes[b]))
            for b, names in boxes.items():
                if b != common:
                    rep.add("fail", "layout", ", ".join(names), f"frame is {b[0]}x{b[1]}, the others are {common[0]}x{common[1]}")
    for i, fs in used_fonts.items():
        extra = sorted(f for f in fs if fontset and f.lower() not in fontset)
        if extra:
            rep.add("warn", "tokens", i, f"fonts outside the system: {', '.join(extra)}")
        if len(fs) > p.cfg.get("max_fonts", 4):
            rep.add("warn", "tokens", i, f"{len(fs)} font families in use")
    for i, cs in stray.items():
        rep.add("warn", "tokens", i, f"{len(cs)} color(s) outside the palette: {', '.join(sorted(cs)[:8])}")


def check_scope(p, rep):
    """Nothing changed that wasn't asked."""
    before, after = p.round_dir / "before", p.round_dir / "after"
    touches = set(p.state.get("touches", []))
    for w in p.state.get("added", []):
        if w["touches"] and not w["asks"]:
            rep.add("look", "scope", ", ".join(w["touches"]), f"added to this round after it opened: {w['why']}")
    pairs = [(b, after / b.name) for b in sorted(before.glob("*.png"))] if before.exists() else []
    if len(pairs) < p.state.get("before", 0):
        rep.add("unchecked", "scope", "before/", f"{p.state['before'] - len(pairs)} of this round's before renders are missing, so changes can't be compared")
    gone = [b.name for b, a in pairs if not a.exists()]
    for g in gone:
        rep.add("fail", "scope", g, "was there before this round and is missing now")
    pairs = [(b, a) for b, a in pairs if a.exists()]
    if not pairs:
        return
    res, err = node([[str(b), str(a)] for b, a in pairs], "--diff")
    if err:
        rep.add("unchecked", "scope", "before/after", err)
        return
    for (b, _), r in zip(pairs, res):
        inside = re.split(r"[@.]", b.name)[0] in touches
        note = f"{r['changed']}% of pixels changed" + (f" ({r['note']})" if r.get("note") else "")
        if inside:
            rep.add("look", "scope", b.name, note)
            rep.changed[b.name] = r["changed"] > 0.1
        elif r["changed"] > 0.1:
            rep.add("fail", "scope", b.name, f"{note}, but this round doesn't touch it")


def check_copy(p, screens, rep):
    copy = p.cfg.get("copy", {})
    src_dir = p.dir / p.cfg.get("sources", "sources")
    sources = plain(" ".join(f.read_text(errors="ignore") for f in sorted(src_dir.rglob("*"))
                             if f.suffix in (".md", ".txt", ".html", ".csv", ".json"))) if src_dir.exists() else ""
    sources += " " + plain(p.doc.text)
    bodies = {}
    for s in screens:
        for t in s.get("texts", []):
            bodies.setdefault(s["id"], []).append(t["full"])
    for d in p.deliverables:
        f = d.get("text") or (d["source"] if p.kind(d) == "text" else None)
        if f and (p.dir / f).exists():
            bodies.setdefault(d["id"], []).append((p.dir / f).read_text())
        elif p.kind(d) == "image":
            rep.add("unchecked", "copy", d["id"], "image only; add a \"text\" file with its wording so it can be checked")
    banned = [b.lower() for b in BANNED + copy.get("banned", [])]
    for i, parts in bodies.items():
        body = "\n".join(dict.fromkeys(parts))
        low, start = plain(body), rep.count("fail")
        for w in banned:
            if re.search(rf"\b{re.escape(w)}", low) and w not in [a.lower() for a in copy.get("allow", [])]:
                rep.add("fail", "copy", i, f"contains \"{w}\"")
        for m in set(re.findall(LEFTOVER, body)):
            rep.add("fail", "copy", i, f"leftover \"{m}\"")
        for q in set(re.findall(r"“([^”]{12,400})”", body) + re.findall(r'(?<!\w)"([^"\n]{12,400})"', body)):
            if len(q.split()) >= 4 and plain(q).strip(" .,!?") not in sources:
                rep.add("fail", "copy", i, f"quote not found in sources: \"{q[:80]}\"")
        for u in set(re.findall(r"\b(?:https?://)?(?:www\.)?((?:[a-z0-9-]+\.)+(?:com|org|net|io|co|ai|app|dev|edu|gov|us)(?:/[\w./#?=&%-]*)?)", body, re.I)):
            if re.fullmatch(r"example\.(?:com|org|net)", u, re.I) and not re.search(rf"(?<![\w@-]){re.escape(u)}", body, re.I):   # only ever after an @
                rep.add("look", "copy", i, f"sample email address at {u}: fine as something a made-up person typed, wrong as a real contact")
            elif plain(u).rstrip("/.") not in sources:
                rep.add("fail", "copy", i, f"link not found in sources: {u}")
        for n in sorted(set(re.findall(r"\b\d[\d,.]*\s?(?:%|percent\b|x\b)|\$\s?\d[\d,.]*\w?", body))):
            if plain(n) not in sources:
                rep.add("warn", "copy", i, f"figure not found in sources: {n.strip()}")
        holes = sorted(set(re.findall(r"\[[^\]\n]{2,60}\](?!\()", body)))
        if holes:
            rep.add("fail" if p.state.get("route") == "rollout" and not copy.get("allow_placeholders") else "look",
                    "copy", i, f"{len(holes)} placeholder(s) still to fill: {', '.join(holes[:5])}")
        if rep.count("fail") == start:
            rep.add("pass", "copy", i, "quotes, links and wording check out against sources")


def facts(screens):
    """What a person meets on each screen: how much is in view before they scroll, and every line."""
    return {s["name"]: {"first": s["first"], "lines": s["lines"]} for s in screens if "first" in s}


def busy(f):
    return ", ".join(f"{f[k]} {k if f[k] != 1 else k[:-1]}" for k in ("lines", "words", "controls"))


def check_reading(p, screens, rep):
    """Counts for the two things only a person can judge: is the first screen crowded, and does each new line sound human?
    Returns the questions to put to the creative director, and the new lines to read out."""
    f = p.round_dir / "before" / "facts.json"
    old, touches, asks, fresh = json.loads(f.read_text()) if f.exists() else {}, p.state.get("touches", []), [], {}
    ids = [d["id"] for d in p.deliverables if p.kind(d) == "page" and (d["id"] in touches or p.state["route"] in ("audit", "kickoff"))]
    groups, was = {}, {}
    for s in screens:
        if s["id"] in ids and "first" in s:
            groups.setdefault((s["id"], re.sub(r"-\d+$", "", s["name"])), []).append(s)
    for name, v in old.items():
        was.setdefault(name.split("@")[0], set()).update(plain(x) for x in v["lines"])
    for (i, _), shots in groups.items():
        s = max(shots, key=lambda x: x["first"]["words"] + x["first"]["lines"])  # a deck is judged by its busiest slide
        now, then = s["first"], (old.get(s["name"]) or {}).get("first")
        what = busy(now) + " in view before scrolling" + (f"; was {busy(then)}" if then and then != now else "; same as before" if then else "")
        rep.add("look", "density", s["name"], what)
        asks.append(f"{s['name']}: {what}")
        for x in shots:
            for line in x["lines"]:
                if re.search(r"[A-Za-z]{2}", line) and plain(line) not in was.get(i, set()):
                    fresh.setdefault(i, {}).setdefault(plain(line), line)
    if p.state["route"] in ("audit", "kickoff"):
        fresh = {}
    for i in ids:
        for x in dict.fromkeys(x for (d, _), shots in groups.items() if d == i for s in shots for x in s["lines"]):
            if re.search(FILE_TALK, plain(x)):
                rep.add("warn", "wording", i, f"describes the file, not what's in it: \"{x[:90]}\"")
    return asks, {i: list(v.values()) for i, v in fresh.items()}


def fingerprint(p, screens):
    """Changes whenever a deliverable, its local assets or the tokens change."""
    files, live = {p.dir / p.cfg.get("tokens", "tokens.json")}, []
    for d in p.deliverables:
        files.add(Path(p.target(d))) if not p.target(d).startswith("http") else live.append(d["id"])
        if d.get("text"):
            files.add(p.dir / d["text"])
    for s in screens:
        files |= {Path(f) for f in s.get("loaded", [])}
        if s["id"] in live:
            live.append([[t["full"], t["size"], t.get("fg"), t["box"]] for t in s.get("texts", [])])
    h = hashlib.sha256(json.dumps(live).encode())
    for f in sorted(files):
        if f.is_file():
            h.update(f.read_bytes())
    return h.hexdigest()[:10]


def run_gate(p):
    if p.state["status"] == "closed":
        raise Stop("No round is open.")
    rep, route = Report(), p.state["route"]
    problems = p.doc.lint()
    for b in problems:
        rep.add("fail", "project doc", "project.md", b)
    if not problems:
        rep.add("pass", "project doc", "project.md", "sections, Intent and ledger are well formed")
    if p.doc.locked and p.state.get("intent") and p.state["intent"] != p.doc.intent_hash():
        rep.add("fail", "intent", "project.md", "the locked Intent changed; restore it, or run lock again if it was approved")
    if route in BUILDS and not p.deliverables:
        rep.add("fail", "deliverables", "harness.json", "nothing is registered, so nothing was checked")
    for d in p.deliverables:
        if not p.exists(d):
            rep.add("fail", "deliverables", d["id"], f"{d['source']} does not exist")
    tokens = check_tokens(p, rep) if p.deliverables else None
    screens, err = render(p, p.round_dir / "after")
    if err:
        rep.add("unchecked", "render", "all pages", err)
    else:
        check_screens(p, screens, tokens, rep)
        check_scope(p, rep)
    check_copy(p, screens, rep)
    rep.density, rep.fresh = check_reading(p, screens, rep)
    rep.finish()
    rep.waive(p.cfg.get("waivers", []))
    gid = fingerprint(p, screens)
    rep.sheets = [] if err else make_sheets(p, rep)
    write_report(p, rep, gid)
    return rep, gid


def make_sheets(p, rep):
    """What this round may change, on as few pictures as possible, each beside how it was. Agents look at these first."""
    shots, after = [], p.round_dir / "after"
    for f in sorted(after.glob("*.png"), key=lambda f: (f.stem.split("@")[-1], f.stem)):
        if re.split(r"[@.]", f.name)[0] not in p.state.get("touches", []):
            continue
        was = p.round_dir / "before" / f.name
        if was.exists() and not rep.changed.get(f.name):
            continue
        shots += [{"file": str(was), "label": f"BEFORE {f.stem}"}] if was.exists() else []
        shots.append({"file": str(f), "label": f.stem})
    if not shots:
        return []
    made, err = node({"out": str(after / "sheets"), "shots": shots}, "--sheets")
    return [] if err else [Path(m).name for m in made]


def write_report(p, rep, gid):
    names = {"fail": "Must fix", "unchecked": "Could not be checked (this is not a pass)", "look": "Look at these by eye",
             "warn": "Worth a look", "waived": "Waived", "pass": "Passed"}
    out = [f"# Gate: {rep.result}", "", f"Gate ID: {gid} · round {p.state['round']} · {p.state['route']} · {today()}", ""]
    if rep.sheets:
        out += [f"**See what changed:** {len(rep.sheets)} picture{'s' * (len(rep.sheets) > 1)} in `after/sheets/` ({', '.join(rep.sheets)}). Open a single render only for a closer look.", ""]
    for lv, title in names.items():
        rows = [r for r in rep.rows if r["level"] == lv]
        if rows:
            out += [f"## {title} ({len(rows)})", "", "| Check | Where | What |", "|---|---|---|"]
            out += [f"| {r['check']} | {r['where']} | {r['what'].replace('|', '/')} |" for r in rows] + [""]
    for i, lines in rep.fresh.items():
        out += [f"## New lines in {i}: read each one out loud ({len(lines)})", ""] + [f"- {x}" for x in lines] + [""]
    p.round_dir.mkdir(parents=True, exist_ok=True)
    (p.round_dir / "gate.md").write_text("\n".join(out))
    (p.round_dir / "gate.json").write_text(json.dumps({"id": gid, "result": rep.result, "rows": rep.rows}, indent=1) + "\n")


# ---------- commands ----------
def cmd_init(a):
    d = Path(a.dir)
    if (d / "project.md").exists():
        raise Stop(f"{d}/project.md already exists; not touching it.")
    (d / "sources").mkdir(parents=True, exist_ok=True)
    (d / "rounds").mkdir(exist_ok=True)
    (d / ".gitignore").write_text("# Re-rendered by every gate. Keep before/, which can't be.\nrounds/*/after/\n")
    (d / "project.md").write_text((TEMPLATES / "project.md").read_text().replace("{{name}}", a.name))
    cfg = json.loads((TEMPLATES / "harness.json").read_text())
    cfg.update(name=a.name, packs=[x for x in a.packs.split(",") if x])
    (d / "harness.json").write_text(json.dumps(cfg, indent=2) + "\n")
    print(f"Created {d}/ (project.md, harness.json, sources/, rounds/). Next: open a kickoff round.")


def cmd_status(a):
    p = Project(a.dir)
    s = p.state
    print(f"{p.cfg['name']} · packs: {', '.join(p.cfg.get('packs', [])) or 'none'} · Intent {'locked' if p.doc.locked else 'draft'}")
    late = [i for x in s.get("added", []) for i in x["asks"]]
    print(f"Round {s['round']} · {s.get('route', '-')} · {s['status']}" + (f" · added since it opened: {', '.join(late)}" if late else ""))
    for r in p.doc.asks():
        if not r["Status"].lower().startswith(("done", "declined")):
            print(f"  {r['ID']} [{r['Status']}] {r['From']}: {r['Their words']}")
    if s["status"] == "in progress":
        c, wait = s.get("choice"), p.awaiting_choice()
        if wait:
            print(f"  waiting: {wait}")
        elif c:
            print(f"Direction {c['direction']}: {c['name']} (chosen by {c['by']})")
    g = p.round_dir / "gate.json"
    if s["status"] != "closed" and g.exists():
        g = json.loads(g.read_text())
        print(f"Last gate: {g['result']} ({g['id']}), {sum(r['level'] == 'fail' for r in g['rows'])} to fix")
    for b in p.doc.lint():
        print(f"  doc problem: {b}")


def cmd_open(a):
    p = Project(a.dir)
    if p.state["status"] != "closed":
        raise Stop(f"Round {p.state['round']} is still {p.state['status']}. Approve it before opening another.")
    bad = p.doc.lint()
    if bad:
        raise Stop("Fix project.md first:\n  " + "\n  ".join(bad))
    if a.route not in ("kickoff", "audit") and not p.doc.locked:
        raise Stop("The Intent isn't locked. Run a kickoff round and get it approved first.")
    asks = [x.strip() for x in a.asks.split(",") if x.strip()]
    touches = [x.strip() for x in a.touches.split(",") if x.strip()]
    if a.route not in ("kickoff", "audit") and not asks:
        raise Stop("Name the asks this round answers (--asks A-01,...).")
    if a.route in ("quick", "light", "full", "feedback", "rollout") and not touches:
        raise Stop("Name the deliverables this round may change (--touches id,...). New ones count too.")
    rows = {r["ID"]: r for r in p.doc.asks()}
    for i in asks:
        if i not in rows:
            raise Stop(f"{i} is not in the ledger. Log it in the speaker's words first.")
        rows[i]["Status"] = "in progress"
    p.doc.write_asks(list(rows.values()))
    p.state = {"round": p.state["round"] + 1, "route": a.route, "asks": asks, "touches": touches, "status": "in progress",
               "intent": p.doc.intent_hash() if p.doc.locked else None}
    p.round_dir.mkdir(parents=True, exist_ok=True)
    screens, err = render(p, p.round_dir / "before")
    (p.round_dir / "before" / "facts.json").write_text(json.dumps(facts(screens), ensure_ascii=False) + "\n")
    p.state["before"] = len(list((p.round_dir / "before").glob("*.png")))
    p.save_state()
    print(f"Round {p.state['round']} open: {p.round_dir}")
    print("Needs: " + (", ".join(ROUTES[a.route]) or "no role files") + ", and a passing gate.")
    if err:
        print(f"Warning: no before renders ({err}), so scope can't be compared.")


def cmd_add(a):
    """People think of things while the work is under way. Make it count: the round isn't done until it's answered."""
    p = Project(a.dir)
    if p.state["status"] == "closed":
        raise Stop(f"Round {p.state['round']} is closed. Open a new round for this.")
    bad = p.doc.lint()
    if bad:
        raise Stop("Fix project.md first:\n  " + "\n  ".join(bad))
    asks = list(dict.fromkeys(x.strip() for x in a.asks.split(",") if x.strip()))
    touches = [x.strip() for x in a.touches.split(",") if x.strip()]
    if not asks and not touches:
        raise Stop("Name the new asks (--asks A-05,...).")
    if not asks and not a.why.strip():
        raise Stop("Widening a round without a new ask needs a reason (--why). It's logged, shown in the gate report and checked by the Verifier.")
    rows = {r["ID"]: r for r in p.doc.asks()}
    for i in asks:
        if i not in rows:
            raise Stop(f"{i} is not in the ledger. Log it in the speaker's words first.")
        if i in p.state["asks"]:
            raise Stop(f"{i} is already in round {p.state['round']}.")
        if rows[i]["Status"].lower().startswith(("done", "declined")):
            raise Stop(f"{i} is already '{rows[i]['Status']}'. Log the new request as a new ask.")
    for i in asks:
        rows[i]["Status"] = "in progress"
    p.doc.write_asks(list(rows.values()))
    new = [t for t in touches if t not in p.state["touches"]]
    verdict = p.round_dir / "verifier.md"
    if not asks and not new:
        raise Stop(f"Round {p.state['round']} may already change {', '.join(touches)}.")
    if not asks:
        line = f"- {today()}: round {p.state['round']} widened to change {', '.join(new)}. {a.why.strip()}"
        p.doc.replace("Decisions", (p.doc.section("Decisions") or "").rstrip("\n") + "\n" + line)
    p.state.setdefault("added", []).append({"asks": asks, "touches": new, "on": today(), "why": a.why.strip(),
                                            "verdict": file_hash(verdict) if verdict.exists() else None})
    p.state["asks"] += asks
    p.state["touches"] += new
    was = p.state["status"]
    p.state["status"] = "in progress"
    p.save_state()
    print(f"Round {p.state['round']} now " + " and ".join(([f"also answers {', '.join(asks)}"] if asks else []) + ([f"may change {', '.join(new)}"] if new else [])) + ".")
    if was == "in review":
        print("It was in review, so it's back in progress.")
    todo = [w for f, w in (("brief.md", "add it to brief.md"), ("maker.md", "tell the Maker"), ("verifier.md", "verify after it's built")) if f in ROUTES[p.state["route"]]]
    if todo and asks:
        print("Next: " + ", ".join(todo) + ".")


def show(rep, gid):
    for r in rep.rows:
        if r["level"] in ("fail", "unchecked"):
            print(f"  {r['level'].upper():9} {r['check']}: {r['where']}: {r['what']}")
    print(f"Gate {rep.result} · id {gid} · " + ", ".join(f"{rep.count(l)} {l}" for l in ("fail", "unchecked", "look", "warn", "waived", "pass")))


def cmd_choose(a):
    p = Project(a.dir)
    if p.state["status"] != "in progress":
        raise Stop(f"Round {p.state['round']} is {p.state['status']}; a direction is chosen while a round is in progress.")
    options = p.directions()
    if options is None:
        raise Stop("There's no directions.md in the round folder to choose from.")
    pick = a.direction.strip().upper()
    if pick not in options:
        raise Stop(f"'{a.direction}' isn't one of {', '.join(options)}.")
    before = p.state.get("choice")
    p.state["choice"] = {"direction": pick, "name": options[pick], "by": a.by, "on": today(), "note": a.note,
                         "options": file_hash(p.round_dir / "directions.md")}
    rest = ", ".join(f"{k}: {v}" for k, v in options.items() if k != pick)
    line = (f"- {today()}: round {p.state['round']}, {a.by} {'changed to' if before else 'chose'} {pick}: {options[pick]}."
            + (f" \"{a.note}\"" if a.note else "") + f" Not chosen: {rest}.")
    p.doc.replace("Decisions", (p.doc.section("Decisions") or "").rstrip("\n") + "\n" + line)
    p.save_state()
    print(f"Direction {pick}: {options[pick]}. Logged under Decisions. Now it can be built.")


def cmd_gate(a):
    p = Project(a.dir)
    wait = p.awaiting_choice() if p.state["status"] != "closed" else None
    if wait:
        raise Stop(f"The gate can't run yet: {wait}.")
    rep, gid = run_gate(p)
    show(rep, gid)
    print(f"Full report: {p.round_dir / 'gate.md'}")
    if rep.sheets:
        print(f"See what changed: {p.round_dir / 'after' / 'sheets'} ({len(rep.sheets)})")
    return {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2}[rep.result]


def already_there(p, rep):
    """A kickoff builds nothing, so faults on screens that existed when it opened came with the work.
    If a screen changed since then, the scope check fails, and that is never counted here."""
    was = {f.stem for f in (p.round_dir / "before").glob("*.png")}
    return [r for r in rep.rows if r["level"] == "fail" and r["check"] in ("contrast", "layout", "type size", "tap target", "render")
            and re.sub(r" and \d+ more$", "", r["where"]) in was]


def cmd_submit(a):
    p = Project(a.dir)
    rep, gid = run_gate(p)
    route, stop = p.state["route"], []
    wait = p.awaiting_choice()
    if wait:
        stop.append(wait)
    old = already_there(p, rep) if route == "kickoff" else []
    if old and rep.count("fail") == len(old) and not rep.count("unchecked"):
        print(f"{len(old)} fault(s) were in the work before this project started. They're in gate.md, and the first round that builds has to clear them.")
    elif rep.result != "PASS" and route != "audit":  # an audit reports problems; it doesn't have to be free of them
        stop.append(f"the gate is {rep.result} ({rep.count('fail')} to fix, {rep.count('unchecked')} unchecked); see gate.md")
    for f in ROUTES[route]:
        if f != "directions.md" and not (p.round_dir / f).exists():
            stop.append(f"{f} is missing from the round folder")
    v = p.round_dir / "verifier.md"
    if "verifier.md" in ROUTES[route] and v.exists():
        t = v.read_text()
        m, g = re.search(r"^\W*VERDICT:\W*(PASS|FAIL)\b", t, re.M), re.search(r"^\W*GATE:\W*(\w+)", t, re.M)
        if not m or not g:
            stop.append("verifier.md needs 'VERDICT: PASS|FAIL' and 'GATE: <id>' lines")
        else:
            if m.group(1) == "FAIL" and route != "audit":
                stop.append("the Verifier said FAIL")
            if g.group(1) != gid:
                stop.append(f"the Verifier judged version {g.group(1)}, but the work is now {gid}; verify again")
        for i in p.state["asks"]:
            if i not in t:
                stop.append(f"verifier.md doesn't mention {i}")
    brief = p.round_dir / "brief.md"
    for late in p.state.get("added", []):
        for i in late["asks"]:
            if brief.exists() and i not in brief.read_text():
                stop.append(f"{i} was added after the round opened, and brief.md doesn't mention it")
        if late["verdict"] and v.exists() and file_hash(v) == late["verdict"]:
            stop.append(f"the Verifier's verdict is from before {', '.join(late['asks'] or late['touches'])} was added; verify again")
    for r in p.doc.asks():
        if r["ID"] in p.state["asks"] and r["Status"].lower().startswith(("open", "in progress")):
            stop.append(f"{r['ID']} is still '{r['Status']}' in the ledger")
    if stop:
        print("Not ready for review:\n  - " + "\n  - ".join(stop))
        return 1
    rows = p.doc.asks()
    for r in rows:
        if r["ID"] in p.state["asks"] and r["Status"].lower().startswith("done") and "verifier.md" in ROUTES[route]:
            r["Verified"] = f"round {p.state['round']}"
    p.doc.write_asks(rows)
    p.state["status"], p.state["gate"] = "in review", gid
    p.save_state()
    print(f"Round {p.state['round']} is in review (gate {gid}). Show the creative director, then wait.")
    if rep.density:
        print("Ask them if the first screen is crowded. Only a person can say:\n  " + "\n  ".join(rep.density))


def cmd_lock(a):
    p = Project(a.dir)
    empty = [f for f, v in p.doc.intent().items() if not v or re.fullmatch(r"\[.*\]", v, re.S)]
    if empty:
        raise Stop("Can't lock: the Intent still needs " + ", ".join(empty))
    p.doc.replace("Intent", p.doc.section("Intent"), f"## Intent (locked {today()} by {a.by}: changes only when they say so)")
    p.doc.save()
    if p.state["status"] != "closed":
        p.state["intent"] = p.doc.intent_hash()
        p.save_state()
    print("Intent locked.")


def cmd_approve(a):
    p = Project(a.dir)
    if p.state["status"] != "in review":
        raise Stop(f"Round {p.state['round']} is {p.state['status']}; only a round in review can be approved.")
    if p.state["route"] == "kickoff" and not p.doc.locked:
        raise Stop("Lock the Intent first; that is what a kickoff approves.")
    p.state.update(status="closed", approved_by=a.by, approved_on=today())
    p.save_state()
    print(f"Round {p.state['round']} approved by {a.by} and closed.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("init", "status", "open", "add", "choose", "gate", "submit", "lock", "approve"):
        s = sub.add_parser(name)
        s.add_argument("dir")
        if name == "init":
            s.add_argument("--name", required=True)
            s.add_argument("--packs", default="")
        if name == "open":
            s.add_argument("--route", required=True, choices=list(ROUTES))
            s.add_argument("--asks", default="")
            s.add_argument("--touches", default="")
        if name == "add":
            s.add_argument("--asks", default="")
            s.add_argument("--touches", default="")
            s.add_argument("--why", default="")
        if name == "choose":
            s.add_argument("--direction", required=True)
            s.add_argument("--note", default="")
        if name in ("lock", "approve", "choose"):
            s.add_argument("--by", required=True)
    a = ap.parse_args(argv)
    try:
        return globals()[f"cmd_{a.cmd}"](a) or 0
    except (Stop, json.JSONDecodeError) as e:
        print(f"Stopped: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
