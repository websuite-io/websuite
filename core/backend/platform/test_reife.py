"""`manage.py reife_daten` - die Daten der Registry fuer `npm run reife` (Core 1.3.8)."""

import io
import json

from django.core.management import call_command


def test_reife_daten_gibt_die_registry_als_json_aus():
    out = io.StringIO()
    call_command("reife_daten", stdout=out)
    data = json.loads(out.getvalue())
    assert {"endpoints", "tables", "backups", "demo", "search", "imports", "load_checks", "contract",
            "server_i18n"} <= set(data)
    # Die Endpunkte des Core sind dabei, mit Methode und vollem Pfad.
    assert {"module": "core.webhooks", "method": "GET", "path": "/api/webhooks", "public": False,
            "session_only": True} in data["endpoints"]
    # Der Vertrag des Core kommt mit: ohne Anmeldung offen ist /api/health.
    assert ["GET", "/api/health"] in data["contract"]["anonymous"]
    assert all(isinstance(n, int) for n in data["server_i18n"].values())
