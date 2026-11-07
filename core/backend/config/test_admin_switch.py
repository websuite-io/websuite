"""`/admin` ist im Echtbetrieb aus und nur mit `MODULSTACK_ADMIN=1` da (Sicherheits-Review 21.10.2026)."""

import importlib
import os
import subprocess
import sys

from django.urls import clear_url_caches

from core.backend.config import urls


def _reload(settings, enabled: bool):
    settings.ADMIN_ENABLED = enabled
    importlib.reload(urls)
    clear_url_caches()


def test_admin_aus_heisst_404(client, db, settings):
    try:
        _reload(settings, False)
        assert client.get("/admin/login/").status_code == 404
        assert client.get("/api/health").status_code == 200
        _reload(settings, True)
        assert client.get("/admin/login/").status_code == 200
    finally:
        _reload(settings, True)


def _admin_enabled(**env) -> str:
    code = "from core.backend.config import settings as s; print(s.ADMIN_ENABLED)"
    clean = {k: v for k, v in os.environ.items() if not k.startswith("MODULSTACK_")}
    # Die Pflichtangaben des Echtbetriebs - Werte sind fuer diesen Test egal.
    prod = {"MODULSTACK_SECRET_KEY": "x" * 60, "MODULSTACK_PUBLIC_URL": "https://ws.example.org",
            "MODULSTACK_DB_PASSWORD": "x", "MODULSTACK_DB_NAME": "x"}
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60,
                            env={**clean, **(prod if env.get("MODULSTACK_ENV") == "prod" else {}), **env})
    assert result.returncode == 0, result.stderr[-2000:]
    return result.stdout.strip()


def test_vorgabe_im_echtbetrieb_aus():
    assert _admin_enabled(MODULSTACK_ENV="prod") == "False"
    assert _admin_enabled(MODULSTACK_ENV="prod", MODULSTACK_ADMIN="1") == "True"
    assert _admin_enabled() == "True"  # Entwicklung
