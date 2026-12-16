"""The checks of rule X31, which other repositories run against a checkout of blis-design.

    python3 -I x31.py links   --design <dir> --version-file <file> [<path> ...]
    python3 -I x31.py copies  --design <dir> --version-file <file> [<path> ...]
    python3 -I x31.py latest  --design <dir> --version-file <file>

--design        a checkout of blis-design; the named version is read from its folder v<version>/.
--version-file  the repository's file that names the design version it follows; it holds one
                published version, such as 9.0.0 (a leading v is allowed).
<path> ...      files to scan; default: every file git tracks in the current directory. Files
                that are not UTF-8 text are skipped and counted.

links   fails when a link to the design names a version other than the version file's, when
        a link whose text is a rule identifier does not go to the rule's section of
        v<version>/blis-target-design.html, or when such a link names a rule that version does not
        define. Inline, reference-style and HTML links are read.
copies  fails when a paragraph that cites a rule's identifier repeats a sentence of that rule's
        statement (compared without markup, case or punctuation; statement sentences under
        MIN_WORDS words are ignored). A paragraph ends at a blank line or a list item. A rule's
        statement is its stmt span, or, for a rule without one, the text of its list item.
latest  prints `current <version>` or `newer <latest>`, and a `warning:` line when it cannot
        tell; it never fails, so a published version never turns a run red.

links and copies print `scanned N files` and exit 1 with one line per finding. They exit 2 on a
usage error: a missing or malformed version file, a version blis-design has not published, a
design page from which fewer than MIN_RULES rules are read, a named path that does not exist,
or nothing to scan.
"""
import argparse
import bisect
import html as htmllib
import json
import pathlib
import re
import subprocess
import sys

SITE = "https://inference-sim.github.io/blis-design/"
PAGE = "blis-target-design.html"
MIN_WORDS = 6
MIN_RULES = 100
RULE_ID = r"[A-Z]+(?:-[A-Z]+)?-?\d+"
DEFINITION = re.compile(r'<span class="inv">(' + RULE_ID + r')</span>\s*(?:<b>|<span class="stmt">| [A-Z])')
HEADING = re.compile(r'<h[234]\b[^>]*\bid="([^"]+)"')
STMT_OPEN = '<span class="stmt">'
URL = re.escape(SITE) + r"[^\s)\"'<>\]]*"
MD_LINK = re.compile(r"\[([^\]]+)\]\((" + URL + r")(?:\s+\"[^\"]*\")?\)")
REF_LINK = re.compile(r"^\s*\[([^\]]+)\]:\s*<?(" + URL + r")>?", re.M)
HTML_LINK = re.compile(r"<a\s[^>]*href=[\"'](" + URL + r")[\"'][^>]*>(.*?)</a>", re.S)
BARE_LINK = re.compile(URL)
VERSIONED = re.compile(re.escape(SITE) + r"v(\d+\.\d+\.\d+)(?:/([^#\s]*))?(?:#(\S*))?$")


class UsageError(Exception):
    pass


def parse_version(text):
    m = re.fullmatch(r"v?(\d+\.\d+\.\d+)", text.strip())
    return tuple(map(int, m.group(1).split("."))) if m else None


def read_version(path):
    try:
        text = pathlib.Path(path).read_text().strip()
    except OSError as e:
        raise UsageError(f"cannot read the version file: {e}")
    if not parse_version(text):
        raise UsageError(f"{path}: expected one version such as 9.0.0, found {text!r}")
    return text.lstrip("v")


def design_page(design, version):
    page = pathlib.Path(design) / f"v{version}" / PAGE
    if not page.is_file():
        raise UsageError(f"design version {version} is not published in {design} (no {page})")
    return page.read_text()


def span_text(html, start):
    """The text of the <span> that opens at `start`, nested spans included, without markup."""
    depth = 0
    for m in re.compile(r"<span\b|</span>").finditer(html, start):
        depth += 1 if m.group(0) == "<span" else -1
        if depth == 0:
            return plain(html[start:m.end()])
    return plain(html[start:])


def plain(text):
    """Text without markup. A tag never spans lines, so code with < and > keeps its text."""
    text = htmllib.unescape(re.sub(r"<[^<>\n]+>", "", text))
    return text.replace("\u2018", "'").replace("\u2019", "'").replace("\u201c", '"').replace("\u201d", '"')


def rules(html):
    """{rule id: (section id, statement text)} for every rule the page defines."""
    heads = [(m.start(), m.group(1)) for m in HEADING.finditer(html)]
    starts = [p for p, _ in heads]
    defs = list(DEFINITION.finditer(html))
    found = {}
    for k, m in enumerate(defs):
        i = bisect.bisect(starts, m.start()) - 1
        if i < 0 or m.group(1) in found:
            continue
        # The rule's own text ends at its list item's end or at the next rule definition.
        limit = min(x for x in (html.find("</li>", m.end()), html.find("</td>", m.end()),
                                defs[k + 1].start() if k + 1 < len(defs) else -1, len(html)) if x != -1)
        s = html.find(STMT_OPEN, m.start(), limit)
        statement = span_text(html, s) if s != -1 else plain(html[m.end(1) + len("</span>"):limit])
        found[m.group(1)] = (heads[i][1], statement.strip())
    return found


def tracked_files():
    done = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True)
    if done.returncode != 0:
        raise UsageError(f"git ls-files: {done.stderr.strip()}")
    return [p for p in done.stdout.split("\0") if p]


def read_texts(paths, named):
    texts, skipped = [], 0
    for p in paths:
        path = pathlib.Path(p)
        if named and not path.exists():
            raise UsageError(f"{p}: no such file")
        if not path.is_file():
            continue
        try:
            texts.append((p, path.read_text()))
        except UnicodeDecodeError:
            skipped += 1
    return texts, skipped


def label_of(text):
    return re.sub(r"[`*_\s]", "", plain(text))


def check_links(texts, version, known):
    findings = []
    for path, text in texts:
        for url in BARE_LINK.findall(text):
            m = VERSIONED.match(url.rstrip(".,;:!?"))
            if m and m.group(1) != version:
                findings.append(f"{path}: {url} names v{m.group(1)}; the version file names {version}")
        labelled = [(label_of(t), u) for t, u in MD_LINK.findall(text)]
        labelled += [(label_of(t), u) for u, t in HTML_LINK.findall(text)]
        labelled += [(label_of(t), u) for t, u in REF_LINK.findall(text)]
        for label, url in labelled:
            if label not in known:
                m = VERSIONED.match(url)
                if re.fullmatch(RULE_ID, label) and m and m.group(1) == version and m.group(2) == PAGE:
                    findings.append(f"{path}: the link for {label} goes to design version {version}, "
                                    f"which defines no rule {label}")
                continue
            want = f"{SITE}v{version}/{PAGE}#{known[label][0]}"
            m = VERSIONED.match(url)
            if not m:
                findings.append(f"{path}: the link for {label} names no version; it goes to {want}")
            elif m.group(1) == version and (m.group(2) != PAGE or m.group(3) != known[label][0]):
                findings.append(f"{path}: the link for {label} is {url}; it goes to {want}")
    return findings


def words(sentence):
    return re.sub(r"[^a-z0-9]+", " ", sentence.lower()).split()


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", plain(text)) if s.strip()]


def paragraphs(text):
    return [b for b in re.split(r"\n\s*\n|\n(?=\s*(?:[-*+]|\d+\.)\s)", plain(text)) if b.strip()]


def check_copies(texts, known):
    pattern = re.compile(r"(?<![A-Za-z0-9-])(" + "|".join(map(re.escape, sorted(known, key=len, reverse=True)))
                         + r")(?![A-Za-z0-9])")
    statement_sentences = {
        rule: [" ".join(w) for w in map(words, sentences(stmt)) if len(w) >= MIN_WORDS]
        for rule, (_, stmt) in known.items()
    }
    findings = []
    for path, text in texts:
        for block in paragraphs(text):
            joined = " " + " ".join(words(block)) + " "
            for rule in sorted(set(pattern.findall(block))):
                for copied in statement_sentences.get(rule, []):
                    if f" {copied} " in joined:
                        findings.append(f"{path}: repeats a sentence of {rule}'s statement: {copied!r}")
                        break
    return findings


def latest(design, version_file):
    try:
        version = read_version(version_file)
        versions = json.loads((pathlib.Path(design) / "versions.json").read_text())
        newest = versions["latest"]
        published = {v["version"] for v in versions["versions"]}
    except (UsageError, OSError, ValueError, KeyError, TypeError) as e:
        return f"warning: {e}"
    if version not in published:
        return f"warning: design version {version} is not published"
    if not parse_version(newest):
        return f"warning: versions.json names latest {newest!r}"
    return f"newer {newest}" if parse_version(newest) > parse_version(version) else f"current {version}"


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=["links", "copies", "latest"])
    parser.add_argument("--design", required=True)
    parser.add_argument("--version-file", required=True)
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args(argv)
    if args.check == "latest":
        print(latest(args.design, args.version_file))
        return 0
    try:
        version = read_version(args.version_file)
        known = rules(design_page(args.design, version))
        if len(known) < MIN_RULES:
            raise UsageError(f"read {len(known)} rules from design version {version}; expected at least {MIN_RULES}")
        texts, skipped = read_texts(args.paths or tracked_files(), named=bool(args.paths))
        if not texts:
            raise UsageError("no files to scan")
    except UsageError as e:
        print(f"error: {e}")
        return 2
    findings = check_links(texts, version, known) if args.check == "links" else check_copies(texts, known)
    for f in findings:
        print(f)
    print(f"scanned {len(texts)} files" + (f", skipped {skipped} that are not UTF-8 text" if skipped else ""))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
