"""Build each built-in stack's QED bundle, serve a hello page, run its linters.

The bundle is what a grader builds, so it is what gets built here. QED's
`qed:submission/...` mounts become the sample folder, and the front service is
published on an ephemeral port.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import urllib.request
import uuid
import warnings
from pathlib import Path

import pytest
import yaml

from stack_samples import SUBMISSIONS, package, write_project
from stencil import pipeline

pytestmark = pytest.mark.integration

FRONT = {
    "php": ("nginx", 80),
    "static": ("web", 80),
    "node": ("web", 3000),
    "python": ("web", 8000),
    "custom": ("web", 8080),
}


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def fetch(url: str) -> str:
    deadline = time.monotonic() + 90
    while True:
        try:
            with urllib.request.urlopen(url, timeout=5) as response:
                return response.read().decode()
        except OSError:
            if time.monotonic() > deadline:
                raise
            time.sleep(1)


@pytest.mark.parametrize("name", sorted(SUBMISSIONS))
def test_stack_builds_serves_and_lints(tmp_path, monkeypatch, name):
    # The php stack's Dockerfiles use short image names. Docker reads those as
    # docker.io; podman without a terminal needs to be told to.
    registries = tmp_path / "registries.conf"
    registries.write_text(
        'unqualified-search-registries = ["docker.io"]\nshort-name-mode = "permissive"\n'
    )
    monkeypatch.setenv("CONTAINERS_REGISTRIES_CONF", str(registries))
    compose = pipeline.compose_command()
    if compose is None:
        pytest.skip("no compose implementation")
    root = tmp_path / "p"
    write_project(root, {"hw": package(name)})
    subprocess.run(
        [sys.executable, "-c", "from stencil.generate import main; main()", "gen", "hw"],
        cwd=root, check=True, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])},
    )
    htdocs = tmp_path / "htdocs"
    for relative, text in SUBMISSIONS[name].items():
        (htdocs / relative).parent.mkdir(parents=True, exist_ok=True)
        (htdocs / relative).write_text(text)
    htdocs.chmod(0o755)

    qed = root / "hw" / "qed"
    bundle = yaml.safe_load((qed / "compose.yml").read_text())
    bundle.pop("x-qed")
    for service in bundle["services"].values():
        service.pop("x-qed", None)
        # Every bind mount is relabelled, or SELinux hides it from the container.
        service["volumes"] = [
            v.replace("qed:submission/htdocs", str(htdocs))
            + (",z" if v.endswith(":ro") else ":z")
            for v in service.get("volumes", [])
        ]
    front, inside = FRONT[name]
    port = free_port()
    bundle["services"][front]["ports"] = [f"127.0.0.1:{port}:{inside}"]
    (qed / "test-compose.yml").write_text(yaml.safe_dump(bundle, sort_keys=False))
    run = [*compose, "-p", f"stencil-{name}-{uuid.uuid4().hex[:8]}",
           "-f", str(qed / "test-compose.yml")]

    def call(*args):
        return subprocess.run(
            [*run, *args], cwd=qed, capture_output=True, text=True, timeout=900
        )

    try:
        # Built first: podman-compose's `up --build <service>` builds only the
        # named service, then waits forever on the dependency it did not build.
        built = call("build")
        assert built.returncode == 0, built.stdout + built.stderr
        up = call("up", "-d", front)
        assert up.returncode == 0, up.stdout + up.stderr
        assert "hello from the stack" in fetch(f"http://127.0.0.1:{port}/p1/")
        for service in bundle["services"]:
            if service.startswith("lint-"):
                lint = call("run", "--rm", "--build", service)
                assert lint.returncode == 0, service + lint.stdout + lint.stderr
    finally:
        down = call("down", "-v")
        if down.returncode:
            warnings.warn(f"compose down failed for {run[-3]}: {down.stderr}")

