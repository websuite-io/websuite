"""Kampagnen 0.1: Formulare, Webhook von OpnForm, Herkunft an der Organisation (seit CRM 0.9 ohne Lead)."""

import hashlib
import hmac
import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from . import opnform
from .models import Attribution, FormHook

# Nur `public/` des CRM ist importierbar - die Modelle fuer die Pruefung holt Django.
Activity, Contact, Organization = (apps.get_model("crm", name) for name in ("Activity", "Contact", "Organization"))

EINSENDUNG = {
    "form_id": 7, "form_title": "Kontakt", "form_slug": "kontakt",
    "submission": {"Vorname": "Clara", "Nachname": "Weiß"},
    "data": {
        "a1": {"name": "Vorname", "value": "Clara", "type": "text"},
        "a2": {"name": "Nachname", "value": "Weiß", "type": "text"},
        "a3": {"name": "E-Mail", "value": "clara@beispiel.de", "type": "email"},
        "a4": {"name": "Firma", "value": "Beispiel GmbH", "type": "text"},
        "a5": {"name": "Telefon", "value": "+49 151 2345678", "type": "phone_number"},
        "a6": {"name": "Nachricht", "value": "Bitte um Rückruf.", "type": "text"},
        "a7": {"name": "Interessen", "value": ["Kurs A", "Kurs B"], "type": "multi_select"},
        "h1": {"name": "li_fat_id", "value": "li-123", "type": "text"},
        "h2": {"name": "besucher", "value": "v-42", "type": "text"},
    },
    "submission_id": 42,
    "meta": {"attribution": {"utm_source": "facebook", "utm_medium": "paid", "utm_campaign": "herbst",
                             "fbclid": "fb-1", "ttclid": "tt-9"}},
}


@pytest.fixture
def admin(client, db):
    get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    client.login(username="chefin", password="geheim123")
    return client


@pytest.fixture
def formular(db):
    chefin = get_user_model().objects.create_user("ersteller", is_staff=True)
    return FormHook.objects.create(name="Kontakt Webseite", user=chefin, lead_source="Webseite")


class Antwort:
    """Die Antwort des Webhooks - und, fuer die Tests, was `receive` intern ergab (die Antwort nennt keine Kennungen)."""

    def __init__(self, response, result):
        self.response, self.result = response, result
        self.status_code, self.content = response.status_code, response.content

    def json(self):
        return self.result if self.result is not None else self.response.json()


def senden(client, form, payload, **headers):
    from . import api

    gesehen = {}
    original = api.receive

    def mitlesen(*args, **kwargs):
        gesehen["ergebnis"] = original(*args, **kwargs)
        return gesehen["ergebnis"]

    api.receive = mitlesen
    try:
        body = json.dumps(payload).encode()
        response = client.post(f"/api/kampagnen/hook/{form.token}", data=body, content_type="application/json", **headers)
    finally:
        api.receive = original
    return Antwort(response, gesehen.get("ergebnis"))


def test_antwort_des_webhooks_nennt_keine_kennungen(client, formular):
    """Wer die Adresse kennt, erfaehrt aus der Antwort nicht, ob eine Adresse schon Kunde ist."""
    body = json.dumps(EINSENDUNG).encode()
    antwort = client.post(f"/api/kampagnen/hook/{formular.token}", data=body, content_type="application/json")
    assert antwort.status_code == 200 and antwort.json() == {"ok": True}


def test_felder_rollen_und_herkunft_lesen():
    werte = opnform.fields(EINSENDUNG)
    assert werte["Interessen"] == "Kurs A, Kurs B"
    rollen = opnform.roles(werte)
    assert (rollen["first_name"], rollen["email"], rollen["company"], rollen["visitor_id"]) == (
        "Clara", "clara@beispiel.de", "Beispiel GmbH", "v-42")
    herkunft = opnform.attribution(EINSENDUNG, werte)
    assert herkunft["utm_source"] == "facebook" and herkunft["li_fat_id"] == "li-123" and herkunft["ttclid"] == "tt-9"
    # Alte Fassung ohne `data` und ohne `meta`: versteckte Felder und ganzer Name.
    alt = {"submission": {"Ihr Name": "Max Muster", "utm_source": "google"}}
    assert opnform.roles(opnform.fields(alt))["last_name"] == "Muster"
    assert opnform.attribution(alt, opnform.fields(alt)) == {"utm_source": "google"}
    # Eigene Zuordnung geht vor.
    assert opnform.roles({"Unternehmen der Person": "X AG"}, {"company": "Unternehmen der Person"})["company"] == "X AG"


def test_webhook_legt_organisation_und_person_mit_herkunft_an(client, formular):
    antwort = senden(client, formular, EINSENDUNG)  # ohne Anmeldung, ohne CSRF
    assert antwort.status_code == 200, antwort.content
    daten = antwort.json()
    assert daten["created"] is True and "lead_id" not in daten
    org = Organization.objects.get(pk=daten["organization_id"])
    person = Contact.objects.get(pk=daten["contact_id"])
    assert (org.source, org.name, org.status, person.email) == ("facebook", "Beispiel GmbH", "lead", "clara@beispiel.de")
    assert org.contact_id == person.pk and person.organization_id == org.pk
    assert person.phone_dial == "tel:+491512345678"
    assert Activity.objects.filter(organization=org, contact=person, kind=Activity.NOTE, notes="Bitte um Rückruf.").exists()
    herkunft = Attribution.objects.get(organization=org)
    assert herkunft.contact_id == person.pk
    assert (herkunft.utm_campaign, herkunft.fbclid, herkunft.li_fat_id, herkunft.visitor_id) == ("herbst", "fb-1", "li-123", "v-42")
    assert herkunft.click_ids == {"ttclid": "tt-9"}
    formular.refresh_from_db()
    assert formular.received_count == 1 and formular.last_error == ""


def test_zweite_einsendung_keine_zweite_person(client, formular):
    erste = senden(client, formular, EINSENDUNG).json()
    zweite = senden(client, formular, {**EINSENDUNG, "meta": {}}).json()
    assert (zweite["contact_id"], zweite["organization_id"]) == (erste["contact_id"], erste["organization_id"])
    assert zweite["created"] is False
    assert Contact.objects.count() == 1 and Organization.objects.count() == 1
    assert Attribution.objects.filter(new_lead=False).count() == 1


def test_ohne_name_und_email_abgelehnt(client, formular):
    antwort = senden(client, formular, {"data": {"x": {"name": "Nachricht", "value": "Hallo"}}})
    assert antwort.status_code == 400
    formular.refresh_from_db()
    assert "Weder Name noch E-Mail" in formular.last_error


def test_signatur_wird_geprueft(client, formular):
    formular.secret = "streng-geheim"
    formular.save()
    assert senden(client, formular, EINSENDUNG).status_code == 401
    body = json.dumps(EINSENDUNG).encode()
    signatur = "sha256=" + hmac.new(b"streng-geheim", body, hashlib.sha256).hexdigest()
    antwort = client.post(f"/api/kampagnen/hook/{formular.token}", data=body, content_type="application/json",
                          HTTP_X_WEBHOOK_SIGNATURE=signatur)
    assert antwort.status_code == 200, antwort.content


def test_unbekannter_schluessel(client, db):
    assert client.post("/api/kampagnen/hook/gibtsnicht", data="{}", content_type="application/json").status_code == 404


def test_formulare_nur_fuer_admins(admin, client):
    neu = admin.post("/api/kampagnen/forms", data=json.dumps({"name": "Kurs-Anfrage", "secret": "s"}),
                     content_type="application/json").json()
    assert neu["has_secret"] is True and "/api/kampagnen/hook/" in neu["webhook_url"]
    alt = neu["webhook_url"]
    neu = admin.post(f"/api/kampagnen/forms/{neu['id']}/token").json()
    assert neu["webhook_url"] != alt
    geaendert = admin.patch(f"/api/kampagnen/forms/{neu['id']}", data=json.dumps({"mapping": {"company": "Betrieb", "quatsch": "x"}}),
                            content_type="application/json").json()
    assert geaendert["mapping"] == {"company": "Betrieb"}

    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.get("/api/kampagnen/forms").status_code == 403
    # Die Formulare mit Schluessel liest kein Konto ueber /api/db; die Herkunft nur mit Recht.
    assert client.get("/api/db/kampagnen_attributions").status_code == 403
    assert client.get("/api/db/kampagnen_forms").status_code == 404


def test_neuer_schluessel_sperrt_die_alte_adresse(admin, formular):
    from django.test import Client

    alt = formular.token
    form_id = formular.id
    antwort = admin.post(f"/api/kampagnen/forms/{form_id}/token")
    assert antwort.status_code == 200, antwort.content
    formular.refresh_from_db()
    assert formular.token != alt and antwort.json()["webhook_url"].endswith(f"/api/kampagnen/hook/{formular.token}")
    # Die alte Adresse nimmt nichts mehr an, die neue schon.
    draussen = Client()
    assert draussen.post(f"/api/kampagnen/hook/{alt}", data=json.dumps(EINSENDUNG),
                         content_type="application/json").status_code == 404
    assert senden(draussen, formular, EINSENDUNG).status_code == 200
    # Unbekanntes oder kaputtes Formular: 404.
    for unknown in ("00000000-0000-0000-0000-000000000000", "quatsch"):
        assert admin.post(f"/api/kampagnen/forms/{unknown}/token").status_code == 404


def test_neuer_schluessel_nur_fuer_admins(client, formular):
    alt = formular.token
    form_id = formular.id
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.post(f"/api/kampagnen/forms/{form_id}/token").status_code == 403
    client.logout()
    assert client.post(f"/api/kampagnen/forms/{form_id}/token").status_code in (401, 403)
    formular.refresh_from_db()
    assert formular.token == alt


def test_auswerten_nur_mit_recht(client, db, settings, tmp_path):
    """Uebersicht und Herkunft: Vorgabe nur Administratoren, das Recht gibt es auch Gruppen."""
    from core.backend.registry.rights import with_entry, write_rights

    settings.DATA_DIR = tmp_path
    get_user_model().objects.create_user("anna", password="geheim123")
    client.login(username="anna", password="geheim123")
    assert client.get("/api/kampagnen/overview?days=30").status_code == 403
    assert client.get("/api/db/kampagnen_attributions").status_code == 403
    write_rights(tmp_path, with_entry({}, "users", "anna", ["kampagnen.analytics"]))
    assert client.get("/api/kampagnen/overview?days=30").status_code == 200
    assert client.get("/api/db/kampagnen_attributions").status_code == 200


# --- Übersicht je Kampagne (0.3) ----------------------------------------------


def test_uebersicht_je_kampagne(admin, formular, monkeypatch):
    from datetime import timedelta

    from django.utils import timezone

    from modules.crm.public import set_organization_status

    from . import visitors

    class Quelle:
        """Besucher, wie sie eine Erweiterung bringt (`kampagnen.umami`)."""

        def available(self):
            return True

        def by_campaign(self, start, end):
            return {"herbst": 200, "winter": 50}

        def by_source(self, start, end):
            return {"facebook": 250}

    monkeypatch.setattr(visitors, "_SOURCE", {})
    visitors.register_visitor_source(Quelle(), module="kampagnen")

    def einsendung(email, kampagne):
        payload = {**EINSENDUNG, "meta": {"attribution": {"utm_source": "facebook", "utm_campaign": kampagne}}}
        # Jede Person bei einer eigenen Firma - sonst landeten alle in einer Organisation.
        payload["data"] = {**EINSENDUNG["data"], "a3": {"name": "E-Mail", "value": email},
                           "a4": {"name": "Firma", "value": f"Firma {email}"}}
        return senden(admin, formular, payload).json()["organization_id"]

    a = einsendung("a@x.de", "herbst")
    einsendung("b@x.de", "herbst")
    einsendung("c@x.de", "")
    einsendung("a@x.de", "winter")  # dieselbe Person schreibt noch einmal - zaehlt weiter fuer „herbst“
    # Kunde ist die Organisation - ihr Status zaehlt.
    set_organization_status(a, "kunde")
    Activity.objects.create(organization_id=a, kind=Activity.CALL, appointment=True, user=formular.user)
    alt = einsendung("d@x.de", "herbst")
    Attribution.objects.filter(organization_id=alt).update(created_at=timezone.now() - timedelta(days=60))

    daten = admin.get("/api/kampagnen/overview?days=30").json()
    zeilen = {z["key"]: z for z in daten["rows"]}
    assert zeilen["herbst"] | {} == {"key": "herbst", "visitors": 200, "leads": 2, "appointments": 1, "customers": 1,
                                   "visitor_to_lead": 1.0, "lead_to_customer": 50.0}
    assert zeilen["winter"]["leads"] == 0 and zeilen["winter"]["visitors"] == 50
    assert zeilen[""]["leads"] == 1
    assert daten["totals"]["leads"] == 3 and daten["umami"] is True

    quellen = admin.get("/api/kampagnen/overview?days=30&by=source").json()
    assert quellen["rows"][0]["key"] == "facebook" and quellen["rows"][0]["leads"] == 3


def test_crm_organization_outcomes(db):
    from modules.crm.public import organization_outcomes

    assert organization_outcomes([]) == {}
    assert organization_outcomes(["00000000-0000-0000-0000-000000000000"]) == {}


# --- Kampagne in der Liste der Organisationen im CRM ----------------------------


def test_erster_kontakt_steht_an_der_organisation_und_ist_filterbar(admin, formular):
    org = senden(admin, formular, EINSENDUNG).json()["organization_id"]
    assert Organization.objects.get(pk=org).attributes == {
        "kampagnen.utm_source": "facebook", "kampagnen.utm_medium": "paid", "kampagnen.utm_campaign": "herbst"}
    # Eine spaetere Einsendung ueber eine andere Kampagne aendert den ersten Kontakt nicht.
    spaeter = {**EINSENDUNG, "meta": {"attribution": {"utm_campaign": "winter"}}}
    senden(admin, formular, spaeter)
    assert Organization.objects.get(pk=org).attributes["kampagnen.utm_campaign"] == "herbst"

    treffer = admin.get("/api/db/crm_organizations?attributes.kampagnen.utm_campaign=ilike.herb").json()
    assert [row["id"] for row in treffer] == [org]
    assert admin.get("/api/db/crm_organizations?attributes.kampagnen.utm_campaign=ilike.winter").json() == []
    # Von Hand ueber /api/db nicht zu aendern.
    admin.patch(f"/api/db/crm_organizations?id=eq.{org}", data=json.dumps({"attributes": {"x": "y"}}),
                content_type="application/json")
    assert "x" not in Organization.objects.get(pk=org).attributes
    # `crm_leads` gibt es seit CRM 0.9 nicht mehr.
    assert admin.get("/api/db/crm_leads").status_code == 404


def test_zweite_person_derselben_organisation_behaelt_ersten_kontakt(admin, formular):
    """`organization_attributions` - fuer den Weg in Umami und die Organisationsseite."""
    from modules.kampagnen.public import organization_attributions

    erste = senden(admin, formular, EINSENDUNG).json()
    zweite = {**EINSENDUNG, "meta": {"attribution": {"utm_campaign": "winter"}},
              "data": {**EINSENDUNG["data"], "a3": {"name": "E-Mail", "value": "ben@beispiel.de"}}}
    zweite = senden(admin, formular, zweite).json()
    assert zweite["created"] is True and zweite["contact_id"] != erste["contact_id"]
    assert zweite["organization_id"] == erste["organization_id"]
    rows = organization_attributions(erste["organization_id"])
    assert [(r["contact_id"], r["utm_campaign"]) for r in rows] == [
        (erste["contact_id"], "herbst"), (zweite["contact_id"], "winter")]
    assert organization_attributions("kaputt") == []
    # Die Organisation behaelt den ersten Kontakt.
    org = Organization.objects.get(pk=erste["organization_id"])
    assert org.attributes["kampagnen.utm_campaign"] == "herbst"
    # Ansprechpartner bleibt die erste Person.
    assert str(org.contact_id) == erste["contact_id"]


def test_erster_kontakt_auch_an_bestehender_organisation_ohne_herkunft(admin, formular):
    """Gibt es die Organisation schon (ohne Herkunft), bekommt sie mit der ersten Einsendung den ersten Kontakt."""
    org = Organization.objects.create(name="Beispiel GmbH")
    daten = senden(admin, formular, EINSENDUNG).json()
    assert daten["organization_id"] == str(org.pk)
    org.refresh_from_db()
    assert org.attributes["kampagnen.utm_campaign"] == "herbst"


def test_erster_kontakt_auch_wenn_die_person_schon_bekannt_ist(admin, formular):
    """Die Person steht schon im CRM (von Hand), ihre Organisation hat noch keine Herkunft."""
    org = Organization.objects.create(name="Beispiel GmbH")
    Contact.objects.create(organization=org, first_name="Clara", email="clara@beispiel.de")
    daten = senden(admin, formular, EINSENDUNG).json()
    assert daten["created"] is False and daten["organization_id"] == str(org.pk)
    org.refresh_from_db()
    assert org.attributes["kampagnen.utm_campaign"] == "herbst"


def test_set_organization_attributes_entfernt_leere(formular, client):
    from modules.crm.public import set_organization_attributes

    org = senden(client, formular, EINSENDUNG).json()["organization_id"]
    set_organization_attributes(org, "kampagnen", {"utm_medium": None, "neu": "wert"})
    attribute = Organization.objects.get(pk=org).attributes
    assert "kampagnen.utm_medium" not in attribute and attribute["kampagnen.neu"] == "wert"
    with pytest.raises(ValueError):
        set_organization_attributes(org, "a.b", {})


def test_uebersicht_ohne_besucherquelle(admin, monkeypatch):
    """Ohne Erweiterung fuer Besucher (oder abgeschaltet) gibt es keine Besucher-Spalten."""
    from . import visitors

    monkeypatch.setattr(visitors, "_SOURCE", {})
    daten = admin.get("/api/kampagnen/overview?days=30").json()
    assert daten["umami"] is False and daten["totals"]["visitors"] == 0


@pytest.mark.parametrize("mit_geheimnis", [False, True])
def test_einsendungen_sind_gebremst(client, formular, monkeypatch, mit_geheimnis):
    """
    Ein oeffentliches Formular darf nicht beliebig viele Leads (und daran haengende Mails der Automationen) ausloesen:
    je Formular und Stunde begrenzt - auch signiert, denn OpnForm signiert jede Einsendung eines Besuchers.
    """
    from . import api

    monkeypatch.setattr(api, "HOOK_LIMIT_PER_FORM", 2)
    if mit_geheimnis:
        formular.secret = "streng-geheim"
        formular.save()
    body = json.dumps(EINSENDUNG).encode()
    headers = {"HTTP_X_WEBHOOK_SIGNATURE": "sha256=" + hmac.new(b"streng-geheim", body, hashlib.sha256).hexdigest()}
    antworten = [client.post(f"/api/kampagnen/hook/{formular.token}", data=body, content_type="application/json",
                             **(headers if mit_geheimnis else {})).status_code for _ in range(3)]
    assert antworten == [200, 200, 429]
