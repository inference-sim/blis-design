"""The checks of rule X31, which other repositories run against a checkout of blis-design.

    python3 -I x31.py links   --design <dir> --version-file <file> [<path> ...]
    python3 -I x31.py copies  --design <dir> --version-file <file> [<path> ...]
    python3 -I x31.py latest  --design <dir> --version-file <file>

--design        a checkout of blis-design; the named version is read from its folder v<version>/.
--version-file  the repository's file that names the design version it follows; it holds one
                version, such as 9.0.0 (a leading v is allowed).
<path> ...      files to scan; default: every file git tracks in the current directory.

links   fails when a link to the design names a version other than the version file's, or when
        a link whose text is a rule identifier does not go to the section that contains the rule.
copies  fails when a paragraph that cites a rule's identifier repeats a sentence of that rule's
        statement (compared without markup, case or punctuation; statement sentences under
        MIN_WORDS words are ignored). A paragraph ends at a blank line or a list item.
latest  prints `current <version>` or `newer <latest>`; it never fails, so a published version
        never turns a run red.

links and copies exit 1 with one line per finding, and 2 on a usage error or a version that
blis-design has not published.
"""
import argparse
import bisect
import json
import pathlib
import re
import subprocess
import sys

SITE = "https://inference-sim.github.io/blis-design/"
MIN_WORDS = 6
RULE_ID = r"[A-Z]+(?:-[A-Z]+)?-?\d+"
DEFINITION = re.compile(r'<span class="inv">(' + RULE_ID + r')</span>\s*(?:<b>|<span class="stmt">| [A-Z])')
HEADING = re.compile(r'<h[234] id="([^"]+)"')
STMT_OPEN = '<span class="stmt">'
MD_LINK = re.compile(r"\[([^\]]+)\]\((" + re.escape(SITE) + r"[^)\s]*)\)")
HTML_LINK = re.compile(r'<a\s[^>]*href="(' + re.escape(SITE) + r'[^"]*)"[^>]*>(.*?)</a>', re.S)
BARE_LINK = re.compile(re.escape(SITE) + r"[^\s)\"'<>\]]*")
VERSIONED = re.compile(re.escape(SITE) + r"v(\d+\.\d+\.\d+)/([^#\s]*)(?:#(\S*))?")


class UsageError(Exception):
    pass


def read_version(path):
    text = pathlib.Path(path).read_text().strip()
    m = re.fullmatch(r"v?(\d+\.\d+\.\d+)", text)
    if not m:
        raise UsageError(f"{path}: expected one version such as 9.0.0, found {text!r}")
    return m.group(1)


def design_page(design, version):
    page = pathlib.Path(design) / f"v{version}" / "blis-target-design.html"
    if not page.is_file():
        raise UsageError(f"design version {version} is not published in {design} (no {page})")
    return page.read_text()


def span_text(html, start):
    """The text of the <span> that opens at `start`, nested spans included, without markup."""
    depth, i = 0, start
    for m in re.compile(r"<span\b|</span>").finditer(html, start):
        depth += 1 if m.group(0) == "<span" else -1
        if depth == 0:
            i = m.end()
            break
    return plain(html[start:i])


def plain(text):
    text = re.sub(r"<[^>]+>", "", text)
    for entity, char in (("&rsquo;", "'"), ("&lsquo;", "'"), ("&ldquo;", '"'), ("&rdquo;", '"'),
                         ("&amp;", "&"), ("&lt;", "<"), ("&gt;", ">"), ("&nbsp;", " ")):
        text = text.replace(entity, char)
    return text


def rules(html):
    """{rule id: (section id, statement text or "")} for every rule the page defines."""
    heads = [(m.start(), m.group(1)) for m in HEADING.finditer(html)]
    starts = [p for p, _ in heads]
    found = {}
    for m in DEFINITION.finditer(html):
        i = bisect.bisect(starts, m.start()) - 1
        if i < 0 or m.group(1) in found:
            continue
        end = html.find("</li>", m.end())
        s = html.find(STMT_OPEN, m.start())
        statement = span_text(html, s) if s != -1 and (end == -1 or s < end) else ""
        found[m.group(1)] = (heads[i][1], statement)
    return found


def tracked_files():
    out = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True).stdout
    return [p for p in out.split("\0") if p]


def read_texts(paths):
    for p in paths:
        try:
            yield p, pathlib.Path(p).read_text()
        except (UnicodeDecodeError, IsADirectoryError, FileNotFoundError):
            continue


def check_links(texts, version, known):
    findings = []
    for path, text in texts:
        for url in BARE_LINK.findall(text):
            m = VERSIONED.match(url)
            if m and m.group(1) != version:
                findings.append(f"{path}: {url} names v{m.group(1)}; the version file names {version}")
        labelled = [(t, u) for t, u in MD_LINK.findall(text)]
        labelled += [(plain(t), u) for u, t in HTML_LINK.findall(text)]
        for label, url in labelled:
            label = label.strip().strip("`")
            if label not in known:
                continue
            m = VERSIONED.match(url)
            section = known[label][0]
            if not m:
                findings.append(f"{path}: the link for {label} names no version; it goes to v{version}/#{section}")
            elif m.group(3) != section:
                findings.append(f"{path}: the link for {label} goes to #{m.group(3) or ''}; "
                                f"{label} is in #{section}")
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
        for rule, (_, stmt) in known.items() if stmt
    }
    findings = []
    for path, text in texts:
        for block in paragraphs(text):
            joined = " " + " ".join(words(block)) + " "
            for rule in set(pattern.findall(block)):
                for copied in statement_sentences.get(rule, []):
                    if f" {copied} " in joined:
                        findings.append(f"{path}: repeats a sentence of {rule}'s statement: {copied!r}")
                        break
    return findings


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("check", choices=["links", "copies", "latest"])
    parser.add_argument("--design", required=True)
    parser.add_argument("--version-file", required=True)
    parser.add_argument("paths", nargs="*")
    args = parser.parse_args(argv)
    if args.check == "latest":
        try:
            version = read_version(args.version_file)
            latest = json.loads((pathlib.Path(args.design) / "versions.json").read_text())["latest"]
        except (UsageError, OSError, ValueError, KeyError) as e:
            print(f"warning: {e}")
            return 0
        print(f"newer {latest}" if tuple(map(int, latest.split("."))) > tuple(map(int, version.split(".")))
              else f"current {version}")
        return 0
    try:
        version = read_version(args.version_file)
        known = rules(design_page(args.design, version))
    except UsageError as e:
        print(f"error: {e}")
        return 2
    texts = list(read_texts(args.paths or tracked_files()))
    findings = check_links(texts, version, known) if args.check == "links" else check_copies(texts, known)
    for f in findings:
        print(f)
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
