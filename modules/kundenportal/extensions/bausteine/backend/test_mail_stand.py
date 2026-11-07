"""
Bausteine im Portal (30.10.2026): die Mail an die Kunden bei einer Freigabe - nur an Zugaenge, die den Baustein
sehen, ohne Fragen und Antworten, abschaltbar je Zugang, mit Bremse, aus heisst aus - und der Stand der
Freigaben fuer die Liste der Bausteine und die Karte im CRM (`/states`, nur was das Team sieht).
"""

import json

import pytest
from django.core import mail

from .models import AssetRelease
from .test_api import PORTAL, TEAM, _aus, ablage, freigeben, login, send, welt  # noqa: F401 - Fixtures

STATES = "/api/kundenportal-bausteine/states"
PROFILE = "/api/portal/profile"
KIND = "kundenportal.bausteine"


@pytest.fixture
def post(settings):
    settings.MAILERS = {"default": {"BACKEND": "django.core.mail.backends.locmem.EmailBackend"}}
    settings.MAIL_CONFIGURED = True
    return mail.outbox


def _an(outbox) -> list[str]:
    return sorted(to for m in outbox for to in m.to)


def test_mail_an_die_zugaenge_die_den_baustein_sehen(welt, post):
    response = send(login("team"), "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": ["kern"]})
    assert response.status_code == 200 and response.json()["mailed"] == 3
    # chefin und leser sehen alle Projekte, ida das Projekt des Bausteins; udo ein anderes, otto eine fremde
    # Organisation, zweit ein anderes Unternehmen.
    assert _an(post) == ["chefin@example.org", "ida@example.org", "leser@example.org"]
    nachricht = post[0]
    assert "Marketing-Thesis" in nachricht.subject
    assert f"/kundenportal/fragen/{welt['thesis'].id}" in nachricht.body
    # Nur Name und Link - keine Fragen, keine Antworten, nichts Internes.
    for geheim in ("Kernbotschaft", "Alt", "Geheim", "Budget"):
        assert geheim not in nachricht.body


def test_bremse_je_baustein(welt, post):
    team = login("team")
    assert send(team, "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": None}).json()["mailed"] == 3
    # Auswahl gleich danach geaendert, erneut freigegeben: keine zweite Runde in der Stunde.
    assert send(team, "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": ["kern"]}).json()["mailed"] == 0
    assert len(post) == 3
    # Die Freigabe selbst gilt trotzdem.
    assert AssetRelease.objects.get(asset_id=str(welt["thesis"].id)).question_ids == ["kern"]


def test_zugang_schaltet_die_mail_ab(welt, post):
    chefin = login("chefin")
    schalter = chefin.get(PROFILE).json()["notifications"]["more"]
    assert schalter == [{"kind": KIND, "on": True}]
    response = send(chefin, "put", f"{PROFILE}/notifications", {"more": {KIND: False}})
    assert response.status_code == 200 and response.json()["more"] == [{"kind": KIND, "on": False}]
    # Unbekannte Arten und keine Wahrheitswerte sind ein Fehler; die anderen Schalter bleiben.
    assert send(chefin, "put", f"{PROFILE}/notifications", {"more": {"gibts.nicht": False}}).status_code == 400
    assert send(chefin, "put", f"{PROFILE}/notifications", {"more": {KIND: "nein"}}).status_code == 400
    assert chefin.get(PROFILE).json()["notifications"]["replies"] is True
    freigeben(welt)
    assert _an(post) == ["ida@example.org", "leser@example.org"]


def test_ohne_mailserver_keine_mail(welt, post, settings):
    settings.MAIL_CONFIGURED = False
    assert send(login("team"), "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": None}).json()["mailed"] == 0
    assert post == []


def test_aus_heisst_aus_kein_schalter_keine_mail(welt, post, settings):
    from modules.kundenportal.public import mail_customers

    _aus(settings, KIND)
    assert login("chefin").get(PROFILE).json()["notifications"]["more"] == []
    assert send(login("chefin"), "put", f"{PROFILE}/notifications", {"more": {KIND: False}}).status_code == 400
    # Auch wer den Baustein des Portals direkt ruft, schickt nichts, solange die Erweiterung aus ist.
    assert mail_customers(str(welt["acme"].id), str(welt["thesis"].company_id), kind=KIND, path="/kundenportal",
                          subject=lambda: "x", text=lambda: "x") == 0
    assert post == []


def test_stand_fuer_liste_und_karte(welt, post):
    team = login("team")
    ids = f"{welt['thesis'].id},{welt['fremde'].id},kaputt"
    assert team.get(STATES, {"ids": ids}).json() == {"states": {}}
    freigeben(welt)
    stand = team.get(STATES, {"ids": ids}).json()["states"]
    assert list(stand) == [str(welt["thesis"].id)] and stand[str(welt["thesis"].id)]["state"] == "waiting"
    chefin = login("chefin")
    send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "Fertig gedacht"}})
    assert send(chefin, "post", f"{PORTAL}/{welt['thesis'].id}/send").status_code == 200
    stand = team.get(STATES, {"ids": ids}).json()["states"][str(welt["thesis"].id)]
    assert stand["state"] == "sent" and stand["sent_at"]
    # Ein Team eines anderen Unternehmens sieht den Baustein nicht - also auch nicht seinen Stand.
    assert login("fremdteam").get(STATES, {"ids": ids}).json() == {"states": {}}
    # Ein Portal-Konto fragt den Stand des Teams nicht ab.
    assert chefin.get(STATES, {"ids": ids}).status_code in (401, 403, 404)
    # Zu viele auf einmal.
    zu_viele = ",".join(f"id{i}" for i in range(501))
    assert team.get(STATES, {"ids": zu_viele}).status_code == 400


def test_stand_aus_heisst_aus(welt, post, settings):
    freigeben(welt)
    _aus(settings, KIND)
    assert login("team").get(STATES, {"ids": str(welt["thesis"].id)}).status_code == 404
    _aus(settings, "projekte.bausteine")
    assert login("team").get(STATES, {"ids": str(welt["thesis"].id)}).status_code == 404


def test_mail_geht_als_eine_je_zugang(welt, post):
    """Jede Mail einzeln - niemand sieht die Adressen der anderen."""
    freigeben(welt, question_ids=None)
    assert all(len(m.to) == 1 and not m.cc and not m.bcc for m in post)
    assert json.dumps([m.to for m in post]).count("@") == 3
