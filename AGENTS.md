# Agent Instructions

## Issue Tracking: Linear

Linear is the single source of truth for engineering tickets and for task and
dependency graphs (standing decision, 2026-12-20). Beads (`bd`, `.beads/`)
is retired and is no longer used for task tracking here.

- Workspace: **HappySTL** (https://linear.app/happystl)
- Team: **ENG** (issue identifiers look like `ENG-1234`)
- Project: **Stencil** (https://linear.app/happystl/project/stencil-f81c177b156e)

Use Linear for all durable task tracking: find ready work, claim an issue by
moving it to In Progress and assigning it, file follow-up issues for remaining
work, and close issues when the work lands. Reference issues by their Linear
identifier in branches, commits, and pull requests. Do not keep markdown TODO
lists as the source of truth.

**Living Workpad.** For cross-machine shared scratch notes on an issue (plans,
progress, handoff state between sff, the Mac, cloud agents, and Grok Bot), use
the single editable comment on that Linear issue whose first line is
`Living Workpad`. Edit that one comment in place instead of adding new
comments or local scratch files.

Older Beads identifiers (for example `qed-...`, `stn-...`, `fd-...`) still
appear in git history and older docs. Their history was imported into Linear,
so search Linear for the old identifier when one is cited.

## Non-Interactive Shell Commands

**ALWAYS use non-interactive flags** with file operations to avoid hanging on confirmation prompts.

Shell commands like `cp`, `mv`, and `rm` may be aliased to include `-i` (interactive) mode on some systems, causing the agent to hang indefinitely waiting for y/n input.

**Use these forms instead:**

```bash
# Force overwrite without prompting
cp -f source dest           # NOT: cp source dest
mv -f source dest           # NOT: mv source dest
rm -f file                  # NOT: rm file

# For recursive operations
rm -rf directory            # NOT: rm -r directory
cp -rf source dest          # NOT: cp -r source dest
```

**Other commands that may prompt:**

- `scp` - use `-o BatchMode=yes` for non-interactive
- `ssh` - use `-o BatchMode=yes` to fail instead of prompting
- `apt-get` - use `-y` flag
- `brew` - use `HOMEBREW_NO_AUTO_UPDATE=1` env var

## Build & Test

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pre-commit install          # mdformat over the markdown

stencil list                # packages in .config.yaml
stencil gen <pkg>           # generate one package  (--all for every package)
stencil gen <pkg> --dry-run # preview without writing
stencil clean <pkg>         # remove what stencil generated  (--all)
stencil install             # refresh the managed .gitignore section
```

```bash
pytest -m 'not integration'   # unit assertions on the rendered scaffolding
pytest                        # adds the container-backed builds
```

The `integration` tests drive a real pandoc container and headless Chromium. They
skip rather than fail when no runtime is found, so a contributor without docker
still gets a useful run — but a template change is not verified until they have
run, because reading a template and reasoning about it is how the citeproc
ordering bugs got in.

Some of them also drive **compose** — `tests/test_compose_check_access.py` runs
the generated `check-access` service the way `make check-access` does, rather
than assembling its mounts in Python. `pipeline.compose_command()` finds the
implementation the generated Makefile would use, preferring `docker compose`
(its `DC` default) and falling back through `podman compose` and the standalone
binaries; it probes by running `<impl> version`, because `docker compose` is a
plugin and docker can be installed and working while the plugin is absent.
Missing compose is a skip locally and a hard failure in CI, since a tier that
silently stops running is the failure mode this repository already learned from
its pre-push hook.

### A passing test's output is deleted; a failing test's is kept

`pyproject.toml` sets `tmp_path_retention_policy = "failed"`, and the reason is
arithmetic rather than tidiness. Each generated package is about **10.75MB** —
`html-template.html` at 5.30MB and `slide-template.html` at 5.32MB, each
carrying its own inlined Bootstrap, highlight.js, Mermaid and fonts. The unit
tier alone retained **823MB across 310 directories** per run, and pytest's
default keeps the last **three** runs. A 7.7GB tmpfs `/tmp` does not hold that,
and when it ran out the run did not fail like a disk failure: `51 failed, 540 passed, 157 errors`, almost all `OSError: [Errno 28]` on unrelated tests, with
the harness capturing the output hitting ENOSPC of its own (`stn-7im`).

**The fix is retention, not package size.** The 10.75MB is the deliberate trade
recorded elsewhere in this file — a handout that makes no network request — and
nothing here argues with it. What does not scale is keeping it for every
passing test, three runs deep.

Measured on the same full container-tier run, before and after: the basetemp
tree went from **4.0GB to 117MB** — a 34x reduction, 872 tests passing either
way.

The cost being accepted: **a test that passed no longer leaves its generated
package to look at**, and reading a generated Makefile is how several of these
bugs were found. Buy it back for a debugging session:

```bash
pytest -o tmp_path_retention_policy=all
```

Two things support it. `tests/conftest.py` prints the basetemp and its free
space in every run's header, so the number is in the log of the run that
failed rather than in a postmortem someone thinks to do; and it annotates a
*failing* test when space is low, at the moment of failure — with retention
`failed`, passing tests free their trees as they go, so a run that genuinely
exhausted the disk can look healthy by the time the summary is written.
`tests/test_tmp_footprint.py` guards both, and guards the policy behaviourally
by running an inner pytest against this repository's own `pyproject.toml`
rather than asserting on the setting's string.

The other candidate fix — having the tier share one generated package instead
of running `stencil gen` per test — was deliberately **not** taken here. It is
a wall-clock change rather than a disk one, it is a much larger change to the
fixtures, and it is `stn-vda`. Concurrency is a third thing again: two runs
sharing a `--basetemp`, or the one fixed browser image tag, corrupt each other
(`stn-zim`).

### The container tier runs in parallel with `-n auto --dist loadfile` (`stn-vda`)

`pytest -n auto --dist loadfile` is the local fast path for the container
tier — the same flags CI's integration job uses. `loadfile`,
not xdist's default `load`: nine test files carry module- or file-scoped
fixtures that each pay one container run to answer many assertions —
`accessibility` in `test_check_access.py` at 44s, `installed` in
`test_pins.py`, and the module-scoped fixtures in `test_pdf_ua`, `test_pdf`,
`test_columns`, `test_painted_gaps` and `test_download`. Under `load`, a
file's tests scatter across workers and each worker rebuilds that fixture —
up to four times. A regression dressed as parallelism.

The flag lives on the CI step, not in `[tool.pytest.ini_options]` addopts. In
addopts it would change what plain `pytest` does for every contributor and
break `-x` and `--pdb` by default, and a contributor who wants the speed can
pass the two flags. Not, note, because the fast tier has nothing to gain: it
goes from 18.18s to 5.24s under the same flags, which is a better ratio than
the container tier manages. Being wrong about that is the reason it is written
down — the argument for keeping the default serial is about `-x`, `--pdb` and
a predictable plain `pytest`, and it does not need a speed claim that is
false. The standing risk of a CI-only flag — a code path exercised
only in CI can silently stop working, the same failure this file already
records for the pre-push hook — is answered by `tests/test_parallel_harness.py`,
which pins the two harness behaviours this depends on in the fast tier, not by
trusting the job to notice.

What it buys, measured on CI rather than predicted: the `pytest -v` step went
from 565s to 352.95s and the job from 9m42s to 6m10s — 1.60x, not the 3.2-3.5x
the plan expected. The plan assumed these tests are IO-bound on container
startup; they are not. 65% of every container test is pandoc parsing the 5.3MB
generated `html-template.html`, which is CPU and memory bandwidth, so four
workers on four vCPUs contend: the four were saturated (busy 348s/327s/317s/343s
of a 351s run, so the bin-packing is not the problem) and spent 1,335
worker-seconds on work that costs 565s on one worker. Do not expect `-n auto`
to scale further here without making the template smaller, which is the one
cut this repository has decided not to take.

Two of `stn-vda`'s three proposed fixes were measured and not taken, recorded
here so the question does not get re-litigated from scratch. Widening fixture
scope targets `stencil gen` at 31ms of an 870ms test — about 3.5% of the tier
— while introducing shared mutable package directories across fifteen test
files. Batching `test_dates.py`'s 102 builds into one container saves only the
container starts (102 × 0.30s ≈ 31s), because each of the 102 still parses
the same 5.3MB template, while turning a spreadable file into a serialized
57s critical path. CHANGELOG.md's 0.39.0 entry carries the full per-container
breakdown these numbers come from.

One practical warning worth its line: a pytest run spawned as a subprocess
from inside the suite must not inherit `$PYTEST_XDIST_WORKER`, or it announces
itself as its own parent's worker and exempts itself from the basetemp guard.
`conftest.inner_pytest_env()` is what strips it. Four guard tests
failed this way the first time the fast tier ran in parallel.

## Architecture Overview

**stencil is a scaffolding generator, not a renderer.** It never invokes pandoc.
`generate.py` renders Jinja2 templates into per-package output directories; the
`Makefile` and `docker-compose.yml` it emits are what actually run pandoc.

Templates resolve through a search path — every `templates_dir` in config order, then
the bundled `stencil/templates/`, first match wins — so a consuming project overrides
one template without vendoring the set.

Under `stencil/templates/`: two pandoc HTML templates (`html-template` for flowing
documents, `slide-template` for decks), shared partials (`_page-head`, `_page-style`,
`_page-scripts`) that both include, deck-only partials (`_slide-*`), and the Lua
filters that do the real work — `hidden-filter` (WITH= variants), `mermaid-figure-filter`
(figure/figcaption), `embed-images` (base64 inlining), `slide-sections` (slide grouping).

## Conventions & Patterns

`services: [web]` plus `stack:` picks a stack plugin: `stencil/stacks/<name>/`
(`stacks.py` loads them; `docs/stacks.md` is the format). A stack's files override
the built-in `mysql` and `qed-bundle` capability files of the same name. The `php`
stack reproduces one consumer's dev and QED files byte for byte, including its
unpinned dev-only linters; change its output deliberately.

### All changes go through a pull request

**Never commit directly to `main`.** Branch, open a PR (draft is fine), then merge.
This applies to every change including documentation, tracker bookkeeping, and
tooling setup. If a tool auto-commits to `main` on your behalf, say so and move the
work onto a branch before pushing.

### Agents may do this work themselves, in a worktree

This repository **explicitly opts in** to letting agents land their own work.
(That opt-in used to be described as the team-maintainer profile in the Beads
block that Linear issue tracking replaced.) An agent may create branches, commit, push, and open pull
requests as part of normal work, without asking permission first.

That opt-in does not relax the rule above it. `main` is still off limits and the route
to it is still a pull request; what changes is only that an agent no longer needs to
hand the commands back to a human to run.

Work in a worktree rather than the shared checkout, so an interrupted session never
leaves the main working tree dirty or parked on the wrong branch:

```bash
git worktree add .claude/worktrees/<branch> -b <branch>
```

`.claude/worktrees/` is gitignored for exactly this purpose.

**A worktree run tests the worktree, and that took fixing** (`stn-2et`). Several
source trees sharing one `pip install -e .` is the arrangement this section
asks for, and pytest resolved it wrongly: `prepend` import mode puts
`<checkout>/tests` on `sys.path` and never `<checkout>`, so `import stencil`
fell through to the editable install's finder and resolved, by absolute path,
to whichever checkout owned it. A worktree's suite graded the main checkout's
source and reported a confident pass or fail about code nobody had touched.

Measured, from a worktree using the main checkout's venv: `pytest` imported
`<main>/stencil/__init__.py`, while `PYTHONPATH=$(pwd) pytest` over the same
tree differed by two tests. The failing direction is the lucky one. The
dangerous one is a broken change passing green because main's code is fine —
or, with several worktrees in flight as there usually are here, one worktree
quietly grading another's state.

Two things hid it, and both are worth knowing because they are why the obvious
check did not catch it:

- `python -m pytest` was right all along — `-m` puts the cwd on `sys.path`
  first. Only the console script, the one this file documents, was wrong.
- `tests/test_cli.py`'s stn-12v guard passes either way. It derives
  `REPO_ROOT` from `generate.__file__`, so it pins the CLI subprocess to
  whatever the in-process import already chose: consistency, which is what it
  was for, and not correctness. Under this bug both halves agreed on the wrong
  tree.

`pythonpath = ["."]` in `[tool.pytest.ini_options]` is the fix — the rootdir on
`sys.path`, before `tests/conftest.py` is imported. **So a worktree changing
only source needs no venv of its own**, and borrowing the main checkout's is
fine.

Only source, and the boundary is worth stating because it is where the fix
stops helping. `pythonpath` decides which `stencil/` gets imported; it decides
nothing about what is *installed*. A worktree that adds or bumps a dependency,
adds a pytest plugin, changes an entry point in `pyproject.toml`, or touches
packaging still needs its own venv — the borrowed one resolves imports from
whatever was installed into it, and the new dependency simply is not there.
The symptom is an honest `ModuleNotFoundError` rather than a silent wrong
answer, which is why it is a footnote here and not a second ticket.

That claim cost a second fix to make true. An inner pytest — the ones
`test_parallel_harness.py` and `test_tmp_footprint.py` spawn to answer
questions that cannot be answered from inside the process — gets no ini file
of its own, so `pythonpath` never reaches it, and it resolved `stencil`
through the interpreter's install: another checkout, under exactly the
borrowing this paragraph blesses. Those runs had the same bug, one level
down. `conftest.inner_pytest_env()` now appends this checkout to their
`PYTHONPATH` — appended rather than prepended, because two tests hand an
inner run a competing `stencil` on purpose and need it to win.

What to expect if it ever stops working: `tests/conftest.py` refuses the run
rather than reporting on it, naming the checkout whose tests are running, the
`stencil` that got imported, and the two ways out. It compares against the
conftest's own checkout rather than against `config.rootpath`, because this
suite deliberately runs inner pytests that load this conftest against a
throwaway rootdir and a rootdir rule would refuse those. `tests/test_worktree_imports.py`
holds the guard's tests, including a control that the scaffolding still lands
on the wrong tree when the setting is removed — without which the whole file
could pass while measuring nothing.

There is a door, and it is loud: `STENCIL_ALLOW_FOREIGN_STENCIL=1` lets a run
proceed against a `stencil` from somewhere else — testing an installed wheel
to check packaging, say — and warns on every run, including under `-q`, which
is where the header would have been swallowed. A guard with no way past it is
one somebody deletes outright the first time it blocks something legitimate;
a guard that can be waved through in silence is not a guard.

The cost of `pythonpath = ["."]`, accepted deliberately: the repository root
now precedes site-packages on `sys.path` for every pytest run, where before
only `tests/` did, so a top-level `yaml.py` or `filelock.py` would become the
one this suite imports. That is not new power — CI builds fork pull requests,
so landing a test file already runs code there, which is what `permissions: contents: read` and the absence of secrets are for — but it lets such a file
look more ordinary than one inside `tests/`. `tests/test_worktree_imports.py`
fails if any git-tracked name at the root starts shadowing an installed
module, so the risk is watched rather than merely accepted.

Roll forward from a mistake: `git revert`, or a follow-up commit that fixes it. Never
`git reset --hard`, and never rewrite a branch that has already been pushed.

### Tracker bookkeeping moved to Linear

Until December 2026 this repository kept its tracker export in
`.beads/issues.jsonl`, written by the commit hooks in `.beads/hooks/` and
guarded at push by `scripts/check_bd_export_drift.py`. That machinery and its
tests were retired along with Beads by the `.beads/` retirement pull
request (#157). There is nothing tracker-related to export, stage, or check
before a commit or push. Update the
Linear issue itself (status, comments, Living Workpad) instead.

### This file is the one to edit; CLAUDE.md is only a pointer

`CLAUDE.md` contains a single line, `@AGENTS.md`, and should stay that way. Agent
instructions and repository conventions go here, in `AGENTS.md`, so there is one copy
to keep current rather than two that drift.

Beads used to manage its own blocks in both files. Beads is retired, so those
blocks are gone; keep `CLAUDE.md` as the one-line pointer.

### A consumer's composition template is an interface, so partials have a contract

A consuming project may override `Makefile.j2` or `docker-compose.yml.j2` and `{% include %}`
stencil's partials into its own version — one consumer does exactly that, across several
configs pointed at a single templates directory. That is the search path working as designed, and it means the context
keys those partials read are an interface with someone on the other side of it.

Two things hold it, and both are needed:

- `tests/test_template_contract.py` records what each shared partial reads, and fails when a
  partial starts requiring a key or stops requiring one. Update the table deliberately; every
  entry is something a consumer's composition must keep providing.
- The Jinja environment uses `StrictUndefined`, so an unknown name raises at `stencil gen`
  instead of rendering the empty string. Without it, renaming a context key left the consumer
  emitting a Makefile with a recipe missing, found by whoever next ran `make`.
- The same test file checks that every shared partial's rendered output **ends with a
  newline**. The environment's `trim_blocks` strips the newline after a block tag, so a partial
  whose last line ends in `{% endfor %}` or `{% endif %}` with content before it ends the whole
  include mid-line, and whatever the consumer writes next lands on that line. That is how
  cs234's `pkg: fix lint lint-sql` became the tail of `clean-pkg`'s `rm -f` recipe and
  `make pkg` stopped linting (stn-l08). End a partial in an expression or a plain line, never a
  block tag with content before it.

`StrictUndefined` is why custom keys have to be declared. A key set by at least one package is
undefined — not `False` — for the packages that do not set it, so `{% if key %}` and
`{{ key | default('x') }}` both still behave. There is no config-level `template_env`; see
STENCIL.md. Do not "fix" an undefined-key
error by defaulting the key to `False`: a concrete `False` satisfies `| default(...)`, which
is how the literal string "False" once reached generated TypeScript where a filename belonged.

### Cutting a release

The version in `pyproject.toml` is bumped **by hand**, in the commit that also
updates `CHANGELOG.md`, and the tag is cut from that commit:

The version lives in `stencil/__init__.py`; `pyproject.toml` reads it from there
via `[tool.setuptools.dynamic]`, so there is one place to change and the module
and the installed distribution cannot drift apart. `stencil version` prints it.

```bash
# on a branch, in the PR that ships the release
$EDITOR stencil/__init__.py CHANGELOG.md    # bump __version__, add the entry
# after the PR merges:
git switch main && git pull
git tag -a v0.3.0 -m "stencil 0.3.0"
git push origin v0.3.0
```

Deriving the version from the tag instead (setuptools-scm and friends) was
considered and rejected: it adds a build-time dependency, makes the version
unreadable in the file where a person looks for it, and buys reproducibility
that nothing here needs — no consumer pins stencil, deliberately, so the
version is a reference point rather than a contract.

What a tag is for, given nobody pins: `git diff v0.3.0..HEAD -- stencil/templates/`
is a real question with a real answer when a handout starts rendering wrong.
Against an untagged history it is archaeology.

Bump the minor for anything that changes what a generated package contains or
how it builds; the patch for fixes that leave the output the same. There is
deliberately no written policy on what breaks a consumer, because no consumer
pins.

### The pandoc filter order is load-bearing — do not reorder it

In `stencil/templates/docker-compose-html.yml.j2`, the argument order encodes two
constraints that nothing in the build enforces yet:

- `--citeproc` **after** `--lua-filter=hidden-filter.lua`. Citeproc collects a
  reference entry for every citation still present, so running it first puts the works
  an answer key cites into the reference list of the build that drops the answer key.
  The content stays hidden; its sources leak.
- For decks, `--citeproc` **before** `--lua-filter=slide-sections.lua`. Citeproc appends
  the reference list to the document's blocks, so it must be there before they are
  grouped into slides. Reversed, the list renders at `div.container.deck > div#refs` —
  outside every slide card, where present mode never shows it.

`--fail-if-warnings` is deliberate: a mistyped citation key must fail the build rather
than ship `(**key?**)` into a handout. It does not affect `embed-images.lua`'s
missing-figure notice, which goes to stderr rather than through pandoc's warning system.

### The print stylesheet is the PDF page geometry, not decoration

`make pdf` prints the generated HTML through headless Chromium with `preferCSSPageSize`
and `printBackground` enabled, so the `@page` and `@media print` blocks in
`_page-style.css.j2` and `_slide-style.css.j2` are the only thing deciding page size,
margins, and where every page break lands. Documents are letter portrait at 1in; decks are
letter landscape with `break-after: page` on `.slide`. Changing a `@page` rule or a
`break-*` declaration changes PDF pagination, not just what Ctrl+P happens to produce.

The conversion also depends on what the page does after it loads. `html-to-pdf.js` waits
for `window.__mermaidReady` before printing, because Mermaid renders client-side and the
tab panes are only assembled once it fires. If `_page-scripts.html.j2` stops setting that
flag, every PDF build hangs until it times out rather than failing with a useful message.

For the same reason the pandoc services run with `--fail-if-warnings`, `html-to-pdf.js`
treats a failed asset request as a build failure. Bootstrap, highlight.js, Mermaid, and the
fonts are inlined into the HTML at `stencil gen` time — so a typical handout never makes a
network request — but the refusal still catches a page that has been edited to fetch
something that is not there.

### Every version the scaffolding installs lives in `pipeline.py` — Chromium does not

`PANDOC_IMAGE`, `VERAPDF_IMAGE`, `NODE_IMAGE`, `BROWSER_NPM_PINS` and `FORMAT_NPM_PINS`
are the complete set of versions a generated package builds with. They are exact, they are
rendered into the templates from there rather than spelled out in them, and bumping one is
one edit followed by a run of the container tier. `tests/test_pins.py` fails if anything in
a generated file installs by name at all, so a new tool added to a template cannot arrive
unpinned.

**The two npm pin maps are a request; the lockfile beside them is the answer.**
`BROWSER_NPM_PINS` fixes three packages and the exact puppeteer-core puppeteer declares —
and used to leave the other 43 in the resolved tree floating (`stn-5hv`). What fixes those
is `stencil/assets/browser-package-lock.json` and `stencil/assets/format-package-lock.json`,
committed, installed with `npm ci`, and verified per tarball by sha512 rather than by a
version number. That is the same vendoring shape as the page assets: a maintainer runs a
script once, with the network, and `stencil gen` ships the artifact.

So **bumping a pin is two steps, not one**:

```bash
$EDITOR stencil/pipeline.py             # the version
python3 scripts/vendor_npm_locks.py     # re-resolve, needs docker/podman + network
```

Commit both together. Forgetting the second is loud in three places rather than silent:
`tests/test_pins.py` fails on the root dependencies, the container tier fails on the
installed tree, and `npm ci` itself refuses with `EUSAGE ... lock file's pdf-lib@1.17.1 does not satisfy pdf-lib@1.17.0`. A lockfile is a supply-chain artifact, so read the
re-vendoring diff as one: check that every changed `resolved` still points at
registry.npmjs.org (a test refuses anything else), and read the advisories for whatever
moved transitively, not only for the package you bumped.

A generated package therefore carries two files it did not before —
`browser-package-lock.json` and `format-package-lock.json`. The `package.json` each install
needs is derived from the pins and written inline by the Dockerfile and the format-md
entrypoint, so there is still one place a version is written down.

Those two files land in a directory the consumer owns, and `npm ci` fetches whatever host
each `resolved` names — so the format-md entrypoint checks the copy it is about to install
from against the sha256 of the lockfile `stencil gen` wrote, and refuses anything else
(`stn-qge`). **That digest is derived, not stored**: `pipeline.lockfile_digest()` hashes
what `read_lockfile()` returns plus the newline the template restores, which is the file
the package receives. Re-vendoring therefore stays the two steps above — the lockfile and
its digest move together, and there is nothing extra to keep in sync by hand. A checksum
is not a signature, and the comment above the service in `docker-compose-html.yml.j2` says
what it does and does not prove. `Dockerfile.browser` now does the same for its own
lockfile (`stn-egv`), checking it after the `COPY` and before `npm ci`.

**Both guards are checks, not gates, and the difference matters when you reason about
them.** Three limits are worth holding in mind together, because each one is invisible
from inside the file that carries the guard:

- A digest proves two files in the package directory agree. Whoever edits the lockfile can
  edit the file carrying its digest, so it refuses accident — a script, a bad merge, a
  half-finished hand edit — rather than a determined author.
- It is only reached when the build actually uses the file it lives in. `stn-qli` closed
  the documented route — the generated Makefile now pins `-f`, and an explicit `-f` makes
  compose ignore `COMPOSE_FILE` entirely — so a `docker-compose.override.yml` dropped
  beside a package no longer redirects `make`. A hand-run `docker compose` with no `-f`
  still merges one, as it always has. The guard makes stencil's lockfile authoritative for
  the build that uses these files; it does not make these files the only way to build.
- How much a reviewer can see of a tampered digest depends on whether these files are in
  git at all, and right now that is config-dependent rather than known: the managed
  `.gitignore` section omits the top-level `output_dir`, so for a config that sets one it
  ignores nothing (`stn-jl3`). Do not assert either way in a comment until that is fixed.

The browser guard departs from format-md's in one respect, deliberately: it ends
`>/dev/null` where format-md ends `>/dev/null 2>&1`. Keeping stderr is what separates
"this lockfile is not stencil's" from "this image has no working `sha256sum`" — both are
fail-closed, but silencing stderr reports the second as the first and sends the reader to
re-run `stencil gen` over a file that was already correct. `stn-jjw` carries that back to
format-md.

The one thing not pinned is Chromium, and that is a decision rather than an oversight —
`stn-s5b`, with the measurements, in `Dockerfile.browser.j2`'s comment. Alpine keeps one
version of a package per branch and drops it when superseded, so a pin there is a
countdown rather than a pin: both `chromium=<exact>` and the fuzzy `chromium=~<major>`
turn into a hard `unable to select packages` build failure on a schedule, and neither the
Makefile nor the compose file gives a consumer a build argument to work around it with. What Chromium decides — page-break placement and
the PDF text layer — is measured by outcome instead, by `tests/test_pdf.py` and the PDF/UA
suite, on every pull request. Pinning the Alpine branch is the half that is both pinnable
and load-bearing, and that is what `NODE_IMAGE` does.

Do not "finish the job" by pinning the apk package. Read the comment first.

The cost of pinning is that a pin does not update itself: a CVE disclosed against Node
24.20.0, puppeteer, pa11y, pdf-lib or prettier sits there until someone opens
`pipeline.py`. When you bump one, read the advisories for all of them rather than only the
release notes — and be wary of a release that is only days old, which is the window in
which a compromised one is usually still being found. `npm audit` over the resolved tree
reported clean at the versions 0.31.0 pinned; that was a measurement of a day, not a
property of the pins, and the lockfile does not change that — it fixes *which* code you
get, not whether that code is sound.

**The images are pinned by manifest digest too, not only by tag** (`stn-8vi`), and bumping
one is two steps for the same reason the npm pins are: edit the tag, then re-resolve.

```bash
$EDITOR stencil/pipeline.py                    # the tag, in IMAGE_TAGS
python3 scripts/resolve_image_digests.py       # re-resolve, needs docker/podman + network
```

Commit both together, along with the `stencil/assets/image-digests.json` the script
rewrites. `NODE_IMAGE`, `PANDOC_IMAGE` and `VERAPDF_IMAGE` now carry
`<tag>@sha256:<digest>`, and the digest is looked up **by** the tag in
`image-digests.json` rather than written inline beside it as one string. That is
deliberate: a registry resolves `name:tag@digest` BY THE DIGEST and ignores the tag
entirely, so an inline pair that goes stale — tag bumped, digest not re-resolved — would
silently keep building the OLD image under a name that now says something else. Keyed by
the tag, that state cannot be expressed: `pinned_image()` has nothing to look up for a tag
with no entry, so a forgotten re-resolve fails loudly and offline, the same way `npm ci`
refuses a lockfile the manifest does not satisfy. It fails at the first *read* of
`NODE_IMAGE`/`PANDOC_IMAGE`/`VERAPDF_IMAGE` rather than at import, which is deliberate and
is why those three resolve lazily: failing at import would take `stencil version` down with
them, and — worse — would deadlock `scripts/resolve_image_digests.py` itself, which has to
import `pipeline` to read `IMAGE_TAGS` before it can resolve the very tag that is missing.

Pinning by digest broke the pull guard every *generated* package runs, so the fix reaches
the generated Makefile, not only `pipeline.py`. Measured: `docker images -q <ref>` prints
nothing for a reference that carries a digest, even when that exact image is present
locally under it, while the bare-tag form of the same probe prints the id — so the old
`ensure_image` guard could never succeed once a digest was pinned, and every `make doc`,
`make pdf` and `make format-md` would have pulled again on every build. The guard runs
`docker image inspect <ref>` now (through `$(STENCIL_CONTAINER)`, derived from `$(DC)` so a
podman-only host probes with `podman` rather than a hardcoded `docker`), which checks the
reference actually named, digest included — stricter than the old probe was ever able to
be, since it also catches a wrong digest rather than only a missing name.

veraPDF is the odd one out: `verapdf/cli:v1.30.2` is a single `linux/amd64` manifest, not a
manifest list, so there is no index to resolve per architecture and its pin is an ordinary
image digest rather than a multi-arch one. It already runs emulated on arm64 today; pinning
the digest makes that fact visible rather than causing it, and freezes it — a future
multi-arch repush of the same tag would otherwise start running it native on arm64 with
nothing in any diff to say so.

**The cost of a digest pin, so it is not "fixed" back to a tag later.** This is the same
shape of regret AGENTS.md already records about Chromium above — a pin with no consumer
override — reproduced deliberately on three more images rather than silently:

1. Registry garbage collection gives a digest pin an expiry date a tag pin did not. A tag
   degrades to different bytes under the same name; a digest degrades to `manifest unknown`, once upstream repushes the tag and the old manifest is untagged and eventually
   reclaimed.
1. `docker save` → transfer → `docker load` loses `RepoDigests`, so both `docker image inspect <ref>@sha256:...` and the compose pull fail against a reference that worked fine
   as a tag. A pull-through cache preserves digests; a save/load air gap does not.
1. `generate.py`'s `reject_derived` refuses `template_env: {pandoc_image: ...}` on purpose,
   so a consumer behind a mirror has no supported override, and hand-editing the generated
   Makefile is undone by the next `stencil gen`.

The recovery path is the same for all three: a pull failing with `manifest unknown` means
the digest was garbage-collected upstream — re-resolve with
`python3 scripts/resolve_image_digests.py` and regenerate. There is deliberately no escape
hatch beyond that; wiring an override through `Makefile-doc.j2`, `Makefile-pkg.j2` and
`docker-compose-html.yml.j2` would let an environment variable downgrade the very pin this
exists to create.

### Keep the two guides in step with the templates

`AUTHORING.md` is written for the person authoring markdown; `STENCIL.md` for the person
configuring a package. A template change that alters what an author may write belongs in
`AUTHORING.md` in the same commit.

Both kinds of markdown parse as pandoc's `markdown` with the full default extension set —
no `--from` is passed. Decks are **not** pandoc slide shows; `slide-sections.lua` plus CSS
does that work, so nothing in pandoc's "Slide shows" chapter applies.
