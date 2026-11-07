"""Der Schalter fuer den Echtbetrieb: Pflichtangaben brechen den Start ab, sonst sichere Vorgaben."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHOW = "from django.conf import settings as s; print(s.DEBUG, s.SESSION_COOKIE_SECURE, s.USE_X_ACCEL_REDIRECT, s.DATABASES['default']['ENGINE'])"


def settings_with(tmp_path, **env):
    clean = {k: v for k, v in os.environ.items() if not k.startswith("MODULSTACK_")}
    clean.update({"MODULSTACK_DATA_DIR": str(tmp_path), "DJANGO_SETTINGS_MODULE": "core.backend.config.settings", **env})
    return subprocess.run([sys.executable, "-c", "import django; django.setup(); " + SHOW], cwd=ROOT, env=clean,
                          capture_output=True, text=True)


def test_ohne_schalter_wie_in_der_entwicklung(tmp_path):
    result = settings_with(tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["True", "False", "False", "django.db.backends.sqlite3"]


def test_echtbetrieb_verlangt_schluessel_und_https(tmp_path):
    ohne_schluessel = settings_with(tmp_path, MODULSTACK_ENV="prod", MODULSTACK_PUBLIC_URL="https://ws.example.org")
    assert ohne_schluessel.returncode != 0 and "MODULSTACK_SECRET_KEY" in ohne_schluessel.stderr
    ohne_https = settings_with(tmp_path, MODULSTACK_ENV="prod", MODULSTACK_SECRET_KEY="x" * 50,
                               MODULSTACK_PUBLIC_URL="http://ws.example.org")
    assert ohne_https.returncode != 0 and "MODULSTACK_PUBLIC_URL" in ohne_https.stderr


def test_echtbetrieb_mit_postgres_und_sicheren_keksen(tmp_path):
    result = settings_with(tmp_path, MODULSTACK_ENV="prod", MODULSTACK_SECRET_KEY="x" * 50,
                           MODULSTACK_PUBLIC_URL="https://ws.example.org", MODULSTACK_DB_NAME="modulstack")
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["False", "True", "True", "django.db.backends.postgresql"]


def test_ohne_https_nur_ausdruecklich(tmp_path):
    result = settings_with(tmp_path, MODULSTACK_ENV="prod", MODULSTACK_SECRET_KEY="x" * 50,
                           MODULSTACK_PUBLIC_URL="http://192.168.1.5:23817", MODULSTACK_INSECURE_HTTP="1")
    assert result.returncode == 0, result.stderr
    assert result.stdout.split()[:2] == ["False", "False"]
