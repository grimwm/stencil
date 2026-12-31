"""Stacks: the web service a package runs, as a plugin.

A stack is a directory holding a ``stack.yaml`` plus the templates it names:
Dockerfile, lint setup, compose fragment and QED bundle pieces. The built-in
stacks under ``stencil/stacks/`` use exactly that format. A package picks one
with ``stack:``, written as

* a built-in name (``php``),
* a folder (``./stacks/java``, resolved against the config file), or
* a git repository pinned to a tag or a full commit
  (``github.com/owner/repo@v1.2``, ``https://host/repo.git//subdir@<sha>``).

``extends:`` inherits another stack; files and manifest entries in the child
replace the parent's, so a child lists only what changes.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

MANIFEST = "stack.yaml"
BUILTIN_ROOT = Path(__file__).resolve().parent / "stacks"

_NAME = re.compile(r"[a-z0-9][a-z0-9_-]*")
_SHA = re.compile(r"[0-9a-f]{40}")
_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+/-]*")
_SCHEMES = ("https://", "ssh://", "file://", "git@")
_KEYS = {
    "id", "description", "extends", "templates", "fragments", "remove",
    "qed", "lint", "port", "settings",
}


class StackError(ValueError):
    """A stack reference or manifest stencil will not use."""


@dataclass
class Stack:
    name: str
    source: str
    dirs: list[Path]  # child first, so its files win
    templates: list[dict] = field(default_factory=list)
    fragments: list[dict] = field(default_factory=list)
    qed_files: list[dict] = field(default_factory=list)
    base_url: str = "http://web"
    lint: list[str] = field(default_factory=list)
    port: int = 80
    settings: dict = field(default_factory=dict)
    # Set when any link of the chain came from git.
    external: bool = False
    # Settings keys your own local stack folders set: not built in, not fetched.
    own_settings: set = field(default_factory=set)
    commits: list[dict] = field(default_factory=list)


def builtin_names() -> list[str]:
    return sorted(p.name for p in BUILTIN_ROOT.iterdir() if (p / MANIFEST).is_file())


def cache_root() -> Path:
    override = os.environ.get("STENCIL_CACHE_DIR")
    if override:
        return Path(override) / "stacks"
    base = os.environ.get("XDG_CACHE_HOME") or str(Path.home() / ".cache")
    return Path(base) / "stencil" / "stacks"


def _is_path(spec: str) -> bool:
    return spec in (".", "..") or spec.startswith(("./", "../", "/", "~"))


def parse_git(spec: str) -> tuple[str, str, str]:
    """Split a git reference into (url, subdirectory, ref). Refuses no pin."""
    body, at, ref = spec.rpartition("@")
    if not at or not body or ":" in ref or not _REF.fullmatch(ref):
        raise StackError(
            f"stack {spec!r} is not pinned. Add a tag or full commit: "
            f"<repository>@v1.0.0"
        )
    scheme = next((s for s in _SCHEMES if body.startswith(s)), "")
    rest = body[len(scheme):]
    repo, sep, subdir = rest.partition("//")
    if not scheme:
        if "://" in body or "." not in repo.split("/")[0] or "/" not in repo:
            raise StackError(
                f"stack {spec!r}: not a built-in ({', '.join(builtin_names())}), "
                "a folder (./path) or a git repository (host/owner/repo@tag)"
            )
        scheme = "https://"
    if sep and (".." in Path(subdir).parts or Path(subdir).is_absolute()):
        raise StackError(f"stack {spec!r}: the subdirectory must stay in the repository")
    return scheme + repo, subdir, ref


def _git(*args: str, cwd: Path | None = None) -> str:
    command = [
        "git", "-c", "protocol.ext.allow=never",
        "-c", f"core.hooksPath={os.devnull}", *args,
    ]
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        env.pop(name, None)
    try:
        done = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True, timeout=300
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        raise StackError(f"git {args[0]} failed: {e}") from e
    if done.returncode != 0:
        raise StackError(f"git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout


def _resolve_commit(url: str, ref: str) -> str:
    """The commit a tag or commit id names. A branch is not a pin."""
    if _SHA.fullmatch(ref):
        return ref
    tag = f"refs/tags/{ref}"
    found = dict(
        reversed(line.split("\t", 1))
        for line in _git("ls-remote", "--", url, tag, tag + "^{}").splitlines()
    )
    commit = found.get(tag + "^{}") or found.get(tag)
    if not commit:
        raise StackError(
            f"{url}: {ref!r} is not a tag. Pin a tag or a full 40-character commit; "
            "branches move."
        )
    return commit


def fetch(url: str, ref: str) -> tuple[Path, str]:
    """A cached checkout of ``url`` at ``ref``, and the commit it resolved to.

    The first resolution of a tag is remembered, so a tag moved later does not
    silently change what this machine builds.
    """
    repo_cache = cache_root() / hashlib.sha256(url.encode()).hexdigest()[:24]
    refs_file = repo_cache / "refs.json"
    refs = json.loads(refs_file.read_text()) if refs_file.is_file() else {}
    commit = ref if _SHA.fullmatch(ref) else refs.get(ref)
    if commit and (repo_cache / commit).is_dir():
        return repo_cache / commit, commit

    commit = commit or _resolve_commit(url, ref)
    repo_cache.mkdir(parents=True, exist_ok=True)
    target = repo_cache / commit
    if not target.is_dir():
        with tempfile.TemporaryDirectory(dir=repo_cache) as tmp:
            checkout = Path(tmp) / "checkout"
            _git("clone", "--quiet", "--no-checkout", "--", url, str(checkout))
            _git("checkout", "--quiet", "--detach", commit, cwd=checkout)
            shutil.rmtree(checkout / ".git")
            try:
                checkout.rename(target)
            except OSError:
                if not target.is_dir():
                    raise
    if not _SHA.fullmatch(ref):
        refs[ref] = commit
        with tempfile.NamedTemporaryFile(
            "w", dir=repo_cache, delete=False
        ) as handle:
            handle.write(json.dumps(refs, indent=2, sort_keys=True) + "\n")
        os.replace(handle.name, refs_file)
    return target, commit


def _refuse_links(directory: Path, source: str) -> None:
    # A link in a fetched stack could pull any file on this machine into a
    # bundle that is then uploaded.
    for path in directory.rglob("*"):
        if path.is_symlink():
            raise StackError(
                f"stack {source!r}: {path.relative_to(directory)} is a symbolic link"
            )


def _locate(spec: str, base: Path, repo: Path | None) -> tuple[Path, Path | None, dict | None]:
    """(stack directory, fetched repository root or None, commit record or None).

    ``base`` resolves a folder reference; ``repo`` is the checkout the
    referring stack came from, which its relative references may not leave.
    """
    if _NAME.fullmatch(spec):
        directory = BUILTIN_ROOT / spec
        if not (directory / MANIFEST).is_file():
            raise StackError(
                f"unknown stack {spec!r}. Built in: {', '.join(builtin_names())}. "
                "A folder starts with ./"
            )
        return directory, None, None
    if _is_path(spec):
        directory = (base / Path(spec).expanduser()).resolve()
        if repo is not None and not directory.is_relative_to(repo.resolve()):
            raise StackError(f"stack {spec!r} leaves the repository that referred to it")
        return directory, repo, None
    url, subdir, ref = parse_git(spec)
    if repo is not None and url.startswith("file://"):
        raise StackError(f"stack {spec!r}: a fetched stack may not read local repositories")
    root, commit = fetch(url, ref)
    directory = (root / subdir).resolve() if subdir else root
    if not directory.is_relative_to(root.resolve()):
        raise StackError(f"stack {spec!r}: the subdirectory leaves the repository")
    return directory, root, {"source": spec, "ref": ref, "commit": commit}


def _manifest(directory: Path, source: str) -> dict:
    path = directory / MANIFEST
    if path.is_symlink() or not path.is_file():
        raise StackError(f"stack {source!r}: no {MANIFEST} in {directory}")
    try:
        data = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise StackError(f"{path}: not valid YAML: {e}") from e
    if not isinstance(data, dict):
        raise StackError(f"{path}: must be a mapping of keys to values")
    unknown = sorted(str(k) for k in set(data) - _KEYS)
    if unknown:
        raise StackError(f"{path}: unknown keys: {', '.join(unknown)}")
    qed = data.get("qed") or {}
    if not isinstance(qed, dict) or set(qed) - {"base_url", "files"}:
        raise StackError(f"{path}: qed takes base_url and files")
    for key, entries in (
        ("templates", data.get("templates")),
        ("fragments", data.get("fragments")),
        ("qed.files", qed.get("files")),
    ):
        for entry in entries or []:
            if not (
                isinstance(entry, dict)
                and isinstance(entry.get("src"), str)
                and isinstance(entry.get("dest"), str)
            ):
                raise StackError(f"{path}: every {key} entry needs a src and a dest")
            extra = sorted(str(k) for k in set(entry) - {"src", "dest", "when"})
            if extra:
                raise StackError(f"{path}: {key} entries take src, dest and when")
            if entry["src"].startswith("@"):
                raise StackError(f"{path}: {key} src may not start with @")
            if not isinstance(entry.get("when", ""), str):
                raise StackError(f"{path}: {key} when is text")
    if "base_url" in qed and not isinstance(qed["base_url"], str):
        raise StackError(f"{path}: qed.base_url is text")
    remove = data.get("remove")
    if remove is not None and not (
        isinstance(remove, list) and all(isinstance(n, str) for n in remove)
    ):
        raise StackError(f"{path}: remove is a list of dest paths")
    if not isinstance(data.get("settings") or {}, dict):
        raise StackError(f"{path}: settings is a mapping")
    lint = data.get("lint")
    if lint is not None and not (
        isinstance(lint, list)
        and all(isinstance(n, str) and _NAME.fullmatch(n) for n in lint)
    ):
        raise StackError(f"{path}: lint is a list of compose service names")
    if "port" in data and not isinstance(data["port"], int):
        raise StackError(f"{path}: port is a number")
    return data


def _merge(base: list[dict], over: list[dict], remove: set[str]) -> list[dict]:
    merged = {e["dest"]: e for e in base if e["dest"] not in remove}
    merged.update({e["dest"]: e for e in over})
    return list(merged.values())


def resolve(spec: str, config_dir: Path | None) -> Stack:
    """Load ``spec`` and everything it extends into one merged Stack."""
    if not isinstance(spec, str) or not spec.strip():
        raise StackError(f"stack must be a name, folder or git reference, not {spec!r}")
    chain: list[tuple[str, Path, dict]] = []
    own_settings: set = set()
    commits: list[dict] = []
    base = Path(config_dir) if config_dir is not None else Path.cwd()
    repo: Path | None = None
    next_spec: str | None = spec
    seen: set[Path] = set()
    while next_spec:
        directory, repo, record = _locate(next_spec, base, repo)
        if directory in seen:
            raise StackError(f"stack {spec!r}: extends goes in a circle at {next_spec!r}")
        seen.add(directory)
        data = _manifest(directory, next_spec)
        if repo is not None:
            _refuse_links(directory, next_spec)
        if record:
            commits.append(record)
        chain.append((next_spec, directory, data))
        if repo is None and next_spec not in builtin_names():
            own_settings.update(data.get("settings") or {})
        parent = data.get("extends")
        if parent is not None and not isinstance(parent, str):
            raise StackError(f"stack {next_spec!r}: extends is one stack reference")
        next_spec, base = parent, directory

    first = chain[0]
    stack = Stack(
        name=str(first[2].get("id") or first[1].name),
        source=spec,
        dirs=[directory for _, directory, _ in chain],
        commits=commits,
        external=bool(commits),
        own_settings=own_settings,
    )
    for _, _, data in reversed(chain):
        remove = set(data.get("remove") or [])
        qed = data.get("qed") or {}
        stack.templates = _merge(stack.templates, data.get("templates") or [], remove)
        stack.fragments = _merge(stack.fragments, data.get("fragments") or [], remove)
        stack.qed_files = _merge(stack.qed_files, qed.get("files") or [], remove)
        stack.base_url = qed.get("base_url", stack.base_url)
        stack.lint = data.get("lint", stack.lint)
        stack.port = data.get("port", stack.port)
        stack.settings = {**stack.settings, **(data.get("settings") or {})}
    return stack
