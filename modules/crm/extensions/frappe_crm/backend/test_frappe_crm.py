"""Frappe CRM: Pipeline anlegen, Organisationen/Kontakte schicken, ein Deal je Organisation, Status zurueck, Warteschlange, Link."""

import json
from urllib.parse import parse_qs, unquote

import httpx
import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from core.backend.registry import CONNECTION_KINDS, SCHEDULES

from . import sync
from .models import FrappeCrmSettings, Outbox, RecordRef

Organization = apps.get_model("crm", "Organization")
Contact = apps.get_model("crm", "Contact")
Activity = apps.get_model("crm", "Activity")
PASSWORD = "ein-langes-Passwort-17"


class FakeFrappeCrm:
    """Frappe CRM wie 1.88: eindeutige Organisationsnamen, Deals nach Nummernkreis, Pflicht-Verlustgrund."""

    def __init__(self):
        self.down = False
        self.docs: dict[str, dict[str, dict]] = {
            "CRM Deal Status": {"Qualification": {"name": "Qualification", "type": "Open"}},
            "CRM Lost Reason": {"Other": {"name": "Other"}},
            "CRM Organization": {}, "Contact": {}, "CRM Deal": {}, "FCRM Note": {},
            "User": {"clara@team.test": {"name": "clara@team.test", "email": "clara@team.test", "enabled": 1},
                     "Administrator": {"name": "Administrator", "email": "admin@team.test", "enabled": 1}},
        }
        self.clock = 0
        self.deals = 0

    def tick(self) -> str:
        self.clock += 1
        return f"2026-10-20 10:00:{self.clock:02d}.000000"

    def handler(self, request: httpx.Request):
        if self.down:
            raise httpx.ConnectError("weg", request=request)
        if request.headers.get("authorization") != "token key:geheim":
            return httpx.Response(401, json={})
        path, method = unquote(request.url.path), request.method
        query = {k: v[0] for k, v in parse_qs(request.url.query.decode()).items()}
        body = json.loads(request.content or b"{}")
        if path == "/api/method/frappe.auth.get_logged_user":
            return httpx.Response(200, json={"message": "websuite@team.test"})
        if path == "/api/method/frappe.client.rename_doc":
            table = self.docs[body["doctype"]]
            if body["new_name"] in table:
                return httpx.Response(409, json={"exc_type": "DuplicateEntryError"})
            doc = table.pop(body["old_name"])
            table[body["new_name"]] = {**doc, "name": body["new_name"]}
            return httpx.Response(200, json={"message": body["new_name"]})
        parts = path.removeprefix("/api/resource/").split("/", 1)
        doctype, name = parts[0], (parts[1] if len(parts) > 1 else "")
        table = self.docs[doctype]
        if method == "GET":
            rows = list(table.values())
            for field, op, value in json.loads(query.get("filters", "[]")):
                rows = [r for r in rows if (str(r.get(field)) == str(value) if op == "=" else str(r.get(field, "")) > value)]
            start = int(query.get("limit_start", 0))
            return httpx.Response(200, json={"data": rows[start:start + int(query.get("limit_page_length", 20))]})
        if method == "DELETE":
            # Wie Frappe: eine Organisation, auf die noch ein Deal zeigt, bleibt (`LinkExistsError`).
            if doctype == "CRM Organization" and any(d.get("organization") == name for d in self.docs["CRM Deal"].values()):
                return httpx.Response(417, json={"exc_type": "LinkExistsError"})
            table.pop(name, None)
            return httpx.Response(202, json={})
        # Wie Frappe 16: `<` im Namen ist ein NameError (409), zu lange Datenfelder ein Prüffehler (417).
        if "<" in str(body.get("organization_name", "")):
            return httpx.Response(409, json={"exc_type": "NameError", "exception": "frappe.exceptions.NameError"})
        if any(isinstance(v, str) and len(v) > 140 for k, v in body.items() if k in ("website", "first_name")):
            return httpx.Response(417, json={"exc_type": "CharacterLengthExceededError", "exception": "zu lang"})
        if doctype == "CRM Deal" and self.docs["CRM Deal Status"].get(body.get("status"), {}).get("type") == "Lost" \
                and not body.get("lost_reason"):
            return httpx.Response(417, json={"exc_type": "ValidationError", "exception": "Please specify a reason"})
        if method == "PUT":
            table[name].update(body)
            table[name]["modified"] = self.tick()
            return httpx.Response(200, json={"data": table[name]})
        key = {"CRM Deal Status": "deal_status", "CRM Lost Reason": "lost_reason", "CRM Organization": "organization_name"}.get(doctype)
        if key:
            name = body[key]
        elif doctype == "Contact":
            name = f"{body['first_name']} {body.get('last_name', '')}".strip()
        elif doctype == "FCRM Note":
            self.deals += 1
            name = f"note-{self.deals}"
        else:
            self.deals += 1
            name = f"CRM-DEAL-2026-{self.deals:05d}"
        if name in table:
            return httpx.Response(409, json={"exc_type": "DuplicateEntryError"})
        table[name] = {**body, "name": name, "modified": self.tick()}
        return httpx.Response(200, json={"data": table[name]})


@pytest.fixture
def crm(monkeypatch):
    fake = FakeFrappeCrm()
    monkeypatch.setattr(outbound, "_transport", httpx.MockTransport(fake.handler))
    return fake


@pytest.fixture
def welt(db, crm):
    admin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True, first_name="Clara")
    verbindung = Connection.objects.create(kind="frappe", label="Frappe", url="https://frappe.example", secret="geheim",
                                           options={"api_key": "key", "public_url": "https://crm.example"})
    FrappeCrmSettings.objects.create(pk=1, connection_id=str(verbindung.id))
    beta = Organization.objects.create(user=admin, name="Beta AG", website="https://beta.test", status="quali_call")
    bea = Contact.objects.create(user=admin, organization=beta, first_name="Bea", last_name="Berg", email="bea@beta.test")
    beta.contact = bea  # der Ansprechpartner wird der Kontakt des Deals
    beta.save()
    Outbox.objects.all().delete()  # die Signale beim Anlegen - hier geht es um den Lauf
    return {"admin": admin, "beta": beta, "bea": bea, "verbindung": verbindung}


def test_angemeldet_verbindung_und_zeitplan(db):
    assert "frappe" in CONNECTION_KINDS and "crm.frappe_crm" in CONNECTION_KINDS["frappe"].modules
    assert "crm.frappe_crm.sync" in SCHEDULES


def test_pipeline_und_saetze_gehen_hinueber(welt, crm):
    bericht = sync.run()
    assert "Organisationen 1 · Kontakte 1 · Deals 1" in bericht
    # Die Status der WebSuite sind die Pipeline, die verlorenen auch Verlustgruende.
    assert crm.docs["CRM Deal Status"]["Quali-Call"]["type"] == "Ongoing"
    assert crm.docs["CRM Deal Status"]["Kunde"]["type"] == "Won"
    assert "Doppelt" in crm.docs["CRM Lost Reason"]
    assert crm.docs["CRM Organization"]["Beta AG"]["website"] == "https://beta.test"
    kontakt = crm.docs["Contact"]["Bea Berg"]
    assert (kontakt["company_name"], kontakt["email_ids"]) == ("Beta AG", [{"email_id": "bea@beta.test", "is_primary": 1}])
    deal = crm.docs["CRM Deal"]["CRM-DEAL-2026-00001"]
    assert (deal["organization"], deal["status"], deal["contacts"]) == (
        "Beta AG", "Quali-Call", [{"contact": "Bea Berg", "is_primary": 1}])
    assert RecordRef.objects.get(kind="deal").record_id == welt["beta"].id  # der Deal ist die Organisation
    # Ein zweiter Lauf schickt nichts Unveraendertes.
    assert "Organisationen 0 · Kontakte 0 · Deals 0" in sync.run()


def test_vorhandene_wird_uebernommen_gleichnamige_bekommt_die_kennung(welt, crm):
    crm.docs["CRM Organization"]["Beta AG"] = {"name": "Beta AG"}  # gibt es drueben schon
    sync.run()
    assert RecordRef.objects.get(kind="organization").remote_name == "Beta AG"  # uebernommen
    assert crm.docs["CRM Organization"]["Beta AG"]["website"] == "https://beta.test"
    zweite = Organization.objects.create(user=welt["admin"], name="Beta AG")
    sync.run()
    name = RecordRef.objects.get(kind="organization", record_id=zweite.id).remote_name
    assert name == f"Beta AG ({zweite.display_id})"


def test_status_aus_der_pipeline_kommt_zurueck(welt, crm):
    sync.run()
    crm.docs["CRM Deal"]["CRM-DEAL-2026-00001"].update(status="Closing-Call", modified=crm.tick())
    assert "Status aus Frappe CRM 1" in sync.run()
    welt["beta"].refresh_from_db()
    assert welt["beta"].status == "closing_call"
    # Die Chronik nennt den Wechsel - und er geht nicht noch einmal hinueber.
    assert welt["beta"].activities.filter(kind="status_change", status_to="closing_call").exists()
    assert "Status aus Frappe CRM 0" in sync.run()


def test_aenderung_geht_sofort_und_verloren_mit_grund(welt, crm, django_capture_on_commit_callbacks):
    sync.run()
    with django_capture_on_commit_callbacks(execute=True):
        welt["beta"].status = "doppelt"
        welt["beta"].save()
    deal = crm.docs["CRM Deal"]["CRM-DEAL-2026-00001"]
    assert (deal["status"], deal["lost_reason"]) == ("Doppelt", "Doppelt")
    assert Outbox.objects.count() == 0


def test_umbenennen_und_loeschen(welt, crm, django_capture_on_commit_callbacks):
    sync.run()
    with django_capture_on_commit_callbacks(execute=True):
        welt["beta"].name = "Beta Holding AG"
        welt["beta"].save()
    assert "Beta Holding AG" in crm.docs["CRM Organization"] and "Beta AG" not in crm.docs["CRM Organization"]
    with django_capture_on_commit_callbacks(execute=True):
        welt["beta"].delete()
    # Mit der Organisation geht ihr Deal - er zuerst, sonst bliebe die Organisation drueben.
    assert crm.docs["CRM Deal"] == {} and "Beta Holding AG" not in crm.docs["CRM Organization"]
    assert not RecordRef.objects.filter(kind="deal").exists()


def test_deals_alter_leads_werden_drueben_geloescht(welt, crm):
    """CRM 0.9: Migration `0003` stellt die Deals alter Leads als `lead` zum Loeschen in die Warteschlange."""
    import uuid

    alt = uuid.uuid4()
    crm.docs["CRM Deal"]["CRM-DEAL-2025-00007"] = {"name": "CRM-DEAL-2025-00007", "status": "Lead"}
    RecordRef.objects.create(kind="lead", record_id=alt, remote_name="CRM-DEAL-2025-00007")
    Outbox.objects.create(kind="lead", record_id=alt, deleted=True)
    sync.run()
    assert "CRM-DEAL-2025-00007" not in crm.docs["CRM Deal"]
    assert not RecordRef.objects.filter(kind="lead").exists() and not Outbox.objects.exists()
    # Auch ohne `deleted`: einen Lead gibt es nicht mehr, also loeschen.
    assert sync.export("lead", alt) is None


def test_warteschlange_wenn_frappe_weg_ist(welt, crm, django_capture_on_commit_callbacks):
    sync.run()
    crm.down = True
    with django_capture_on_commit_callbacks(execute=True):
        Organization.objects.create(user=welt["admin"], name="Gamma GmbH")
    # Mit der Organisation auch ihr Deal (CRM 0.9).
    assert set(Outbox.objects.values_list("kind", flat=True)) == {"organization", "deal"}
    eintrag = Outbox.objects.get(kind="organization")
    assert eintrag.attempts == 1 and "nicht erreichbar" in eintrag.last_error
    crm.down = False
    sync.run()
    assert Outbox.objects.count() == 0 and "Gamma GmbH" in crm.docs["CRM Organization"]
    assert any(deal["organization"] == "Gamma GmbH" for deal in crm.docs["CRM Deal"].values())


def test_einstellungen_nur_fuer_admins_und_link_fuer_das_team(client, welt, crm):
    assert client.login(username="chefin", password=PASSWORD)
    lauf = client.post("/api/crm/frappe/sync").json()
    assert lauf["run"]["state"] == "done" and lauf["mirrored"] == {"organization": 1, "contact": 1, "deal": 1, "activity": 0}
    assert client.put("/api/crm/frappe/settings", data=json.dumps({"interval_minutes": 10}),
                      content_type="application/json").json()["interval_minutes"] == 10
    assert client.get(f"/api/crm/frappe/link?kind=deal&record_id={welt['beta'].id}").json() == {
        "url": "https://crm.example/crm/deals/CRM-DEAL-2026-00001", "linked": True}
    client.logout()
    get_user_model().objects.create_user("ben", password=PASSWORD)
    assert client.login(username="ben", password=PASSWORD)
    assert client.get("/api/crm/frappe/settings").status_code == 403
    assert client.get(f"/api/crm/frappe/link?kind=organization&record_id={welt['beta'].id}").json()["url"] == \
        "https://crm.example/crm/organizations/Beta%20AG"


def test_aktivitaeten_werden_notizen_am_deal(welt, crm, django_capture_on_commit_callbacks):
    sync.run()
    with django_capture_on_commit_callbacks(execute=True):
        Activity.objects.create(user=welt["admin"], organization=welt["beta"], contact=welt["bea"], kind="call",
                                reached=True, appointment=True, call_type_name="Quali-Call",
                                notes="Will ein Angebot.\nBis Freitag.", duration_seconds=125)
        Activity.objects.create(user=welt["admin"], organization=welt["beta"], kind="note", summary="Ohne Person")
    # Seit CRM 0.9 hat jede Organisation ihren Deal - beide Eintraege kommen an ihn.
    notes = sorted(crm.docs["FCRM Note"].values(), key=lambda n: n["name"])
    assert len(notes) == 2
    assert {n["reference_docname"] for n in notes} == {"CRM-DEAL-2026-00001"}
    assert notes[1]["title"] == "Notiz: Ohne Person"
    note = notes[0]
    assert note["title"] == "Anruf · Quali-Call · erreicht · Termin vereinbart"
    assert (note["reference_doctype"], note["reference_docname"]) == ("CRM Deal", "CRM-DEAL-2026-00001")
    assert "Will ein Angebot.<br>Bis Freitag." in note["content"] and "Dauer: 2:05" in note["content"]
    # Statuswechsel und „angelegt“ schreibt die Chronik selbst - die gehen nicht hinüber.
    with django_capture_on_commit_callbacks(execute=True):
        welt["beta"].status = "closing_call"
        welt["beta"].save()
    assert len(crm.docs["FCRM Note"]) == 2


def test_abgelehnte_saetze_halten_den_abgleich_nicht_auf(welt, crm):
    Organization.objects.create(user=welt["admin"], name="<IT>rockt!", website="https://www.google.com/url?" + "x" * 200)
    Organization.objects.create(user=welt["admin"], name="Gamma GmbH")
    # Bis 200 Zeichen bei uns, 140 in Frappe; Vornamen fassen nur 100 (PostgreSQL prüft das, SQLite nicht).
    Organization.objects.create(user=welt["admin"], name="G" * 200)
    Contact.objects.create(user=welt["admin"], organization=welt["beta"], first_name="Bea", email="keine-mail")
    bericht = sync.run()
    # Bereinigt statt abgelehnt: `<` wird `(`, die lange Weiterleitung fällt weg, der Name gekürzt.
    assert "(IT)rockt!" in crm.docs["CRM Organization"] and crm.docs["CRM Organization"]["(IT)rockt!"]["website"] == ""
    assert "Gamma GmbH" in crm.docs["CRM Organization"] and "G" * 140 in crm.docs["CRM Organization"]
    kontakt = next(c for c in crm.docs["Contact"].values() if c["first_name"] == "Bea")
    assert kontakt["email_ids"] == []
    assert "abgelehnt" not in bericht


def test_was_frappe_trotzdem_ablehnt_wird_gezaehlt(welt, crm, monkeypatch):
    monkeypatch.setattr(sync, "_name", lambda value: value)  # ohne Bereinigung lehnt Frappe `<` ab
    Organization.objects.create(user=welt["admin"], name="<Kaputt>")
    Organization.objects.create(user=welt["admin"], name="Delta AG")
    bericht = sync.run()
    # Einmal - auch wenn mit der Organisation ihr Deal nicht hinuebergeht.
    assert "abgelehnt 1" in bericht and "Delta AG" in crm.docs["CRM Organization"]
    beispiel = FrappeCrmSettings.load().last_report["examples"][0]
    assert beispiel["name"] == "<Kaputt>" and "NameError" in beispiel["error"]


def test_umlaute_in_der_adresse_und_telefon_als_nummer(welt, crm):
    from .sync import _email

    assert _email("info@bäckerei-müller.de") == "info@xn--bckerei-mller-bfb28a.de"
    assert _email("j.möller@beispiel.de") == "" and _email("kein-at") == ""
    Contact.objects.create(user=welt["admin"], organization=welt["beta"], first_name="Tom", phone_country="+49",
                           phone_area="30", phone_number="1234567", phone_extension="12")
    sync.run()
    tom = next(c for c in crm.docs["Contact"].values() if c["first_name"] == "Tom")
    assert tom["phone_nos"] == [{"phone": "+49301234567-12", "is_primary_phone": 1}]  # Nummer, kein tel:-Link


def test_abgelehnte_saetze_werden_noch_einmal_versucht(welt, crm, monkeypatch):
    bereinigen = sync._name
    monkeypatch.setattr(sync, "_name", lambda value: value)
    kaputt = Organization.objects.create(user=welt["admin"], name="<Kaputt>")
    for _ in range(sync.RETRIES + 2):
        sync.run()
    eintrag = Outbox.objects.get(kind="organization", record_id=kaputt.id)
    assert eintrag.attempts == sync.RETRIES and "NameError" in eintrag.last_error  # danach Ruhe
    # Geändert: wieder von vorn - und mit Bereinigung geht er jetzt durch.
    monkeypatch.setattr(sync, "_name", bereinigen)
    kaputt.name = "<Repariert>"
    kaputt.save()
    assert list(Outbox.objects.filter(record_id=kaputt.id).values_list("kind", "attempts").order_by("kind")) == [
        ("deal", 0), ("organization", 0)]
    sync.run()
    assert "(Repariert)" in crm.docs["CRM Organization"] and not Outbox.objects.filter(record_id=kaputt.id).exists()


def test_verantwortliche_werden_deal_owner(welt, crm):
    welt["admin"].email = "clara@team.test"
    welt["admin"].save()
    ben = get_user_model().objects.create_user("ben", password=PASSWORD, email="ben@team.test")
    welt["beta"].assigned_to = welt["admin"]
    welt["beta"].save()
    zweite = Organization.objects.create(user=welt["admin"], name="Zweite AG", assigned_to=ben)
    chef = get_user_model().objects.create_user("chef", password=PASSWORD, email="admin@team.test")
    dritte = Organization.objects.create(user=welt["admin"], name="Dritte AG", assigned_to=chef)
    sync.run()
    besitzer = {doc["organization"]: doc["deal_owner"] for doc in crm.docs["CRM Deal"].values()}
    # Ben hat drüben kein Konto; der Administrator heißt drüben nicht wie seine E-Mail.
    assert besitzer == {"Beta AG": "clara@team.test", "Zweite AG": "", "Dritte AG": "Administrator"}
    assert {r.record_id for r in RecordRef.objects.filter(kind="deal")} == {welt["beta"].id, zweite.id, dritte.id}


def test_aus_heisst_aus(client, welt, crm, settings, tmp_path, monkeypatch, django_capture_on_commit_callbacks):
    """Abgeschaltet: keine Adressen, kein Zeitplan, keine Kopie bei Aenderungen, keine Frappe-App gefordert."""
    from core.backend.platform import schedules
    from core.backend.registry.state import ModuleState, is_enabled, write_state
    from modules.frappe.public import required_apps

    from . import hooks

    settings.DATA_DIR = tmp_path
    zeitplan = SCHEDULES["crm.frappe_crm.sync"]
    assert schedules.due(zeitplan) and "crm.frappe_crm" in required_apps(enabled_only=False)
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.frappe_crm"})))

    assert client.login(username="chefin", password=PASSWORD)
    assert client.get("/api/crm/frappe/settings").status_code == 404
    assert client.post("/api/crm/frappe/sync").status_code == 404
    assert client.get(f"/api/crm/frappe/link?kind=organization&record_id={welt['beta'].id}").status_code == 404
    assert not schedules.due(zeitplan)
    assert "crm.frappe_crm" not in required_apps()
    shown = CONNECTION_KINDS["frappe"].shown(is_enabled)
    assert shown is None or shown.module != "crm.frappe_crm"
    # Der Empfaenger traegt die Kennung (`connect_receiver(..., module=…)`) - auch ohne eigene Pruefung bleibt er still.
    monkeypatch.setattr(hooks, "is_enabled", lambda module: True)
    with django_capture_on_commit_callbacks(execute=True):
        welt["beta"].name = "Beta Holding AG"
        welt["beta"].save()
        Organization.objects.create(user=welt["admin"], name="Gamma GmbH")
    assert not Outbox.objects.exists() and crm.docs["CRM Organization"] == {} and crm.docs["CRM Deal"] == {}
