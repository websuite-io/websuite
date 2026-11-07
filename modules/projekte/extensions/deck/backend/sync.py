"""
Der Abgleich der Aufgaben mit Karten in Nextcloud Deck (`projekte.deck` 0.2) - nur, wenn der Schalter in den
Einstellungen an ist (`SyncSettings.enabled`, Vorgabe aus) und das Projekt ein Board hat.

**Aufbau im Board:** je Meilenstein ein Stack mit seinem Namen (gibt es einen Stack dieses Namens, wird er
genommen, sonst angelegt; benennt man den Meilenstein um, folgt der Stack), Aufgaben ohne Meilenstein in
„Ohne Meilenstein“. Je Aufgabe eine Karte mit Titel, Beschreibung und Frist; erledigt ist sie mit `done`
(Deck ab 1.12) oder archiviert (aeltere Versionen, `deck.knows_done`).

**WebSuite → Deck sofort:** jede gespeicherte Aufgabe (`post_save`) und jede, die in den Papierkorb geht oder
zurueckkommt (`trashed`, `restored`), kommt in die Warteschlange (`Outbox`, je Aufgabe eine Zeile) und geht
nach dem Commit hinaus - im Request hoechstens `IMMEDIATE_MAX` Aufgaben mit kurzer Zeitgrenze, der Rest im
Zeitplan. Eine Aufgabe im Papierkorb archiviert ihre Karte; geloescht wird in Deck nie etwas.

**Deck → WebSuite per Zeitplan** (`projekte.deck.sync`): Titel und Erledigt-Stand der verknuepften Karten.
Eine Karte, die es nicht mehr gibt, loest nur die Zuordnung (`gone`) - die Aufgabe bleibt, und es entsteht
keine neue Karte. Neue Karten in Deck werden keine Aufgaben.

**Konflikte:** `CardLink` merkt sich beide Staende beim letzten Abgleich. Hat sich nur eine Seite geaendert,
gilt sie; haben sich beide geaendert, gewinnt die spaetere Aenderung (`lastModified` der Karte gegen
`updated_at` der Aufgabe).

**Robust:** Fehler der Gegenseite stehen als Satz ohne Interna am Schalter (`SyncSettings.last_error`). Eine
Aufgabe, die nicht hinausging, bleibt in der Warteschlange und wird wiederholt, mit wachsendem Abstand
(`backoff`, hoechstens eine Stunde). Die Bremse: je Lauf hoechstens `RUN_MAX` Aufgaben, und nach einem Fehler
`PAUSE` lang nichts im Request - dann nur noch der Zeitplan.
"""

from __future__ import annotations

import logging
import time
from contextvars import ContextVar
from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from core.backend.i18n import tr
from core.backend.registry.state import is_enabled
from modules.projekte.public import Milestone, Task

from .deck import MODULE, Board, DeckApiError, DeckError, card_done, connection_for, knows_done, modified
from .models import CardLink, Outbox, ProjectBoard, StackLink, SyncSettings

log = logging.getLogger(__name__)

#: So viele Aufgaben gehen gleich nach dem Speichern hinaus (im Request) - der Rest im Zeitplan.
IMMEDIATE_MAX = 10
#: So viele Aufgaben je Lauf des Zeitplans - die Bremse fuer grosse Projekte und den ersten Abgleich.
RUN_MAX = 200
#: Nach einem Fehler so lange nichts im Request - Nextcloud soll nicht bei jedem Klick warten lassen.
PAUSE = timedelta(minutes=5)
#: Zeitgrenzen: im Request kurz, im Zeitplan laenger.
IMMEDIATE_TIMEOUT = 8
RUN_TIMEOUT = 20

#: Projekte, fuer die schon ein `soon` nach dem Commit wartet (mit Zeitpunkt) - viele Aufgaben in einem Zug
#: (Vorlage, Import) loesen so nur einen Versuch aus, nicht einen je Aufgabe. Rollt die Transaktion zurueck,
#: verfaellt der Eintrag nach einer Minute.
_waiting: dict = {}

#: Was der Abgleich selbst an Aufgaben schreibt (Titel, Stand aus Deck), geht nicht zurueck nach Deck.
importing: ContextVar[bool] = ContextVar("projekte_deck_importing", default=False)


class Brake(Exception):
    """Genug fuer diesen Lauf - der Rest kommt beim naechsten."""


def enabled() -> bool:
    return is_enabled(MODULE) and SyncSettings.load().enabled


def no_stack_title() -> str:
    return tr("Ohne Meilenstein")


def backoff(attempts: int) -> timedelta:
    """1, 2, 4, 8 … Minuten, hoechstens eine Stunde."""
    return timedelta(minutes=min(60, 2 ** max(0, attempts - 1)))


# --- In die Warteschlange --------------------------------------------------------------------------


def enqueue(tasks: list[tuple]) -> None:
    """`[(task_id, project_id)]` in die Warteschlange - nur Projekte mit Board, und nur bei „an“."""
    if importing.get() or not tasks or not enabled():
        return
    boards = set(ProjectBoard.objects.filter(project_id__in={p for _, p in tasks}).values_list("project_id", flat=True))
    projects = set()
    for task_id, project_id in tasks:
        if project_id not in boards:
            continue
        Outbox.objects.update_or_create(task_id=task_id, defaults={
            "project_id": project_id, "attempts": 0, "next_try_at": None, "last_error": ""})
        projects.add(project_id)
    now = time.monotonic()
    for project_id in projects:
        if now - _waiting.get(project_id, -120.0) < 60:
            continue
        _waiting[project_id] = now
        transaction.on_commit(lambda pk=project_id: soon(pk))


def soon(project_id) -> None:
    """Gleich nach dem Commit: dieses Projekt hinaus - ausser die Bremse ist gezogen. Wirft nie."""
    _waiting.pop(project_id, None)
    settings = SyncSettings.load()
    if not settings.enabled or not is_enabled(MODULE):
        return
    if settings.last_error_at and timezone.now() - settings.last_error_at < PAUSE:
        return  # nach einem Fehler nur noch der Zeitplan
    link = ProjectBoard.objects.filter(project_id=project_id).first()
    if link is None:
        return
    try:
        target = Target(link, budget=[IMMEDIATE_MAX], timeout=IMMEDIATE_TIMEOUT)
        target.rename_stacks()
        target.flush()
    except Brake:
        return
    except DeckError as error:
        note_error(str(error))
    except Exception:  # noqa: BLE001 - der Request des Nutzers soll daran nie scheitern
        log.exception("Abgleich mit Deck (Projekt %s) gescheitert", project_id)
        note_error(tr("Der Abgleich ist gescheitert."))


def note_error(message: str) -> None:
    now = timezone.now()
    SyncSettings.objects.update_or_create(pk=1, defaults={"last_error": message[:300], "last_error_at": now})


# --- Ein Projekt -----------------------------------------------------------------------------------


class Target:
    """Ein Projekt mit seinem Board - Stacks und Karten anlegen, aendern, holen."""

    def __init__(self, link: ProjectBoard, *, budget: list[int], timeout: float):
        connection = connection_for(link.connection_id)
        if connection is None:
            raise DeckError(tr("Keine Verbindung zu Nextcloud – unter Einstellungen → Verbindungen anlegen."))
        self.board = Board(connection, link.board_id, timeout=timeout)
        self.board_id = int(link.board_id)
        self.project_id = link.project_id
        self.budget = budget
        self._stacks: list[dict] | None = None
        self.report = {"created": 0, "updated": 0, "archived": 0, "pulled": 0, "gone": 0, "failed": 0}

    def spend(self) -> None:
        if self.budget[0] <= 0:
            raise Brake()
        self.budget[0] -= 1

    def deck_stacks(self) -> list[dict]:
        if self._stacks is None:
            self._stacks = self.board.stacks()
        return self._stacks

    # --- Stacks ---

    def stack_for(self, milestone) -> int:
        """Der Stack des Meilensteins (oder „Ohne Meilenstein“) - gemerkt, sonst gesucht, sonst angelegt."""
        links = StackLink.objects.filter(project_id=self.project_id, board_id=self.board_id)
        links = links.filter(milestone=milestone) if milestone is not None else links.filter(milestone__isnull=True)
        found = links.first()
        if found is not None:
            return found.stack_id
        title = milestone.title if milestone is not None else no_stack_title()
        existing = next((s for s in self.deck_stacks() if s["title"].strip().lower() == title.strip().lower()), None)
        if existing is None:
            created = self.board.create_stack(title, order=len(self.deck_stacks()))
            if not str(created.get("id", "")).isdigit():
                raise DeckApiError(tr("Deck hat den Stack nicht angelegt."))
            existing = {"id": int(created["id"]), "title": title, "order": len(self.deck_stacks()), "cards": []}
            self.deck_stacks().append(existing)
        StackLink.objects.create(project_id=self.project_id, milestone=milestone, board_id=self.board_id,
                                 stack_id=existing["id"], title=title[:200])
        return existing["id"]

    def forget_stack(self, stack_id: int) -> None:
        StackLink.objects.filter(project_id=self.project_id, board_id=self.board_id, stack_id=stack_id).delete()
        self._stacks = None

    def rename_stacks(self) -> None:
        """Umbenannte Meilensteine: der Stack bekommt den neuen Namen."""
        links = [s for s in StackLink.objects.filter(project_id=self.project_id, board_id=self.board_id,
                                                     milestone__isnull=False).select_related("milestone")
                 if not s.milestone.in_trash and s.milestone.title != s.title]
        for link in links:
            stack = next((s for s in self.deck_stacks() if s["id"] == link.stack_id), None)
            if stack is None:
                link.delete()  # in Deck geloescht - beim naechsten Mal neu gesucht oder angelegt
                continue
            self.spend()
            self.board.rename_stack(link.stack_id, link.milestone.title, stack["order"])
            StackLink.objects.filter(pk=link.pk).update(title=link.milestone.title[:200])

    # --- Warteschlange ---

    def flush(self) -> int:
        """Die faelligen Aufgaben dieses Projekts hinaus. Ein Fehler der Verbindung bricht ab, einer der Karte nicht."""
        now = timezone.now()
        due = Outbox.objects.filter(project_id=self.project_id).filter(Q(next_try_at__isnull=True) | Q(next_try_at__lte=now))
        sent = 0
        for item in due:
            self.spend()
            try:
                self.push(item.task_id)
            except DeckApiError as error:
                attempts = item.attempts + 1
                Outbox.objects.filter(pk=item.pk).update(attempts=attempts, next_try_at=timezone.now() + backoff(attempts),
                                                         last_error=str(error)[:300])
                self.report["failed"] += 1
                if error.status is None or error.status in (401, 403) or error.status >= 500:
                    raise  # Nextcloud nicht da oder Zugang falsch - der Rest wartet
                continue
            Outbox.objects.filter(pk=item.pk).delete()
            sent += 1
        return sent

    def enqueue_missing(self) -> None:
        """Aufgaben ohne Karte (erster Abgleich, neues Board) - in die Warteschlange, die Bremse zaehlt beim Senden."""
        linked = CardLink.objects.filter(task__project_id=self.project_id, board_id=self.board_id).values("task_id")
        waiting = Outbox.objects.filter(project_id=self.project_id).values("task_id")
        missing = (Task.objects.filter(project_id=self.project_id).exclude(pk__in=linked).exclude(pk__in=waiting)
                   .values_list("pk", flat=True)[:RUN_MAX])
        Outbox.objects.bulk_create([Outbox(task_id=pk, project_id=self.project_id) for pk in missing],
                                   ignore_conflicts=True)

    # --- Eine Aufgabe hinaus ---

    def push(self, task_id) -> str:
        task = Task.all_objects.select_related("milestone", "project").filter(pk=task_id).first()
        if task is None:
            return "skip"  # endgueltig geloescht - die Zuordnung ging mit
        link = CardLink.objects.filter(task_id=task.pk).first()
        if link is not None and link.board_id != self.board_id:
            link.delete()  # anderes Board gewaehlt - die alte Karte bleibt, wie sie ist
            link = None
        if link is not None and link.gone:
            return "skip"
        if task.in_trash or task.project.in_trash:
            if link is None or link.archived:
                return "skip"
            card = self.board.archive_card(link.stack_id, link.card_id, True)
            CardLink.objects.filter(pk=link.pk).update(archived=True, card_modified=max(modified(card), link.card_modified))
            self.report["archived"] += 1
            return "archived"
        milestone = task.milestone if task.milestone_id and not task.milestone.in_trash else None
        values = values_of(task)
        if link is None:
            return self._create(task, milestone, values)
        card = self._card(link)
        if card is None:
            return "gone"
        if link.archived:
            card = self.board.archive_card(link.stack_id, link.card_id, False) or card
            link.archived = False
        deck_changed = modified(card) > link.card_modified
        task_changed = link.task_modified is None or task.updated_at > link.task_modified
        if deck_changed and (not task_changed or modified(card) > task.updated_at.timestamp()):
            apply_card(task, card, link)  # in Deck spaeter geaendert - Deck gewinnt
            self.report["pulled"] += 1
            return "pulled"
        stack_id = self.stack_for(milestone)
        if stack_id != link.stack_id:
            self.board.move_card(link.stack_id, link.card_id, stack_id)
            link.stack_id = stack_id
        with_done = knows_done(card)
        if differs(card, values, done=task.done if with_done else None):
            if with_done:
                values = {**values, "done": timezone.now().isoformat() if task.done else None}
            card = self.board.update_card(stack_id, card, values) or card
        if not with_done and bool(card.get("archived")) != task.done:
            card = self.board.archive_card(stack_id, link.card_id, task.done) or card
        link.card_modified = max(modified(card), link.card_modified)
        link.task_modified = task.updated_at
        link.save()
        self.report["updated"] += 1
        return "updated"

    def _create(self, task, milestone, values) -> str:
        stack_id = self.stack_for(milestone)
        try:
            card = self.board.create_card(stack_id, values)
        except DeckApiError as error:
            if error.status != 404:
                raise
            self.forget_stack(stack_id)  # Stack in Deck geloescht - einmal neu
            stack_id = self.stack_for(milestone)
            card = self.board.create_card(stack_id, values)
        if not str(card.get("id", "")).isdigit():
            raise DeckApiError(tr("Deck hat die Karte nicht angelegt."))
        if task.done:
            if knows_done(card):
                card = self.board.update_card(stack_id, card, {**values, "done": timezone.now().isoformat()}) or card
            else:
                card = self.board.archive_card(stack_id, int(card["id"]), True) or card
        CardLink.objects.create(task=task, board_id=self.board_id, stack_id=stack_id, card_id=int(card["id"]),
                                card_modified=modified(card), task_modified=task.updated_at)
        self.report["created"] += 1
        return "created"

    def _card(self, link: CardLink) -> dict | None:
        """Die Karte - in Deck verschoben: im Board gesucht; nicht mehr da: `gone`, die Aufgabe bleibt."""
        try:
            return self.board.card(link.stack_id, link.card_id)
        except DeckApiError as error:
            if error.status != 404:
                raise
        for archived in (False, True):
            for stack in self.board.stacks(archived=archived):
                for card in stack["cards"]:
                    if int(card["id"]) == link.card_id:
                        CardLink.objects.filter(pk=link.pk).update(stack_id=stack["id"])
                        link.stack_id = stack["id"]
                        return card
        CardLink.objects.filter(pk=link.pk).update(gone=True)
        self.report["gone"] += 1
        return None

    # --- Deck → WebSuite ---

    def pull(self) -> None:
        links = list(CardLink.objects.filter(task__project_id=self.project_id, board_id=self.board_id, gone=False)
                     .select_related("task"))
        if not links:
            return
        cards: dict[int, tuple[dict, int]] = {}
        for archived in (False, True):
            for stack in self.board.stacks(archived=archived):
                for card in stack["cards"]:
                    cards[int(card["id"])] = (card, stack["id"])
        for link in links:
            found = cards.get(link.card_id)
            if found is None:
                CardLink.objects.filter(pk=link.pk).update(gone=True)
                self.report["gone"] += 1
                continue
            card, stack_id = found
            if stack_id != link.stack_id:
                CardLink.objects.filter(pk=link.pk).update(stack_id=stack_id)
                link.stack_id = stack_id
            if link.archived or modified(card) <= link.card_modified or link.task.in_trash:
                continue
            task = link.task
            task_changed = link.task_modified is None or task.updated_at > link.task_modified
            if task_changed and task.updated_at.timestamp() >= modified(card):
                continue  # hier spaeter geaendert - geht mit der Warteschlange hinaus
            apply_card(task, card, link)
            self.report["pulled"] += 1


def values_of(task) -> dict:
    return {"title": task.title, "description": task.description or "",
            "duedate": f"{task.due_date.isoformat()}T12:00:00+00:00" if task.due_date else None}


def differs(card: dict, values: dict, *, done: bool | None) -> bool:
    """Weicht die Karte ab? `done` nur, wenn Deck es kennt (sonst gilt archiviert, eigens gesetzt)."""
    due = str(card.get("duedate") or "")[:10] or None
    want = (values["duedate"] or "")[:10] or None
    if str(card.get("title") or "") != values["title"][:255] or str(card.get("description") or "") != values["description"]:
        return True
    if due != want:
        return True
    return done is not None and bool(card.get("done")) != done


def apply_card(task, card: dict, link: CardLink) -> None:
    """Titel und Erledigt-Stand aus Deck an die Aufgabe - ohne dass es zurueck nach Deck geht."""
    title = str(card.get("title") or "").strip()[:300]
    done = card_done(card)
    changed = False
    if title and title != task.title:
        task.title = title
        changed = True
    if done != bool(task.done):
        task.done = done
        changed = True
    if changed:
        token = importing.set(True)
        try:
            task.save()
        finally:
            importing.reset(token)
    CardLink.objects.filter(pk=link.pk).update(card_modified=modified(card), task_modified=task.updated_at,
                                               stack_id=link.stack_id)


# --- Der Lauf --------------------------------------------------------------------------------------


def run() -> str:
    """Die Aufgabe `projekte.deck.sync`: je Projekt mit Board Stacks benennen, Warteschlange, holen."""
    settings = SyncSettings.load()
    if not settings.enabled:
        return "Abgleich aus."
    budget = [RUN_MAX]
    total = {"created": 0, "updated": 0, "archived": 0, "pulled": 0, "gone": 0, "failed": 0}
    errors: list[str] = []
    braked = False
    for link in ProjectBoard.objects.filter(project__deleted_at__isnull=True).order_by("created_at"):
        target = None
        try:
            target = Target(link, budget=budget, timeout=RUN_TIMEOUT)
            target.rename_stacks()
            target.enqueue_missing()
            target.flush()
            target.pull()
        except Brake:
            braked = True
        except DeckError as error:
            if str(error) not in errors:
                errors.append(str(error))
        except Exception:  # noqa: BLE001 - ein kaputtes Projekt haelt die anderen nicht auf
            log.exception("Abgleich mit Deck (Projekt %s) gescheitert", link.project_id)
            message = tr("Der Abgleich ist gescheitert.")
            if message not in errors:
                errors.append(message)
        if target is not None:
            for key in total:
                total[key] += target.report[key]
        if braked:
            break
    now = timezone.now()
    message = " · ".join(errors)[:300]
    SyncSettings.objects.update_or_create(pk=1, defaults={
        "last_sync_at": now, "last_error": message, "last_error_at": now if errors else None,
        "last_report": {**total, "braked": braked}})
    if errors:
        raise DeckError(message)
    return (f"neu {total['created']} · geändert {total['updated']} · aus Deck {total['pulled']} · "
            f"archiviert {total['archived']}" + (" · Rest beim nächsten Lauf" if braked else ""))


def interval() -> int:
    """Wie oft der Zeitplan laeuft: aus oder ohne Board nie; wartet etwas, jede Minute."""
    try:
        settings = SyncSettings.load()
        if not settings.enabled or not ProjectBoard.objects.exists():
            return 0
        now = timezone.now()
        if Outbox.objects.filter(Q(next_try_at__isnull=True) | Q(next_try_at__lte=now)).exists():
            return 1
        return max(1, settings.interval_minutes)
    except Exception:  # noqa: BLE001 - Tabelle noch nicht angelegt (vor der Migration)
        return 0


# --- Signale (verbunden mit `connect_receiver(..., module="projekte.deck")`) -----------------------


def on_saved(sender, instance, raw=False, **kwargs) -> None:
    if raw:
        return
    if sender is Task:
        enqueue([(instance.pk, instance.project_id)])
    elif sender is Milestone:
        if StackLink.objects.filter(milestone_id=instance.pk).exclude(title=instance.title).exists() and enabled():
            transaction.on_commit(lambda pk=instance.project_id: soon(pk))


def on_trash(sender, ids, **kwargs) -> None:
    """In den Papierkorb (Karte archivieren) oder zurueck (Karte wieder holen)."""
    if sender is not Task:
        return
    rows = Task.all_objects.filter(pk__in=ids).values_list("pk", "project_id")
    enqueue(list(rows))
