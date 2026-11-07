from django.apps import AppConfig


class DeckConfig(AppConfig):
    """
    Nextcloud Deck - eine Erweiterung der Projekte: je Projekt ein Board in Deck, unter „Verbindungen“
    verknuepft und von Meilenstein und Aufgabe aus geoeffnet („In Deck öffnen“).

    Das Label ist `projekte_deck`. Router, Tabellen, Sicherung, Messpunkt, die Anmeldung der Verbindungsart
    `nextcloud` (mit denselben Feldern wie Ordner, Tickets und Dashboard - eine Verbindung fuer alle) und - seit
    0.2 - der Abgleich der Aufgaben mit Karten (Zeitplan `projekte.deck.sync`, Empfaenger an `post_save` und am
    Papierkorb) gelten nur, solange sie eingeschaltet ist (`module="projekte.deck"`). Sie importiert aus dem
    Core, aus sich selbst und aus `modules/projekte/public/`.
    """

    name = "modules.projekte.extensions.deck.backend"
    label = "projekte_deck"
    verbose_name = "Projekte: Nextcloud Deck"

    def ready(self):
        from django.db.models.signals import post_save

        from core.backend.database.trash import restored, trashed
        from core.backend.registry import (
            ConnectionKind, connect_receiver, register_backup, register_connection_kind, register_load_check,
            register_router, register_schedule, register_tables,
        )

        from . import sync
        from .api import router
        from .backup_io import DeckBackup
        from .deck import MODULE, check_connection, connection_in_use
        from .loadchecks import CHECKS
        from .tables import TABLES

        register_router("/projekte/deck", router, module=MODULE, session_only=True)
        register_tables(TABLES, module=MODULE)
        register_backup(DeckBackup(), module=MODULE)
        for check in CHECKS:
            register_load_check(MODULE, check["name"], **{k: v for k, v in check.items() if k != "name"})
        # Abgleich (0.2): WebSuite → Deck sofort (Signale), Deck → WebSuite und Wiederholungen im Zeitplan.
        register_schedule("projekte.deck.sync", label="projekte.deck.schedule", every=sync.interval, job=sync.run,
                          module=MODULE)
        connect_receiver(post_save, sync.on_saved, module=MODULE, dispatch_uid="projekte_deck_saved")
        connect_receiver(trashed, sync.on_trash, module=MODULE, dispatch_uid="projekte_deck_trashed")
        connect_receiver(restored, sync.on_trash, module=MODULE, dispatch_uid="projekte_deck_restored")
        register_connection_kind(
            ConnectionKind(
                kind="nextcloud",
                label="projekte.deck.connection.nextcloud",
                fields=(
                    {"name": "url", "label": "projekte.deck.connection.url", "type": "url"},
                    {"name": "username", "label": "projekte.deck.connection.username", "type": "text"},
                    {"name": "secret", "label": "projekte.deck.connection.password", "type": "secret",
                     "open": {"path": "/settings/user/security", "label": "projekte.deck.connection.password.open"}},
                ),
                test=check_connection,
                in_use=connection_in_use,
            ),
            module=MODULE,
        )
