"""Run: python3 plugins/design-harness/tests/run.py   (in parallel; or use unittest discover)
Browser tests are skipped, visibly, where Playwright isn't available."""
import contextlib, importlib.util, io, json, re, struct, subprocess, tempfile, unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent / "skills" / "design-harness"
spec = importlib.util.spec_from_file_location("harness", SKILL / "scripts" / "harness.py")
H = importlib.util.module_from_spec(spec)
spec.loader.exec_module(H)
BROWSER = "NO_BROWSER" not in subprocess.run(["node", "-e", "try{require('playwright')}catch(e){console.log('NO_BROWSER')}"],
                                             capture_output=True, text=True).stdout

GOOD = """<!doctype html><meta name=viewport content="width=device-width"><style>body{margin:0;background:#fff;color:#111;font:18px sans-serif}
main{padding:24px}button{min-height:48px;font-size:16px}</style><main><h1>Bring a friend</h1>
<p>As they told us, “every post is a small welcome” to someone new.</p><p>Visit example.org/join</p><button>Copy link</button></main>"""


def run(*args):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = H.main([str(a) for a in args])
    return code, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name) / "design"
        run("init", self.d, "--name", "Test", "--packs", "product-ui")

    def edit(self, old, new):
        f = self.d / "project.md"
        t = f.read_text()
        self.assertIn(old, t)
        f.write_text(t.replace(old, new, 1))

    def ask(self, i, status="open", where=""):
        self.edit("|---|---|---|---|---|---|---|\n", f"|---|---|---|---|---|---|---|\n| {i} | 2026-01-01 | Sam | \"make it warmer\" | {status} | {where} | |\n")

    def config(self, **kw):
        f = self.d / "harness.json"
        c = json.loads(f.read_text())
        c.update(kw)
        f.write_text(json.dumps(c))

    def fill_intent(self):
        f = self.d / "project.md"
        f.write_text(re.sub(r"^(- (?:Goal|Audience|Problem|Idea|Success looks like|In scope|Out of scope|People): )\[.*\]$", r"\1Something real", f.read_text(), flags=re.M))

    def lock(self):
        self.fill_intent()
        self.assertEqual(run("lock", self.d, "--by", "Sam")[0], 0)

    def page(self, html=GOOD, id="page", **kw):
        (self.d / f"{id}.html").write_text(html)
        c = json.loads((self.d / "harness.json").read_text())
        c["deliverables"] = [x for x in c["deliverables"] if x["id"] != id] + [{"id": id, "source": f"{id}.html", **kw}]
        (self.d / "harness.json").write_text(json.dumps(c))
        (self.d / "tokens.json").write_text(json.dumps({"color": {"ink": "#111111", "ground": "#FFFFFF"}, "pairs": [["ink", "ground", "small"]]}))
        (self.d / "sources" / "call.md").write_text('Client call: "Every post is a small welcome". Site: example.org/join')

    def rows(self, level="fail"):
        g = json.loads(sorted(self.d.glob("rounds/*/gate.json"))[-1].read_text())
        return [f"{r['check']}: {r['what']}" for r in g["rows"] if r["level"] == level]


class Process(Base):
    def test_no_build_round_before_intent_is_locked(self):
        self.ask("A-01")
        code, out = run("open", self.d, "--route", "light", "--asks", "A-01", "--touches", "page")
        self.assertEqual(code, 1)
        self.assertIn("Intent isn't locked", out)

    def test_cannot_lock_an_unfilled_intent(self):
        code, out = run("lock", self.d, "--by", "Sam")
        self.assertEqual(code, 1)
        self.assertIn("Goal", out)

    def test_unknown_ask_is_refused(self):
        self.lock()
        self.assertIn("not in the ledger", run("open", self.d, "--route", "light", "--asks", "A-09", "--touches", "page")[1])

    def test_malformed_ledger_is_loud(self):
        self.edit("|---|---|---|---|---|---|---|\n", "|---|---|---|---|---|---|---|\n| A-01 | today | Sam | open |\n")
        code, out = run("status", self.d)
        self.assertEqual(code, 1)
        self.assertIn("4 cells, needs 7", out)

    def test_done_needs_a_place_and_parked_needs_a_reason(self):
        self.ask("A-01", "done")
        self.ask("A-02", "parked")
        problems = " ".join(H.Doc(self.d).lint())
        self.assertIn("A-01: done, but 'Answered where' is empty", problems)
        self.assertIn("A-02: parked needs a reason", problems)

    def test_pipes_survive_a_ledger_rewrite(self):
        self.ask("A-01")
        self.edit("make it warmer", r"red \| blue")
        d = H.Doc(self.d)
        d.write_asks(d.asks())
        self.assertEqual(d.asks()[0]["Their words"], '"red | blue"')

    def test_older_client_docs_work_as_they_are(self):
        (self.d / "project.md").write_text("# Client\n\n## Round state\nRound 7 · full · asks [A-01] · crew [x] · closed\n\n"
            "## Intent (locked: changes only when Evan says)\n- Goal, in the client's words: \"x\"\n- Audience: a\n- The problem we're solving: b\n"
            "- The idea: c\n- Success looks like: d\n- In scope: e\n- Out of scope: f\n- People: g\n\n## Asks ledger\n"
            "| ID | Date | From | Their words | Status | Answered where | Verified |\n|---|---|---|---|---|---|---|\n| A-01 | d | n | \"q\" | open | | |\n\n"
            "## Decisions (so we don't re-propose them)\n\n## Standing preferences\n\n## Deliverables map (what each artifact is)\n- x\n")
        self.assertEqual(H.Doc(self.d).lint(), [])
        code, out = run("open", self.d, "--route", "light", "--asks", "A-01", "--touches", "page")
        self.assertEqual(code, 0, out)
        self.assertIn("Round 8 open", out)

    def test_an_ask_can_join_an_open_round(self):
        self.lock(); self.ask("A-01")
        run("open", self.d, "--route", "quick", "--asks", "A-01", "--touches", "page")
        self.assertIn("not in the ledger", run("add", self.d, "--asks", "A-02")[1])
        self.assertIn("already in round 1", run("add", self.d, "--asks", "A-01")[1])
        self.ask("A-02")
        code, out = run("add", self.d, "--asks", "A-02", "--touches", "page,card")
        self.assertEqual(code, 0, out)
        s = json.loads((self.d / "rounds/state.json").read_text())
        self.assertEqual((s["asks"], s["touches"]), (["A-01", "A-02"], ["page", "card"]))
        self.assertEqual({r["ID"]: r["Status"] for r in H.Doc(self.d).asks()}, {"A-01": "in progress", "A-02": "in progress"})
        self.assertIn("added since it opened: A-02", run("status", self.d)[1])
        self.assertIn("A-02 is still 'in progress'", run("submit", self.d)[1])

    def test_an_answered_ask_or_a_closed_round_takes_no_additions(self):
        self.lock(); self.ask("A-01")
        self.assertIn("is closed", run("add", self.d, "--asks", "A-01")[1])
        run("open", self.d, "--route", "quick", "--asks", "A-01", "--touches", "page")
        self.ask("A-02", "done", "page")
        self.assertIn("Log the new request as a new ask", run("add", self.d, "--asks", "A-02")[1])

    def test_contrast_rounds_down(self):
        self.assertEqual(H.contrast("#000", "#FFFFFF"), 21.0)
        self.assertLess(H.contrast("#777777", "#FFFFFF"), 4.5)

    def test_missing_browser_is_incomplete_not_a_pass(self):
        self.lock(); self.ask("A-01"); self.page()
        run("open", self.d, "--route", "light", "--asks", "A-01", "--touches", "page")
        real, H.node = H.node, lambda *a: (None, "NO_BROWSER")
        self.addCleanup(setattr, H, "node", real)
        self.assertEqual(run("gate", self.d)[0], 2)


class Checkpoint(Base):
    TWO = "## A: Open door (recommended)\nWarm.\n\n## B: Loud poster\nBold.\n"

    def begin(self, route="full", directions=None):
        self.lock(); self.ask("A-01")
        code, out = run("open", self.d, "--route", route, "--asks", "A-01", "--touches", "page")
        self.assertEqual(code, 0, out)
        if directions:
            self.write(directions)

    def write(self, text):
        (self.d / "rounds/01/directions.md").write_text(text)

    def choose(self, pick="B", *more):
        return run("choose", self.d, "--direction", pick, "--by", "Sam", *more)

    def test_a_full_round_waits_for_a_person(self):
        self.begin()
        self.assertIn("write two or three directions", run("gate", self.d)[1])
        self.write(self.TWO)
        code, out = run("gate", self.d)
        self.assertEqual(code, 1)
        self.assertIn("no direction has been chosen", out)
        self.assertIn("no direction has been chosen", run("submit", self.d)[1])
        self.assertIn("waiting: no direction", run("status", self.d)[1])

    def test_a_choice_opens_the_gate_and_is_remembered(self):
        self.begin(directions=self.TWO)
        code, out = self.choose("b", "--note", "but keep A's headline")
        self.assertEqual(code, 0, out)
        self.assertNotIn("can't run yet", run("gate", self.d)[1])
        log = H.Doc(self.d).section("Decisions")
        for words in ("Sam chose B: Loud poster", "but keep A's headline", "Not chosen: A: Open door"):
            self.assertIn(words, log)
        self.assertIn("Direction B: Loud poster (chosen by Sam)", run("status", self.d)[1])
        self.assertEqual(self.choose("A")[0], 0)
        self.assertIn("Sam changed to A", H.Doc(self.d).section("Decisions"))

    def test_changed_options_need_a_new_choice(self):
        self.begin(directions=self.TWO); self.choose()
        self.write(self.TWO.replace("Loud poster", "Something else"))
        self.assertIn("changed after the choice", run("gate", self.d)[1])

    def test_it_has_to_be_a_real_choice(self):
        self.begin(directions="## A: Only option\n")
        self.assertIn("two or three options", self.choose("A")[1])
        self.write(self.TWO)
        self.assertIn("isn't one of A, B", self.choose("C")[1])

    def test_small_rounds_are_not_asked_unless_there_is_a_choice(self):
        self.begin("light")
        self.assertNotIn("can't run yet", run("gate", self.d)[1])
        self.write(self.TWO)
        self.assertIn("no direction has been chosen", run("gate", self.d)[1])

    def test_a_choice_does_not_carry_into_the_next_round(self):
        self.begin(directions=self.TWO); self.choose()
        s = self.d / "rounds/state.json"
        s.write_text(json.dumps({**json.loads(s.read_text()), "status": "closed"}))
        run("open", self.d, "--route", "full", "--asks", "A-01", "--touches", "page")
        self.assertNotIn("choice", json.loads(s.read_text()))


@unittest.skipUnless(BROWSER, "Playwright not available")
class Gate(Base):
    def start(self, touches="page", route="light", **kw):
        self.lock(); self.ask("A-01")
        code, out = run("open", self.d, "--route", route, "--asks", "A-01", "--touches", touches)
        self.assertEqual(code, 0, out)

    def gate(self, html, **kw):
        self.page(); self.start(); self.page(html, **kw)
        code, _ = run("gate", self.d)
        return code, "\n".join(self.rows())

    def test_good_page_passes(self):
        code, fails = self.gate(GOOD)
        self.assertEqual((code, fails), (0, ""))

    def test_whole_round_and_its_locks(self):
        self.page(); self.start(); self.page(GOOD.replace("Bring a friend", "Come as you are"))
        rd = self.d / "rounds" / "01"
        code, out = run("submit", self.d)
        self.assertEqual(code, 1)
        for need in ("brief.md is missing", "verifier.md is missing", "A-01 is still 'in progress'"):
            self.assertIn(need, out)
        self.assertEqual(run("approve", self.d, "--by", "Sam")[0], 1)
        gid = json.loads((rd / "gate.json").read_text())["id"]
        for f in ("brief.md", "maker.md"):
            (rd / f).write_text("x")
        self.edit("| in progress |  |", "| done | page, headline |")
        (rd / "verifier.md").write_text(f"VERDICT: PASS\nGATE: {gid}\nA-01 answered")
        self.page(GOOD.replace("Bring a friend", "Changed after the verdict"))
        self.assertIn("verify again", run("submit", self.d)[1])
        self.page(GOOD.replace("Bring a friend", "Come as you are"))
        (rd / "verifier.md").write_text(f"VERDICT: FAIL\nGATE: {gid}\nA-01")
        self.assertIn("Verifier said FAIL", run("submit", self.d)[1])
        (rd / "verifier.md").write_text(f"**VERDICT:** PASS\n**GATE:** {gid}\nA-01 answered")
        code, out = run("submit", self.d)
        self.assertEqual(code, 0, out)
        self.assertIn("round 1", H.Doc(self.d).asks()[0]["Verified"])
        self.assertEqual(run("approve", self.d, "--by", "Sam")[0], 0)
        self.assertIn("· closed", (self.d / "project.md").read_text())

    def test_a_late_ask_needs_the_brief_and_a_new_verdict(self):
        self.page(); self.start()
        r = self.d / "rounds/01"
        run("gate", self.d)
        gid = json.loads((r / "gate.json").read_text())["id"]
        verdict = f"VERDICT: PASS\nGATE: {gid}\nA-01 answered. A-02 is not in this round.\n"
        for f, t in (("brief.md", "A-01"), ("maker.md", "Notes"), ("verifier.md", verdict)):
            (r / f).write_text(t)
        settle = lambda: (self.d / "project.md").write_text(re.sub(r"\| (?:open|in progress) \| *\|", "| done | page |", (self.d / "project.md").read_text()))
        settle()
        code, out = run("submit", self.d)
        self.assertEqual(code, 0, out)
        self.ask("A-02")
        self.assertIn("back in progress", run("add", self.d, "--asks", "A-02")[1])
        self.assertEqual(run("approve", self.d, "--by", "Sam")[0], 1)
        settle()
        out = run("submit", self.d)[1]
        self.assertIn("brief.md doesn't mention it", out)
        self.assertIn("from before A-02 was added", out)
        (r / "brief.md").write_text("A-01, A-02")
        run("gate", self.d)
        gid = json.loads((r / "gate.json").read_text())["id"]
        (r / "verifier.md").write_text(f"VERDICT: PASS\nGATE: {gid}\nA-01 and A-02 answered.\n")
        code, out = run("submit", self.d)
        self.assertEqual(code, 0, out)

    def test_widening_a_round_needs_a_reason_and_leaves_a_trace(self):
        self.page(); self.page(id="menu"); self.start()
        self.page(GOOD.replace("Bring a friend", "Bring everybody along today"), id="menu")
        self.assertIn("doesn't touch it", run("gate", self.d)[1])
        r = self.d / "rounds/01"
        (r / "verifier.md").write_text("VERDICT: PASS\nGATE: x\nA-01")
        self.assertIn("needs a reason", run("add", self.d, "--touches", "menu")[1])
        self.assertEqual(run("add", self.d, "--touches", "menu", "--why", "The new title shows here too.")[0], 0)
        self.assertIn("may already change", run("add", self.d, "--touches", "menu", "--why", "Again")[1])
        self.assertNotIn("doesn't touch it", run("gate", self.d)[1])
        self.assertTrue(any("The new title shows here too." in x for x in self.rows("look")))
        self.assertIn("widened to change menu", H.Doc(self.d).section("Decisions"))
        self.assertIn("from before menu was added", run("submit", self.d)[1])

    def test_untouched_deliverable_may_not_change(self):
        self.page(); self.page(id="flyer"); self.start(touches="page")
        self.page(GOOD.replace("Bring a friend", "Surprise redesign"), id="flyer")
        run("gate", self.d)
        self.assertTrue(any("doesn't touch it" in r for r in self.rows()), self.rows())

    def test_lost_before_renders_are_not_a_pass(self):
        self.page(); self.start()
        next((self.d / "rounds/01/before").glob("*.png")).unlink()
        self.assertEqual(run("gate", self.d)[0], 2)

    def test_locked_intent_may_not_drift(self):
        self.page(); self.start(); self.edit("- Goal: Something real", "- Goal: Something else")
        run("gate", self.d)
        self.assertTrue(any("locked Intent changed" in r for r in self.rows()))

    def test_a_kickoff_lists_faults_the_work_came_with(self):
        pale = GOOD.replace("<p>Visit", "<p style='color:#999'>Visit")
        self.page(pale); self.fill_intent(); self.ask("A-01")
        self.assertEqual(run("open", self.d, "--route", "kickoff", "--asks", "A-01", "--touches", "")[0], 0)
        r = self.d / "rounds/01"
        for f in ("brief.md", "amplifier.md"):
            (r / f).write_text("Notes")
        (r / "directions.md").write_text("## A: One\nx\n## B: Two\nx\n")
        run("choose", self.d, "--direction", "A", "--by", "Sam")
        doc = self.d / "project.md"
        doc.write_text(doc.read_text().replace('"make it warmer" | in progress |  |', '"make it warmer" | done | brief |').replace('"make it warmer" | in progress | |', '"make it warmer" | done | brief |'))
        self.page(pale.replace("Bring a friend", "Bring everybody along with you today"))
        self.assertIn("doesn't touch it", run("gate", self.d)[1])
        self.assertIn("the gate is FAIL", run("submit", self.d)[1])  # changed work gets no pass
        self.page(pale)
        code, out = run("submit", self.d)
        self.assertEqual(code, 0, out)
        self.assertIn("were in the work before", out)
        self.assertEqual(run("lock", self.d, "--by", "Sam")[0], 0)
        self.assertEqual(run("approve", self.d, "--by", "Sam")[0], 0)
        run("open", self.d, "--route", "light", "--asks", "A-01", "--touches", "page")
        self.assertIn("the gate is FAIL", run("submit", self.d)[1])  # the first build has to clear them

    def test_the_first_screen_is_counted_beside_the_last_version(self):
        self.page(GOOD)
        self.start()
        self.page(GOOD.replace("</main>", "<p>One more <b>bold</b> thing</p><a href='#x' style='display:block'>Go</a><p style='margin-top:3000px'>Far below</p></main>"))
        run("gate", self.d)
        row = next(r for r in self.rows("look") if r.startswith("density"))
        self.assertIn("6 lines", row)  # the bold word is part of its line, and what's below the fold isn't in view
        self.assertIn("2 controls", row)
        self.assertIn("was 4 lines", row)

    def test_new_lines_are_listed_and_old_ones_are_not(self):
        self.page(GOOD)
        self.start()
        self.page(GOOD.replace("</main>", "<p>A short <i>new</i> line</p></main>"))
        run("gate", self.d)
        report = sorted(self.d.glob("rounds/*/gate.md"))[-1].read_text()
        self.assertIn("read each one out loud (1)", report)
        self.assertIn("- A short new line", report)

    def test_a_line_about_the_file_is_flagged(self):
        self.gate(GOOD.replace("</main>", "<p>A 24-second tour of the map on a phone. It has no sound.</p></main>"))
        self.assertTrue(any("describes the file" in r for r in self.rows("warn")))
        self.page(GOOD.replace("</main>", "<p>Ride a line into another universe, then follow Spider-Man across.</p></main>"))
        run("gate", self.d)
        self.assertFalse(any("describes the file" in r for r in self.rows("warn")))

    def test_submit_asks_a_person_about_crowding(self):
        self.page(GOOD)
        self.start()
        run("gate", self.d)
        gid = json.loads((self.d / "rounds/01/gate.json").read_text())["id"]
        for f in ("brief.md", "maker.md"):
            (self.d / "rounds/01" / f).write_text("A-01")
        (self.d / "rounds/01/verifier.md").write_text(f"VERDICT: PASS\nGATE: {gid}\n\nA-01 answered")
        self.edit("| in progress |  |", "| done | page |")
        code, out = run("submit", self.d)
        self.assertFalse(code, out)
        self.assertIn("Ask them if the first screen is crowded", out)
        self.assertIn("page@390x844", out)

    def test_low_contrast(self):
        self.assertIn("contrast:", self.gate(GOOD.replace("<p>Visit", "<p style='color:#999'>Visit"))[1])

    def test_contrast_through_opacity_and_overlays(self):
        self.assertIn("contrast:", self.gate(GOOD.replace("<p>Visit", "<p style='opacity:.4'>Visit"))[1])

    def test_text_over_a_photo_is_flagged_for_the_eye_not_passed(self):
        self.gate(GOOD.replace("<h1>", "<h1 style='background:linear-gradient(#000,#fff)'>"))
        self.assertTrue(any("judge by eye" in r for r in self.rows("look")))

    def test_clipped_text(self):
        self.assertIn("clipped", self.gate(GOOD.replace("<h1>", "<h1 style='height:12px;overflow:hidden'>"))[1])

    def test_a_dialog_the_app_built_is_measured_on_its_own(self):
        page = ("<p style='color:#ccc'>Behind</p></main><div style='position:fixed;inset:0;background:{}'></div>"
                "<div role=dialog {} style='position:fixed;top:0;left:0;background:#fff;pointer-events:auto'><p style='color:{}'>In front</p></div>")
        fails = lambda html: (self.page(html), run("gate", self.d), "\n".join(self.rows()))[2]
        html = lambda says, color, style="<style>", dim="none": GOOD.replace("<style>", style, 1).replace("</main>", page.format(dim, says, color))
        self.assertEqual(self.gate(GOOD)[1], "")
        for style, says in (("<style>body{pointer-events:none}", ""), ("<style>", "aria-modal=true")):
            self.assertEqual(fails(html(says, "#111", style, "rgba(0,0,0,.8)")), "")
            front = fails(html(says, "#ccc", style))
            self.assertIn("In front", front)
            self.assertNotIn("Behind", front)
        # A panel that leaves the page in use doesn't excuse what's behind it, and neither does a dialog that's closed.
        self.assertIn("Behind", fails(html("", "#111")))
        self.assertIn("Behind", fails(html("aria-modal=true hidden", "#111").replace("position:fixed;top", "display:none;position:fixed;top")))

    def test_text_covered_by_a_panel_but_not_by_a_dialog(self):
        panel = "<div {}style='position:fixed;top:0;left:0;width:200px;height:90px;background:#fff'></div></main>"
        self.assertIn("covered", self.gate(GOOD.replace("</main>", panel.format("")))[1])
        self.page(GOOD.replace("</main>", panel.format("role=dialog ")))
        run("gate", self.d)
        self.assertNotIn("covered", "".join(self.rows()))

    MAP = ("<div id=win style='position:relative;width:300px;height:200px;overflow:hidden'><div id=map style='position:absolute;width:3000px;height:900px'>"
           "<b style='position:absolute;left:20px;top:20px'>Home stop</b><b style='position:absolute;left:2000px;top:20px'>Far stop</b>{}</div></div>")

    def test_a_map_people_drag_is_not_cut_off(self):
        page = GOOD.replace("</main>", self.MAP.format("") + "</main>")
        self.assertIn("clipped", self.gate(page)[1])
        self.page(page, pan="#map")
        run("gate", self.d)
        self.assertEqual("".join(self.rows()), "")
        self.assertTrue(any("1 label(s)" in r and "weren't measured" in r for r in self.rows("look")))

    def test_faults_in_view_on_a_map_still_fail(self):
        bad = "<b style='position:absolute;left:24px;top:22px'>Other stop</b><b style='position:absolute;left:20px;top:90px;color:#aaa'>Pale stop</b>"
        fails = self.gate(GOOD.replace("</main>", self.MAP.format(bad) + "</main>"), pan="#map")[1]
        self.assertIn("text-overlap", fails)
        self.assertIn("contrast:", fails)

    def test_small_stops_on_a_map_are_counted_not_failed(self):
        stop = "<button style='position:absolute;left:90px;top:90px;min-height:0;height:12px;width:12px;padding:0'></button>"
        self.assertEqual(self.gate(GOOD.replace("</main>", self.MAP.format(stop) + "</main>"), pan="#map")[1], "")
        self.assertTrue(any("under 24px at this zoom" in r for r in self.rows("look")))

    def test_a_label_under_a_panel_on_a_map_is_for_the_eye(self):
        panel = "<div style='position:absolute;left:0;top:0;width:200px;height:60px;background:#fff'>Details</div>"
        page = GOOD.replace("</main>", self.MAP.format("").replace("</div></div>", "</div>" + panel + "</div>") + "</main>")
        self.assertEqual(self.gate(page, pan="#map")[1], "")
        self.assertTrue(any("sit under a panel" in r for r in self.rows("look")))

    def test_an_open_modal_is_measured_on_its_own(self):
        dialog = "<p style='color:#ccc'>Behind</p><dialog id=d><p style='color:{}'>In front</p></dialog><script>d.showModal()</script></main>"
        self.assertEqual(self.gate(GOOD.replace("</main>", dialog.format("#111")))[1], "")
        self.page(GOOD.replace("</main>", dialog.format("#ccc")))
        run("gate", self.d)
        self.assertIn("In front", "".join(self.rows()))

    def test_text_further_down_a_scrolling_panel_is_measured(self):
        panel = "<div style='height:90px;overflow:auto'><div style='height:400px'>Top</div><p style='color:{}'>Last line</p></div><p>After it</p></main>"
        self.assertEqual(self.gate(GOOD.replace("</main>", panel.format("#111")))[1], "")
        self.assertFalse(any("contrast:" in r for r in self.rows("look")), self.rows("look"))
        self.page(GOOD.replace("</main>", panel.format("#ccc")))
        run("gate", self.d)
        self.assertIn("Last line", "".join(self.rows()))

    def test_screen_reader_text_is_not_a_layout_fault(self):
        vh = "<span style='position:absolute;width:1px;height:1px;overflow:hidden;white-space:nowrap'>Copy link: <b>to this page</b></span>"
        self.assertEqual(self.gate(GOOD.replace("Copy link", "Copy link" + vh))[1], "")

    def test_overlapping_text(self):
        self.assertIn("text-overlap", self.gate(GOOD.replace("<p>Visit", "<p style='position:absolute;top:30px;left:30px;font-size:30px'>Visit"))[1])

    SHORT = "<div style='display:flex;gap:8px'><span style='width:70px;overflow:hidden;white-space:nowrap;text-overflow:{}'>Treadmill (Distance)</span><span>0/1</span></div><button>"

    def test_a_shortened_label_is_not_an_overlap(self):
        self.assertEqual(self.gate(GOOD.replace("<button>", self.SHORT.format("ellipsis")))[1], "")

    def test_a_label_cut_off_without_dots_still_fails(self):
        self.assertIn("clipped", self.gate(GOOD.replace("<button>", self.SHORT.format("clip")))[1])

    # A panel opened part way down: its tabs stay put and a line of the list has slid beneath them.
    PINNED = ("<div id='list' style='height:160px;overflow:auto;position:relative'><nav style='position:sticky;top:0;{}'>Block one tabs</nav>"
              "<p style='margin:0'>Barbell press here</p><div style='height:600px'></div></div><script>document.getElementById('list').scrollTop = 22</script><button>")

    def test_text_that_slid_under_pinned_tabs_is_not_an_overlap(self):
        self.assertEqual(self.gate(GOOD.replace("<button>", self.PINNED.format("background:color-mix(in oklab, #fff 95%, transparent)")))[1], "")

    def test_text_showing_through_pinned_tabs_still_fails(self):
        self.assertIn("text-overlap", self.gate(GOOD.replace("<button>", self.PINNED.format("background:rgba(255,255,255,.5)")))[1])

    # A sheet lying over the end of a list that can still be scrolled out from under it.
    SHEET = ("<div style='position:relative;height:260px'><div style='height:260px;overflow:auto'><p style='margin:0'>First line</p><div style='height:156px'></div>"
             "<p style='margin:0'>Dumbbell curl here</p><div style='height:300px'></div></div>"
             "<div style='position:absolute;left:0;right:0;bottom:0;height:80px;{}'><span>Log your set</span></div></div><button>")

    def test_text_under_a_solid_sheet_is_not_an_overlap(self):
        self.assertEqual(self.gate(GOOD.replace("<button>", self.SHEET.format("background:#fff")))[1], "")

    def test_text_showing_through_a_sheet_still_fails(self):
        self.assertIn("text-overlap", self.gate(GOOD.replace("<button>", self.SHEET.format("")))[1])

    def test_text_stuck_under_a_sheet_still_fails(self):
        page = GOOD.replace("<button>", self.SHEET.format("background:#fff").replace("overflow:auto", "overflow:hidden").replace("<div style='height:300px'></div>", ""))
        self.assertIn("covered", self.gate(page)[1])

    def test_a_button_with_a_bigger_tap_area_does_not_cover_its_own_label(self):
        page = GOOD.replace("<style>", "<style>.big{position:relative;background:#fff;color:#111}.big::after{content:'';position:absolute;inset:-6px}", 1)
        self.assertIn(".big", page)
        self.assertEqual(self.gate(page.replace("<button>", "<div style='padding:12px'><button class='big'><span>Barbell press</span></button></div><button>"))[1], "")

    def test_contrast_reads_newer_color_functions(self):
        self.assertIn("contrast:", self.gate(GOOD.replace("<p>Visit", "<p style='color:oklch(0.8 0 0);background:oklab(1 0 0)'>Visit"))[1])

    def test_sentence_broken_by_flex(self):
        self.assertIn("broken-sentence", self.gate(GOOD.replace("<p>Visit", "<p style='display:flex'>Go <b>now</b> and visit"))[1])

    def test_inline_markup_is_not_an_overlap(self):
        long = "<p>A long line that wraps on a phone, with <b>bold words that also wrap</b> and <a href='#'>a link</a> in the middle of it, and more after.</p>"
        self.assertEqual(self.gate(GOOD.replace("<button>", long + "<button>"))[1], "")

    def test_sideways_scroll_and_small_targets_on_phones(self):
        fails = self.gate(GOOD.replace("<button>", "<div style='width:700px;height:4px'></div><button style='min-height:0;height:18px;padding:0'>"))[1]
        self.assertIn("sideways-scroll", fails)
        self.assertIn("tap target", fails)

    def test_missing_image_and_script_error(self):
        fails = self.gate(GOOD + "<img src='gone.png' width=20 height=20><script>nope()</script>")[1]
        self.assertIn("missing image", fails)
        self.assertIn("script error", fails)

    def test_what_changed_is_on_a_few_pictures(self):
        self.gate(GOOD + "<div style='height:4000px'></div>")
        sheets = sorted((self.d / "rounds/01/after/sheets").glob("*.png"))
        self.assertTrue(1 <= len(sheets) <= 4, sheets)
        for f in sheets:
            w, h = struct.unpack(">II", f.read_bytes()[16:24])
            self.assertLessEqual(max(w, h), 1560)
        self.assertIn("See what changed", (self.d / "rounds/01/gate.md").read_text())

    def test_screens_keep_their_order_when_taken_side_by_side(self):
        for i in range(7):
            self.page(GOOD, id=f"p{i}", viewports=[[390, 844], [800, 600]], settle=(7 - i) * 60)
        screens, err = H.render(H.Project(str(self.d)), self.d / "out")
        self.assertIsNone(err)
        self.assertEqual([s["name"] for s in screens if s["id"].startswith("p") and s["id"] != "page"], [f"p{i}@{v}" for i in range(7) for v in ("390x844", "800x600")])

    def test_a_picture_that_waits_to_be_scrolled_to_is_loaded_first(self):
        self.assertIn("missing image", self.gate(GOOD + "<div style='height:20000px'></div><img loading=lazy src='gone.png' width=20 height=20>")[1])

    def test_invented_quote_link_and_wording(self):
        fails = self.gate(GOOD.replace("Visit example.org/join", "“This changed everything for our family” Seamless. TODO. example.com/fake"))[1]
        for w in ("quote not found", "seamless", "TODO", "example.com/fake"):
            self.assertIn(w, fails)

    def test_sample_email_is_for_the_eye_and_a_link_still_fails(self):
        self.assertNotIn("example.net", self.gate(GOOD.replace("Visit", "Sent to maya@example.net. Visit"))[1])
        self.assertIn("sample email address at example.net", (self.d / "rounds/01/gate.md").read_text())
        for real in ("Go to example.net.", "Go to www.example.net.", "Sent to maya@example.net. Or go to example.net", "Write to hi@realshop.net"):
            self.setUp(); self.assertIn(".net", self.gate(GOOD.replace("Visit", real + " Visit"))[1], real)

    def test_slides_must_share_a_size(self):
        deck = """<!doctype html><style>body{margin:0}.s{display:none;height:600px;background:#fff}.s.on{display:block}.s.lead{height:200px}p{font-size:30px;margin:40px}</style>
        <div class="s lead on"><p>One</p></div><div class=s><p>Two</p></div><div class=s><p>Three</p></div>
        <script>let i=0,s=document.querySelectorAll('.s');onkeydown=()=>{s[i].classList.remove('on');s[++i].classList.add('on')}</script>"""
        self.assertIn("frame is", self.gate(deck, viewports=[[1000, 600]], states=3, frame=".s.on", fixed=True)[1])

    def test_waiver_needs_a_name_and_reason(self):
        self.page(); self.start(); self.page(GOOD.replace("<p>Visit", "<p style='color:#999'>Visit"))
        w = {"check": "contrast", "match": "#999999"}
        self.config(waivers=[w]); self.assertEqual(run("gate", self.d)[0], 1)
        self.config(waivers=[{**w, "by": "Sam", "reason": "decorative"}]); self.assertEqual(run("gate", self.d)[0], 0)


if __name__ == "__main__":
    unittest.main()
