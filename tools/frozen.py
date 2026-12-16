"""Refuse a change to a published version.

    python3 -I tools/frozen.py <base ref>

A version is published once versions.json at <base ref> lists it. Exits 1, naming each file,
when the working tree differs from <base ref> in any published version's folder (sources and
built pages); a published version that is wrong is followed by the next version.
"""
import json
import subprocess
import sys


def git(*args):
    done = subprocess.run(["git", *args], capture_output=True, text=True)
    if done.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def changed(base):
    published = json.loads(git("show", f"{base}:versions.json"))["versions"]
    folders = [v["path"].strip("/") + "/" for v in published if v["path"].strip("/")]
    if not folders:
        return []
    return [p for p in git("diff", "--name-only", base, "--", *folders).splitlines() if p]


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    files = changed(argv[1])
    for f in files:
        print(f"published version changed: {f}")
    return 1 if files else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
