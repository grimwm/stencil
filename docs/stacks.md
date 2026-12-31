# Stacks

A **stack** is the web service a package runs: its Dockerfile, its linter, its compose
services and its pieces of the [QED bundle](qed-bundle.md). Stacks are plugins. A stack is a
folder with a `stack.yaml` and the files that manifest names, and the built-in stacks are
written in exactly that format, so each one is also an example to copy. They live in
[`stencil/stacks/`](../stencil/stacks).

A package picks a stack with `stack:`:

```yaml
packages:
  hw1:
    package_type: zip
    package_name: hw1.zip
    services: [web] # add mysql for a database
    stack: python
```

> [!WARNING]
> **A stack is code.** Its Dockerfiles run when an image is built, and its compose services
> can mount folders from your machine. Read a stack before you use it, and pin only stacks
> from people you trust.

![How stencil, stacks, packages and the QED bundle fit together](diagrams/architecture.svg)

## The built-in stacks

| Stack    | Student code in `htdocs/`       | Served by                  | Linter                  | Extends  |
| -------- | ------------------------------- | -------------------------- | ----------------------- | -------- |
| `php`    | `.php` and `.html` pages        | php-fpm behind nginx       | phpcs (PSR-12), HTML    |          |
| `static` | `.html`, `.css`, scripts        | nginx                      | html-validate           |          |
| `node`   | `server.js`, listening on 3000  | Node                       | ESLint                  | `static` |
| `python` | `app.py` exposing a WSGI `app`  | gunicorn (Flask installed) | ruff                    | `static` |
| `custom` | whatever your Dockerfile serves | your image                 | the command you provide | `static` |

`services: [web, mysql]` adds a MySQL database to any of them. The `php` stack also adds
phpMyAdmin. A package with only `services: [mysql]` still names a `stack:`, which decides
whether phpMyAdmin comes with the database.

![Compose services, ports and mounts for each stack](diagrams/wiring.svg)

## Choosing where a stack comes from

| You write                               | stencil loads                                           |
| --------------------------------------- | ------------------------------------------------------- |
| `stack: node`                           | the built-in stack of that name                         |
| `stack: ./stacks/mine`                  | a folder, relative to the config file                   |
| `stack: github.com/owner/repo@v1.2`     | a git repository over HTTPS, at tag `v1.2`              |
| `stack: github.com/owner/repo//java@v1` | the `java` folder inside that repository                |
| `stack: https://host/repo.git@<commit>` | the full 40-character commit                            |
| `stack: git@host:owner/repo.git@v1.2`   | the same over SSH (`ssh://` and `file://` work as well) |

A folder reference starts with `./`, `../`, `/` or `~`.

### Git stacks are pinned

A git reference must end in `@<tag>` or `@<full commit>`. A reference with no pin, a branch
name or a shortened commit is refused, because what it names can change under you.

- Fetched stacks are cached in `~/.cache/stencil/stacks` (or `$XDG_CACHE_HOME/stencil/stacks`,
  or `$STENCIL_CACHE_DIR/stacks`). Later runs use the cache and need no network.
- The first commit a tag resolves to is remembered. A tag moved afterwards does not change
  what your machine builds; delete the cache to fetch it again.
- The resolved commit is written to `.stencil/stack.json` in the package and, when the
  package has a QED bundle, into a comment at the top of `qed/compose.yml`.
- A fetched stack may not contain symbolic links, and its templates render in a Jinja
  sandbox that sees the stack's own files and your `qed-*` hook templates, not the rest of
  `templates_dir`. Neither makes an untrusted stack safe to build.

## Extending a stack

`extends:` inherits another stack. Files and manifest entries in your stack replace the
inherited ones of the same name, so you write only what changes.

To give the Python stack one more library, this is the whole stack:

```text
stacks/python-requests/
  stack.yaml
  Dockerfile
```

```yaml
# stacks/python-requests/stack.yaml
id: python-requests
description: Python with requests installed
extends: python
```

```dockerfile
FROM docker.io/library/python:3.14-slim
RUN pip install --no-cache-dir gunicorn==27.0.1 flask==3.1.3 requests==2.32.5
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["gunicorn", "--bind", "0.0.0.0:8000", "--reload", "app:app"]
```

The inherited manifest names `Dockerfile`, and your folder is searched first, so your file is
the one both the development stack and the QED bundle build. Point the package at it with
`stack: ./stacks/python-requests`.

`extends:` takes any reference from the table above, so a course can extend a stack published
by someone else and pinned to a tag. A folder reference inside a fetched stack stays inside
that stack's repository.

## Writing a stack

```text
mystack/
  stack.yaml
  Dockerfile                 # the web service's image
  web.mk.j2                  # Makefile targets
  web.compose.yml.j2         # development compose services
  qed/services.yml.j2        # compose services inside the QED bundle
  qed/readme-rows.md.j2      # rows for the bundle's README table
```

Starting from `extends: static` gives you the Makefile fragment and the `up`, `down`, `ps` and
`lint` targets for free.

### `stack.yaml`

| Key           | Meaning                                                                            |
| ------------- | ---------------------------------------------------------------------------------- |
| `id`          | The stack's name. The folder name is used if it is left out.                       |
| `description` | One line for people.                                                               |
| `extends`     | One stack reference to inherit.                                                    |
| `templates`   | Files to render: `{src, dest, when}`. `dest` is relative to the package.           |
| `fragments`   | Makefile and compose pieces, same shape. Use `.stencil/web.mk` and `.compose.yml`. |
| `qed`         | `base_url` the test suites browse, and `files`: `{src, dest}` copied into `qed/`.  |
| `lint`        | Compose service names that lint; each becomes a `make` target.                     |
| `port`        | The port the app listens on inside its container.                                  |
| `settings`    | Settings a package may override with `stack_settings:`, with their defaults.       |
| `remove`      | `dest` values of inherited entries to drop.                                        |

Any other key is an error.

Stack entries apply to packages with a web service or a database, so guard web-only files
with `when: has_web`.

### What a stack template can read

Templates are Jinja2 with undefined names treated as errors.

| Name                   | Value                                                 |
| ---------------------- | ----------------------------------------------------- |
| `has_web`, `has_mysql` | which services the package asked for                  |
| `package_type`         | `zip`, `doc` or `none`                                |
| `stack_info.name`      | the stack's name                                      |
| `stack_info.port`      | `stack_settings.port`, else the manifest's `port`     |
| `stack_info.lint`      | the manifest's `lint` list                            |
| `stack_info.base_url`  | `qed.base_url`, with `{port}` filled in               |
| `stack_info.settings`  | `settings` merged with the package's `stack_settings` |

A file in your stack with the same name as one of the database files (for example
`mysql.compose.yml.j2`) replaces it for packages using your stack. That is how `php` adds
phpMyAdmin.

### Rules worth following

- Install everything when the image is built. A grading container has no network.
- Pin versions of base images and tools, so a bundle built next term behaves like this one.
- Keep the QED services to the compose keys QED accepts: no `ports`, `networks`, `restart`
  or `container_name`. Mount the submission as `qed:submission/htdocs:<path>`.
- A linter exits `0` to pass and `1` for a violation. Exit `125` when it could not run.

## The custom stack

`custom` takes your Dockerfile and your lint command; stencil wires compose, linting and the
QED bundle around them.

```yaml
packages:
  hw1:
    package_type: zip
    package_name: hw1.zip
    services: [web]
    stack: custom
    stack_settings:
      dockerfile: Dockerfile # relative to the config file
      lint: "! grep -rn TODO ." # runs in your image, in /workspace
      port: 8080 # the port your app listens on
      app_dir: /app # where htdocs/ is mounted
```

The Dockerfile's text is copied into the package and the QED bundle, so it must not `COPY`
files: the only build context is the generated folder. Your code arrives in `htdocs/`,
mounted at `app_dir` when the container runs.

If the stack you name is fetched from git and takes a Dockerfile from you (it extends
`custom`), set `stack_settings.dockerfile` yourself: a fetched stack does not choose which of
your files goes into the bundle. A stack with its own image has no such setting and refuses
the key.
