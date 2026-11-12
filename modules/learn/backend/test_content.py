"""Learn 0.1 Schritt 2: Inhalt mit Revision, Medien in Lektionen, Fortschritt, Lektionsnavigation."""

import json

import pytest

from core.backend.platform.models import Media, Share

from .access import lesson_place
from .models import LearnLesson
from .test_access import (  # noqa: F401 - Fixtures
    BASE, als, autorin, fremd, kurs, lerner, mitschreiber, patch, post, rechte, teilen,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def speichern(client, lesson_id, content, revision):
    return client.put(f"{BASE}/lessons/{lesson_id}/content", data=json.dumps({"content": content, "revision": revision}),
                      content_type="application/json")


def doc(*blocks):
    return {"schemaVersion": 1, "content": list(blocks)}


def absatz(text, block_id="a"):
    return {"id": block_id, "type": "paragraph", "text": [{"text": text}]}


def bild(media_id, alt="Plan", block_id="b"):
    return {"id": block_id, "type": "image", "attrs": {"media": media_id, "alt": alt}}


def hoch(client, lesson_id):
    antwort = client.put(f"/api/core-media?place={lesson_place(lesson_id)}&name=plan.png", data=PNG,
                         content_type="application/octet-stream")
    return antwort


# --- Inhalt ---------------------------------------------------------------------------------------------------------

def test_speichern_und_laden(kurs, autorin):
    client = als(autorin)
    antwort = speichern(client, kurs["offen"], doc(absatz("Hallo")), 1)
    assert antwort.status_code == 200, antwort.content
    assert antwort.json()["revision"] == 2
    geladen = client.get(f"{BASE}/lessons/{kurs['offen']}").json()
    assert geladen["content"]["content"][0]["text"] == [{"text": "Hallo"}] and geladen["revision"] == 2
    assert geladen["editable"] is True


def test_konflikt_liefert_die_fassung_des_servers(kurs, autorin, mitschreiber):
    teilen(kurs["kurs"], "redaktion", Share.WRITE)
    assert speichern(als(mitschreiber), kurs["offen"], doc(absatz("Von der Redaktion")), 1).status_code == 200
    antwort = speichern(als(autorin), kurs["offen"], doc(absatz("Meine Fassung")), 1)
    assert antwort.status_code == 409
    data = antwort.json()
    assert data["revision"] == 2 and data["updated_by_name"] == "mitschreiber"
    assert data["content"]["content"][0]["text"] == [{"text": "Von der Redaktion"}]
    # „Meine Fassung behalten“ = erneut mit der Revision des Servers.
    assert speichern(als(autorin), kurs["offen"], doc(absatz("Meine Fassung")), 2).status_code == 200


def test_boeser_inhalt_wird_nicht_gespeichert(kurs, autorin):
    client = als(autorin)
    knopf = {"id": "k", "type": "button", "attrs": {"href": "javascript:alert(1)"}, "text": [{"text": "Los"}]}
    assert speichern(client, kurs["offen"], doc(knopf), 1).status_code == 400
    assert speichern(client, kurs["offen"], doc(bild("f" * 32)), 1).status_code == 400  # fremde Datei
    assert LearnLesson.objects.get(pk=kurs["offen"]).revision == 1


def test_lernender_speichert_nicht_und_sieht_keinen_entwurf(kurs, lerner):
    teilen(kurs["kurs"], "vertrieb")
    client = als(lerner)
    assert speichern(client, kurs["offen"], doc(absatz("x")), 1).status_code == 404
    assert client.get(f"{BASE}/lessons/{kurs['entwurf']}").status_code == 404
    assert client.get(f"{BASE}/lessons/{kurs['offen']}").json()["editable"] is False


# --- Medien ---------------------------------------------------------------------------------------------------------

def test_medien_der_lektion(kurs, autorin, lerner, fremd, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    teilen(kurs["kurs"], "vertrieb")
    autor = als(autorin)
    assert hoch(als(lerner), kurs["offen"]).status_code == 403  # Lernende laden nicht hoch
    offen_bild = hoch(autor, kurs["offen"]).json()["id"]
    entwurf_bild = hoch(autor, kurs["entwurf"]).json()["id"]
    assert speichern(autor, kurs["offen"], doc(bild(offen_bild)), 1).status_code == 200
    assert Media.objects.get(pk=offen_bild).used_at is not None
    # Eine Datei einer anderen Lektion gehoert nicht hierher.
    assert speichern(autor, kurs["offen"], doc(bild(entwurf_bild)), 2).status_code == 400

    assert als(lerner).get(f"/api/core-media/{offen_bild}").status_code == 200
    assert als(lerner).get(f"/api/core-media/{entwurf_bild}").status_code == 404
    assert als(fremd).get(f"/api/core-media/{offen_bild}").status_code == 404


def test_medien_gehen_erst_beim_endgueltigen_loeschen(kurs, autorin, lerner, django_capture_on_commit_callbacks):
    teilen(kurs["kurs"], "vertrieb")
    autor = als(autorin)
    media_id = hoch(autor, kurs["offen"]).json()["id"]
    speichern(autor, kurs["offen"], doc(bild(media_id)), 1)
    autor.delete(f"{BASE}/courses/{kurs['kurs']}")
    # Im Papierkorb: die Lektion und ihre Medien sind fuer alle weg, die Datei bleibt.
    assert als(lerner).get(f"/api/core-media/{media_id}").status_code == 404
    assert autor.get(f"{BASE}/lessons/{kurs['offen']}").status_code == 404
    assert Media.objects.filter(pk=media_id).exists()
    # Endgueltig loescht im Core nur ein Administrator (oder die Frist des Papierkorbs).
    autorin.is_staff = True
    autorin.save()
    with django_capture_on_commit_callbacks(execute=True):
        antwort = autor.post("/api/trash/learn_course/purge", data=json.dumps({"ids": [kurs["kurs"]]}),
                             content_type="application/json")
    assert antwort.status_code == 200, antwort.content
    assert not Media.objects.filter(pk=media_id).exists()


# --- Fortschritt und Navigation -------------------------------------------------------------------------------------

def test_fortschritt_je_konto(kurs, lerner, autorin):
    teilen(kurs["kurs"], "vertrieb")
    client = als(lerner)
    assert client.put(f"{BASE}/lessons/{kurs['offen']}/progress").status_code == 204
    assert client.put(f"{BASE}/lessons/{kurs['offen']}/progress").status_code == 204  # idempotent
    kurs_karte = client.get(f"{BASE}/academies").json()["academies"][0]["courses"][0]
    assert (kurs_karte["done"], kurs_karte["lessons"]) == (1, 1)
    assert als(autorin).get(f"{BASE}/academies").json()["academies"][0]["courses"][0]["done"] == 0
    assert client.put(f"{BASE}/lessons/{kurs['entwurf']}/progress").status_code == 404
    assert client.delete(f"{BASE}/lessons/{kurs['offen']}/progress").status_code == 204
    assert client.get(f"{BASE}/lessons/{kurs['offen']}").json()["done"] is False


def test_navigation_ueber_module_hinweg(kurs, autorin):
    client = als(autorin)
    erste = client.get(f"{BASE}/lessons/{kurs['offen']}").json()
    assert erste["previous"] is None and erste["next"]["id"] == kurs["entwurf"]
    assert erste["previous_module"] is None and erste["next_module"]["id"] == kurs["zwei"]
    letzte = client.get(f"{BASE}/lessons/{kurs['versteckt']}").json()
    assert letzte["previous"]["id"] == kurs["entwurf"] and letzte["next"] is None
    assert letzte["previous_module"]["id"] == kurs["eins"]


def test_navigation_fuer_lernende_nur_sichtbares(kurs, autorin, lerner):
    teilen(kurs["kurs"], "vertrieb")
    patch(als(autorin), f"/lessons/{kurs['versteckt']}", {"status": "published"})
    lektion = als(lerner).get(f"{BASE}/lessons/{kurs['offen']}").json()
    assert lektion["next"]["id"] == kurs["versteckt"]  # der Entwurf dazwischen fehlt


@pytest.fixture(autouse=True)
def _ohne_caddy(settings):
    settings.USE_X_ACCEL_REDIRECT = False
