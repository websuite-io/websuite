"""
Abgleich der Aufgaben mit Karten (`projekte.deck` 0.2) gegen einen Ersatz der Deck-API (`httpx.MockTransport`,
nie das Netz): anlegen, aendern, erledigen (`done` und archiviert), loeschen (archivieren, nie loeschen),
Rueckweg aus Deck, Konflikt (letzte Aenderung gewinnt), Karte weg, Fehler ohne Interna mit Wiederholung und
Bremse, „In Deck öffnen“ auf die Karte, Schalter mit frischer Anmeldung, Sicherung der Zuordnung, aus heisst aus.
"""

import json
import re
import time
from datetime import date, timedelta

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.database.trash import restore
from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from modules.projekte.public import Milestone, Project, Task

from . import sync
from .backup_io import DeckBackup
from .models import CardLink, Outbox, ProjectBoard, StackLink, SyncSettings

PASSWORD = "Richtig-2026-x"
API = "/nc/index.php/apps/deck/api/v1.0/boards/7"


class FakeDeck:
    """Ein Board 7 mit Stacks und Karten - so, wie Deck sie liefert (`with_done`: Deck ab 1.12)."""

    def __init__(self):
        self.stacks = {}
        self.cards = {}
        self.calls = []
        self.next_id = 100
        self.with_done = True
        self.fail = None  # Status, mit dem jede Anfrage scheitert

    def _id(self):
        self.next_id += 1
        return self.next_id

    def add_stack(self, title):
        sid = self._id()
        self.stacks[sid] = {"id": sid, "title": title, "order": len(self.stacks), "boardId": 7}
        return sid

    def _card_out(self, card):
        out = {k: v for k, v in card.items() if k != "done" or self.with_done}
        return out

    def _stacks(self, archived):
        return [{**s, "cards": [self._card_out(c) for c in self.cards.values()
                               if c["stackId"] == s["id"] and bool(c["archived"]) == archived and not c.get("deletedAt")]}
                for s in self.stacks.values()]

    def handler(self, request: httpx.Request):
        path, method = request.url.path, request.method
        self.calls.append((method, path))
        if self.fail:
            return httpx.Response(self.fail, text="Fehler in /var/www/nextcloud/lib SQLSTATE")
        body = json.loads(request.content) if request.content else {}
        now = int(time.time())
        if path == f"{API}/stacks" and method == "GET":
            return httpx.Response(200, json=self._stacks(False))
        if path == f"{API}/stacks/archived" and method == "GET":
            return httpx.Response(200, json=self._stacks(True))
        if path == f"{API}/stacks" and method == "POST":
            sid = self.add_stack(body["title"])
            return httpx.Response(200, json=self.stacks[sid])
        if m := re.fullmatch(rf"{API}/stacks/(\d+)", path):
            self.stacks[int(m[1])]["title"] = body["title"]
            return httpx.Response(200, json=self.stacks[int(m[1])])
        if m := re.fullmatch(rf"{API}/stacks/(\d+)/cards", path):
            cid = self._id()
            self.cards[cid] = {"id": cid, "title": body["title"], "description": body.get("description", ""),
                               "duedate": body.get("duedate"), "stackId": int(m[1]), "archived": False, "done": None,
                               "type": "plain", "owner": {"uid": "deck"}, "order": 999, "lastModified": now}
            return httpx.Response(200, json=self._card_out(self.cards[cid]))
        if m := re.fullmatch(rf"{API}/stacks/(\d+)/cards/(\d+)(/\w+)?", path):
            card = self.cards.get(int(m[2]))
            if card is None or card.get("deletedAt"):
                return httpx.Response(404, text="nicht da /var/www")
            action = m[3]
            if action is None and method == "GET":
                return httpx.Response(200, json=self._card_out(card))
            if action is None and method == "PUT":
                assert body["owner"] == "deck" and body["type"] == "plain"
                card.update(title=body["title"], description=body["description"], duedate=body["duedate"])
                if "done" in body:
                    card["done"] = body["done"]
            elif action == "/archive":
                card["archived"] = True
            elif action == "/unarchive":
                card["archived"] = False
            elif action == "/reorder":
                card["stackId"] = body["stackId"]
            card["lastModified"] = now
            return httpx.Response(200, json=self._card_out(card))
        return httpx.Response(404)

    def card_titled(self, title):
        return next(c for c in self.cards.values() if c["title"] == title)

    def writes(self):
        return [c for c in self.calls if c[0] != "GET"]


@pytest.fixture
def deck(db, monkeypatch):
    fake = FakeDeck()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example/nc", secret="app-pass",
                              options={"username": "deck"})
    return fake


@pytest.fixture
def welt(db):
    User = get_user_model()
    chefin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    anna = User.objects.create_user("anna", password=PASSWORD)
    with acting_as(chefin):
        web = Project.objects.create(user=chefin, name="Webseite", company=companies.first_company())
        entwurf = Milestone.objects.create(user=chefin, project=web, title="Entwurf")
    ProjectBoard.objects.create(project=web, board_id=7, board_title="Webseite Acme")
    return {"chefin": chefin, "anna": anna, "web": web, "entwurf": entwurf}


@pytest.fixture
def an(db):
    SyncSettings.objects.update_or_create(pk=1, defaults={"enabled": True})


def neu(welt, title="Texte schreiben", **values):
    with acting_as(welt["chefin"]):
        return Task.objects.create(user=welt["chefin"], project=welt["web"], title=title, **values)


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def test_standard_aus_nur_verknuepfen(welt, deck, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        neu(welt)
    assert SyncSettings.load().enabled is False
    assert not Outbox.objects.exists() and not CardLink.objects.exists() and deck.calls == []
    assert sync.run() == "Abgleich aus." and deck.calls == []


def test_anlegen_sofort_mit_stack_je_meilenstein(welt, deck, an, django_capture_on_commit_callbacks):
    deck.add_stack("entwurf")  # gibt es schon (gross/klein egal) - wird genommen
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt, milestone=welt["entwurf"], description="Für die Startseite", due_date=date(2026, 11, 20))
        lose = neu(welt, title="Ohne Plan")
    karte = deck.card_titled("Texte schreiben")
    assert karte["description"] == "Für die Startseite" and karte["duedate"].startswith("2026-11-20")
    assert deck.stacks[karte["stackId"]]["title"] == "entwurf"
    assert deck.stacks[deck.card_titled("Ohne Plan")["stackId"]]["title"] == "Ohne Meilenstein"
    assert ("POST", f"{API}/stacks") in deck.calls  # nur „Ohne Meilenstein“ neu
    assert sum(1 for c in deck.calls if c == ("POST", f"{API}/stacks")) == 1
    assert CardLink.objects.get(task=task).card_id == karte["id"]
    assert CardLink.objects.filter(task=lose).exists() and not Outbox.objects.exists()


def test_aendern_erledigen_verschieben_mit_done(welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
    with django_capture_on_commit_callbacks(execute=True):
        task.title, task.done, task.milestone = "Texte fertig", True, welt["entwurf"]
        task.save()
    karte = deck.card_titled("Texte fertig")
    assert karte["done"] and not karte["archived"], "Deck ab 1.12: done, nicht archiviert"
    assert deck.stacks[karte["stackId"]]["title"] == "Entwurf"
    vorher = len(deck.writes())
    with django_capture_on_commit_callbacks(execute=True):
        task.position = 5  # nichts, was Deck sieht
        task.save()
    assert len(deck.writes()) == vorher, "ohne Abweichung nichts schreiben"
    with django_capture_on_commit_callbacks(execute=True):
        task.done = False
        task.save()
    assert deck.card_titled("Texte fertig")["done"] is None


def test_erledigen_alte_deck_version_archiviert(welt, deck, an, django_capture_on_commit_callbacks):
    deck.with_done = False
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt, done=True)
    assert deck.card_titled("Texte schreiben")["archived"] is True
    with django_capture_on_commit_callbacks(execute=True):
        task.done = False
        task.save()
    assert deck.card_titled("Texte schreiben")["archived"] is False
    assert all("done" not in json.dumps(c) for c in deck.calls)


def test_loeschen_archiviert_nie_loeschen(welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
    with django_capture_on_commit_callbacks(execute=True):
        with acting_as(welt["chefin"]):
            task.delete()
    karte = deck.card_titled("Texte schreiben")
    assert karte["archived"] is True and CardLink.objects.get(task_id=task.pk).archived
    with django_capture_on_commit_callbacks(execute=True):
        restore(Task, [task.pk])
    assert karte["archived"] is False and not CardLink.objects.get(task_id=task.pk).archived
    assert not any(method == "DELETE" for method, _ in deck.calls)


def test_rueckweg_titel_und_erledigt_aus_deck(welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
    karte = deck.card_titled("Texte schreiben")
    karte.update(title="Texte (Kunde)", done="2026-10-30T10:00:00+00:00", lastModified=int(time.time()) + 60)
    deck.calls.clear()
    with django_capture_on_commit_callbacks(execute=True):
        assert "aus Deck 1" in sync.run()
    task.refresh_from_db()
    assert task.title == "Texte (Kunde)" and task.done and task.status == Task.DONE
    assert deck.writes() == [] and not Outbox.objects.exists(), "was aus Deck kommt, geht nicht zurueck"
    # Archiviert in Deck heisst auch erledigt - und wieder offen
    karte.update(done=None, archived=False, lastModified=int(time.time()) + 120)
    sync.run()
    task.refresh_from_db()
    assert not task.done


def test_konflikt_spaetere_aenderung_gewinnt(welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
    karte = deck.card_titled("Texte schreiben")
    # Beide geaendert - Deck spaeter: Deck gewinnt, auch wenn die Aufgabe noch in der Warteschlange steht.
    Task.objects.filter(pk=task.pk).update(title="hier", updated_at=timezone.now() + timedelta(seconds=5))
    Outbox.objects.create(task_id=task.pk, project_id=welt["web"].pk)
    karte.update(title="dort", lastModified=int(time.time()) + 60)
    sync.run()
    task.refresh_from_db()
    assert task.title == "dort" and karte["title"] == "dort"
    # Beide geaendert - hier spaeter: die Aufgabe gewinnt.
    karte.update(title="dort wieder", lastModified=int(time.time()) + 70)
    Task.objects.filter(pk=task.pk).update(title="hier zuletzt", updated_at=timezone.now() + timedelta(seconds=120))
    Outbox.objects.create(task_id=task.pk, project_id=welt["web"].pk)
    sync.run()
    task.refresh_from_db()
    assert task.title == "hier zuletzt" and karte["title"] == "hier zuletzt"


def test_karte_in_deck_geloescht_aufgabe_bleibt(welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
    deck.card_titled("Texte schreiben")["deletedAt"] = 1700000000
    sync.run()
    assert Task.objects.filter(pk=task.pk).exists() and CardLink.objects.get(task=task).gone
    with django_capture_on_commit_callbacks(execute=True):
        task.title = "noch da"
        task.save()
    assert sum(1 for m, p in deck.calls if m == "POST" and p.endswith("/cards")) == 1, "keine neue Karte"


def test_meilenstein_umbenannt_stack_folgt(welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        neu(welt, milestone=welt["entwurf"])
    with django_capture_on_commit_callbacks(execute=True):
        welt["entwurf"].title = "Erster Entwurf"
        welt["entwurf"].save()
    assert [s["title"] for s in deck.stacks.values()] == ["Erster Entwurf"]
    assert StackLink.objects.get().title == "Erster Entwurf"


def test_fehler_ohne_interna_wiederholung_und_bremse(welt, deck, an, django_capture_on_commit_callbacks, monkeypatch):
    deck.fail = 500
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
    item = Outbox.objects.get(task_id=task.pk)
    assert item.attempts == 1 and item.next_try_at > timezone.now()
    settings = SyncSettings.load()
    assert "500" in settings.last_error and "/var/www" not in settings.last_error and "SQL" not in item.last_error
    # Bremse: nach dem Fehler nichts mehr im Request
    deck.fail, deck.calls = None, []
    with django_capture_on_commit_callbacks(execute=True):
        neu(welt, title="Zweite")
    assert deck.calls == [] and Outbox.objects.count() == 2
    # Der Zeitplan wiederholt - die faellige gleich, die verschobene nach ihrer Wartezeit
    Outbox.objects.filter(pk=item.pk).update(next_try_at=timezone.now() - timedelta(seconds=1))
    monkeypatch.setattr(sync, "RUN_MAX", 1)
    assert "Rest beim nächsten Lauf" in sync.run()
    assert CardLink.objects.count() == 1 and Outbox.objects.count() == 1
    monkeypatch.setattr(sync, "RUN_MAX", 50)
    sync.run()
    assert CardLink.objects.count() == 2 and not Outbox.objects.exists()
    assert SyncSettings.load().last_error == ""


def test_viele_auf_einmal_nur_ein_teil_im_request(welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        for n in range(sync.IMMEDIATE_MAX + 5):
            neu(welt, title=f"Aufgabe {n}")
    assert CardLink.objects.count() == sync.IMMEDIATE_MAX and Outbox.objects.count() == 5
    sync.run()
    assert CardLink.objects.count() == sync.IMMEDIATE_MAX + 5


def test_erster_abgleich_legt_karten_fuer_vorhandene_an(welt, deck, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        neu(welt)
        neu(welt, title="Zweite")
    assert deck.calls == []
    SyncSettings.objects.update_or_create(pk=1, defaults={"enabled": True})
    assert sync.interval() == 5
    sync.run()
    assert CardLink.objects.count() == 2


def test_in_deck_oeffnen_auf_die_karte(client, welt, deck, an, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
        weg = neu(welt, title="Papierkorb")
    with acting_as(welt["chefin"]):
        weg.delete()
    login(client, welt["anna"])
    cards = client.get(f"/api/projekte/deck/projects/{welt['web'].pk}").json()["cards"]
    karte = CardLink.objects.get(task=task).card_id
    assert cards == {str(task.pk): f"https://cloud.example/nc/index.php/apps/deck/board/7/card/{karte}"}


def test_schalter_nur_admin_und_frisch_angemeldet(client, welt, deck):
    login(client, welt["anna"])
    assert client.get("/api/projekte/deck/settings").status_code == 403
    assert client.put("/api/projekte/deck/settings", data='{"enabled": true}', content_type="application/json").status_code == 403
    assert client.post("/api/projekte/deck/settings/sync").status_code == 403
    login(client, welt["chefin"])
    assert client.get("/api/projekte/deck/settings").json()["enabled"] is False
    assert client.post("/api/projekte/deck/settings/sync").status_code == 409
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    antwort = client.put("/api/projekte/deck/settings", data='{"enabled": true}', content_type="application/json")
    assert antwort.status_code == 403 and antwort.json().get("code") == "reauth_required"
    assert SyncSettings.load().enabled is False
    login(client, welt["chefin"])
    assert client.put("/api/projekte/deck/settings", data='{"enabled": "ja"}', content_type="application/json").status_code == 400
    assert client.put("/api/projekte/deck/settings", data='{"enabled": true}', content_type="application/json").json()["enabled"]
    neu(welt)
    body = client.post("/api/projekte/deck/settings/sync").json()
    assert body["run"]["state"] == "done" and CardLink.objects.count() == 1 and body["last_error"] == ""


def test_sicherung_der_zuordnung(welt, deck):
    from core.backend.platform.models import Company, CompanyMember

    erste = companies.first_company()
    erste.groups = []
    erste.save()
    cora = get_user_model().objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=cora, company=Company.objects.create(name="OpenMoto", short="OM", position=1))
    task = neu(welt)
    with acting_as(welt["chefin"]):
        fremd = Project.objects.create(user=welt["chefin"], name="Fremd", company=welt["web"].company)
        fremde = Task.objects.create(user=welt["chefin"], project=fremd, title="ohne Board")
    data = {
        "projekte_deck_cards": [
            {"task_id": str(task.pk), "board_id": 7, "stack_id": 3, "card_id": 55, "card_modified": 9},
            {"task_id": str(task.pk), "board_id": 7, "stack_id": 3, "card_id": 56},  # schon eine Karte
            {"task_id": str(fremde.pk), "board_id": 7, "stack_id": 3, "card_id": 57},  # Projekt ohne dieses Board
            {"task_id": str(task.pk), "board_id": 8, "stack_id": 3, "card_id": 58}, "kaputt",
        ],
        "projekte_deck_stacks": [
            {"project_id": str(welt["web"].pk), "milestone_id": str(welt["entwurf"].pk), "board_id": 7, "stack_id": 3,
             "title": "Entwurf"},
            {"project_id": str(welt["web"].pk), "milestone_id": None, "board_id": 9, "stack_id": 4},
        ],
    }
    assert DeckBackup().restore(cora, data, None, set()) == {
        "projekte_deck_boards": 0, "projekte_deck_cards": 0, "projekte_deck_stacks": 0}
    assert DeckBackup().restore(welt["chefin"], data, None, set()) == {
        "projekte_deck_boards": 0, "projekte_deck_cards": 1, "projekte_deck_stacks": 1}
    assert CardLink.objects.get().card_id == 55 and StackLink.objects.get().stack_id == 3
    assert {"projekte_deck_cards", "projekte_deck_stacks"} <= set(DeckBackup().tables())


def test_messpunkt(welt, deck, an, django_capture_on_commit_callbacks):
    from core.backend.registry import LOAD_CHECKS

    from .loadchecks import _project

    check = next(c for c in LOAD_CHECKS if c.name == "projekte.deck.project")
    assert check.module == "projekte.deck" and _project({}) is None
    with django_capture_on_commit_callbacks(execute=True):
        neu(welt)
    assert _project({}) == f"/api/projekte/deck/projects/{welt['web'].pk}"


def test_aus_heisst_aus(client, welt, deck, an, settings, django_capture_on_commit_callbacks):
    from core.backend.platform import schedules
    from core.backend.registry.state import ModuleState, write_state

    with django_capture_on_commit_callbacks(execute=True):
        task = neu(welt)
    deck.calls.clear()
    write_state(settings.DATA_DIR, ModuleState(("projekte",), frozenset({"projekte.deck"}), frozenset()))
    with django_capture_on_commit_callbacks(execute=True):
        task.title = "nach dem Ausschalten"
        task.save()
        with acting_as(welt["chefin"]):
            task.delete()
    assert deck.calls == [] and not Outbox.objects.exists()
    schedule = schedules.find("projekte.deck.sync")
    assert schedule.module == "projekte.deck" and not schedules.due(schedule)
    login(client, welt["chefin"])
    for antwort in (client.get("/api/projekte/deck/settings"), client.post("/api/projekte/deck/settings/sync"),
                    client.get("/api/db/projekte_deck_cards")):
        assert antwort.status_code == 404
    assert CardLink.objects.count() == 1, "die Zuordnung bleibt"
