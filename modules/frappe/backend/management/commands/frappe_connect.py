"""
Die Verbindung `frappe` aus einer Schluesseldatei anlegen oder nachziehen - fuer Docker.

    manage.py frappe_connect --url http://frappe-frontend:8080 --public-url https://erp.example.org \
        --key-file /run/frappe/websuite.json

Die Datei schreibt die Frappe-Instanz beim Einrichten (`modulstack-frappe`, `websuite-setup.py`):
`{"user": …, "api_key": …, "api_secret": …}`. Der Befehl laeuft bei jedem Start des Containers
(`entrypoint.sh`) und ist idempotent: gibt es die Verbindung schon mit denselben Werten, bleibt sie,
wie sie ist. Er nimmt die Verbindung, die das Modul gewaehlt hat, sonst die mit derselben Adresse,
sonst legt er eine an - und waehlt sie im Modul. Das Geheimnis landet nur in der Datenbank; die
Ausgabe nennt nie Schluessel oder Geheimnis.
"""

from __future__ import annotations

import json
from urllib.parse import urlsplit

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core.backend.platform.models import Connection

from ...models import FrappeSettings

LABEL = "Frappe"


def read_key_file(path: str) -> tuple[str, str]:
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as error:
        raise CommandError(f"Schluesseldatei {path} fehlt - ist die Frappe-Instanz schon eingerichtet?") from error
    except (OSError, ValueError) as error:
        # Nur die Art des Fehlers - der Inhalt koennte das Geheimnis sein.
        raise CommandError(f"Schluesseldatei {path} nicht lesbar ({type(error).__name__}).") from error
    if not isinstance(data, dict):
        raise CommandError(f"Schluesseldatei {path}: kein JSON-Objekt.")
    api_key, api_secret = str(data.get("api_key") or "").strip(), str(data.get("api_secret") or "").strip()
    if not api_key or not api_secret:
        raise CommandError(f"Schluesseldatei {path}: api_key oder api_secret fehlt.")
    return api_key, api_secret


def clean_url(url: str, name: str) -> str:
    url = (url or "").strip().rstrip("/")
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise CommandError(f"{name} muss mit http:// oder https:// beginnen.")
    return url


class Command(BaseCommand):
    help = "Legt die Verbindung frappe aus einer Schluesseldatei an oder zieht sie nach (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--url", required=True, help="Adresse, unter der der Server Frappe erreicht")
        parser.add_argument("--public-url", default="", help="Adresse fuer den Browser (leer: wie --url)")
        parser.add_argument("--key-file", required=True, help="JSON mit api_key und api_secret")
        parser.add_argument("--label", default=LABEL)

    def handle(self, *args, **options):
        url = clean_url(options["url"], "--url")
        public_url = clean_url(options["public_url"], "--public-url") if options["public_url"] else ""
        api_key, api_secret = read_key_file(options["key_file"])

        with transaction.atomic():
            settings = FrappeSettings.load()
            connection = None
            if settings.connection_id:
                connection = Connection.objects.filter(pk=settings.connection_id, kind="frappe").first()
            if connection is None:
                connection = Connection.objects.filter(kind="frappe", url=url).order_by("created_at").first()
            created = connection is None
            if created:
                connection = Connection(kind="frappe", label=(options["label"] or LABEL)[:100])

            wanted_options = {**(connection.options or {}), "api_key": api_key, "public_url": public_url}
            changed = created or (connection.url, connection.secret, connection.options) != (url, api_secret, wanted_options)
            if changed:
                connection.url, connection.secret, connection.options = url, api_secret, wanted_options
                connection.save()
            if settings.connection_id != str(connection.id):
                settings.connection_id = str(connection.id)
                settings.save()
                changed = True

        state = "angelegt" if created else ("aktualisiert" if changed else "unveraendert")
        self.stdout.write(f"Verbindung frappe {state}: {url}" + (f" (Browser: {public_url})" if public_url else ""))
