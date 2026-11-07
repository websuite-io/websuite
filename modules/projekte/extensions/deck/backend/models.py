"""
Was `projekte.deck` sich merkt.

- `ProjectBoard` (0.1): das Board eines Projekts.
- `SyncSettings`, `StackLink`, `CardLink`, `Outbox` (0.2): der Abgleich der Aufgaben mit Karten - Schalter
  und Stand, Stack je Meilenstein, Karte je Aufgabe (die Zuordnungstabelle, mit gesichert), Warteschlange.

Das Deck-Board eines Projekts - eine Zeile je Projekt, nicht am Projekt selbst: so geht es mit der
Erweiterung, und die Tabelle der Projekte bleibt, wie sie ist. Geloescht wird es mit dem Projekt.

`connection_id` leer: die erste Verbindung der Art `nextcloud` (`deck.connection_for`). `board_title` ist
der Name beim Verknuepfen - zum Anzeigen, ohne bei jedem Seitenaufruf Nextcloud zu fragen.
"""

import uuid

from django.conf import settings
from django.db import models


class ProjectBoard(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: Wer es zuletzt verknuepft hat - bleibt leer, wenn das Konto geht.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    project = models.OneToOneField("projekte.Project", on_delete=models.CASCADE, related_name="+")
    connection_id = models.CharField(max_length=36, blank=True, default="")
    board_id = models.PositiveIntegerField()
    board_title = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        db_table = "projekte_deck_boards"


# --- Abgleich der Aufgaben mit Karten (0.2) ------------------------------------------------------


class SyncSettings(models.Model):
    """
    Der Schalter „Aufgaben mit Karten abgleichen“ (eine Zeile, `pk=1`) und was der letzte Lauf getan hat.
    Aus (Vorgabe): Deck ist nur verknuepft und wird geoeffnet, wie in 0.1.
    """

    enabled = models.BooleanField(default=False)
    interval_minutes = models.PositiveIntegerField(default=5)
    last_sync_at = models.DateTimeField(null=True, blank=True)
    #: Ein Satz fuer Menschen (`DeckError`) - nie eine Antwort oder ein Pfad von Nextcloud.
    last_error = models.CharField(max_length=300, blank=True, default="")
    #: Wann zuletzt etwas schiefging - die Bremse: danach eine Weile nichts mehr im Request.
    last_error_at = models.DateTimeField(null=True, blank=True)
    last_report = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "projekte_deck_sync"

    @classmethod
    def load(cls) -> "SyncSettings":
        return cls.objects.filter(pk=1).first() or cls(pk=1)


class StackLink(models.Model):
    """Der Stack eines Meilensteins im Board des Projekts - `milestone` leer: „Ohne Meilenstein“."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey("projekte.Project", on_delete=models.CASCADE, related_name="+")
    milestone = models.ForeignKey("projekte.Milestone", null=True, blank=True, on_delete=models.CASCADE,
                                  related_name="+")
    board_id = models.PositiveIntegerField()
    stack_id = models.PositiveIntegerField()
    #: Der Name in Deck beim letzten Abgleich - ist der Meilenstein umbenannt, wird der Stack es auch.
    title = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        db_table = "projekte_deck_stacks"


class CardLink(models.Model):
    """
    Die Zuordnung Aufgabe ↔ Karte. `card_modified` (Deck, Unix-Sekunden) und `task_modified` sind die Staende
    beim letzten Abgleich: was danach neuer ist, hat sich geaendert - aendern sich beide, gewinnt das Spaetere.
    `gone`: die Karte gibt es in Deck nicht mehr - die Aufgabe bleibt, es wird keine neue Karte angelegt.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    task = models.OneToOneField("projekte.Task", on_delete=models.CASCADE, related_name="+")
    board_id = models.PositiveIntegerField()
    stack_id = models.PositiveIntegerField()
    card_id = models.PositiveIntegerField()
    card_modified = models.BigIntegerField(default=0)
    task_modified = models.DateTimeField(null=True, blank=True)
    #: Archiviert, weil die Aufgabe im Papierkorb liegt - kommt sie zurueck, die Karte auch.
    archived = models.BooleanField(default=False)
    gone = models.BooleanField(default=False)

    class Meta:
        db_table = "projekte_deck_cards"
        constraints = [models.UniqueConstraint(fields=("board_id", "card_id"), name="projekte_deck_card_once")]


class Outbox(models.Model):
    """
    Aufgaben, die nach Deck muessen - je Aufgabe hoechstens eine Zeile (was zu tun ist, sagt die Aufgabe
    selbst, wenn sie hinausgeht). Scheitert es, bleibt sie mit `attempts` und `next_try_at` (immer laengerer
    Abstand, hoechstens eine Stunde) und kommt beim naechsten Lauf wieder.
    """

    task_id = models.UUIDField(unique=True)
    project_id = models.UUIDField(db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveIntegerField(default=0)
    next_try_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        db_table = "projekte_deck_outbox"
        ordering = ("created_at",)
