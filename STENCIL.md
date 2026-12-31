# Stencil Template Specification

Stencil is a general-purpose scaffolding tool that generates project files from Jinja2 templates.
It can scaffold any type of project - documents, web applications, assignments, or custom workflows.
This document describes the bundled templates, features, and conventions.

## Document Generation

### Basic Usage

```bash
make doc              # Generate HTML documents from markdown files
make pdf              # Print the generated HTML to PDF
make doc D=Guide.md   # Build that one file (the path, or the path without .md)
make format-md        # Format markdown files with prettier
```

### Features (WITH variable)

Use the `WITH` variable to include optional content sections in your documents:

```bash
make doc WITH=hidden              # Include hidden sections
make doc WITH=hidden,draft        # Include multiple features (comma-separated)
make doc with=hidden              # Lowercase also works
```

**Output filenames** reflect the features used:

- `make doc` → `Document.html`
- `make doc WITH=hidden` → `Document-hidden.html`
- `make doc WITH=hidden,draft` → `Document-hidden-draft.html`

### Available Features

| Feature  | Description                              | Markdown Syntax         |
| -------- | ---------------------------------------- | ----------------------- |
| `hidden` | Answer keys, solutions, instructor notes | `::: {.hidden} ... :::` |

### Markdown Syntax for Features

Wrap content in fenced divs to control visibility:

```markdown
## Practice Questions

1. What is 2 + 2?
2. Explain the concept of recursion.

::: {.hidden}

## Answers

1. 4
2. Recursion is when a function calls itself...
   :::
```

The content inside `::: {.hidden}` will only appear when `WITH=hidden` is specified.

### Blockquotes as Callout Cards

Markdown blockquotes (`>`) render as styled callout cards with borders and shadows. Use them for
notes, tips, or "Think about it" prompts:

```markdown
> **Think about it:** Why might this approach be inefficient for large datasets?
```

### Math Support

Math is rendered using MathML, which is natively supported by modern browsers:

```markdown
Inline math: $E = mc^2$

Block math:
$$\sum_{i=1}^{n} i = \frac{n(n+1)}{2}$$
```

### Citations

Pandoc's citation processor is enabled. Set `bibliography:` in the markdown front matter and cite with
`[@key]`; the reference list is generated where an empty `::: {#refs}` div appears, or appended at the
end. `--citeproc` runs after `hidden-filter.lua` so that a work cited only inside a `::: {.hidden}`
block stays out of the reference list of a build that drops it, and before `slide-sections.lua` so the
generated list is grouped into a slide.

### Build Failures

Pandoc runs with `--fail-if-warnings`, so a warning stops the build instead of shipping a damaged
page. In practice this catches two things: a citation key with no matching bibliography entry, which
would otherwise render as `(**key?**)`, and an unclosed fenced div. A missing image is reported by
`embed-images.lua` on stderr and does not fail the build, because the broken figure is visible in the
page itself.

### Code Syntax Highlighting

Code blocks are highlighted using highlight.js with the GitHub theme:

````markdown
```sql
SELECT * FROM users WHERE active = true;
```
````

### Mermaid Diagrams

Mermaid code blocks (```` ```mermaid ````) are rendered in the browser by Mermaid.js. The HTML template
replaces each block with a `div.mermaid`, runs Mermaid, then dispatches `mermaid-ready` so that the
nav-tabs script runs only after diagrams are rendered (avoiding layout errors from moving nodes
into hidden tabs mid-render).

### Printing and PDFs

There are two ways to reach a PDF, and they produce the same document because both render through
the same print stylesheet:

- `make pdf` prints every generated HTML file to a PDF beside it (`Document.html` →
  `Document.pdf`), using headless Chromium in a container. It depends on `doc`, so it always prints
  the HTML from the current build rather than whatever was left over from the last one. Feature
  variants pair up: `make pdf with=hidden` produces `Document-hidden.pdf` from
  `Document-hidden.html`.
- Your browser's print function (Ctrl+P / Cmd+P) on any built HTML file.

Either way you get:

- Proper page margins (1 inch for documents; decks print letter landscape, one slide per page)
- Print-safe fonts and sizes
- Code blocks and tables won't break across pages
- Colored backgrounds preserved for headers and callouts
- Tabbed sections expanded, so nothing is hidden behind a tab nobody can click on paper

`make pdf` fails instead of writing a file when an asset does not load or the page's client-side
rendering never finishes. Bootstrap, highlight.js, Mermaid and the webfonts are inlined into the
HTML at generate time, so a typical handout never makes a network request; the refusal still
catches a page that has been edited to fetch something that is not there.

## Project Structure

Stencil generates files based on your `.config.yaml` template list. For document packages, the
bundled templates produce:

| File                 | Purpose                                           |
| -------------------- | ------------------------------------------------- |
| `Makefile`           | Build targets (doc, pdf, format-md, clean, etc.)  |
| `docker-compose.yml` | Container definitions for doc and PDF generation  |
| `html-template.html` | HTML template with Bootstrap 5 styling            |
| `hidden-filter.lua`  | Pandoc filter for conditional content             |
| `html-to-pdf.js`     | Headless-Chromium driver behind `make pdf`        |
| `Dockerfile.browser` | Chromium image shared by `pdf` and `check-access` |

Two of them are npm lockfiles, and they are generated output like everything else
here — `stencil clean` removes them and the managed `.gitignore` section covers
them. Do not edit them by hand; `stencil gen` overwrites them from stencil's own
committed copies.

| File                        | Purpose                                                     |
| --------------------------- | ----------------------------------------------------------- |
| `browser-package-lock.json` | What `Dockerfile.browser`'s `npm ci` installs, hash by hash |
| `format-package-lock.json`  | The same for the `format-md` service's prettier             |

`browser-package-lock.json` arrives with the pandoc/Chromium templates, for any
package that renders markdown — `Dockerfile.browser` copies it into the image, so
the two always travel together. `format-package-lock.json` arrives for *every*
package, with no condition: `make format-md` formats the markdown a package
contains whether or not it renders any, and a compose file can reach stencil's
format-md service through a composition template stencil cannot inspect from the
outside. It is 1.3 KB, and `stencil clean` removes it either way.

### The Manifest

Every package `stencil gen` writes also gets `.stencil-manifest.json` in its own
directory: `manifest_version`, the `stencil_version` that wrote it, the package's
id and `dir`, and `entries` — every file and build-artifact glob that package
generates, relative to the package directory. It is generated output like
everything else on this page — the managed `.gitignore` section covers it,
`stencil clean` removes it, last, after the rest of the package — and it is
never hand-edited; `stencil gen` overwrites it in full on every run.

`stencil clean` reads a package's manifest in preference to re-deriving the
removal list from `.config.yaml`; see [When the config is
wrong](#when-the-config-is-wrong) for what that buys.

**What this does not protect.** The manifest is rewritten on every `gen`, so it
protects `edit config → clean → gen` but not `edit config → gen → clean`:
regenerating replaces the manifest with the new, shorter list, and the orphans
from the old config are then named by nothing — not the new manifest, not the
config as it reads now. Clean a package before you regenerate it, not after,
whenever you have just trimmed its config. Unioning the old manifest's entries
into the new one was considered and rejected: a stale name that an author later
re-creates by hand would then be deleted by a clean that believes it just
generated it. The manifest's authority is deliberately narrow — what `gen`
produced *this run*, not the union of everything it has ever produced.

Two more cases fall out of the same design and are not bugs:

- **A package whose `dir` was renamed after `gen`** is orphaned in full, the
  same as a package deleted from the config outright. `clean` looks for the
  manifest under the *current* `dir`; finding none, it derives from the config
  as it reads today, which no longer mentions the old location, so nothing
  under it is removed.

- **A package-level `output_dir`** can put build artifacts outside the package
  directory. `clean` only unlinks a path that resolves under the package's own
  directory — the same containment rule that keeps a symlinked package
  directory from reaching outside the output tree — so those artifacts are
  never in scope. That is a deliberate limit of what `clean` will touch, not a
  gap in the manifest.

  This is the supported way to build somewhere else, and the escape is
  deliberate — unlike the *top-level* `output_dir`, which must stay under the
  config file's directory (see [Configuration](#configuration) below).

  The key **is** path-validated as of 0.39.0 (`stn-1a4`): no shell or Make
  metacharacter, no whitespace, no control character, no leading `~`, no
  absolute path, no `#` (it would comment out the generated Makefile's
  `OUT_HOST` assignment), and no glob metacharacter. The `..` escape is the
  one clause that stays off, because it is this key's whole purpose.

  Read what that escape means plainly, because the comfortable version is
  wrong: *stencil* writes nothing there and `clean` deletes nothing there,
  but **the package stencil generates does both**. The Makefile runs
  `mkdir -p $(OUT_HOST)` and `rm -f $(OUT_HOST)/<your documents>`, and the
  compose file bind-mounts that directory into a container whose processes
  run as root. So an `output_dir` six levels up is a real instruction to
  build and clean six levels up, not a contained one. That is the feature;
  it is not a safe place to put a value you did not write yourself.

- **Packages sharing one `dir` share one manifest, and one blast radius.**
  There is a single `.stencil-manifest.json` in that directory and `gen`
  rewrites it, so it names whichever package generated last. `clean` unions it
  with the config-derived entries of every other package configured with that
  directory, so nothing is left behind — but the consequence is that
  `stencil clean alpha` removes what `beta` generated there too, because a
  manifest naming `beta` cannot be removed without removing what it names.
  Give two packages the same `dir` only when cleaning one should clean both.
  If the config *also* does not parse, the member the manifest does not name
  cannot be derived from anywhere: it is reported by name and `clean` exits
  non-zero, having removed only what the manifest listed.

You can create custom templates for any project type. Templates are Jinja2 files (`.j2` suffix)
that have access to the package context variables.

## Configuration

Projects configure stencil via `.config.yaml`:

```yaml
templates_dir: ../_generator/templates # Optional: custom templates (searched first)
output_dir: . # Where to generate packages (must stay under this file's directory)

templates: # Which templates to render
  - src: Makefile.j2
  - src: docker-compose.yml.j2
  - src: html-template.html.j2
  - src: hidden-filter.lua.j2
  - src: custom-script.sh.j2 # Any custom templates
    dest: setup.sh # Optional: rename output file
    when: has_mysql # Optional: conditional rendering

packages:
  lessons:
    name: "Classroom Lessons"
    dir: lessons
    package_type: doc
    docs:
      - RDCIS.md
      - Introduction.md
```

Templates are searched in order: `templates_dir` (if specified), then bundled stencil templates.
This allows projects to override or extend the default templates.

**A `templates_dir` is executable, so treat it like source, not like data.** A Jinja2 template is
code — stencil renders it in an ordinary, non-sandboxed environment — and the search path puts your
directory *first*, so a file there named after any bundled or auto-injected template replaces it.
Two consequences worth being deliberate about:

- `stencil gen` and `stencil gen --dry-run` both run whatever is on that path. `--dry-run` writes
  nothing to the output tree and still renders every template, so it is not a safe way to inspect an
  untrusted config; the render's output also lands in the preview, and therefore in any CI log.
- `stencil clean`, `stencil install`, `stencil list`, `stencil version` and `stencil update` execute
  nothing from the config at all. Those are the ones that are safe to point at a config you have not
  read. `update` does install a newer stencil into the current environment when you accept.

None of this is a defect to be fixed — overriding a template *is* the extension mechanism, and a
template that could not run code could not generate anything. It is a reason to give a
`templates_dir` the same review a `.py` file in your repository gets, and to be as careful running
`stencil gen` over someone else's pull request as you would be running their test suite.

`output_dir` is resolved **relative to this file**, not to the working directory, and it must stay
under this file's directory. A value that escapes — `../build`, an absolute path, or a directory
that is itself a symlink pointing out — is refused with an error naming the key. That is a change
in behaviour: such a config generated at exit 0 before 0.39.0.

Two halves of that check reach different commands, which is worth knowing before you rely on it.
The **string** checks — not a string, `..`, absolute, `~`, whitespace, a metacharacter — run in the
config pre-flight, so every command applies them. The **containment** check, the only half that can
see an `output_dir` that is itself a *symlink* out of the tree, runs where the output base is
computed: `gen` and `clean` reach it, while `install` and `list` return above it. `install` never
writes through the output base, so nothing outside the tree is touched either way — the refusal is
deferred to the next `gen` or `clean`, not skipped.

If you were using the top-level key to build somewhere else, the **package-level** `output_dir` is
the supported way to do that — but read it as a different key rather than the same one from another
scope: it moves a package's *build products* relative to its package directory, while this one
decides where *scaffolding is generated*. If you were using it to keep generated scaffolding out of
the config directory, there is no equivalent key; move the config file. The package-level key is
path-validated as of 0.39.0 (`stn-1a4`) and keeps its `..` escape; see
[what that escape actually means](#the-manifest) above before pointing it at
anything you did not write yourself.

`output_dir` and every package's `dir` are additionally refused if they start with `!` or `#` or
contain a glob metacharacter. Those two values lead every line of the managed `.gitignore` section,
where a line is a **pattern** rather than a path: a leading `!` negates it and re-includes files
your own rules ignore, and a leading `#` comments it out. A `dir: "!solutions"` made `stencil install` un-ignore a handout's answer key.

A package's `dir` must also name a directory of its own — `.` and `""` are refused. They made the
package directory the config directory itself, which is the ground `clean` resolves every path it
removes against.

The same containment rule now covers a package's `dir`, so a symlinked package directory can no
longer take `gen`'s writes out of the output tree — **and, since 0.39.0, every path below it as
well** (`stn-h5q`). Before writing anything, `gen` checks each component of each destination under
the package directory and refuses a symlink at any of them, a hardlinked file at the last (which no
path check can see — the second name for the inode lives outside and `resolve()` reports the path
contained, because it is), and any node that is not the kind of file `gen` writes. A FIFO planted at
a destination used to hang `gen` forever. The check runs as one pass before the first write, so a
refused run touches nothing, and the writes themselves use `O_NOFOLLOW`.

What that makes symmetric is the **parent**: `gen` and `clean` now compute it with one function, so
anything `gen` writes, `clean` can remove. `clean` also now removes a symlink standing where a
generated file belongs even when it dangles or points at a directory — its type checks followed the
link, so those were the two cases it silently skipped while reporting success. The final component stays asymmetric on purpose — `gen`
refuses a link there because it would follow it, `clean` unlinks one without resolving it because
removing the link is the only way such a package is ever cleanable again. `gen` is therefore
slightly stricter than `clean`, never the reverse.

Since 0.39.0 the writes go through **descriptors rather than paths** (`stn-avv`). `gen` opens the
package directory once, walks each component of a destination with `os.open(..., O_DIRECTORY | O_NOFOLLOW, dir_fd=…)`, and writes with `dir_fd=`, so the object it checked and the object it wrote
are the same inode — a symlink swapped in at an intermediate directory *between* the check and the
write is refused rather than followed. The write also `fstat`s the descriptor it just opened and
refuses a non-regular file or a hardlink *there*, so all three of the refusals above hold against
the file actually opened instead of only against a snapshot taken earlier. That last part matters
more than it sounds: a FIFO with a reader already attached is not refused by `O_NONBLOCK`, and used
to hand whoever planted it the rendered template content — every `template_env` value the config
carries — while `gen` printed `Generated:` and exited 0.

**On Windows this is a documented no-op.** There is no `O_DIRECTORY`, no `O_NOFOLLOW` and no
`dir_fd` support, so `gen` keeps the path-based behaviour and the check-to-write window stays open
there. Stated rather than implied away.

Two limits remain on the **write** side, each pinned by a test so this paragraph cannot quietly go
stale:

- **The output base itself**, and its own ancestors, are resolved by ordinary path lookup. There is
  no descriptor further up to walk from — `output_dir` *is* the start — and the declared output root
  is your boundary, the same way the config directory already is.
- **The package directory's own name** is followed if it is a symlink, deliberately: a package `dir`
  that is a symlink resolving back inside the output base is permitted and has been since 0.38.0.
  For that one component, containment rests on the earlier resolve rather than on the open.
  Everything *below* the package directory is descriptor-walked.
  The **delete side** is now descriptor-based too (`stn-cfby`), with limits of its own. `clean` walks
  from a descriptor on the package directory and removes with `os.unlink(name, dir_fd=…)`, so the
  directory it checked is the directory it deleted from; the glob listing for an entry like
  `Guide*.html` goes through the same descriptor, so the names come from the directory the removal
  then happens in. Before this, swapping an entry's parent for a symlink between the containment
  check and the unlink deleted a file *outside* the output tree while printing a `Removed` line naming
  a path inside the package, and recorded no failure at all.

Three things about `clean` are worth knowing:

- **A symlinked intermediate directory pointing back *inside* the package is still followed**, and
  that is deliberate. `gen` refuses such a package; `clean` has always been able to remove it, and
  `gen`'s own refusal tells you to run `stencil clean`. Making `clean` refuse it too would leave the
  package neither generable nor cleanable, so the link is resolved, *required* to land under the
  package directory, and walked through. That one component is opened by path, so a swap between
  that check and the open is not caught — the narrow residual this choice accepts, against a
  capability it keeps.
- **A generated file replaced by a symlink is removed as the link**, never followed to its target.
  That is the same asymmetry as before: removing the link is the only way such a package becomes
  regenerable, and `gen` is the side that refuses a link there.
- **Three deletes are still path-based**: the manifest (always the last delete of a run), the
  empty-parent-directory sweep, and the `exists`/`is_file` type checks that decide what gets
  printed. `rmdir` only removes an empty directory, so the sweep's blast radius is an empty
  directory elsewhere. On **Windows** none of the delete side applies, exactly as none of the write
  side does.

A `.stencil-manifest.json` is **not** authenticated, and cannot be — every field stencil writes into
one is guessable. What holds instead is an authority rule (`stn-jez`): **a manifest may narrow what
the config authorises, never widen it.** When the config is readable, `clean` removes only entries
the config also derives for that package; anything else is named and *nothing* under that package is
removed. A manifest missing any field stencil's writer emits is refused outright rather than read
as "no opinion", which is how a planted one used to slip past the ownership check.

The one case that rule cannot cover is when **the set that directory's own packages authorise cannot
be derived** — because a package configured with it has a config entry that does not read. There the
manifest is the only thing that can name what the directory holds, so it is trusted; that is the
trade `clean` exists to make, and a forged manifest is then honoured. A documented limit, pinned by
a test named after it, not a defect with a fix pending.

Note how narrow that is, because an earlier draft of this paragraph was wrong about it in a way that
mattered. The trigger is **not** "the config does not parse", and it is not any problem anywhere in
the file: a fault in a package configured with some *other* directory leaves this one derivable, and
the rule applies in full. It has to be that way. The gate was briefly a whole-config boolean, and a
single quoted `show_download: "no"` on an unrelated package then switched the rule off for every
package — restoring the planted-manifest deletion at exit 0, underneath a warning saying `clean` was
fine. A security rule any unrelated typo disables is not a rule.

One consequence worth knowing before it surprises you: if you remove a template from the config and
then run `clean`, the manifest legitimately names a file the config no longer derives, and `clean`
now refuses that package rather than removing it. The message names the entry; restore the config
entry if you still want the file, or delete it by hand.

### Capabilities

Which files a package gets is decided by capabilities: directories that say when they apply, and
that write their output under `.stencil/` beside the package `Makefile`. The README's
[Capabilities](README.md#capabilities) section describes the rule (`when`), explicit blocks, and the
Compose command `make help` prints.

### Where the managed `.gitignore` goes

`stencil install` writes its section into a `.gitignore` **beside the config file**, not in the
directory you happened to run it from, and every line carries the top-level `output_dir` as well as
the package's `dir` (`stn-jl3`). Both changed in 0.39.0. Before, a config with `output_dir: out`
produced lines reading `demo/Makefile` for files at `out/demo/Makefile`, so the section ignored
nothing stencil writes; and `stencil --config sub/.config.yaml install` from a repository root
wrote its lines into the root's `.gitignore`, where none of them applied.

If you have a `.gitignore` holding a stencil section written by an older version from a different
working directory, `stencil install` now says so and you should delete that block — stencil no
longer maintains it. It is not removed for you, because it may be in a different repository.

One consequence of "beside the config file": the directory is the one holding the file `--config`
resolves to, so if `.config.yaml` is itself a symlink, the `.gitignore` lands beside the link's
*target*.

And `package_name` is now checked as what it is, a filename in the package directory: no separator,
no whitespace, no `..`, no shell or glob metacharacter. It is checked for every package type, where
before only `zip` and `doc` ever read it — so a `package_name` carrying a path, on a package type
that ignored it, is refused now where it was silently accepted before.

A handful of keys can also be set at this top level — `lang`, `brand`, `brand-alt`, and
`show_download` — to give every package in the config the same default without repeating it. Each
resolves package first, then config-wide, then a built-in default; see
[Package Configuration](#package-configuration) below for what each key does at the package level,
and [AUTHORING.md](AUTHORING.md) for how a document's own front matter overrides whatever is
configured here. `.config.yaml` is read as YAML 1.1, so `show_download: false` (unquoted) is already
a real boolean there — a *quoted* `"false"` is a string, and stencil refuses it with an error naming
the key rather than silently coercing it. That refusal stops the run: see
[When the config is wrong](#when-the-config-is-wrong).

### When the config is wrong

A config mistake stops the command. It does not skip the package it appears in.

That is worth stating because it used to be the other way round: a package with a bad value was
quietly dropped from the managed `.gitignore` section, from what `clean` removed, and from a
`stencil gen --all` that still exited 0. The section then went stale and nothing said so.

Three things follow, all deliberate:

- **Every problem is reported at once, not just the first.** Fixing a config one error per run,
  when the errors were all visible on the first pass, is a bad trade for an author with a dozen
  packages.
- **A mistake anywhere fails every command, including package-scoped ones.** `stencil gen hs1`
  refuses while `hs9` is broken. `stencil` already worked this way for `template_env` and `when:`
  mistakes, which have always been checked across the whole config; this extends the same rule to
  the rest of it rather than having two kinds of config error with two behaviours. The read-only
  commands are the exception: `list` and `show` print what is there without validating it, which
  is what makes `show` useful for inspecting a config `gen` refuses.
- **`clean` reads each package's own manifest before it reads the config, so it is no longer
  simply "the awkward one."** It works on a config that no longer parses, for every package that
  has a manifest — see [The Manifest](#the-manifest). The rule: exit **0** when every package in
  scope was cleaned, with the config problem printed as a warning; **non-zero**, naming the
  packages, when any package in scope had neither a manifest nor a readable config. A package
  generated before the manifest existed has none, and falls back to deriving from the config for
  that package — the old behaviour exactly.

The one check that is **not** applied everywhere is whether a `brand` logo's file exists. Only
`gen` looks, because only `gen` copies it: the `.gitignore` entry and the clean list are both
derived from the brand *string*, so a missing file cannot make either of them wrong, and checking
for it would take `clean` away for no benefit. A missing `brand-alt`, which needs no filesystem at
all, is reported by every command.

### Documents vs. Slide Decks

A package renders markdown two ways, and a file belongs to exactly one of them:

| Key      | Pandoc template       | Output                                              |
| -------- | --------------------- | --------------------------------------------------- |
| `docs`   | `html-template.html`  | One flowing document                                |
| `slides` | `slide-template.html` | A slide deck: one slide per `##`, plus present mode |

```yaml
packages:
  lessons:
    name: "Classroom Lessons"
    dir: lessons
    package_type: doc
    docs: [Introduction.md]
    slides: [kanban-deck.md]
```

`make doc` builds everything the package declares; `make slide` builds only the decks.
`D=notes/intro.md` or `D=notes/intro` builds that one file instead: `doc` and `pdf` both
honor it, a document selection does not rebuild the decks, and `check-pdf` checks the PDF
that selection produced. `format-md` and `check-access` still cover the whole package.
`D` may contain letters, digits, and `-` `_` `.` `/`. A name that is not one of the
package's markdown files is an error.

Stencil injects the pandoc template and Lua filters each kind needs, so the `templates:` list never
has to mention them.

Both kinds parse as the same dialect -- pandoc's `markdown`, inferred from the `.md` extension, with
its full default extension set; no `--from` is passed. Only the template and filter set differ.
Writing the markdown itself -- the dialect and its extensions, which constructs work in which kind,
slide breaks, layout fences, presenter-only content, present mode and printing -- is covered in the
[Authoring Guide](AUTHORING.md).

### Package Configuration

| Field                     | Required | Description                                                                                                                                                                             |
| ------------------------- | -------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `name`                    | No       | Display name (defaults to package ID)                                                                                                                                                   |
| `lang`                    | No       | Language for this package's pages, overriding the config-wide `lang` (default `en`)                                                                                                     |
| `brand`                   | No       | Brand for this package's documents, overriding the config-wide `brand`: a name, or a `file://` path to a logo resolved relative to this config file                                     |
| `brand-alt`               | No       | Alt text for a `brand` logo. Required when `brand` is an image; `gen`, `install` and `clean` all fail without it. Whether the logo *file* exists is checked by `gen` only               |
| `show_download`           | No       | Whether pages in this package carry the download button, overriding the config-wide `show_download` (default `true`); a document's own front matter overrides this, in either direction |
| `dir`                     | No       | Output subdirectory (defaults to package ID)                                                                                                                                            |
| `package_type`            | Yes      | `doc` for HTML documents, `zip` for submissions                                                                                                                                         |
| `docs`                    | No       | List of markdown files to convert to HTML docs                                                                                                                                          |
| `slides`                  | No       | List of markdown files to convert to slide decks                                                                                                                                        |
| `package_name`            | zip only | Submission filename (a `doc` using `package_sources` needs one too, ending in `.pdf`)                                                                                                   |
| `package_sources`         | No       | What `pkg` puts into `package_name` (zip default: `[htdocs]`); a glob expands sorted, a directory means every file under it, recursively, anything else is used as written              |
| `package_include_stencil` | No       | `true` puts `.stencil/` and `.stencil-manifest.json` into a zip of `.`, which otherwise leaves both out. Only for `package_type: zip` with `package_sources: [.]`                       |
| `services`                | No       | Docker services: `web`, `mysql`                                                                                                                                                         |
| `stack`                   | No       | The web stack to generate: `php`, `static`, `node`, `python`, `custom`, a folder, or a pinned git reference                                                                             |
| `stack_settings`          | No       | Values for the settings the stack declares                                                                                                                                              |
| `qed`                     | No       | Writes a QED services folder: `parts`, `tests`, `grader`, `id`, `source`                                                                                                                |
| `deps_script`             | No       | Install scripts keyed by OS                                                                                                                                                             |

All package fields are available as template context variables. Custom fields can be added and
accessed in your templates.

## Stacks and the QED bundle

`services: [web]` says a package has a web service; `stack:` says which one. Without `stack:`
stencil writes no web or database files of its own, so a project that generates those from its
own capabilities is unaffected.

```yaml
packages:
  hw1:
    package_type: zip
    package_name: hw1.zip
    services: [web, mysql]
    stack: node
    qed:
      parts: [p1, p2]
```

- A stack is a folder with a `stack.yaml`: built in, local (`./stacks/mine`) or a git
  repository pinned to a tag or a full commit. `extends:` inherits one stack into another.
  [docs/stacks.md](docs/stacks.md) is the reference for the format.
- `mysql` is optional beside any stack. A package with only `services: [mysql]` still names a
  `stack:`.
- `qed:` writes `qed/`, the services folder QED runs. [docs/qed-bundle.md](docs/qed-bundle.md)
  covers its keys, test suites and upload steps.
- The stack is the web service, so a `capabilities_dir` capability called `web` cannot be
  combined with `stack:`. A project capability with the id `mysql` or `qed-bundle` replaces
  the built-in one.
- A stack fetched from git records its resolved commit in `.stencil/stack.json`.

A stack also adds Makefile targets: `up`, `down`, `ps`, `lint` and one target per linter. The
`php` stack adds `fix` and `prune` as well.

## Makefile Targets

These are the targets stencil writes into a generated package's `Makefile`. `doc`, `slide`, `pdf`,
`check-access` and `check-pdf` exist only for a package with `docs:`, `slides:` or
`package_sources`, and `slide` only when there are `slides:`. The generator itself is
`stencil gen <package>`; the generated `Makefile` carries no target for it. A consuming
repository may wrap `stencil gen` in a target of its own, and that wrapper is the repository's
convention rather than stencil's.

| Target         | Description                                                                                                       |
| -------------- | ----------------------------------------------------------------------------------------------------------------- |
| `help`         | Show available targets                                                                                            |
| `doc`          | Generate all HTML (add `WITH=hidden` for extras; `D=file.md` builds one file)                                     |
| `slide`        | Generate HTML slide decks only (`D=file.md` builds one deck)                                                      |
| `pdf`          | Print the generated HTML to PDF/UA-1 files (`D=file.md` prints one file)                                          |
| `check-access` | Check the generated HTML against WCAG 2.1 AA (pa11y); `D=` checks the file it names                               |
| `check-pdf`    | Check the generated PDFs for PDF/UA-1 conformance (veraPDF); `D=` checks the file it names                        |
| `format-md`    | Format markdown files with prettier                                                                               |
| `pkg`          | `zip` packages: the submission archive; `doc` packages with `package_sources`: the combined PDF. Absent otherwise |
| `clean`        | Remove generated files                                                                                            |
| `clean-pkg`    | Remove package-specific generated files                                                                           |

### What `make` actually reads, and what `gen` refuses beside it

GNU make prefers `GNUmakefile`, then `makefile`, then `Makefile`. A file named `GNUmakefile` sitting
beside the generated `Makefile` therefore **replaces it entirely**, and its recipes run as you, on
your machine, with no container involved. Nothing inside the generated `Makefile`'s contents can
prevent that — make has already chosen a different file to read.

So since 0.39.0 `gen` refuses to write a package whose directory already holds a make-file name of
higher precedence that stencil did not itself generate (`stn-bux`), naming the file and saying what
`make` would run instead. The check reads the directory listing and compares names exactly, which is
what make itself does: a lowercase `gnumakefile` does not shadow anything, even as the only file in
the directory, however `test -f GNUmakefile` answers on a case-insensitive filesystem.

Declaring `dest: GNUmakefile` yourself is fine — stencil only refuses a name it is *not* writing.

**This is a behaviour change, not only a hardening.** `gen` used to be self-healing: re-running it
overwrote a tampered `Makefile`, compose file, lockfile or Lua filter. While a shadowing file is
present it refuses instead, so nothing in that package is refreshed until you remove or rename the
file — and `clean` will not remove it for you, because it is in no manifest and no config-derived
list. The refusal says so rather than only telling you to delete something.

What this does **not** cover, stated plainly: a file planted *after* `gen` has run, and `MAKEFILES`
in the environment, which makes `make` read a file of its own before anything in the directory. Both
are outside what a generator can see at generation time.

### Compose File Pinning

Every target above that drives compose does so through two Make variables: `DC ?= docker compose` names the implementation (override to `DC="podman compose"`, unchanged from before),
and `COMPOSE_FILES ?= docker-compose.yml` names the file(s) that implementation is pinned to.
Because of the pin, a `docker-compose.override.yml` sitting in the package directory next to the
markdown — or a `.env` setting `COMPOSE_FILE` — is **ignored**, not auto-discovered and merged
the way plain `docker compose` would. To merge one back in, name it explicitly:

```
make doc COMPOSE_FILES="docker-compose.yml docker-compose.override.yml"
```

- **`DC` names an implementation, and nothing else.** A flag inside it is refused —
  `DC="docker compose -f other.yml"` fails with *DC names a compose implementation only* —
  and so is an **empty** one: `DC= make doc` fails with *DC must name a compose
  implementation*. `?=` only asks whether `DC` is *defined*, so an empty value used to sail
  through and produce a build that exited 0 having written nothing, while running whatever
  `image` it found on your `PATH` (`stn-mbq`).
  This is not pedantry: `DC` is placed *before* the pin, so a compose file smuggled in there
  would be **merged** with `docker-compose.yml` rather than replaced by it, which is the exact
  behaviour the pin exists to stop. Compose files go in `COMPOSE_FILES`. All four spellings
  `stencil` itself probes for — `docker compose`, `podman compose`, `docker-compose`,
  `podman-compose` — are unaffected, whether exported or passed on the command line.

- **The pull guard's runtime follows `DC`, and is not a knob of its own.** Before each
  compose call the Makefile probes whether the pinned image is already present, so a build
  that needs no pull does none. That probe needs the *runtime* CLI rather than the compose one
  — there is no `compose image inspect` — so it derives one from `DC`: `docker compose` and
  `docker-compose` both probe with `docker`, both podman spellings with `podman`. It is
  written `override STENCIL_CONTAINER = ...`, which means an exported or command-line
  `CONTAINER` or `STENCIL_CONTAINER` is **ignored**. That is deliberate: the probe's result is
  run as a command, so a value exported once for something unrelated would otherwise change
  what every generated package executes (`stn-3y8`). The trade is that `make doc CONTAINER=podman` no longer does anything, and make issues no warning for an unused
  command-line variable, so there is no signal — set `DC` instead, and the probe follows it.

  If your `DC` is not a bare implementation name, the derivation reads its first word and gets
  this wrong: `sudo docker compose` probes with `sudo`, `env FOO=1 docker compose` with `env`,
  `/opt/my-tools/docker compose` with `/opt/my` (the `-` split reaches into the path too). The
  probe then always fails, which costs a pull on every build rather than breaking it — except
  for `sudo` on a host with no cached credential and a tty, where `sudo` opens `/dev/tty` for a
  password prompt that the probe's `>/dev/null 2>&1` does **not** suppress, so the build stalls
  on a prompt instead. `podman-remote compose` is quieter and worse: it probes the *local*
  image store while compose pulls to the remote.

  On any of those hosts, name the runtime in your own composition, after the include:

  ```make
  override STENCIL_CONTAINER = nerdctl
  ```

  The `override` is required — a plain assignment there loses to the Makefile's own.

- **What none of these checks close, said plainly.** They are honest-mistake protection, not a
  boundary against a hostile environment — anyone who can set `DC` or `MAKEFLAGS` can already
  run commands. Two routes get a value past them and are accepted rather than guarded
  (`stn-2je`): `MAKEFLAGS=--eval` on GNU Make 4.0+, which injects makefile text from the
  environment alone, and a target- or pattern-specific assignment in a makefile that includes
  stencil's partials. Two defences against the first were built and measured; both were
  defeated by a one-clause change to the same string and each refused something legitimate, so
  neither shipped. `MAKEFILES` — an environment variable naming makefile text to read first —
  *is* closed, by the point-of-use half of the checks above. The reasoning and the measurements
  are in `Makefile-base.j2`'s own comment.

- **`BUILD_DATE` may contain only digits, `-`, `T` and `:`.** It is how the build host's day
  reaches a document carrying `show_date:` — `make doc BUILD_DATE=2026-09-01` — and the
  accepted characters are exactly those of the date shapes the frontmatter filter honours,
  `yyyy-mm-dd` and `yyyy-mm-ddThh:mm`. It is a *character* class and not a date check:
  `2026-13-45` passes here and is refused later, by the filter, with a message about months.

  The check runs on the targets that actually stamp a date — `doc` and `slide`, and `pdf` and
  `check-pdf`, which reach them as prerequisites — and nowhere else. `pkg` is deliberately not
  among them: it never reaches `doc`, so it reads `WITH` but no date, and it is checked for
  `WITH` alone. So an unrelated `BUILD_DATE` in your environment (the OCI
  `org.opencontainers.image.created` convention uses that name, and its `Z` is out of class)
  leaves `make help`, `make clean` and `make format-md` working. On a stamping target it is a
  hard error naming the variable; `make doc BUILD_DATE=` builds with the container's own date
  instead.

  **This costs you a vendored template, and that is the real price of the change.** `Makefile.j2`
  is four `{% include %}`s with no extension point, and `stencil gen` overwrites the generated
  `Makefile`, so "your own composition" means overriding `Makefile.j2` through `templates_dir`.
  If you have not done that, there is now **no** way to set the probe's runtime — `make doc STENCIL_CONTAINER=docker` is ignored by design. The old `CONTAINER ?=` was a working
  one-liner for exactly the `sudo docker compose` case above, and it is gone; that is the
  deliberate trade for a probe that cannot be repointed by a stray export. Do not reach for a
  `GNUmakefile` beside the generated `Makefile` as a cheaper workaround: that it silently
  replaces the generated `Makefile` at all is itself a filed defect (`stn-bux`), not a
  supported extension point.

- **Bare paths, not flags.** `COMPOSE_FILES` is a space-separated list of compose files, not a
  string of compose arguments — the Makefile adds each file's `-f` itself. Writing
  `COMPOSE_FILES="-f docker-compose.yml"` fails, and loudly: `-f` is a word like any other, so
  it gets a `-f` of its own and compose is handed `-f -f -f docker-compose.yml`, which ends in
  `open .../-f: no such file or directory`.

- **Order matters, and `docker-compose.yml` stays first.** With more than one `-f`, compose
  takes the *first* file's directory as the project directory — the value that becomes both the
  compose project name and the base every relative volume source in the file resolves against.
  Naming an override first would change both of those for a package whose own files never moved.

- **If you rename the compose template's `dest:`, rename `COMPOSE_FILES` to match.** A `.config.yaml`
  can render `docker-compose.yml.j2` under another name (see `dest:` under
  [Configuration](#configuration)) — say, `compose.yaml`, which works today purely because
  plain compose auto-discovers it. Under the pin it does not: compose looks for the literal
  name(s) in `COMPOSE_FILES` and refuses with `open .../docker-compose.yml: no such file or directory` if the rendered file isn't among them. That is the fix working as intended — a
  silently-broken build becomes a loud one. (`no configuration file provided` is the
  *auto-discovery* failure, printed only when compose is given no `-f` at all and finds
  nothing to fall back on; a pinned-but-missing file fails the other way. Measured on Docker
  Compose v5.3.1.)

- **No spaces in a `COMPOSE_FILES` entry on Windows.** The generated Makefile's Windows pull
  guard embeds the compose invocation inside a `powershell -Command "..."` string; a path
  containing a space is not quoted for that context and breaks it.

- **This is a pin, not a new configuration surface.** The reviewable, version-controlled way to
  customize what compose builds is still the template search path — overriding
  `docker-compose.yml.j2` (or `Makefile.j2`) in your own `templates_dir`, which stencil searches
  before its bundled templates. See [Extending Stencil](#extending-stencil) below.

## Extending Stencil

### Custom Templates

Create any `.j2` file and add it to your `.config.yaml` templates list. Templates have access to
all package configuration fields plus derived variables like `has_web`, `has_mysql`, `has_docs`.

#### `html-to-pdf.js.j2` and `Dockerfile.browser.j2` now travel together

Overriding `html-to-pdf.js.j2` still works, and still takes effect: the pdf service's image is
built from your package directory, so the copy `stencil gen` renders there is the one that gets
built in. What changed is that the script is **run from inside the image** rather than from the
mounted package directory — Node decides whether a `.js` file is CommonJS or an ES module from the
nearest `package.json` to the file, and from the mount that was yours.

Two consequences worth knowing before you override either file:

- If you also override `Dockerfile.browser.j2`, keep its `COPY html-to-pdf.js` line. Without it the
  pdf service starts with `Cannot find module`, and the script's own diagnostic — the one that
  explains a missing tools directory — cannot run, because the script is not there to run it.
- Keep its lockfile guard too — the `RUN … sha256sum -c …` between the `COPY` of
  `browser-package-lock.json` and the `npm ci` that installs from it. It refuses to build when that
  lockfile is not the one `stencil gen` wrote, which is what stops a changed `resolved` URL deciding
  which bytes become the puppeteer, pa11y and pdf-lib your build then runs as root. An override that drops it
  builds perfectly well and is simply no longer checked — nothing fails, which is the problem.
  `StrictUndefined` cannot warn you here: it catches a template that reads a key stencil stopped
  providing, not one that stopped reading a key stencil still provides. If you keep the guard, keep
  `{{ browser_lockfile_digest }}` with it; that value is derived from the vendored lockfile on every
  `stencil gen`, so it follows a re-vendor on its own.
- **Overriding either lockfile template is the one move that does not work on its own.**
  `browser-package-lock.json.j2` and `format-package-lock.json.j2` both resolve through
  the same search path, so you can replace either one — but the digest that checks it comes from
  stencil's *vendored* copy, not your rendered one, so the build refuses a package that is exactly
  what you asked for. Worse, the refusal tells you to run `stencil gen`, which regenerates your
  override and refuses again. The two guards live in different templates, so overriding the wrong
  one leaves the trap standing: `browser-package-lock.json.j2`'s guard is the `RUN … sha256sum -c …`
  in `Dockerfile.browser.j2` (`{{ browser_lockfile_digest }}`); `format-package-lock.json.j2`'s is
  inlined in the compose template, `docker-compose-html.yml.j2` (`{{ format_lockfile_digest }}`). If
  you override a lockfile, override its own guard template in the same breath and put your own
  digest in it — or drop the lockfile override and pin what you need through `pipeline.py` instead.
  Both refusal messages say so too, so nobody has to find this page first.
- `docker compose run --rm pdf …` on its own now runs whichever script was baked the last time the
  image was built. `make pdf` runs `docker compose build pdf` first and is unaffected; if you
  invoke the service by hand while editing the script, build first. The `check-access` service does
  not have this property — its script is inlined into `docker-compose.yml`, so an edit there takes
  effect immediately.

### Custom Document Features

To add a new conditional feature (e.g., `draft`):

1. Create a Lua filter `draft-filter.lua.j2` in your templates directory
1. Add it to the pandoc entrypoint in `docker-compose.yml.j2`
1. Add template to your `.config.yaml`
1. Use `::: {.draft}` in markdown

The `WITH=` variable automatically passes `--metadata include-<feature>=true` to pandoc for any
feature name.

**A feature name may contain letters, digits, `-` and `_`, and the list is separated by commas.**
Anything else — a space, a slash, a shell metacharacter — is refused by name before the build
starts. The value reaches a `pandoc` command line *and* an output filename, and before this it
reached both unquoted, so `WITH='a;rm -rf /;b'` ran what it said (`stn-cb8`). The lowercase
`with=` spelling is checked the same way.

### Custom context keys

A package's `template_env` puts arbitrary keys into the context, and `when:` conditions test
them:

```yaml
packages:
  graded:
    template_env:
      has_playwright: true
```

`template_env` is package level only; a config-level `template_env` is not read. A key set by at
least one package needs no declaration; the packages that do not set it see it as undefined, so
`{% if key %}` is false and `{{ key | default('x') }}` still gives `x`. A capability's own
`activates` key is not a `template_env` key: write it on the package.

Stencil refuses a key that cannot do anything, in either direction:

- a `when:` naming a key that is neither derived nor set by any package, which would skip the
  template it guards for every package;
- a `template_env` key whose name appears in no `when:` and nowhere in any template.
  Appearing is all that is asked, because a key does not have to reach a template as a
  variable — `(template_env | default({})).get('docroot_subdir')` is a dict lookup — so the
  only sound complaint is that the name occurs nowhere at all, which is what a typo looks
  like.

Both used to be silent. An undefined name rendered as the empty string, so a mistyped
`has_vscde` produced no output and no error.

### Template Includes

Templates can include other templates using Jinja2's `{% include %}`. Stencil searches your
`templates_dir` first, then falls back to bundled templates, allowing selective overrides.

Overriding a *composition* template — `Makefile.j2`, `docker-compose.yml.j2` — while including
stencil's partials is the intended way to extend a build. Be aware that those partials read
context keys, and that set is an interface: `tests/test_template_contract.py` records it, and
stencil's own suite fails if it changes. Since an undefined name is now an error rather than
the empty string, a composition that has fallen out of step fails your `stencil gen` instead
of quietly emitting a Makefile with a recipe missing.

## Hidden text (`ai_prompt`)

A document's `ai_prompt` front matter is hidden in the built page; [AUTHORING.md](AUTHORING.md#ai_prompt) says what the author sees. These settings belong to whoever runs the build.

### Reproducible builds

Each build chooses the place and the styling at random. To get the same output again, set `STENCIL_PROMPT_SEED` in the environment of the build:

```bash
STENCIL_PROMPT_SEED="$(cat ~/.config/my-course/seed)" make doc
```

Keep the value private, outside the repository and outside anything students receive. The same seed with the same source gives the same page.

### Your own placement or hiding

Copy `_hidden-text-hook.lua.j2` into one of your `templates_dir` directories, assign any of the following, and run `stencil gen`. Keep that directory private if the choices should stay private.

| Assign        | Signature                       | Effect                                                                          |
| ------------- | ------------------------------- | ------------------------------------------------------------------------------- |
| `hook.layers` | `{ tags = false, pdf = false }` | Turns a layer off for every document.                                           |
| `hook.place`  | `(blocks, first, last, rand)`   | Returns the index to insert after, between `first` and `last`, or nil.          |
| `hook.hide`   | `(rand)`                        | Returns CSS declarations, as a string or a list, in place of the built-in ones. |
| `hook.render` | `(body, rand)`                  | Returns the whole HTML for one copy, replacing the built-in markup.             |

Stencil still adds the declarations that keep the block out of sight, after yours. `rand(n)` returns a number from 1 to `n` and follows the seed. `blocks` is the list being placed into: the document's top-level blocks, or a Div's contents when tab headings sit inside one. `body` is already escaped. With `hook.render`, the PDF layer is yours to handle as well: stencil only carries its own markup into the PDF. Do not use `display:none` or `visibility:hidden`, which drop the text from a copy.

## Accessibility

HTML output is natively accessible:

- Semantic HTML structure
- Proper heading hierarchy
- MathML for screen reader-compatible math
- High contrast print styles
- No PDF/UA compliance headaches
