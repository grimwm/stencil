# Troubleshooting

## Generating

| Message                                        | What to do                                                               |
| ---------------------------------------------- | ------------------------------------------------------------------------ |
| `unknown stack 'x'`                            | Use a built-in name, or start a folder reference with `./`.              |
| `stack ... is not pinned`                      | Add `@<tag>` or `@<full commit>` to the git reference.                   |
| `'main' is not a tag`                          | Branches move. Pin a tag or a 40-character commit.                       |
| `git ls-remote failed` or `git clone failed`   | Check the address and your access. stencil never prompts for a password. |
| `a capability called 'web' also exists`        | Your `capabilities_dir` has its own `web`. Remove it, or drop `stack:`.  |
| `stack_settings sets x, which ... not declare` | Only settings listed in that stack's `settings` can be set.              |
| `stack_settings.lint: give the command`        | The `custom` stack needs `lint:` and a `dockerfile:`.                    |
| `qed: a package with a web service needs ...`  | Add `stack:` to the package.                                             |
| `qed: the default suites browse a web service` | A database-only package needs `tests:` set to a folder or `none`.        |
| `qed: database dump ... does not exist`        | Each `sql_import` `file` is relative to the package folder.              |
| `needs exactly one P1.* file`                  | Your `tests` folder needs one file per part, no more.                    |

A config mistake stops the whole command and writes nothing. A missing `sql_import` dump is
the exception: it is found while the files are being written. Fix it and run again.

## Running

**The port is already in use.** The `static`, `node`, `python` and `custom` stacks read
`WEB_PORT` (default 8000) and `MYSQL_PORT` (default 3306): `WEB_PORT=8100 make up`. The `php`
stack publishes 8000 and 3306 as written; stop whatever holds them.

**`docker: command not found`.** The Makefile runs `docker compose` unless told otherwise:
`make up DC="podman compose"`.

**The page is a 404.** Student code goes in the package's `htdocs/` folder. For `node` it
needs `htdocs/server.js`, and for `python` it needs `htdocs/app.py` with an `app` object.

**A Node or Python library is missing.** Nothing is installed when the container starts.
[Extend the stack](stacks.md#extending-a-stack) and install it in the Dockerfile.

**A changed Dockerfile has no effect.** Run `make up` again; it rebuilds the image.

## QED

**The score ignores a suite.** Delete the problem's test groups; groups decide the score
while any exist.

**A file from an old bundle is still there.** Run `stencil clean <package>`, then generate
again.

**A lint check reports it could not run.** The linter exited with something other than 0 or 1. Build the lint service locally (`make lint`) and read its output.

## Stacks from git

**A tag was moved but the build did not change.** stencil remembers the first commit a tag
resolved to. Delete `~/.cache/stencil/stacks` to resolve it again, or better, publish a new
tag.
