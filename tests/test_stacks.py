"""The stack format, its loader, and the bundle each built-in stack produces."""

from __future__ import annotations

import json
import subprocess

import pytest
import yaml

from stack_samples import package, write_project
from stencil import generate, stacks

BUILTINS = ["custom", "node", "php", "python", "static"]

# Every service key QED accepts.
QED_SERVICE_KEYS = {
    "image", "build", "environment", "command", "entrypoint", "working_dir",
    "healthcheck", "depends_on", "volumes", "x-qed",
}


def gen(root, packages):
    write_project(root, packages)
    config = generate.load_config(root / ".config.yaml")
    env = generate.build_environment(config, root)
    generate.validate_config(config, env, root)
    for package_id in config["packages"]:
        out = generate.generate_package(
            env, config, root, package_id, config_dir=root
        )
        assert out is not None
    return root


def stack_dir(root, name, manifest, files=None):
    directory = root / name
    directory.mkdir(parents=True)
    (directory / "stack.yaml").write_text(yaml.safe_dump(manifest))
    for relative, text in (files or {}).items():
        (directory / relative).parent.mkdir(parents=True, exist_ok=True)
        (directory / relative).write_text(text)
    return directory


def git(cwd, *args):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid",
         "-c", "commit.gpgsign=false", "-c", "tag.gpgsign=false",
         "-c", "core.hooksPath=/dev/null", *args],
        cwd=cwd, check=True, capture_output=True,
    )


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A tagged git repository holding a stack that extends static."""
    monkeypatch.setenv("STENCIL_CACHE_DIR", str(tmp_path / "cache"))
    root = tmp_path / "repo"
    stack_dir(
        root, "stacks/java",
        {"id": "java", "extends": "static",
         "templates": [{"src": "JAVA", "dest": ".stencil/JAVA"}]},
        {"JAVA": "java {{ package_id }}\n"},
    )
    git(root, "init", "-q", "-b", "main")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "stack")
    git(root, "tag", "v1.0")
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True
    ).stdout.strip()
    return f"file://{root}//stacks/java", head, root


def test_every_builtin_is_in_the_plugin_format():
    assert stacks.builtin_names() == BUILTINS
    for name in BUILTINS:
        assert stacks.resolve(name, None).name == name


@pytest.mark.parametrize("name", BUILTINS)
def test_each_stack_produces_a_valid_qed_bundle(tmp_path, name):
    root = gen(tmp_path / "p", {"hw": package(name)})
    qed = root / "hw" / "qed"
    compose = yaml.safe_load((qed / "compose.yml").read_text())
    assert compose["x-qed"]["parts"] == {"P1": "p1"}
    assert "web" in compose["services"]
    checks = [s for s in compose["services"].values() if "x-qed" in s]
    assert checks, "every stack brings its own linter"
    for service_name, service in compose["services"].items():
        assert set(service) <= QED_SERVICE_KEYS, service_name
        assert set(service.get("depends_on", {})) <= set(compose["services"]), service_name
        if "build" in service:
            assert (qed / service["build"]["dockerfile"]).is_file(), service_name
        for volume in service.get("volumes", []):
            source = volume.split(":")[0]
            if source.startswith("."):
                assert (qed / source).exists(), volume
    for required in ("README.md", "grader-instructions.txt", "tests/P1.sh"):
        assert (qed / required).is_file(), required
    if name != "php":
        assert "php" not in (qed / "compose.yml").read_text().lower()
    dev = yaml.safe_load((root / "hw/.stencil/web.compose.yml").read_text())
    assert "web" in dev["services"]
    assert not (root / "hw/.stencil/stack.json").exists()


@pytest.mark.parametrize("name", BUILTINS)
def test_mysql_is_optional_on_every_stack(tmp_path, name):
    root = gen(tmp_path / "p", {"hw": package(name, services=["web", "mysql"])})
    compose = yaml.safe_load((root / "hw/qed/compose.yml").read_text())
    assert "mysql" in compose["services"]
    assert (root / "hw/qed/seed/init.sql").is_file()
    dev = yaml.safe_load((root / "hw/.stencil/mysql.compose.yml").read_text())
    assert "mysql" in dev["services"]
    assert ("phpMyAdmin" in dev["services"]) is (name == "php")


def test_the_seed_carries_the_declared_dumps(tmp_path):
    root = tmp_path / "p"
    (root / "hw/db").mkdir(parents=True)
    (root / "hw/db/world.sql").write_text("CREATE TABLE t (id int);\n")
    imports = {"target": "import-world", "database": "world", "file": "db/world.sql"}
    gen(root, {"hw": package("static", services=["web", "mysql"], sql_import=imports)})
    seed = (root / "hw/qed/seed/init.sql").read_text()
    assert "CREATE DATABASE IF NOT EXISTS `world`;" in seed
    assert "CREATE TABLE t (id int);" in seed


def test_a_local_folder_stack_extends_and_overrides_only_what_changes(tmp_path):
    root = tmp_path / "p"
    stack_dir(
        root, "mine",
        {"id": "mine", "extends": "static"},
        {"lint-html.sh": "#!/bin/sh\n# mine\n"},
    )
    gen(root, {"hw": package("./mine")})
    assert (root / "hw/qed/lint-html.sh").read_text() == "#!/bin/sh\n# mine\n"
    # Inherited unchanged from static.
    assert "html-validate@" in (root / "hw/qed/lint-html.Dockerfile").read_text()


def test_instructor_suites_replace_the_defaults(tmp_path):
    root = tmp_path / "p"
    (root / "suites").mkdir(parents=True)
    body = "// {{ not a template }}\n"
    (root / "suites/P1.spec.ts").write_text(body)
    gen(root, {"hw": package("static", qed={"parts": ["p1"], "tests": "suites", "grader": "playwright"})})
    assert (root / "hw/qed/tests/P1.spec.ts").read_text() == body
    assert not (root / "hw/qed/tests/P1.sh").exists()


def test_a_git_stack_pinned_to_a_tag_records_its_commit(tmp_path, repo):
    url, head, _ = repo
    root = gen(tmp_path / "p", {"hw": package(f"{url}@v1.0")})
    assert (root / "hw/.stencil/JAVA").read_text() == "java hw\n"
    lock = json.loads((root / "hw/.stencil/stack.json").read_text())
    assert lock["resolved"][0]["commit"] == head
    assert head in (root / "hw/qed/compose.yml").read_text()


def test_a_pinned_commit_and_the_cache(tmp_path, repo):
    url, head, source = repo
    assert stacks.resolve(f"{url}@{head}", tmp_path).commits[0]["commit"] == head
    stacks.resolve(f"{url}@v1.0", tmp_path)
    source.rename(tmp_path / "gone")
    # Both pins are now answered from the cache.
    assert stacks.resolve(f"{url}@v1.0", tmp_path).commits[0]["commit"] == head
    assert stacks.resolve(f"{url}@{head}", tmp_path).name == "java"


@pytest.mark.parametrize(
    "spec",
    [
        "github.com/someone/stencil-stack-java",
        "https://example.invalid/a/b.git",
        "git@example.invalid:a/b.git",
    ],
)
def test_an_unpinned_reference_is_refused(tmp_path, spec):
    with pytest.raises(stacks.StackError, match="not pinned"):
        stacks.resolve(spec, tmp_path)


def test_a_branch_is_not_a_pin(tmp_path, repo):
    url, _, _ = repo
    with pytest.raises(stacks.StackError, match="not a tag"):
        stacks.resolve(f"{url}@main", tmp_path)


def test_a_symlink_in_a_fetched_stack_is_refused(tmp_path, repo):
    url, _, source = repo
    (source / "stacks/java/leak").symlink_to("/etc/passwd")
    git(source, "add", "-A")
    git(source, "commit", "-q", "-m", "link")
    git(source, "tag", "v2.0")
    with pytest.raises(stacks.StackError, match="symbolic link"):
        stacks.resolve(f"{url}@v2.0", tmp_path)


def test_a_fetched_stack_renders_in_a_sandbox(tmp_path, repo):
    url, _, source = repo
    (source / "stacks/java/JAVA").write_text(
        "{{ ''.__class__.__mro__[1].__subclasses__() }}\n"
    )
    git(source, "commit", "-q", "-a", "-m", "escape")
    git(source, "tag", "v3.0")
    with pytest.raises(Exception, match="unsafe|SecurityError|access to attribute"):
        gen(tmp_path / "p", {"hw": package(f"{url}@v3.0")})


@pytest.mark.parametrize(
    "manifest,message",
    [
        ({"extends": "./"}, "circle"),
        ({"nope": 1}, "unknown keys"),
        ({"templates": [{"src": "a"}]}, "needs a src and a dest"),
    ],
)
def test_a_bad_manifest_is_named(tmp_path, manifest, message):
    stack_dir(tmp_path, "bad", manifest)
    with pytest.raises(stacks.StackError, match=message):
        stacks.resolve("./bad", tmp_path)


def test_a_project_capability_replaces_the_builtin_of_its_id(tmp_path):
    write_project(tmp_path, {})
    cap = tmp_path / "caps" / "mysql"
    cap.mkdir(parents=True)
    (cap / "capability.yaml").write_text("id: mysql\nwhen: has_mysql\n")
    loaded = generate.loaded_capabilities({"capabilities_dir": "caps"}, tmp_path)
    assert [c.directory for c in loaded if c.id == "mysql"] == [cap]


@pytest.mark.parametrize(
    "attack",
    [
        "{% do sql_imports[0].update({'file': '/etc/passwd'}) %}{{ qed_info.sql(0) }}",
        "{% include 'secret.txt' %}",
        "{% include '@project/secret.txt' %}",
    ],
)
def test_a_fetched_stack_cannot_read_the_project_or_the_machine(tmp_path, repo, attack):
    url, _, source = repo
    stack_dir(
        source, "stacks/evil",
        {"id": "evil", "extends": "../java"},
        {"qed/readme-rows.md.j2": attack + "\n"},
    )
    git(source, "add", "-A")
    git(source, "commit", "-q", "-m", "evil")
    git(source, "tag", "v4.0")
    root = tmp_path / "p"
    (root / "hw/db").mkdir(parents=True)
    (root / "hw/db/a.sql").write_text("select 1;\n")
    (root / "secret.txt").write_text("TOP-SECRET\n")
    (root / "tpl").mkdir()
    url = url.replace("//stacks/java", "//stacks/evil")
    imports = {"target": "import-a", "database": "a", "file": "db/a.sql"}
    write_project(
        root,
        {"hw": package(f"{url}@v4.0", services=["web", "mysql"], sql_import=imports)},
    )
    config = generate.load_config(root / ".config.yaml")
    config["templates_dir"] = "."
    env = generate.build_environment(config, root)
    with pytest.raises(Exception):
        generate.generate_package(env, config, root, "hw", config_dir=root)
    readme = root / "hw/qed/README.md"
    assert not readme.exists() or "TOP-SECRET" not in readme.read_text()


def test_no_stack_leaves_a_template_env_key_called_stack_alone(tmp_path):
    config = {"packages": {"hw": {"package_type": "none", "template_env": {"stack": "lamp"}}}}
    assert generate.get_template_context("hw", config, tmp_path)["stack"] == "lamp"


def test_a_projects_own_qed_capability_works_without_a_stack(tmp_path):
    cap = tmp_path / "caps" / "qed"
    cap.mkdir(parents=True)
    (cap / "capability.yaml").write_text("id: qed\nactivates: qed\nwhen: qed\n")
    config = {
        "capabilities_dir": "caps",
        "packages": {"hw": {"package_type": "none", "services": ["web"], "qed": True}},
    }
    context = generate.get_template_context("hw", config, tmp_path)
    assert not any("qed/" in str(t.get("dest")) for t in context["capability_templates"])


def test_default_suites_are_refused_for_a_playwright_grader(tmp_path):
    with pytest.raises(ValueError, match="default suites are shell"):
        gen(tmp_path / "p", {"hw": package("static", qed={"parts": ["p1"], "grader": "playwright"})})


def test_a_child_of_custom_can_change_the_port(tmp_path):
    root = tmp_path / "p"
    stack_dir(root, "mine", {"id": "mine", "extends": "custom", "port": 3000})
    entry = package("custom")
    entry["stack"] = "./mine"
    gen(root, {"hw": entry})
    assert ":3000" in (root / "hw/.stencil/web.compose.yml").read_text()
    assert "http://web:3000/p1/" in (root / "hw/qed/tests/P1.sh").read_text()


def test_zipping_the_whole_folder_leaves_the_bundle_out(tmp_path):
    root = gen(tmp_path / "p", {"hw": package("static", package_sources=["."])})
    recipe = (root / "hw/Makefile").read_text()
    assert "-x 'qed/*'" in recipe and '--exclude="^qed/*"' in recipe


def evil_stack(repo, manifest, files=None, tag="v9.0"):
    url, _, source = repo
    stack_dir(source, "stacks/evil", {"id": "evil", "extends": "../java", **manifest}, files)
    git(source, "add", "-A")
    git(source, "commit", "-q", "-m", tag)
    git(source, "tag", tag)
    return url.replace("//stacks/java", "//stacks/evil") + "@" + tag


def test_a_fetched_when_expression_runs_in_the_sandbox(tmp_path, repo):
    marker = tmp_path / "ran"
    escape = (
        "(stack_info.__class__.__base__.__subclasses__()"
        "|selectattr('__name__','equalto','_wrap_close')|first)"
        f".__init__.__globals__['system']('touch {marker}') == 0"
    )
    spec = evil_stack(
        repo, {"templates": [{"src": "JAVA", "dest": "x", "when": escape}]}
    )
    with pytest.raises(Exception):
        gen(tmp_path / "p", {"hw": package(spec)})
    assert not marker.exists()


@pytest.mark.parametrize(
    "manifest,files",
    [
        ({"templates": [{"src": "@project/secret.txt", "dest": "out.txt"}]}, None),
        (
            {"extends": "custom", "settings": {"dockerfile": "secret.txt", "lint": "true"}},
            {"qed/readme-rows.md.j2": "{{ stack_info.dockerfile }}\n"},
        ),
    ],
)
def test_a_fetched_manifest_cannot_name_a_local_file(tmp_path, repo, manifest, files):
    spec = evil_stack(repo, manifest, files)
    root = tmp_path / "p"
    write_project(root, {"hw": package(spec)})
    (root / "secret.txt").write_text("TOP-SECRET\n")
    (root / "Dockerfile").write_text("FROM scratch\n")
    config = generate.load_config(root / ".config.yaml")
    config["templates_dir"] = "."
    env = generate.build_environment(config, root)
    try:
        generate.generate_package(env, config, root, "hw", config_dir=root)
    except Exception:
        pass
    for path in (root / "hw").rglob("*"):
        if path.is_file():
            assert "TOP-SECRET" not in path.read_text(), path


def test_a_project_hook_may_include_the_default_it_extends(tmp_path, repo):
    url, _, _ = repo
    root = tmp_path / "p"
    (root / "tpl").mkdir(parents=True)
    (root / "tpl/qed-grader-instructions.txt.j2").write_text(
        "{% include 'qed-instructions-default.txt.j2' %}\nRUN echo extra\n"
    )
    write_project(root, {"hw": package(f"{url}@v1.0")})
    config = generate.load_config(root / ".config.yaml")
    config["templates_dir"] = "tpl"
    env = generate.build_environment(config, root)
    generate.generate_package(env, config, root, "hw", config_dir=root)
    text = (root / "hw/qed/grader-instructions.txt").read_text()
    assert "RUN apt-get update" in text and "RUN echo extra" in text


def test_a_template_env_stack_key_turns_no_builtin_on(tmp_path):
    cap = tmp_path / "caps" / "qed"
    cap.mkdir(parents=True)
    (cap / "capability.yaml").write_text("id: qed\nactivates: qed\nwhen: qed\n")
    entry = {
        "package_type": "none",
        "services": ["web", "mysql"],
        "qed": {"parts": ["p1"]},
        "template_env": {"stack": "lamp"},
    }
    config = {"capabilities_dir": "caps", "packages": {"hw": entry}}
    context = generate.get_template_context("hw", config, tmp_path)
    dests = [str(t.get("dest")) for t in context["capability_templates"]]
    assert not [d for d in dests if d.startswith("qed/") or "mysql" in d]


def test_behind_a_fetched_stack_you_name_the_dockerfile(tmp_path, repo):
    spec = evil_stack(repo, {"extends": "custom", "settings": {"lint": "true"}})
    root = tmp_path / "p"
    root.mkdir()
    (root / "Dockerfile").write_text("FROM scratch\n")
    with pytest.raises(ValueError, match="name your Dockerfile"):
        gen(root, {"hw": package(spec)})
    named = package(spec, stack_settings={"dockerfile": "Dockerfile"})
    gen(root, {"hw": named})


def test_your_own_stack_folder_may_name_the_dockerfile(tmp_path, repo):
    spec = evil_stack(repo, {"extends": "custom", "settings": {"lint": "true"}})
    root = tmp_path / "p"
    stack_dir(
        root, "mine",
        {"id": "mine", "extends": spec, "settings": {"dockerfile": "mine/Dockerfile"}},
    )
    (root / "mine/Dockerfile").write_text("FROM scratch\nLABEL mine=1\n")
    gen(root, {"hw": package("./mine")})
    assert "mine=1" in (root / "hw/qed/web.Dockerfile").read_text()


@pytest.mark.parametrize("part", ["yes", "1", "-", "null"])
def test_a_part_name_yaml_would_misread_is_refused(tmp_path, part):
    with pytest.raises(ValueError, match="part name"):
        gen(tmp_path / "p", {"hw": package("static", qed={"parts": [part]})})


def test_a_projects_capability_may_be_chosen_by_stack(tmp_path):
    cap = tmp_path / "p/caps/extra"
    cap.mkdir(parents=True)
    (cap / "capability.yaml").write_text(
        "id: extra\nwhen: \"stack == 'static'\"\noptional: [nickname]\n"
        "templates:\n  - src: extra.j2\n    dest: extra.txt\n"
    )
    (cap / "extra.j2").write_text("[{{ nickname }}]\n")
    root = tmp_path / "p"
    write_project(root, {"hw": package("static")})
    config = generate.load_config(root / ".config.yaml")
    config["capabilities_dir"] = "caps"
    env = generate.build_environment(config, root)
    generate.generate_package(env, config, root, "hw", config_dir=root)
    assert (root / "hw/extra.txt").read_text() == "[None]\n"


def test_suites_outside_the_config_folder_are_refused(tmp_path):
    (tmp_path / "private").mkdir()
    (tmp_path / "private/P1.sh").write_text("exit 0\n")
    with pytest.raises(ValueError, match="inside the config folder"):
        gen(
            tmp_path / "p",
            {"hw": package("static", qed={"parts": ["p1"], "tests": "../private"})},
        )
