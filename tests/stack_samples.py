"""One hello-world submission per built-in stack, shared by the stack tests."""

from __future__ import annotations

import yaml

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Hello</title>
</head>
<body>
<p>hello from the stack</p>
</body>
</html>
"""

NODE = """const http = require("node:http");

http
  .createServer((request, response) => {
    response.end("hello from the stack\\n");
  })
  .listen(process.env.PORT || 3000);
"""

PYTHON = """def app(environ, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"hello from the stack\\n"]
"""

SUBMISSIONS = {
    "php": {"p1/index.php": '<?php\n\necho "hello from the stack\\n";\n'},
    "static": {"p1/index.html": PAGE},
    "node": {"server.js": NODE},
    "python": {"app.py": PYTHON},
    "custom": {"p1/index.html": PAGE},
}

CUSTOM_DOCKERFILE = (
    "FROM docker.io/library/python:3.14-slim\n"
    'CMD ["python", "-m", "http.server", "8080", "--directory", "/app"]\n'
)


def package(stack: str, **extra) -> dict:
    entry = {
        "package_type": "zip",
        "package_name": "hw.zip",
        "services": ["web"],
        "stack": stack,
        "qed": {"parts": ["p1"]},
    }
    if stack == "custom":
        entry["stack_settings"] = {
            "dockerfile": "custom.Dockerfile",
            "lint": "test -f p1/index.html",
        }
    entry.update(extra)
    return entry


def write_project(root, packages: dict) -> None:
    root.mkdir(parents=True, exist_ok=True)
    (root / ".config.yaml").write_text(yaml.safe_dump({"packages": packages}))
    (root / "custom.Dockerfile").write_text(CUSTOM_DOCKERFILE)
