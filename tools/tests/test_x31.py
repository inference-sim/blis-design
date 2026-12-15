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
<h3 id="s4-proc">4.1 More rules</h3>
<ul><li><span class="inv">X13</span> <span class="stmt">{STATEMENT} See <span class="inv">X1</span>.</span><span class="enf">x</span></li></ul>
<h3 id="s12-1">12.1 Triggers</h3>
<ul><li><span class="inv">T-M1</span> A trigger outcome with no statement span.</li></ul>
</body></html>"""


class Fixture:
    """A design checkout with versions 1.0.0 and 2.0.0, and a repository that names 1.0.0."""

    def __init__(self, tmp, files, version="1.0.0"):
        self.design = pathlib.Path(tmp) / "design"
        self.repo = pathlib.Path(tmp) / "repo"
        for v in ("1.0.0", "2.0.0"):
            (self.design / f"v{v}").mkdir(parents=True)
            (self.design / f"v{v}" / "blis-target-design.html").write_text(DESIGN_PAGE)
        (self.design / "versions.json").write_text(json.dumps({"latest": "2.0.0", "versions": []}))
        self.repo.mkdir()
        (self.repo / "design-version").write_text(version + "\n")
        for name, text in files.items():
            (self.repo / name).write_text(text)
        subprocess.run(["git", "init", "-q"], cwd=self.repo, check=True)
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)

    def run(self, check):
        return subprocess.run([sys.executable, "-I", str(TOOLS / "x31.py"), check, "--design", str(self.design),
                               "--version-file", "design-version"],
                              cwd=self.repo, capture_output=True, text=True, timeout=120)


def run(check, files, version="1.0.0"):
    with tempfile.TemporaryDirectory() as tmp:
        return Fixture(tmp, files, version).run(check)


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
        self.assertIn("X13 is in #s4-proc", done.stdout)

    def test_link_naming_another_version_fails(self):
        done = run("links", {"AGENTS.md": f"[X13]({SITE}v2.0.0/blis-target-design.html#s4-proc)"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("names v2.0.0", done.stdout)

    def test_unversioned_rule_link_fails(self):
        done = run("links", {"AGENTS.md": f"[X13]({SITE})"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("names no version", done.stdout)

    def test_a_repositorys_own_rule_is_not_checked(self):
        done = run("links", {"AGENTS.md": f"[INV-1]({SITE})"})
        self.assertEqual(done.returncode, 0, done.stdout)


class TestCopies(unittest.TestCase):
    def test_paragraph_citing_a_rule_and_repeating_its_statement_fails(self):
        done = run("copies", {"AGENTS.md": "- **X13:** every behaviour change has a test that fails without it.\n"})
        self.assertEqual(done.returncode, 1)
        self.assertIn("X13", done.stdout)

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
        self.assertEqual(found["T-M1"], ("s12-1", ""))


if __name__ == "__main__":
    unittest.main()
