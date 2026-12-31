"""Turn a package's ``stack:`` and ``qed:`` keys into template context."""

from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from stencil import stacks

_PART = re.compile(r"[A-Za-z0-9_-]+")


def _reads_as_text(word: str) -> bool:
    """Whether YAML reads ``word``, written bare, as that same string."""
    try:
        return yaml.safe_load(word) == word
    except (yaml.YAMLError, ValueError):
        return False


def stack_info(stack: stacks.Stack, package: dict, config_dir: Path | None) -> dict:
    """What a stack's templates may read about this package's use of it."""
    overrides = package.get("stack_settings") or {}
    if not isinstance(overrides, dict):
        raise ValueError("stack_settings must be a mapping")
    unknown = sorted(str(k) for k in set(overrides) - set(stack.settings) - {"port"})
    if unknown:
        raise ValueError(
            f"stack_settings sets {', '.join(unknown)}, which the {stack.name} "
            f"stack does not declare"
        )
    settings = {**stack.settings, **overrides}
    port = overrides.get("port", stack.port)
    if not isinstance(port, int):
        raise ValueError("stack_settings.port must be a number")
    settings["port"] = port
    info = {
        "name": stack.name,
        "settings": settings,
        "port": port,
        "lint": list(stack.lint),
        "base_url": stack.base_url.replace("{port}", str(port)),
        "commits": stack.commits,
        "lock": json.dumps(
            {"stack": stack.source, "resolved": stack.commits}, indent=2
        ),
    }
    # The custom stack: the instructor's own Dockerfile and lint command.
    if "dockerfile" in settings:
        root = Path(config_dir) if config_dir is not None else Path.cwd()
        # Behind a fetched stack, only you choose which of your files is copied
        # into the bundle: stack_settings, or a stack folder of your own.
        if stack.external and not (
            "dockerfile" in overrides or "dockerfile" in stack.own_settings
        ):
            raise ValueError(
                "stack_settings.dockerfile: name your Dockerfile. A fetched stack "
                "does not choose which of your files goes into the bundle."
            )
        path = (root / str(settings["dockerfile"])).resolve()
        if not path.is_relative_to(root.resolve()):
            raise ValueError("stack_settings.dockerfile must be inside the config folder")
        if not path.is_file():
            raise ValueError(f"stack_settings.dockerfile: {path} does not exist")
        info["dockerfile"] = path.read_text()
        lint = settings.get("lint")
        if not isinstance(lint, str) or not lint.strip():
            raise ValueError("stack_settings.lint: give the command that lints /workspace")
        info["lint_command"] = lint
    return info


class QedInfo:
    """What the QED bundle templates read. ``sql`` reads only declared dumps."""

    def __init__(self, package_id: str, package: dict, context: dict, package_root: Path | None):
        block = context.get("qed")
        block = block if isinstance(block, dict) else {}
        grading = context.get("grading")
        grading = grading if isinstance(grading, dict) else {}
        unknown = sorted(
            str(k) for k in set(block) - {"parts", "tests", "grader", "id", "source"}
        )
        if unknown:
            raise ValueError(f"qed: unknown keys: {', '.join(unknown)}")

        parts = block.get("parts") or grading.get("problems")
        if not isinstance(parts, list) or not parts:
            raise ValueError("qed: list the parts, as `qed: {parts: [p1, p2]}`")
        self.parts = [p["name"] if isinstance(p, dict) else p for p in parts]
        for part in self.parts:
            if not isinstance(part, str) or not _PART.fullmatch(part):
                raise ValueError(f"qed: part name {part!r} is not letters, digits, - or _")
            if not _reads_as_text(part):
                raise ValueError(
                    f"qed: part name {part!r} means something else in compose.yml; "
                    "name it like p1"
                )

        self.engine = block.get("grader") or grading.get("engine") or "shell"
        if self.engine not in ("shell", "playwright", "sql"):
            raise ValueError(f"qed.grader is {self.engine!r}: shell, playwright or sql")
        self.id = block.get("id") or grading.get("id") or package_id
        self.tests = block.get("tests", "default")
        self.source = block.get("source") or "this package's settings in the config file"
        if self.tests == "default" and self.engine != "shell":
            raise ValueError(
                f"qed: the default suites are shell scripts. With the {self.engine} "
                "grader set qed.tests to a folder of your suites, or `none`."
            )
        root = package_root if package_root is not None else Path(".")
        # Fixed here: templates, a fetched stack's included, choose only the index.
        self._dumps = tuple(
            root / str(imp["file"]) for imp in context.get("sql_imports") or []
        )

    def sql(self, index: int) -> str:
        path = self._dumps[index]
        if not path.is_file():
            raise ValueError(f"qed: database dump {path} does not exist")
        return path.read_text()


def suites(info: QedInfo, config_dir: Path | None) -> list[dict]:
    """One test script per part: defaults, the instructor's files, or none."""
    if info.tests == "none":
        return []
    if info.tests == "default":
        return [
            {
                "src": "qed-suite.sh.j2",
                "dest": f"qed/tests/P{n}.sh",
                "vars": {"number": n, "part": part},
            }
            for n, part in enumerate(info.parts, 1)
        ]
    root = Path(config_dir or ".").resolve()
    folder = (root / str(info.tests)).resolve()
    if not folder.is_relative_to(root):
        raise ValueError("qed.tests must be a folder inside the config folder")
    found = []
    for n in range(1, len(info.parts) + 1):
        matches = sorted(folder.glob(f"P{n}.*"))
        if len(matches) != 1 or matches[0].is_symlink():
            raise ValueError(f"qed.tests: {folder} needs exactly one P{n}.* file")
        suffix = ".spec.ts" if info.engine == "playwright" else ".sh"
        if not matches[0].name.endswith(suffix):
            raise ValueError(
                f"qed.tests: {matches[0].name} is not a {info.engine} suite ({suffix})"
            )
        found.append(
            {
                "src": "qed-suite-copy.j2",
                "dest": f"qed/tests/{matches[0].name}",
                "vars": {"suite": matches[0].read_text()},
            }
        )
    return found
