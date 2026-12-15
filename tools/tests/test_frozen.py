"""frozen.py on a fixture repository: a published version's folder never changes."""
import json
import pathlib
import subprocess
import sys
import tempfile
import unittest

from support import TOOLS


def git(repo, *args):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                   cwd=repo, check=True, capture_output=True)


def frozen(edit):
    """Commit a base that publishes v1.0.0, apply `edit` to the tree, and run frozen.py against the base."""
    with tempfile.TemporaryDirectory() as tmp:
        repo = pathlib.Path(tmp)
        (repo / "v1.0.0/src").mkdir(parents=True)
        (repo / "v1.0.0/src/01.html").write_text("one\n")
        (repo / "v1.0.0/index.html").write_text("page\n")
        (repo / "versions.json").write_text(json.dumps(
            {"latest": "1.0.0", "versions": [{"version": "1.0.0", "path": "v1.0.0/"}]}))
        git(repo, "init", "-q")
        git(repo, "add", ".")
        git(repo, "commit", "-q", "-m", "base")
        edit(repo)
        git(repo, "add", ".")
        return subprocess.run([sys.executable, "-I", str(TOOLS / "frozen.py"), "HEAD"],
                              cwd=repo, capture_output=True, text=True, timeout=60)


class TestFrozen(unittest.TestCase):
    def test_a_new_version_and_other_files_pass(self):
        def edit(repo):
            (repo / "v2.0.0/src").mkdir(parents=True)
            (repo / "v2.0.0/src/01.html").write_text("two\n")
            (repo / "README.md").write_text("readme\n")
        done = frozen(edit)
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_a_base_that_publishes_nothing_refuses_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            (repo / "versions.json").write_text(json.dumps({"latest": "", "versions": []}))
            git(repo, "init", "-q")
            git(repo, "add", ".")
            git(repo, "commit", "-q", "-m", "base")
            (repo / "README.md").write_text("readme\n")
            git(repo, "add", ".")
            done = subprocess.run([sys.executable, "-I", str(TOOLS / "frozen.py"), "HEAD"],
                                  cwd=repo, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stdout)

    def test_a_deleted_published_file_fails(self):
        done = frozen(lambda repo: (repo / "v1.0.0/index.html").unlink())
        self.assertEqual(done.returncode, 1)
        self.assertIn("v1.0.0/index.html", done.stdout)

    def test_a_change_to_a_published_source_fails(self):
        done = frozen(lambda repo: (repo / "v1.0.0/src/01.html").write_text("changed\n"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("v1.0.0/src/01.html", done.stdout)

    def test_a_change_to_a_published_page_fails(self):
        done = frozen(lambda repo: (repo / "v1.0.0/index.html").write_text("changed\n"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("v1.0.0/index.html", done.stdout)

    def test_a_file_added_to_a_published_version_fails(self):
        done = frozen(lambda repo: (repo / "v1.0.0/src/02.html").write_text("new\n"))
        self.assertEqual(done.returncode, 1)
        self.assertIn("v1.0.0/src/02.html", done.stdout)


if __name__ == "__main__":
    unittest.main()
