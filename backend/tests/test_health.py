import json
import re

import pytest
from django.test import Client, override_settings

from tests._paths import REPO_ROOT


def _healthcheck_path() -> str:
    iac = (REPO_ROOT / ".railway" / "railway.ts").read_text()
    match = re.search(r'healthcheckPath: "([^"]+)"', iac)
    assert match, "healthcheckPath not found in .railway/railway.ts"
    return match.group(1)


@pytest.mark.unit
class TestHealth:
    def test_ok_without_touching_the_database(self):
        # no django_db mark: any query fails the test
        response = Client().get("/api/health/")

        assert response.status_code == 200
        assert response.json() == {"status": "ok"}

    def test_railway_healthcheck_passes_with_production_settings(
        self, monkeypatch, reload_settings
    ):
        monkeypatch.setenv("RAILWAY_ENVIRONMENT", "production")
        monkeypatch.setenv("SECRET_KEY", "test-secret-key")
        monkeypatch.setenv("ALLOWED_HOSTS", "example.com")
        production = reload_settings()

        with override_settings(
            ALLOWED_HOSTS=production.ALLOWED_HOSTS,
            SECURE_SSL_REDIRECT=production.SECURE_SSL_REDIRECT,
            SECURE_PROXY_SSL_HEADER=production.SECURE_PROXY_SSL_HEADER,
        ):
            response = Client().get(
                _healthcheck_path(),
                headers={"host": "healthcheck.railway.app", "x-forwarded-proto": "https"},
            )

        assert response.status_code == 200

    def test_railway_json_sets_no_healthcheck(self):
        # the cron services read this file too, and they serve no HTTP
        config = json.loads((REPO_ROOT / "railway.json").read_text())

        assert "healthcheckPath" not in config["deploy"]
