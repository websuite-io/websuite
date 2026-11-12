from django.apps import AppConfig


class KiConfig(AppConfig):
    """
    KI - ein Chat mit einem OpenAI-kompatiblen Dienst, unten rechts auf jeder Seite des Teams.

    Eigene Tabellen: die Unterhaltungen und Nachrichten je Konto (nur der Besitzer sieht sie) und
    die Wahl der Verbindung. Woher Adresse und Schluessel kommen, sagt ein kleines Register von
    Anbietern (`providers.py`): die Verbindung der Art `ki` und die Erweiterung
    `ki.libreworkspace` mit einem Zugang je Konto. Chatten nur mit dem Recht `ki.chat`.
    """

    name = "modules.ki.backend"
    label = "ki"
    verbose_name = "KI"

    def ready(self):
        from core.backend.registry import (
            ConnectionKind, register_backup, register_connection_kind, register_right, register_router,
            register_tables,
        )

        from .api import router
        from .backup_io import KiBackup
        from .providers import from_connection, from_only_connection, register_provider
        from .tables import TABLES

        # Nur mit Sitzung: jede Frage geht an einen fremden Dienst, ein Schluessel kommt nicht hin.
        register_router("/ki", router, module="ki", session_only=True)
        # Unterhaltungen gehen nach einem halben Jahr ohne neue Nachricht (Core 1.3.8, Aufbewahrungsfristen) -
        # einstellbar unter Einstellungen → Daten → Aufbewahrung.
        from core.backend.registry import register_retention

        from .models import Conversation

        register_retention("ki.conversations", model=Conversation, field="updated_at", days=180,
                           label="ki.retention.conversations", module="ki")
        register_right(RIGHT, module="ki")
        register_tables(TABLES, module="ki")
        register_backup(KiBackup(), module="ki")
        # Gewaehlt geht allem vor; ohne Wahl erst Libre Workspace (Erweiterung, `order=10`), dann die einzige.
        register_provider("connection", from_connection, module="ki", order=0, label=connection_label)
        register_provider("only_connection", from_only_connection, module="ki", order=100, label=connection_label)
        register_connection_kind(
            ConnectionKind(
                kind="ki",
                label="ki.connection.kind",
                fields=(
                    {"name": "url", "label": "ki.connection.url", "type": "url"},
                    {"name": "secret", "label": "ki.connection.key", "type": "secret"},
                    {"name": "model", "label": "ki.connection.model", "type": "text"},
                ),
                test=test_connection,
                in_use=connection_in_use,
            ),
            module="ki",
        )

        # Demo-Daten (KI 1.0) und Leistungstest (Core 1.3.8): Unterhaltungen der Demo-Konten, im Test 1 000 dazu.
        from core.backend.registry import register_demo_data, register_load_check

        from . import demo
        from .loadchecks import CHECKS

        # Suche über alle Module (KI 1.0): die eigenen Unterhaltungen nach Titel - nur aus der Sitzung, wie `/api/ki`.
        from core.backend.registry import register_search

        from .search import search

        register_search("ki", search, session_only=True)

        register_demo_data("ki", create=demo.create, label="ki.demo.data", order=85)
        for check in CHECKS:
            register_load_check("ki", check["name"], **{k: v for k, v in check.items() if k != "name"})


RIGHT = "ki.chat"


def connection_label() -> str:
    from core.backend.i18n import tr

    return tr("Verbindung")


def test_connection(connection) -> dict:
    """Die Pruefung der Art `ki` (Einstellungen → Verbindungen): welche Modelle der Dienst anbietet."""
    from core.backend.i18n import tr

    from .gateway import GatewayError, list_models
    from .providers import Access

    access = Access(base_url=connection.url.rstrip("/"), api_key=connection.secret, source=f"test:{connection.pk}")
    try:
        models = list_models(access, fresh=True)
    except GatewayError as error:
        return {"ok": False, "detail": str(error)}
    return {"ok": True, "detail": tr("{count} Modelle", count=len(models)), "extra": {"models": models[:200]}}


def connection_in_use(connection) -> list[str]:
    from .providers import chosen_connection

    chosen = chosen_connection()
    return ["ki.connection.usedBy"] if chosen is not None and chosen.pk == connection.pk else []
