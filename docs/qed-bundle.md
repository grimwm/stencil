# The QED bundle

A package with a `stack:` and a `qed:` key gets a `qed/` folder: everything QED needs to run and grade a
submission for that assignment. It holds its own compose file, because QED accepts a smaller
compose dialect than a development machine does, and a grading run has no network.

```yaml
packages:
  hw1:
    package_type: zip
    package_name: hw1.zip
    services: [web]
    stack: static
    qed:
      parts: [p1, p2]
```

```text
hw1/qed/
  compose.yml              # services, lint checks, parts
  grader-instructions.txt  # build instructions for the grader image
  README.md                # upload steps for this bundle
  tests/P1.sh  tests/P2.sh # one test suite per part
  seed/init.sql            # only with mysql
  ...                      # the stack's Dockerfiles and lint scripts
```

![From authoring an assignment to a graded submission](diagrams/sequence.svg)

## `qed:` settings

| Key      | Default                | Meaning                                                           |
| -------- | ---------------------- | ----------------------------------------------------------------- |
| `parts`  | required               | The parts, in order. Part _n_ becomes suite `P<n>`.               |
| `tests`  | `default`              | `default` smoke suites, `none`, or a folder of your own suites.   |
| `grader` | `shell`                | `shell`, `playwright`, or `sql` (for a project's own SQL grader). |
| `id`     | the package id         | The name shown in the bundle's README and instructions.           |
| `source` | the package's settings | What the bundle's README names as the thing to edit.              |

A part name may use letters, digits, `-` and `_`.

## How it maps to setting up a problem in QED

| In QED                         | From the bundle                                                 |
| ------------------------------ | --------------------------------------------------------------- |
| The artifact's services files  | every file in `qed/`, keeping the folder structure              |
| Container build instructions   | `grader-instructions.txt`, on the image its `# Image:` line has |
| One test script (suite) each   | `tests/P1`, `P2`, ... in order, keeping the names               |
| Test type                      | `shell`, or `playwright` when `grader: playwright`              |
| Suite weights                  | equal                                                           |
| Lint checks                    | `x-qed.check` on the lint services, counted once per part       |
| Which folder each suite grades | `x-qed.parts` in `compose.yml`                                  |

Importing the folder as a bundle does these steps for you. Create no test groups: while any
exist, they decide the score instead of the suites.

Students submit a zip that holds `htdocs/`, which is what `make pkg` builds. QED mounts it
into the web and lint services.

## Test suites

### The default suites

Each default `P<n>.sh` requests `<base-url>/<part>/` and passes if the page loads. It proves
the bundle runs; replace it before grading real work. The base URL depends on the stack:

| Stack    | Base URL            |
| -------- | ------------------- |
| `php`    | `http://nginx`      |
| `static` | `http://web`        |
| `node`   | `http://web:3000`   |
| `python` | `http://web:8000`   |
| `custom` | `http://web:<port>` |

### Your own suites

Point `tests` at a folder, relative to the config file, holding exactly one file per part:
`P1.sh`, `P2.sh` (or `P1.spec.ts` with `grader: playwright`, which needs your own folder
because the default suites are shell scripts).

```yaml
    qed:
      parts: [p1, p2]
      tests: hw1-tests
```

```sh
#!/bin/sh
# hw1-tests/P1.sh
. /qed/test.inc.sh

if curl -fsS http://web/p1/ | grep -q "<h1>"; then
  qed_pass "P1 has a heading"
else
  qed_fail "P1 has a heading" "no <h1> on the page"
fi
qed_done
```

Students can see what a bundle you hand out contains, so keep the folder of instructor suites
and any answers out of the package you distribute.

## Databases

With `services: [web, mysql]`, `seed/init.sql` creates and loads each database named by
`sql_import`:

```yaml
    sql_import:
      - target: import-shop
        database: shop
        file: db/shop.sql # relative to the package folder
```

The dump must exist when you run `stencil gen`. A package with a database and no web service
has nothing for the default suites to browse, so set `tests` to a folder or `none`.

## Adding to the bundle

Files with these names in a `templates_dir` extend or replace parts of the bundle:

| File                             | Effect                         |
| -------------------------------- | ------------------------------ |
| `qed-compose-services.yml.j2`    | more services in `compose.yml` |
| `qed-compose-xqed.yml.j2`        | more `x-qed` settings          |
| `qed-readme-rows.md.j2`          | more rows in the README table  |
| `qed-readme-suites.md.j2`        | replaces the README's step 4   |
| `qed-grader-instructions.txt.j2` | replaces the build steps       |
| `qed-seed.sql.j2`                | replaces the database seed     |

A project capability with the id `qed-bundle` replaces the built-in bundle altogether.

A zip of `.` leaves `qed/` out, so suites and seed data do not go out with the student files.
