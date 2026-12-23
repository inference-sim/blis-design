# BLIS design

The BLIS design, in versions. The site is static and is served from `main` at
https://inference-sim.github.io/blis-design/. Every page is a single self-contained HTML file, and every page has a
top bar with a "Design version" picker that opens the same page in another version.

## Pages, per version

Each version has its own folder, and each folder holds the same four pages.

| Page | What it is |
| --- | --- |
| `index.html` | Where to start: the three documents in reading order. |
| `blis-design-3-pages.html` | The design in three printed pages, for a reader who already knows llm-d and vLLM. |
| `blis-design-7-pages.html` | The design in seven printed pages, for a contributor about to change code. |
| `blis-target-design.html` | The full design. It is the authority; the two summaries link to the sections that state each claim. |

The versions:

- [`v1.0.0/`](v1.0.0/index.html) is frozen. Its pages are the pages at tag `v1.0.0` plus the top bar, and nothing else
  changed. Its full design is [`v1.0.0/blis-target-design.html`](v1.0.0/blis-target-design.html).
- [`v2.0.0/`](v2.0.0/index.html) is frozen. Its sources stay in `v2.0.0/src/`, and its pages still rebuild from
  them unchanged.
- [`v2.1.0/`](v2.1.0/index.html) is frozen in the same way.
- [`v2.2.0/`](v2.2.0/index.html) is frozen in the same way.
- [`v2.2.1/`](v2.2.1/index.html) is frozen in the same way.
- [`v2.3.0/`](v2.3.0/index.html) is frozen in the same way.
- [`v2.4.0/`](v2.4.0/index.html) is frozen in the same way.
- [`v3.0.0/`](v3.0.0/index.html) is frozen in the same way.
- [`v4.0.0/`](v4.0.0/index.html) is frozen in the same way.
- [`v4.1.0/`](v4.1.0/index.html) is frozen in the same way.
- [`v4.2.0/`](v4.2.0/index.html) is frozen in the same way.
- [`v5.0.0/`](v5.0.0/index.html) is frozen in the same way.
- [`v6.0.0/`](v6.0.0/index.html) is frozen in the same way.
- [`v7.0.0/`](v7.0.0/index.html) is frozen in the same way.
- [`v7.1.0/`](v7.1.0/index.html) is frozen in the same way.
- [`v8.0.0/`](v8.0.0/index.html) is frozen in the same way.
- [`v9.0.0/`](v9.0.0/index.html) is frozen in the same way.
- [`v10.0.0/`](v10.0.0/index.html) is frozen in the same way.
- [`v10.1.0/`](v10.1.0/index.html) is frozen in the same way.
- [`v11.0.0/`](v11.0.0/index.html) is frozen in the same way.
- [`v11.1.0/`](v11.1.0/index.html) is frozen in the same way.
- [`v11.2.0/`](v11.2.0/index.html) is the latest. It is built from the sources in `v11.2.0/src/`. Its full design is
  [`v11.2.0/blis-target-design.html`](v11.2.0/blis-target-design.html).

A new version starts as a copy of the latest version's `src/` in a new folder, plus one line in `versions.json`.

`versions.json` lists the versions that are published and names the latest. The root `index.html` links to the
latest version. The root `blis-design-3-pages.html`, `blis-design-7-pages.html` and `blis-target-design.html` are
redirects to `v1.0.0/`, so an old link, anchor included, still lands on the same text.

## Source, build and checks

Only the standard library of Python 3 is needed. Run these from the repository root.

```
python3 -I tools/build.py 11.2.0           # write v11.2.0/*.html from v11.2.0/src/
python3 -I tools/build.py 11.2.0 --check   # fail, naming the page, if a built page is stale
python3 -I tools/build.py --landing        # write the root index.html from versions.json
python3 -I tools/check.py v11.2.0/blis-target-design.html      # anchors, nesting, section and rule references
python3 -I tools/standcheck.py v11.2.0/blis-target-design.html # no dates, milestones or release wording
python3 -m unittest discover -s tools/tests                    # tests
```

The sources of a version are in its `src/` folder:

- `head.html` and `style.css` hold the head of the full design.
- `00-front.html` holds its title and abstract. `NN-<id>.html` holds one section each. The build lists them in
  file-name order and generates the table of contents from their `<h2 id="...">` headings. `footer.html` closes the page.
- `summary-3.html`, `summary-7.html` and `index.html` hold the bodies of the other three pages, each with a
  `<name>.head.html`.
- A file or folder whose name starts with an underscore is a working note. The build ignores it.

Edit a source, run the build, and commit the sources and the built pages together. CI rebuilds with `--check` and
fails on any difference. It refuses a change to the folder of any version that `versions.json` on the base branch
already lists (`tools/frozen.py`). It also runs the tests, `check.py` and `standcheck.py`, and a scan for private names. The
JavaScript tests for the version picker and the redirects need Node. They are skipped on a machine without it, and CI
installs it.

A page must not hold a date, a milestone label, an issue number or a statement about the current release. Those belong
to a release plan, not to the design.

## Version numbers

The design has a version of the form MAJOR.MINOR.PATCH.

- MAJOR changes when a rule changes meaning or is removed, or when the repository layout changes.
- MINOR changes when a rule or section is added that conforming implementations already satisfy or can adopt without
  breaking.
- PATCH changes for wording only.

A release is a tag `vMAJOR.MINOR.PATCH`. Tags are signed and annotated, and a tag is never moved. If a published
version is wrong, publish the next one. Each release plan names the design version it implements.

## Adding a version

1. Create the folder `vX.Y.Z/` with a `src/` folder that has the files listed above. Copy them from the previous
   version, then edit.
2. Build it with `python3 -I tools/build.py X.Y.Z`.
3. Add one line to `versions.json` and, if it is the newest, set `latest`. Then run `python3 -I tools/build.py --landing`.
4. Add the version to the workflow's build and check steps in `.github/workflows/design.yml`.
5. Open a pull request. After it merges, tag the merge commit `vX.Y.Z` (signed, annotated) and create the release.

## Checks for other repositories

Rule X31's checks are `tools/x31.py`, which a repository runs through the reusable workflow
`.github/workflows/x31.yml`:

```yaml
jobs:
  design-refs:
    uses: inference-sim/blis-design/.github/workflows/x31.yml@<commit>
    with:
      version-file: <file that names the design version, such as 9.0.0>
      design-ref: <the same commit>   # the checks and the design are read at this commit
      mode: pull_request   # or nightly, with permissions: contents: read, issues: write
```

- `mode` is `pull_request` or `nightly`; any other value fails the run.
- `pull_request` fails when a link to the design names a version other than the version file's, when a link whose text
  is a rule identifier does not go to the section that contains the rule, or when a paragraph that cites a rule repeats
  a sentence of that rule's statement.
- `nightly` opens or updates one issue, "Move to design version X.Y.Z", when a newer version is published. It never
  fails; a problem it meets, such as a version file that names an unpublished version, is a warning on the run.
- `design-ref` (default `main`) is the blis-design commit or branch the design and the checks are read from.

To run the checks by hand, from the repository's root:

```
python3 -I <blis-design>/tools/x31.py links  --design <blis-design> --version-file <file>
python3 -I <blis-design>/tools/x31.py copies --design <blis-design> --version-file <file>
python3 -I <blis-design>/tools/x31.py latest --design <blis-design> --version-file <file>
```
