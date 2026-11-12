"""Learn 0.1: Rechte-Matrix, Gliederung, Reihenfolge, Papierkorb (`docs/module/learn/roadmap/v0-1/bauplan.md`)."""

import json

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import Client

from core.backend.platform.models import Share
from core.backend.registry.rights import write_rights

from .models import PUBLISHED, LearnCourse, LearnLesson

BASE = "/api/learn"
PASSWORT = "geheim123"


@pytest.fixture(autouse=True)
def rechte(settings):
    """Die Gruppe `autoren` hat `learn.author`."""
    write_rights(settings.DATA_DIR, {"groups": {"autoren": ["learn.author"]}, "users": {}})
    yield
    (settings.DATA_DIR / "rights.json").unlink(missing_ok=True)


def konto(name, *gruppen):
    user = get_user_model().objects.create_user(name, password=PASSWORT)
    for gruppe in gruppen:
        user.groups.add(Group.objects.get_or_create(name=gruppe)[0])
    return user


@pytest.fixture
def autorin(db):
    return konto("autorin", "autoren")


@pytest.fixture
def mitschreiber(db):
    return konto("mitschreiber", "redaktion")


@pytest.fixture
def lerner(db):
    return konto("lerner", "vertrieb")


@pytest.fixture
def fremd(db):
    return konto("fremd")


def als(user) -> Client:
    client = Client()
    assert client.login(username=user.username, password=PASSWORT)
    return client


def post(client, path, body):
    return client.post(f"{BASE}{path}", data=json.dumps(body), content_type="application/json")


def patch(client, path, body):
    return client.patch(f"{BASE}{path}", data=json.dumps(body), content_type="application/json")


@pytest.fixture
def kurs(autorin):
    """Akademie, Kurs mit zwei Modulen; Modul 1: veroeffentlichte und Entwurfs-Lektion, Modul 2: nur Entwurf."""
    client = als(autorin)
    akademie = post(client, "/academies", {"title": "WebSuite"}).json()["id"]
    kurs = post(client, "/courses", {"academy": akademie, "title": "Grundlagen"}).json()["id"]
    eins = post(client, "/modules", {"course": kurs, "title": "Einführung"}).json()["id"]
    zwei = post(client, "/modules", {"course": kurs, "title": "Vertiefung"}).json()["id"]
    offen = post(client, "/lessons", {"module": eins, "title": "Willkommen"}).json()["id"]
    entwurf = post(client, "/lessons", {"module": eins, "title": "Noch nicht fertig"}).json()["id"]
    versteckt = post(client, "/lessons", {"module": zwei, "title": "Auch Entwurf"}).json()["id"]
    assert patch(client, f"/lessons/{offen}", {"status": PUBLISHED}).status_code == 200
    return {"akademie": akademie, "kurs": kurs, "eins": eins, "zwei": zwei, "offen": offen, "entwurf": entwurf,
            "versteckt": versteckt}


def teilen(kurs_id, gruppe, level=Share.READ):
    Share.objects.create(table="learn_course", row_id=kurs_id, group=gruppe, level=level)


# --- Wer sieht was -------------------------------------------------------------------------------------------------

def test_lernender_sieht_nur_veroeffentlichtes(kurs, lerner):
    teilen(kurs["kurs"], "vertrieb")
    client = als(lerner)
    baum = client.get(f"{BASE}/courses/{kurs['kurs']}/tree").json()
    assert [m["title"] for m in baum["modules"]] == ["Einführung"]  # Modul nur mit Entwurf bleibt verborgen
    assert [lesson["id"] for lesson in baum["modules"][0]["lessons"]] == [kurs["offen"]]
    assert baum["course"]["editable"] is False
    uebersicht = client.get(f"{BASE}/academies").json()
    assert uebersicht["author"] is False
    assert uebersicht["academies"][0]["courses"][0]["lessons"] == 1


def test_ohne_freigabe_nichts(kurs, fremd):
    client = als(fremd)
    assert client.get(f"{BASE}/academies").json()["academies"] == []
    assert client.get(f"{BASE}/courses/{kurs['kurs']}/tree").status_code == 404
    assert patch(client, f"/lessons/{kurs['offen']}", {"title": "x"}).status_code == 404


def test_lernender_schreibt_nicht(kurs, lerner):
    teilen(kurs["kurs"], "vertrieb")
    client = als(lerner)
    assert patch(client, f"/courses/{kurs['kurs']}", {"title": "x"}).status_code == 404
    assert post(client, "/modules", {"course": kurs["kurs"], "title": "x"}).status_code == 404
    assert patch(client, f"/lessons/{kurs['offen']}", {"title": "x"}).status_code == 404
    assert post(client, "/courses", {"academy": kurs["akademie"], "title": "x"}).status_code == 403
    assert post(client, "/academies", {"title": "x"}).status_code == 403


def test_mitschreiber_legt_im_kurs_des_besitzers_an(kurs, autorin, mitschreiber):
    teilen(kurs["kurs"], "redaktion", Share.WRITE)
    client = als(mitschreiber)
    neu = post(client, "/lessons", {"module": kurs["eins"], "title": "Von der Redaktion"})
    assert neu.status_code == 201
    lesson = LearnLesson.objects.get(pk=neu.json()["id"])
    # Gehoert dem Kursbesitzer - nach Ende der Freigabe fehlt sie nicht in dessen Sicherung.
    assert lesson.user == autorin and str(lesson.course_id) == kurs["kurs"]
    baum = client.get(f"{BASE}/courses/{kurs['kurs']}/tree").json()
    assert {lesson["id"] for m in baum["modules"] for lesson in m["lessons"]} >= {kurs["entwurf"], kurs["versteckt"]}
    # Loeschen und Teilen nur der Besitzer.
    assert client.delete(f"{BASE}/courses/{kurs['kurs']}").status_code == 403


def test_freigabe_entzogen_sieht_nichts_mehr(kurs, mitschreiber):
    teilen(kurs["kurs"], "redaktion", Share.WRITE)
    client = als(mitschreiber)
    post(client, "/lessons", {"module": kurs["eins"], "title": "Von der Redaktion"})
    Share.objects.all().delete()
    assert client.get(f"{BASE}/courses/{kurs['kurs']}/tree").status_code == 404


def test_api_db_nur_fuer_autoren(kurs, autorin, lerner):
    teilen(kurs["kurs"], "vertrieb")
    assert als(lerner).get("/api/db/learn_lesson").status_code == 403
    assert als(lerner).get("/api/db/learn_course").status_code == 403
    zeilen = als(autorin).get("/api/db/learn_lesson").json()
    assert len(zeilen) == 3


def test_api_db_setzt_nur_titel(kurs, autorin):
    client = als(autorin)
    antwort = client.patch(f"/api/db/learn_lesson?id=eq.{kurs['entwurf']}",
                           data=json.dumps({"title": "Neu", "status": PUBLISHED, "position": 99}),
                           content_type="application/json")
    lesson = LearnLesson.objects.get(pk=kurs["entwurf"])
    assert lesson.status != PUBLISHED and lesson.position != 99
    assert antwort.status_code >= 400 or lesson.title == "Neu"


def test_learn_aus_ist_404(kurs, autorin, monkeypatch):
    monkeypatch.setattr("core.backend.platform.module_gate.is_enabled", lambda name: name != "learn")
    assert als(autorin).get(f"{BASE}/academies").status_code == 404


# --- Reihenfolge -------------------------------------------------------------------------------------------------

def test_verschieben_schreibt_positionen_neu(kurs, autorin):
    client = als(autorin)
    dritte = post(client, "/lessons", {"module": kurs["eins"], "title": "Dritte"}).json()["id"]
    order = post(client, f"/lessons/{dritte}/move", {"index": 0}).json()["order"]
    assert order == [dritte, kurs["offen"], kurs["entwurf"]]
    assert list(LearnLesson.objects.filter(module_id=kurs["eins"]).values_list("position", flat=True)) == [0, 1, 2]
    # Index ausserhalb: ans Ende geklemmt.
    assert post(client, f"/lessons/{dritte}/move", {"index": 99}).json()["order"][-1] == dritte


def test_lektion_in_anderes_modul_desselben_kurses(kurs, autorin):
    client = als(autorin)
    antwort = post(client, f"/lessons/{kurs['offen']}/move", {"index": 0, "module": kurs["zwei"]}).json()
    assert antwort["order"] == [kurs["offen"], kurs["versteckt"]]
    assert list(LearnLesson.objects.filter(module_id=kurs["eins"]).values_list("pk", "position")) == [
        (LearnLesson.objects.get(pk=kurs["entwurf"]).pk, 0)]
    anderer = post(client, "/courses", {"academy": kurs["akademie"], "title": "Anderer"}).json()["id"]
    fremdes_modul = post(client, "/modules", {"course": anderer, "title": "M"}).json()["id"]
    assert post(client, f"/lessons/{kurs['offen']}/move", {"index": 0, "module": fremdes_modul}).status_code == 400


# --- Papierkorb, Akademie, Veroeffentlichen ----------------------------------------------------------------------

def test_kurs_im_papierkorb_nimmt_alles_mit_und_kommt_ans_ende(kurs, autorin, lerner):
    teilen(kurs["kurs"], "vertrieb")
    client = als(autorin)
    zweiter = post(client, "/courses", {"academy": kurs["akademie"], "title": "Zweiter"}).json()["id"]
    assert client.delete(f"{BASE}/courses/{kurs['kurs']}").status_code == 204
    assert als(lerner).get(f"{BASE}/courses/{kurs['kurs']}/tree").status_code == 404
    assert not LearnLesson.objects.filter(course_id=kurs["kurs"]).exists()
    assert LearnLesson.all_objects.filter(course_id=kurs["kurs"]).count() == 3

    antwort = client.post("/api/trash/learn_course/restore", data=json.dumps({"ids": [kurs["kurs"]]}),
                          content_type="application/json")
    assert antwort.status_code in (200, 204), antwort.content
    positionen = dict(LearnCourse.objects.values_list("pk", "position"))
    assert positionen[LearnCourse.objects.get(pk=kurs["kurs"]).pk] > positionen[LearnCourse.objects.get(pk=zweiter).pk]
    assert LearnLesson.objects.filter(course_id=kurs["kurs"]).count() == 3


def test_akademie_nur_leer_loeschen(kurs, autorin):
    client = als(autorin)
    assert client.delete(f"{BASE}/academies/{kurs['akademie']}").status_code == 409
    client.delete(f"{BASE}/courses/{kurs['kurs']}")
    # Auch ein Kurs im Papierkorb haelt sie.
    assert client.delete(f"{BASE}/academies/{kurs['akademie']}").status_code == 409


def test_veroeffentlichen_braucht_alt_text(kurs, autorin):
    LearnLesson.objects.filter(pk=kurs["entwurf"]).update(content={"schemaVersion": 1, "content": [
        {"id": "b", "type": "image", "attrs": {"media": "a" * 32, "alt": ""}}]})
    assert patch(als(autorin), f"/lessons/{kurs['entwurf']}", {"status": PUBLISHED}).status_code == 400


def test_eingaben_werden_geprueft(kurs, autorin):
    client = als(autorin)
    assert post(client, "/modules", {"course": kurs["kurs"], "title": "  "}).status_code == 400
    assert post(client, "/modules", {"course": kurs["kurs"], "title": "x" * 201}).status_code == 400
    assert patch(client, f"/lessons/{kurs['offen']}", {"status": "geheim"}).status_code == 400
    assert client.get(f"{BASE}/courses/kein-uuid/tree").status_code == 404
