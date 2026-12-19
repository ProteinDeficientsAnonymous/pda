from tests._paths import REPO_ROOT


def test_nginx_worker_count_is_pinned():
    assert "worker_processes 2;" in (REPO_ROOT / "Dockerfile").read_text()


def test_gunicorn_replaces_entrypoint_shell_without_uv_parent():
    last = (REPO_ROOT / "entrypoint.sh").read_text().strip().splitlines()[-1]
    assert last == "exec /app/.venv/bin/python -m config.run_gunicorn"
