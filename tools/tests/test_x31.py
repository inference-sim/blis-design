"""x31.py on a fixture design and repository, and its rule map on the latest published version."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from support import REPO, TOOLS, LATEST_DIR

import x31

SITE = "https://inference-sim.github.io/blis-design/"
STATEMENT = "Every behaviour change has a test that fails without it. Tests are short."
DESIGN_PAGE = f"""<html><body>
<h2 id="s4">4 Rules</h2>
<ul><li><span class="inv">X1</span> <span class="stmt">A user hands BLIS what they hand the upstream engine, unchanged.</span><span class="enf">x</span></li></ul>
<ul><li><span class="inv">X2</span> <span class="stmt">The first sentence of this rule is long enough. The second sentence of this rule is long enough too.</span><span class="enf">x</span></li></ul>
<h3 id="s4-proc">4.1 More rules</h3>
<ul><li><span class="inv">X13</span> <span class="stmt">{STATEMENT} See <span class="inv">X1</span>.</span><span class="enf">x</span></li></ul>
<h3 id="s12-1">12.1 Triggers</h3>
<ul><li><span class="inv">T-M1</span> A trigger outcome has no statement span and is still a rule.</li>
<li><span class="inv">T-M2</span> <span class="stmt">The next rule has a statement of its own, which T-M1 never takes.</span></li></ul>
<h4 id="s20-1">20.1 Filler</h4>
<ul>{{FILLER}}</ul>
</body></html>"""


FILLER = "".join(f'<li><span class="inv">F{i}</span> <span class="stmt">Filler.</span></li>' for i in range(100))
DESIGN_PAGE = DESIGN_PAGE.replace("{FILLER}", FILLER)


class Fixture:
    """A design checkout with versions 1.0.0 and 2.0.0, and a repository that names 1.0.0."""

    def __init__(self, tmp, files, version="1.0.0", latest="2.0.0"):
        self.design = pathlib.Path(tmp) / "design"
        self.repo = pathlib.Path(tmp) / "repo"
        for v in ("1.0.0", "2.0.0"):
            (self.design / f"v{v}").mkdir(parents=True)
            (self.design / f"v{v}" / "blis-target-design.html").write_text(DESIGN_PAGE)
        (self.design / "versions.json").write_text(json.dumps({"latest": latest, "versions": [
            {"version": v, "path": f"v{v}/"} for v in ("1.0.0", "2.0.0")]}))
        self.repo.mkdir()
        (self.repo / "design-version").write_text(version + "\n")
        for name, text in files.items():
            (self.repo / name).write_text(text)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)

    def run(self, check, *paths):
        return subprocess.run([sys.executable, "-I", str(TOOLS / "x31.py"), check, "--design", str(self.design),
                               "--version-file", "design-version", *paths],
                              cwd=self.repo, capture_output=True, text=True, timeout=120)


def run(check, files, version="1.0.0", paths=(), **kw):
    with tempfile.TemporaryDirectory() as tmp:
        return Fixture(tmp, files, version, **kw).run(check, *paths)


GOOD_LINK = f"[X13]({SITE}v1.0.0/blis-target-design.html#s4-proc)"


class TestLinks(unittest.TestCase):
    def test_link_to_the_rules_section_at_the_named_version_passes(self):
        done = run("links", {"AGENTS.md": f"Follow {GOOD_LINK}.\nThe design: {SITE}\n"})
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_html_link_to_the_rules_section_passes(self):
        html = f'<a href="{SITE}v1.0.0/blis-target-design.html#s12-1"><code>T-M1</code></a>'
        done = run("links", {"page.html": html})
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_link_to_another_section_fails(self):
        done = run("links", {"AGENTS.md": f"[X13]({SITE}v1.0.0/blis-target-design.html#s4)"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("goes to " + SITE + "v1.0.0/blis-target-design.html#s4-proc", done.stdout)

    def test_link_naming_another_version_fails(self):
        done = run("links", {"AGENTS.md": f"[X13]({SITE}v2.0.0/blis-target-design.html#s4-proc)"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("names v2.0.0", done.stdout)

    def test_bare_link_naming_another_version_fails_at_a_sentence_end(self):
        for text in (f"See {SITE}v2.0.0.", f"See {SITE}v2.0.0, and more.", f"See {SITE}v2.0.0/index.html."):
            done = run("links", {"README.md": text + "\n"})
            self.assertEqual(done.returncode, 1, text)
            self.assertIn("names v2.0.0", done.stdout)

    def test_link_to_a_rule_the_version_does_not_define_fails(self):
        done = run("links", {"AGENTS.md": f"[KVS-1]({SITE}v1.0.0/blis-target-design.html#s4)"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("defines no rule KVS-1", done.stdout)

    def test_reference_style_link_is_checked(self):
        done = run("links", {"AGENTS.md": f"See [X13].\n\n[X13]: {SITE}v1.0.0/blis-target-design.html#s4\n"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("X13", done.stdout)

    def test_unversioned_rule_link_fails(self):
        done = run("links", {"AGENTS.md": f"[X13]({SITE})"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("names no version", done.stdout)

    def test_link_to_another_page_fails(self):
        for page in ("", "index.html", "blis-design-3-pages.html"):
            done = run("links", {"AGENTS.md": f"[X13]({SITE}v1.0.0/{page}#s4-proc)"})
            self.assertEqual(done.returncode, 1, page)
            self.assertIn(f"v1.0.0/blis-target-design.html#s4-proc", done.stdout)

    def test_html_link_to_another_section_fails(self):
        html = f"<a href='{SITE}v1.0.0/blis-target-design.html#s4'><code>T-M1</code></a>"
        done = run("links", {"page.html": html})
        self.assertEqual(done.returncode, 1)
        self.assertIn("T-M1", done.stdout)

    def test_formatted_and_titled_markdown_labels_are_checked(self):
        for link in (f"[`X13`]({SITE}v1.0.0/blis-target-design.html#s4)",
                     f"[**X13**]({SITE}v1.0.0/blis-target-design.html#s4)",
                     f'[X13]({SITE}v1.0.0/blis-target-design.html#s4 "the rule")'):
            done = run("links", {"AGENTS.md": link})
            self.assertEqual(done.returncode, 1, link)

    def test_a_repositorys_own_rule_is_not_checked(self):
        done = run("links", {"AGENTS.md": f"[INV-1]({SITE})"})
        self.assertEqual(done.returncode, 0, done.stdout)


class TestCopies(unittest.TestCase):
    def test_paragraph_citing_a_rule_and_repeating_its_statement_fails(self):
        done = run("copies", {"AGENTS.md": "- **X13:** every behaviour change has a test that fails without it.\n"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("X13", done.stdout)

    def test_a_later_sentence_of_a_statement_is_matched(self):
        done = run("copies", {"AGENTS.md": "X2: the second sentence of this rule is long enough too.\n"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("X2", done.stdout)

    def test_a_tracked_binary_file_is_skipped_and_counted(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Fixture(tmp, {"AGENTS.md": "x\n"})
            (f.repo / "image.bin").write_bytes(b"\xff\xfe\x00X13")
            subprocess.run(["git", "add", "."], cwd=f.repo, check=True)
            done = f.run("copies")
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertIn("skipped 1", done.stdout)

    def test_the_same_sentence_without_the_rule_id_passes(self):
        done = run("copies", {"AGENTS.md": "Every behaviour change has a test that fails without it.\n"})
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_a_short_statement_sentence_is_not_matched(self):
        done = run("copies", {"AGENTS.md": "X13 says: tests are short.\n"})
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_the_id_in_another_paragraph_is_not_matched(self):
        text = "See X13.\n\nEvery behaviour change has a test that fails without it.\n"
        done = run("copies", {"AGENTS.md": text})
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_the_id_in_another_list_item_is_not_matched(self):
        text = "- See X13.\n- Every behaviour change has a test that fails without it.\n"
        done = run("copies", {"AGENTS.md": text})
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_a_rule_without_a_statement_span_is_matched_on_its_text(self):
        done = run("copies", {"AGENTS.md": "T-M1: a trigger outcome has no statement span and is still a rule.\n"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("T-M1", done.stdout)

    def test_code_with_angle_brackets_keeps_its_paragraphs(self):
        code = ("if a < b {\n\n// X13 is the rule.\n\n}\n\n"
                "// Every behaviour change has a test that fails without it.\nx := c > d\n")
        done = run("copies", {"main.go": code})
        self.assertEqual(done.returncode, 0, done.stdout)
        hidden = "if a < b {\n// X13: every behaviour change has a test that fails without it.\n}\nx := c > d\n"
        done = run("copies", {"main.go": hidden})
        self.assertEqual(done.returncode, 1, done.stdout)

    def test_a_longer_id_is_not_read_as_a_shorter_one(self):
        done = run("copies", {"AGENTS.md": "X131: every behaviour change has a test that fails without it.\n"})
        self.assertEqual(done.returncode, 0, done.stdout)


class TestVersions(unittest.TestCase):
    def test_latest_reports_a_newer_version_and_never_fails(self):
        done = run("latest", {})
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "newer 2.0.0"))

    def test_latest_reports_current(self):
        done = run("latest", {}, version="2.0.0")
        self.assertEqual((done.returncode, done.stdout.strip()), (0, "current 2.0.0"))

    def test_latest_never_fails_on_a_bad_version_file(self):
        done = run("latest", {}, version="nine")
        self.assertEqual(done.returncode, 0)
        self.assertIn("warning", done.stdout)

    def test_versions_compare_as_numbers(self):
        done = run("latest", {}, version="2.0.0", latest="10.0.0")
        self.assertEqual(done.stdout.strip(), "newer 10.0.0")

    def test_latest_warns_on_an_unpublished_version_or_a_bad_latest(self):
        for version, newest in (("3.0.0", "2.0.0"), ("1.0.0", "2.x")):
            done = run("latest", {}, version=version, latest=newest)
            self.assertEqual(done.returncode, 0, (version, newest))
            self.assertTrue(done.stdout.startswith("warning:"), done.stdout)

    def test_usage_errors_exit_2(self):
        cases = [({}, "nine", ()), ({"AGENTS.md": "x\n"}, "1.0.0", ("AGENTS.md", "missing.md"))]
        for check in ("links", "copies"):
            for files, version, paths in cases:
                done = run(check, files, version=version, paths=paths)
                self.assertEqual(done.returncode, 2, (check, version, paths, done.stdout))

    def test_nothing_to_scan_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Fixture(tmp, {})
            subprocess.run(["git", "rm", "-q", "--cached", "design-version"], cwd=f.repo, check=True)
            done = f.run("copies")
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("no files", done.stdout)

    def test_outside_a_git_repository_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Fixture(tmp, {"AGENTS.md": "x\n"})
            subprocess.run(["rm", "-rf", str(f.repo / ".git")], check=True)
            done = f.run("copies")
        self.assertEqual(done.returncode, 2, done.stdout)
        self.assertIn("git ls-files", done.stdout)

    def test_a_page_with_too_few_rules_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Fixture(tmp, {"AGENTS.md": "x\n"})
            (f.design / "v1.0.0" / "blis-target-design.html").write_text('<h2 class="a" id="s4">4</h2>')
            done = f.run("copies")
        self.assertEqual(done.returncode, 2)
        self.assertIn("rules", done.stdout)

    def test_an_unpublished_version_is_a_usage_error(self):
        for check in ("links", "copies"):
            done = run(check, {}, version="3.0.0")
            self.assertEqual(done.returncode, 2, check)
            self.assertIn("not published", done.stdout)


class TestRulesOfThePublishedDesign(unittest.TestCase):
    def test_each_rule_maps_to_the_section_that_defines_it(self):
        found = x31.rules((REPO / LATEST_DIR / "blis-target-design.html").read_text())
        self.assertGreaterEqual(len(found), 200)
        self.assertEqual(found["DEC-1"][0], "s15-8")
        self.assertEqual(found["SIM-31"][0], "s5-4")
        self.assertEqual(found["X1"][0], "s4")

    def test_a_statement_includes_its_nested_rule_citations(self):
        found = x31.rules(DESIGN_PAGE)
        self.assertEqual(found["X13"], ("s4-proc", STATEMENT + " See X1."))
        self.assertEqual(found["T-M1"], ("s12-1", "A trigger outcome has no statement span and is still a rule."))
        self.assertEqual(found["F99"], ("s20-1", "Filler."))

    def test_entities_are_decoded(self):
        self.assertEqual(x31.plain("a &minus; b &ndash; &epsilon;&#8320; &rsquo;x&amp;"), "a \u2212 b \u2013 \u03b5\u2080 'x&")

    def test_a_rule_without_a_statement_stops_at_the_next_rule(self):
        page = ('<h2 id="s1">1</h2><p><span class="inv">A1</span> Its own text. '
                '<span class="inv">A2</span> <span class="stmt">Not A1&rsquo;s text.</span></p>')
        self.assertEqual(x31.rules(page), {"A1": ("s1", "Its own text."), "A2": ("s1", "Not A1's text.")})


if __name__ == "__main__":
    unittest.main()
