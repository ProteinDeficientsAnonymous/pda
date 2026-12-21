import configparser
import importlib.util
import json
import subprocess
import sys

import pytest

from tests._paths import REPO_ROOT

SCRIPT_PATH = REPO_ROOT / "scripts" / "run_mutation.py"


@pytest.fixture
def mod(monkeypatch):
    spec = importlib.util.spec_from_file_location("run_mutation", SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    return module


@pytest.fixture
def backend(tmp_path):
    root = tmp_path / "backend"
    for pkg in ("community", "users", "tests", "mutants"):
        (root / pkg).mkdir(parents=True)
        (root / pkg / "__init__.py").write_text("")
    (root / "templates").mkdir()
    (root / "openapi_schema.json").write_text("{}")
    return root


def _done(stdout: str) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], 0, stdout=stdout, stderr="")


def _builds_template(mod, cmd: list[str]) -> bool:
    return cmd[-1] == mod.MUTATION_DB_TEMPLATE


@pytest.mark.unit
def test_changed_backend_files_skips_tests_and_migrations(mod, monkeypatch):
    out = "backend/community/views.py\nbackend/tests/test_x.py\nbackend/users/migrations/0001.py\nbackend/a.txt\n"
    monkeypatch.setattr(mod.subprocess, "check_output", lambda *a, **k: out)
    assert mod.changed_backend_files("origin/main") == ["community/views.py"]


@pytest.mark.unit
def test_changed_backend_files_skips_management_commands_but_keeps_seed_guard(mod, monkeypatch):
    out = (
        "backend/community/views.py\n"
        "backend/community/management/commands/seed_staging.py\n"
        "backend/community/management/commands/_seed_staging_data.py\n"
        "backend/community/dev_tools/seed_guard.py\n"
    )
    monkeypatch.setattr(mod.subprocess, "check_output", lambda *a, **k: out)
    assert mod.changed_backend_files("origin/main") == [
        "community/views.py",
        "community/dev_tools/seed_guard.py",
    ]


@pytest.mark.unit
@pytest.mark.parametrize(
    ("listed", "expected"),
    [
        ("tests/test_a.py\ntests/test_b.py\n", ["tests/test_a.py", "tests/test_b.py"]),
        ("__FULL__\n", None),
        ("", None),
    ],
)
def test_affected_tests_has_no_list_for_the_full_suite(mod, monkeypatch, listed, expected):
    monkeypatch.setattr(mod.subprocess, "check_output", lambda *a, **k: listed)
    assert mod.affected_tests("origin/main") == expected


@pytest.mark.unit
def test_render_config_scopes_mutation_to_the_diff(mod, backend):
    text = mod.render_config(backend, ["users/_transitions.py"], ["tests/users/test_x.py"])
    assert text.startswith(mod.CONFIG_MARKER)
    parser = configparser.ConfigParser()
    parser.read_string(text)
    section = parser["mutmut"]
    assert section["process_isolation"] == "forkserver"
    assert section["log_to_file"] == "true"
    assert section["source_paths"].split() == ["community/", "users/"]
    assert section["only_mutate"].split() == ["users/_transitions.py"]
    assert section["also_copy"].split() == ["templates/", "manage.py", "openapi_schema.json"]
    assert "--hypothesis-seed=0" in section["pytest_add_cli_args"].split()
    assert section["pytest_add_cli_args_test_selection"].split() == ["tests/users/test_x.py"]


@pytest.mark.unit
def test_survivor_ids_parses_mutmut_results(mod):
    text = "    users._t.x_a__mutmut_3: survived\n    users._t.x_a__mutmut_4: killed\n    users._t.x_b__mutmut_1: survived\n"
    assert mod.survivor_ids(text) == ["users._t.x_a__mutmut_3", "users._t.x_b__mutmut_1"]


@pytest.mark.unit
def test_no_changed_files_skips_mutation(mod, monkeypatch, capsys):
    monkeypatch.setattr(mod, "changed_backend_files", lambda base: [])
    assert mod.main([]) == 0
    assert "No changed backend domain files" in capsys.readouterr().out


@pytest.mark.unit
def test_run_mutmut_writes_then_removes_config_and_collects_diffs(mod, monkeypatch, backend):
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")
    seen_config: list[bool] = []

    def fake_mutmut(*args):
        seen_config.append((backend / "setup.cfg").exists())
        if args[0] == "results":
            return _done("    users.x__mutmut_1: survived\n")
        return _done(f"diff of {args[1]}")

    monkeypatch.setattr(mod, "_mutmut", fake_mutmut)
    monkeypatch.setattr(mod.subprocess, "run", lambda cmd, **k: _done(""))
    survivors, diffs = mod.run_mutmut(["users/a.py"], ["tests/"])
    assert survivors == ["users.x__mutmut_1"]
    assert diffs == {"users.x__mutmut_1": "diff of users.x__mutmut_1"}
    assert seen_config == [True, True]
    assert not (backend / "setup.cfg").exists()
    assert not (backend / "mutants").exists()


@pytest.mark.unit
def test_failed_mutmut_run_fails_the_step_instead_of_passing(mod, monkeypatch, backend, capsys):
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")
    monkeypatch.setattr(
        mod.subprocess,
        "run",
        lambda cmd, **k: subprocess.CompletedProcess(cmd, 0 if _builds_template(mod, cmd) else 1),
    )
    monkeypatch.setattr(mod, "_mutmut", lambda *a: pytest.fail("results must not be read"))
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    assert mod.main(["users/a.py", "--tests", "tests/"]) == 1
    out = capsys.readouterr().out
    assert "could not run" in out
    assert "no surviving mutants" not in out
    assert "::error::" in out
    assert not (backend / "setup.cfg").exists()


@pytest.mark.unit
def test_full_suite_diff_skips_mutation_with_a_notice(mod, monkeypatch, capsys):
    monkeypatch.setattr(mod, "changed_backend_files", lambda base: ["community/views.py"])
    monkeypatch.setattr(mod, "diff_scope", lambda base, targets: {"community/views.py": None})
    monkeypatch.setattr(mod, "affected_tests", lambda base: None)
    monkeypatch.setattr(mod, "run_mutmut", lambda *a: pytest.fail("must not mutate"))
    assert mod.main(["--enforce"]) == 0
    assert "Mutation testing: skipped" in capsys.readouterr().out


@pytest.mark.unit
def test_failed_baseline_is_rerun_unmutated_and_its_failures_shown(
    mod, monkeypatch, backend, capsys
):
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")
    calls: list[tuple[list[str], dict]] = []

    def fake_run(cmd, **kwargs):
        calls.append((cmd, kwargs))
        if _builds_template(mod, cmd):
            return _done("built\n")
        if cmd[-1] == "run":
            (backend / "mutants").mkdir()
            return subprocess.CompletedProcess(cmd, 1)
        return subprocess.CompletedProcess(
            cmd, 1, stdout="FAILED tests/test_x.py::test_y\n", stderr=""
        )

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.main(["users/a.py", "--tests", "tests/test_x.py"]) == 1
    out = capsys.readouterr().out
    assert "FAILED tests/test_x.py::test_y" in out
    rerun, kwargs = calls[-1]
    assert rerun[-1] == "tests/test_x.py"
    assert "addopts=" in rerun
    assert kwargs["cwd"] == backend / "mutants"
    assert kwargs["env"]["MUTANT_UNDER_TEST"] == ""
    assert kwargs["env"]["PDA_MUTATION_DB_TEMPLATE"] == mod.MUTATION_DB_TEMPLATE
    assert not (backend / "mutants").exists()


@pytest.mark.unit
def test_run_mutmut_refuses_to_overwrite_a_hand_written_config(mod, monkeypatch, backend):
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")
    (backend / "setup.cfg").write_text("[flake8]\n")
    with pytest.raises(SystemExit, match="not overwriting"):
        mod.run_mutmut(["users/a.py"], ["tests/"])
    assert (backend / "setup.cfg").read_text() == "[flake8]\n"


@pytest.mark.unit
def test_survivors_are_reported_and_fail_only_when_enforced(mod, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(
        mod,
        "run_mutmut",
        lambda targets, tests, scope: (["m3", "m7"], {"m3": "-a\n+b", "m7": "-c\n+d"}),
    )
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    assert mod.main(["community/views.py", "--tests", "tests/test_views.py"]) == 0
    assert mod.main(["community/views.py", "--tests", "tests/test_views.py", "--enforce"]) == 1
    out = capsys.readouterr().out
    assert "2 surviving mutant(s)" in out
    assert "-c\n+d" in out
    assert "skips decorated functions" in out
    assert "2 surviving mutant(s)" in summary.read_text()


@pytest.mark.unit
def test_report_truncates_long_survivor_lists(mod):
    names = [str(i) for i in range(mod.MAX_SHOWN + 5)]
    text = mod.report(names, {})
    assert "…and 5 more" in text
    assert text.count("```diff") == mod.MAX_SHOWN


@pytest.mark.unit
def test_no_survivors_passes_when_enforced(mod, monkeypatch, capsys):
    monkeypatch.setattr(mod, "run_mutmut", lambda targets, tests, scope: ([], {}))
    assert mod.main(["community/views.py", "--tests", "tests/", "--enforce"]) == 0
    out = capsys.readouterr().out
    assert "no surviving mutants" in out
    assert "skips decorated functions" in out


@pytest.mark.unit
def test_postgres_mutants_clone_a_premigrated_template(mod, monkeypatch, backend):
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")
    monkeypatch.setattr(mod, "_mutmut", lambda *a: _done(""))
    envs: list[dict] = []

    def fake_run(cmd, **kwargs):
        if _builds_template(mod, cmd):
            assert kwargs["env"]["DJANGO_SETTINGS_MODULE"] == "config.settings"
            return _done("built\n")
        envs.append(kwargs["env"])
        return _done("")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    mod.run_mutmut(["users/a.py"], ["tests/"])
    assert [e["PDA_MUTATION_DB_TEMPLATE"] for e in envs] == [mod.MUTATION_DB_TEMPLATE]


@pytest.mark.unit
def test_non_postgres_mutants_run_without_a_template(mod, monkeypatch, backend):
    monkeypatch.delenv("PDA_MUTATION_DB_TEMPLATE", raising=False)
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod.subprocess, "run", lambda cmd, **k: _done(""))
    assert "PDA_MUTATION_DB_TEMPLATE" not in mod.mutation_env()


@pytest.mark.unit
def test_failed_template_build_reports_instead_of_mutating(mod, monkeypatch, backend, capsys):
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")

    def fake_run(cmd, **kwargs):
        assert _builds_template(mod, cmd), "mutmut must not start"
        return subprocess.CompletedProcess(cmd, 1, stdout="", stderr="migration 0042 broke\n")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    assert mod.main(["users/a.py", "--tests", "tests/"]) == 1
    out = capsys.readouterr().out
    assert "migrating the template test database failed" in out
    assert "migration 0042 broke" in out
    assert not (backend / "setup.cfg").exists()


SOURCE = """\
import os

LIMIT = 3


def plain(x):
    return x + 1


@decorated
def endpoint(request):
    return 1


class Thing:
    size = 2

    def method(self):
        # a comment
        return self.size

    async def other(self):
        return 0
"""


@pytest.mark.unit
@pytest.mark.parametrize(
    ("lines", "expected"),
    [
        ({7}, {"x_plain"}),
        ({10, 12}, {"x_endpoint"}),
        ({19, 20, 23}, {"xǁThingǁmethod", "xǁThingǁother"}),
        ({1, 2, 5, 21}, set()),
        ({3}, None),
        ({16}, None),
        ({99}, set()),
    ],
)
def test_changed_units_maps_lines_to_their_function(mod, lines, expected):
    assert mod.changed_units(SOURCE, lines) == expected


BEFORE = """\
import os

LIMIT = 3


def f():
    return 1


def g():
    # guard
    check()
    return 1


def h():
    return '''
# one
'''
"""
F_CHANGED = BEFORE.replace("return 1", "return 2", 1)


def _git(repo, *args: str) -> str:
    cmd = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args]
    return subprocess.run(cmd, cwd=repo, check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def scope_of(mod, monkeypatch, tmp_path):
    """Commit BEFORE, then the given text, in a real repo; return the file's scope."""
    (tmp_path / "backend/users").mkdir(parents=True)
    monkeypatch.setattr(mod, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(mod, "BACKEND", tmp_path / "backend")
    _git(tmp_path, "init", "-q")

    def scope(after: str, name: str = "a.py", before: str = BEFORE) -> set[str] | None:
        for text in (before, after):
            (tmp_path / "backend/users" / name).write_text(text, encoding="utf-8")
            _git(tmp_path, "add", ".")
            _git(tmp_path, "commit", "-qm", "x")
        targets = mod.changed_backend_files("HEAD^")
        assert targets == [f"users/{name}"]
        return mod.diff_scope("HEAD^", targets)[f"users/{name}"]

    return scope


@pytest.mark.unit
@pytest.mark.parametrize(
    ("after", "expected"),
    [
        (F_CHANGED, {"x_f"}),
        (BEFORE.replace("LIMIT = 3", "LIMIT = 4"), None),
        (BEFORE.replace("    check()\n", ""), {"x_g"}),
        (BEFORE.replace("# one", "# two"), {"x_h"}),
        (BEFORE.replace("import os", "import re").replace("# guard", "# note"), set()),
        ("def e():\n    return '''\n++ b/x.py\n'''\n\n\n" + F_CHANGED, {"x_e", "x_f"}),
    ],
    ids=["function", "constant", "deletion", "hash-in-string", "import-comment", "fake-header"],
)
def test_diff_scope_reads_real_diffs(scope_of, after, expected):
    assert scope_of(after) == expected


@pytest.mark.unit
@pytest.mark.parametrize("name", ["a.py", "sp ace.py", "café.py"])
def test_diff_scope_ignores_path_quoting_and_prefix_config(scope_of, tmp_path, name):
    _git(tmp_path, "config", "diff.noprefix", "true")
    assert scope_of(F_CHANGED, name) == {"x_f"}


@pytest.mark.unit
def test_changed_file_without_hunks_is_mutated_whole(scope_of, tmp_path):
    (tmp_path / ".git/info").mkdir(exist_ok=True)
    (tmp_path / ".git/info/attributes").write_text("*.py -diff\n")
    assert scope_of(F_CHANGED) is None


@pytest.mark.unit
def test_scoped_mutants_keeps_changed_functions_and_whole_files(mod):
    listed = {
        "users/a.py": [
            "users.a.x_plain__mutmut_1",
            "users.a.x_plainer__mutmut_1",
            "users.a.xǁTǁ__init____mutmut_2",
        ],
        "users/b.py": ["users.b.x_f__mutmut_1"],
    }
    scope = {"users/a.py": {"x_plain", "xǁTǁ__init__"}, "users/b.py": None}
    assert mod.scoped_mutants(listed, scope) == [
        "users.a.x_plain__mutmut_1",
        "users.a.xǁTǁ__init____mutmut_2",
        "users.b.x_f__mutmut_1",
    ]


@pytest.mark.unit
def test_main_drops_files_whose_changes_hold_no_code(mod, monkeypatch, capsys):
    monkeypatch.setattr(mod, "changed_backend_files", lambda base: ["users/a.py"])
    monkeypatch.setattr(mod, "diff_scope", lambda base, targets: {"users/a.py": set()})
    monkeypatch.setattr(mod, "affected_tests", lambda base: pytest.fail("must not select tests"))
    assert mod.main([]) == 0
    assert "No changed backend domain files" in capsys.readouterr().out


@pytest.mark.unit
def test_explicit_paths_mutate_whole_files(mod, monkeypatch):
    monkeypatch.setattr(mod, "diff_scope", lambda *a: pytest.fail("explicit paths are not scoped"))
    seen: list = []
    monkeypatch.setattr(
        mod, "run_mutmut", lambda targets, tests, scope: seen.append(scope) or ([], {})
    )
    assert mod.main(["users/a.py", "--tests", "tests/"]) == 0
    assert seen == [None]


def _scoped_run(mod, monkeypatch, backend, listed: dict) -> list[list[str]]:
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")
    monkeypatch.setattr(mod, "_mutmut", lambda *a: _done(""))
    calls: list[list[str]] = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        if mod.LIST_MUTANTS in cmd:
            return _done(json.dumps(listed))
        return _done("")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    return calls


@pytest.mark.unit
def test_run_mutmut_runs_only_the_scoped_mutants(mod, monkeypatch, backend):
    listed = {"users/a.py": ["users.a.x_f__mutmut_1", "users.a.x_g__mutmut_1"]}
    calls = _scoped_run(mod, monkeypatch, backend, listed)
    assert mod.run_mutmut(["users/a.py"], ["tests/"], {"users/a.py": {"x_f"}}) == ([], {})
    run = next(c for c in calls if c[: len(mod.MUTMUT) + 1] == [*mod.MUTMUT, "run"])
    assert run[len(mod.MUTMUT) + 1 :] == ["users.a.x_f__mutmut_1"]
    assert not (backend / "setup.cfg").exists()


@pytest.mark.unit
def test_scope_without_mutants_skips_mutmut(mod, monkeypatch, backend, capsys):
    listed = {"users/a.py": ["users.a.x_g__mutmut_1"]}
    calls = _scoped_run(mod, monkeypatch, backend, listed)
    monkeypatch.setattr(mod, "changed_backend_files", lambda base: ["users/a.py"])
    monkeypatch.setattr(mod, "diff_scope", lambda base, targets: {"users/a.py": {"x_endpoint"}})
    assert mod.main(["--tests", "tests/", "--enforce"]) == 0
    assert "no mutants in the changed functions" in capsys.readouterr().out
    assert len(calls) == 1
    assert not (backend / "setup.cfg").exists()


@pytest.mark.unit
def test_failed_mutant_listing_reports_instead_of_mutating(mod, monkeypatch, backend, capsys):
    monkeypatch.setattr(mod, "BACKEND", backend)
    monkeypatch.setattr(mod, "CONFIG", backend / "setup.cfg")
    monkeypatch.setattr(
        mod.subprocess,
        "run",
        lambda cmd, **k: subprocess.CompletedProcess(cmd, 1, stdout="", stderr="libcst broke\n"),
    )
    monkeypatch.setattr(mod, "changed_backend_files", lambda base: ["users/a.py"])
    monkeypatch.setattr(mod, "diff_scope", lambda base, targets: {"users/a.py": {"x_f"}})
    assert mod.main(["--tests", "tests/"]) == 1
    out = capsys.readouterr().out
    assert "listing mutants failed" in out
    assert "libcst broke" in out
    assert not (backend / "setup.cfg").exists()
