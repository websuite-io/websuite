"""
CRM 0.8 - saubere Daten: Dubletten finden und zusammenfuehren (nichts geht verloren), Import aus
CSV/Excel/vCard mit fehlerhaften Zeilen, Wiedervorlagen (auch ueber Zeitzonen), Suche, ohne Skript-Modul.
"""

import json
import uuid
from datetime import datetime, timedelta, timezone as dt_timezone

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.platform import tabular
from core.backend.platform.models import Company, CompanyMember, CustomField, CustomFieldValue, Notification

from . import duplicates, followups, merge, states
from .models import (
    Activity, Contact, DuplicateDismissal, FollowUp, LeadAlias, Organization, OrganizationAlias,
    OrganizationState,
)

PASSWORD = "Richtig-2026-x"


def send(client, method, path, body=None):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


@pytest.fixture
def anna(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    states.forget()
    user = get_user_model().objects.create_user("anna", password=PASSWORD, email="anna@team.de")
    assert client.login(username="anna", password=PASSWORD)
    return user


def org(user, **values):
    with acting_as(user):
        return Organization.objects.create(user=user, **values)


# --- Dubletten finden ------------------------------------------------------------------------------


def test_schluessel_normalisieren():
    assert duplicates.name_key("Müller GmbH & Co. KG") == duplicates.name_key("Mueller GmbH") == "mueller"
    assert duplicates.name_key("Sportverein Grün-Weiß e.V.") == "sportvereingruenweiss"
    assert duplicates.domain_of("https://www.acme.de/kontakt") == "acme.de"
    assert duplicates.domain_of("info@acme.de") == "acme.de"
    assert duplicates.domain_of("max@gmail.com") == ""
    assert duplicates.phone_key("+49", "30", "1234567") == "49301234567"


def test_vorschlaege_mit_punktzahl_und_grund(client, anna):
    a = org(anna, name="Acme GmbH", website="https://acme.de", phone_area="30", phone_number="1234567")
    b = org(anna, name="ACME AG", email="info@acme.de")
    c = org(anna, name="Beta", email="info@beta.de")
    with acting_as(anna):
        Contact.objects.create(user=anna, organization=c, last_name="X", phone_area="30", phone_number="1234567")
    org(anna, name="Gamma", website="gmail.com")
    items = client.get("/api/crm/duplicates").json()["items"]
    pairs = {frozenset((p["a"]["id"], p["b"]["id"])): p for p in items}
    ab = pairs[frozenset((str(a.pk), str(b.pk)))]
    assert ab["score"] == 90 and ab["reasons"] == ["name", "domain"]
    # Nur das Telefon (ueber einen Kontakt) - 40 Punkte reichen.
    assert pairs[frozenset((str(a.pk), str(c.pk)))]["reasons"] == ["phone"]
    assert len(items) == 2


def test_keine_dublette_markieren(client, anna):
    a, b = org(anna, name="Acme GmbH"), org(anna, name="Acme AG")
    assert len(client.get("/api/crm/duplicates").json()["items"]) == 1
    assert send(client, "post", "/api/crm/duplicates/dismiss", {"first": str(b.pk), "second": str(a.pk)}).status_code == 200
    assert client.get("/api/crm/duplicates").json()["items"] == []
    assert DuplicateDismissal.objects.count() == 1


def test_hinweis_beim_anlegen(client, anna):
    a = org(anna, name="Bäckerei Sonnenschein GmbH", website="sonnenschein.de")
    found = send(client, "post", "/api/crm/duplicates/check", {"name": "Baeckerei Sonnenschein", "phone": ""}).json()["items"]
    assert [f["id"] for f in found] == [str(a.pk)] and found[0]["reasons"] == ["name"]
    assert send(client, "post", "/api/crm/duplicates/check", {"email": "x@sonnenschein.de"}).json()["items"][0]["id"] == str(a.pk)
    assert send(client, "post", "/api/crm/duplicates/check", {"name": "Ganz anders"}).json()["items"] == []


def test_schluessel_stehen_an_der_zeile_und_folgen_aenderungen(anna):
    a = org(anna, name="Müller GmbH", website="https://www.mueller.de", email="info@mueller.de",
            phone_area="30", phone_number="1234567")
    assert (a.name_key, a.domain_key, a.email_domain, a.phone_key) == ("mueller", "mueller.de", "mueller.de", "49301234567")
    a.name = "Schmidt AG"
    a.save(update_fields=["name"])
    a.refresh_from_db()
    assert a.name_key == "schmidt"
    with acting_as(anna):
        k = Contact.objects.create(user=anna, organization=a, last_name="X", email="x@schmidt.de", phone_number="555666")
    assert k.email_domain == "schmidt.de" and k.phone_key == "49555666"


def test_hinweis_fragt_gezielt_auch_bei_vielen_organisationen(client, anna, django_assert_max_num_queries):
    """Viele Organisationen: der Hinweis und die Dubletten einer Organisation laden nicht alle."""
    with acting_as(anna):
        Organization.objects.bulk_create([Organization(user=anna, name=f"Firma {i:05d}", number=10_000 + i,
                                                       display_id=f"O{10_000 + i}", name_key=f"firma{i:05d}",
                                                       company=companies.first_company())
                                          for i in range(5000)])
    a = org(anna, name="Bäckerei Sonnenschein GmbH", website="sonnenschein.de")
    b = org(anna, name="Baeckerei Sonnenschein KG")
    import time

    start = time.perf_counter()
    with django_assert_max_num_queries(25):
        found = send(client, "post", "/api/crm/duplicates/check", {"name": "Bäckerei Sonnenschein"}).json()["items"]
    with django_assert_max_num_queries(25):
        pairs = client.get(f"/api/crm/duplicates?organization_id={a.pk}").json()["items"]
    assert time.perf_counter() - start < 2.0
    assert {f["id"] for f in found} == {str(a.pk), str(b.pk)}
    assert [{p["a"]["id"], p["b"]["id"]} for p in pairs] == [{str(a.pk), str(b.pk)}]


def test_dubletten_sind_gebremst(client, anna, monkeypatch):
    from . import api

    monkeypatch.setattr(api, "DUPLICATE_LIMIT", 1)
    assert client.get("/api/crm/duplicates").status_code == 200
    assert client.get("/api/crm/duplicates").status_code == 429
    assert send(client, "post", "/api/crm/duplicates/check", {"name": "Acme"}).status_code == 429


# --- Zusammenfuehren ---------------------------------------------------------------------------------


@pytest.fixture
def paar(anna):
    """Zwei Eintraege derselben Firma, jeder mit Kontakt, Chronik, Wiedervorlage, Projekt; die Quelle mit altem Lead."""
    with acting_as(anna):
        ziel = Organization.objects.create(user=anna, name="Acme GmbH", city="Berlin", notes="Ziel-Notiz",
                                           status="quali_call")
        quelle = Organization.objects.create(user=anna, name="ACME AG", city="", website="acme.de", status="kunde",
                                             notes="Quelle-Notiz", attributes={"kampagnen.utm_campaign": "herbst"})
        anna_k = Contact.objects.create(user=anna, organization=ziel, last_name="Ziel")
        bodo = Contact.objects.create(user=anna, organization=quelle, last_name="Quelle", email="bodo@acme.de")
        # Eine alte Lead-Kennung (CRM 0.9: nur noch `LeadAlias`) an der Quelle.
        lead = LeadAlias.objects.create(lead_id=uuid.uuid4(), organization=quelle)
        Activity.objects.create(user=anna, organization=quelle, kind=Activity.NOTE, summary="Notiz an der Quelle")
        FollowUp.objects.create(user=anna, organization=quelle, title="Zurückrufen", due_at=timezone.now())
        Project = apps.get_model("projekte", "Project")
        projekt = Project.objects.create(user=anna, name="Webseite", organization=quelle)
    return {"ziel": ziel, "quelle": quelle, "kontakte": (anna_k, bodo), "lead": lead.lead_id, "projekt": projekt}


def test_vorschau_nennt_felder_und_was_mitzieht(client, anna, paar):
    ziel, quelle = paar["ziel"], paar["quelle"]
    body = send(client, "post", "/api/crm/merge/preview", {"target_id": str(ziel.pk), "source_ids": [str(quelle.pk)]}).json()
    felder = {row["field"]: row for row in body["fields"]}
    assert felder["name"]["choice"] == str(ziel.pk)
    # Leer am Ziel -> der Wert der Quelle; Status: der weiteste (Kunde der Quelle).
    assert felder["website"]["choice"] == str(quelle.pk)
    assert felder["status"]["choice"] == str(quelle.pk)
    assert felder["notes"]["choice"] == "both"
    assert body["moving"] == {"contacts": 1, "activities": Activity.objects.filter(organization=quelle).count()}
    kinds = {e["kind"]: e["count"] for e in body["others"]}
    assert kinds["projekte.project"] == 1 and kinds["crm.followup"] == 1
    assert Organization.objects.filter(pk=quelle.pk).exists()  # die Vorschau schreibt nichts


def test_zusammenfuehren_nichts_geht_verloren(client, anna, paar):
    ziel, quelle = paar["ziel"], paar["quelle"]
    chronik_vorher = Activity.objects.filter(organization__in=[ziel, quelle]).count()
    body = send(client, "post", "/api/crm/merge", {
        "target_id": str(ziel.pk), "source_ids": [str(quelle.pk)], "confirm": True,
        "choices": {"name": str(quelle.pk)}}).json()
    assert body["target"] == str(ziel.pk)
    assert not Organization.objects.filter(pk=quelle.pk).exists()
    ziel.refresh_from_db()
    assert ziel.name == "ACME AG" and ziel.city == "Berlin" and ziel.website == "acme.de"
    assert "Ziel-Notiz" in ziel.notes and "Quelle-Notiz" in ziel.notes
    assert ziel.attributes["kampagnen.utm_campaign"] == "herbst"
    assert ziel.status == "kunde"
    # Kontakte, alte Lead-Kennungen, Chronik, Wiedervorlagen und Zeilen anderer Module zeigen aufs Ziel.
    assert set(Contact.objects.filter(organization=ziel).values_list("last_name", flat=True)) == {"Ziel", "Quelle"}
    assert LeadAlias.objects.get(lead_id=paar["lead"]).organization_id == ziel.pk
    assert FollowUp.objects.get().organization_id == ziel.pk
    paar["projekt"].refresh_from_db()
    assert paar["projekt"].organization_id == ziel.pk
    assert Activity.objects.filter(organization=ziel).count() >= chronik_vorher + 1
    assert Activity.objects.filter(organization=ziel, kind=Activity.MERGED).exists()
    # Alte Kennung fuehrt zum Ziel.
    alias = OrganizationAlias.objects.get(old_id=quelle.pk)
    assert alias.organization_id == ziel.pk and alias.old_display_id == quelle.display_id
    assert client.get(f"/api/crm/organizations/{quelle.pk}/resolve").json() == {"organization_id": str(ziel.pk)}
    from modules.crm.public import resolve_organization

    assert resolve_organization(str(quelle.pk)) == str(ziel.pk)


def test_eins_zu_eins_verweis_des_ziels_bleibt(client, anna, paar):
    Folder = apps.get_model("crm_nextcloud", "OrganizationFolder")
    Folder.objects.create(organization=paar["ziel"], path="/Kunden/Acme")
    Folder.objects.create(organization=paar["quelle"], path="/Kunden/ACME AG")
    preview = merge.preview(paar["ziel"], [paar["quelle"]], anna)
    assert [e["kind"] for e in preview["dropped"]] == ["crm_nextcloud.organizationfolder"]
    # Nicht still: ohne eigene Bestaetigung kein Zusammenfuehren.
    with pytest.raises(DataRuleError):
        merge.merge(paar["ziel"], [paar["quelle"]], {}, anna)
    assert Organization.objects.filter(pk=paar["quelle"].pk).exists() and Folder.objects.count() == 2
    response = send(client, "post", "/api/crm/merge", {"target_id": str(paar["ziel"].pk),
                                                       "source_ids": [str(paar["quelle"].pk)], "confirm": True})
    assert response.status_code == 400 and "verloren" in response.json()["detail"]
    report = merge.merge(paar["ziel"], [paar["quelle"]], {}, anna, confirm_loss=True)
    assert report["dropped"] == {"crm_nextcloud.organizationfolder": 1}
    assert list(Folder.objects.values_list("path", flat=True)) == ["/Kunden/Acme"]


def test_zusatzfelder_ziehen_mit(client, anna, paar):
    feld = CustomField.objects.create(table="crm_organizations", name="x_kdnr", label_de="Kundennummer", kind="text")
    CustomFieldValue.objects.create(field=feld, row_id=paar["quelle"].pk, value_text="K-7")
    merge.merge(paar["ziel"], [paar["quelle"]], {}, anna)
    assert CustomFieldValue.objects.get(field=feld).row_id == paar["ziel"].pk


def test_bestaetigung_rechte_und_bremse(client, anna, paar, monkeypatch):
    ids = {"target_id": str(paar["ziel"].pk), "source_ids": [str(paar["quelle"].pk)]}
    assert send(client, "post", "/api/crm/merge", ids).status_code == 400  # ohne confirm
    assert send(client, "post", "/api/crm/merge", {**ids, "source_ids": [str(paar["ziel"].pk)], "confirm": True}).status_code == 400
    assert send(client, "post", "/api/crm/merge", {**ids, "confirm": True,
                                                   "source_ids": ["00000000-0000-0000-0000-000000000000"]}).status_code == 404
    assert send(client, "post", "/api/crm/merge", {**ids, "confirm": True, "choices": {"passwort": "x"}}).status_code == 400
    from . import api

    monkeypatch.setattr(api, "MERGE_LIMIT", 0)
    assert send(client, "post", "/api/crm/merge", {**ids, "confirm": True}).status_code == 429
    assert Organization.objects.filter(pk=paar["quelle"].pk).exists()


def test_zusammenfuehren_immer_frisch_angemeldet(client, anna, paar):
    assert merge.preview(paar["ziel"], [paar["quelle"]], anna)["fresh_login"] is True
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = send(client, "post", "/api/crm/merge", {"target_id": str(paar["ziel"].pk),
                                                       "source_ids": [str(paar["quelle"].pk)], "confirm": True})
    assert response.status_code == 403
    assert Organization.objects.filter(pk=paar["quelle"].pk).exists()


def test_zusammenfuehren_nie_mit_schluessel_und_nicht_in_der_demo(client, anna, paar, monkeypatch):
    from django.test import RequestFactory

    from core.backend.platform import demo_gate
    from core.backend.platform.access import ApiKeyAuth, digest, new_secret, session_only_paths
    from core.backend.platform.models import ApiKey

    secret = new_secret()
    ApiKey.objects.create(user=anna, name="Probe", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    for path in ("/api/crm/merge", "/api/crm/merge/preview"):
        assert path.startswith(session_only_paths())
        assert ApiKeyAuth().authenticate(RequestFactory().post(path), secret) is None
    assert not "/api/crm/duplicates".startswith(session_only_paths())  # nur das Zusammenfuehren
    monkeypatch.setattr(demo_gate, "demo_locked", lambda user: True)
    ids = {"target_id": str(paar["ziel"].pk), "source_ids": [str(paar["quelle"].pk)], "confirm": True}
    for path in ("/api/crm/merge/preview", "/api/crm/merge"):
        response = send(client, "post", path, ids)
        assert response.status_code == 403 and response.json().get("demo") is True
    assert Organization.objects.filter(pk=paar["quelle"].pk).exists()


def test_zusammenfuehren_nicht_mit_daten_eines_nicht_freigegebenen_moduls(client, anna, paar, settings):
    from core.backend.registry.access import write_access

    write_access(settings.DATA_DIR, {"projekte": ("vertrieb",)})
    preview = merge.preview(paar["ziel"], [paar["quelle"]], anna)
    assert [(e["kind"], e["reason"]) for e in preview["blocked"]] == [("projekte.project", "module")]
    assert "count" not in preview["blocked"][0]
    response = send(client, "post", "/api/crm/merge", {"target_id": str(paar["ziel"].pk),
                                                       "source_ids": [str(paar["quelle"].pk)], "confirm": True})
    assert response.status_code == 400
    assert Organization.objects.filter(pk=paar["quelle"].pk).exists()


def test_zusammenfuehren_haelt_pruefregeln_ein(client, anna, paar):
    from core.backend.platform.models import CustomCheck

    CustomCheck.objects.create(table="crm_organizations", message_de="Kein Kunde ohne Ort",
                               condition={"match": "all", "items": [{"field": "status", "op": "eq", "value": "kunde"}]})
    with pytest.raises(DataRuleError):
        merge.merge(paar["ziel"], [paar["quelle"]], {"status": str(paar["quelle"].pk)}, anna)
    assert Organization.objects.filter(pk=paar["quelle"].pk).exists()
    merge.merge(paar["ziel"], [paar["quelle"]], {"status": str(paar["ziel"].pk)}, anna)
    assert not Organization.objects.filter(pk=paar["quelle"].pk).exists()


def test_zusammenfuehren_mit_veralteter_auswahl_ist_ein_konflikt(client, anna, paar):
    ziel, quelle = paar["ziel"], paar["quelle"]
    merge.merge(ziel, [quelle], {}, anna)
    # Dieselbe Auswahl noch einmal (zweites Fenster) - oder umgekehrt: die Quelle gibt es nicht mehr.
    with pytest.raises(merge.MergeConflict):
        merge.merge(ziel, [quelle], {}, anna)
    with pytest.raises(merge.MergeConflict):
        merge.merge(quelle, [ziel], {}, anna)
    assert Organization.objects.filter(pk=ziel.pk).exists()


def test_erpnext_verknuepfung_beider_geht_nicht_still_verloren(client, anna, paar):
    Link = apps.get_model("erpnext", "CustomerLink")
    Invoice = apps.get_model("erpnext", "Invoice")
    Link.objects.create(organization=paar["ziel"], customer="CUST-1")
    Link.objects.create(organization=paar["quelle"], customer="CUST-2")
    Invoice.objects.create(name="RE-1", organization=paar["quelle"], customer="CUST-2", company=companies.first_company())
    preview = merge.preview(paar["ziel"], [paar["quelle"]], anna)
    assert [e["kind"] for e in preview["dropped"]] == ["erpnext.customerlink"]
    assert {e["kind"] for e in preview["others"]} >= {"erpnext.invoice"}
    with pytest.raises(DataRuleError):
        merge.merge(paar["ziel"], [paar["quelle"]], {}, anna)
    merge.merge(paar["ziel"], [paar["quelle"]], {}, anna, confirm_loss=True)
    assert Invoice.objects.get(name="RE-1").organization_id == paar["ziel"].pk
    assert list(Link.objects.values_list("customer", flat=True)) == ["CUST-1"]


@pytest.fixture
def zwei_unternehmen(anna):
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=anna, company=zweite)
    return erste, zweite


def test_stand_anderer_unternehmen_zieht_mit_und_getrennt_nur_eines(client, anna, zwei_unternehmen):
    erste, zweite = zwei_unternehmen
    ziel = org(anna, name="Acme", company=erste, status="kunde")
    quelle = org(anna, name="Acme GmbH", company=zweite, status="quali_call")
    merge.merge(ziel, [quelle], {}, anna)
    stand = OrganizationState.objects.get(organization=ziel, company=zweite)
    assert stand.status == "quali_call"
    ziel.refresh_from_db()
    assert ziel.status == "kunde"
    states.set_mode("separate")
    a, b = org(anna, name="Beta", company=erste), org(anna, name="Beta GmbH", company=zweite)
    with pytest.raises(Exception):
        merge.merge(a, [b], {}, anna)
    states.set_mode("shared")


def test_gemeinsame_kartei_nichts_aus_einem_fremden_unternehmen(anna, zwei_unternehmen):
    erste, zweite = zwei_unternehmen
    cora = get_user_model().objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=cora, company=erste)
    ziel = org(anna, name="Acme", company=erste)
    quelle = org(anna, name="Acme GmbH", company=zweite)
    with acting_as(anna):
        Contact.objects.create(user=anna, organization=quelle, last_name="Fremd", company=zweite)
    preview = merge.preview(ziel, [quelle], cora)
    assert {e["reason"] for e in preview["blocked"]} == {"company"}
    with pytest.raises(DataRuleError):
        merge.merge(ziel, [quelle], {}, cora)
    assert Organization.objects.filter(pk=quelle.pk).exists()
    # Wer zu beiden gehoert, darf.
    assert merge.preview(ziel, [quelle], anna)["blocked"] == []


# --- Import ----------------------------------------------------------------------------------------


def _upload(text, name="liste.csv"):
    return SimpleUploadedFile(name, text.encode("utf-8") if isinstance(text, str) else text)


CSV = (
    "Firma;Vorname;Nachname;E-Mail;Telefon;PLZ;Ort;Status;Website\n"
    "Acme GmbH;Anna;Alt;anna@acme.de;030 1234567;10115;Berlin;Kunde;acme.de\n"
    "Beta KG;Bodo;Bauer;bodo@beta.de;kaputt;;Köln;Lead;\n"
    "ACME AG;Carl;Neu;carl@acme.de;;;;;https://www.acme.de\n"
    "Delta;;;;;;;Gibtsnicht;\n"
    "Echo UG;;;info@echo.de;+49 40 555666;;Hamburg;;\n"
)


def test_import_schlaegt_zuordnung_vor(client, anna):
    body = client.post("/api/imports/crm.organizations/analyze", {"file": _upload(CSV)}).json()
    assert body["mapping"] == {"0": "name", "1": "first_name", "2": "last_name", "3": "email", "4": "phone",
                               "5": "postal_code", "6": "city", "7": "status", "8": "website"}
    assert body["total"] == 5


def test_import_mit_fehlerhaften_zeilen_und_dubletten(client, anna):
    mapping = client.post("/api/imports/crm.organizations/analyze", {"file": _upload(CSV)}).json()["mapping"]
    probe = client.post("/api/imports/crm.organizations/run",
                        {"file": _upload(CSV), "mapping": json.dumps(mapping), "dry_run": "1"}).json()
    assert Organization.objects.count() == 0 and Contact.objects.count() == 0  # Probe schreibt nichts
    report = client.post("/api/imports/crm.organizations/run", {"file": _upload(CSV), "mapping": json.dumps(mapping)}).json()
    assert report["counts"] == probe["counts"] == {"created": 2, "updated": 0, "skipped": 1, "failed": 2}
    status = {r["row"]: r for r in report["rows"]}
    assert status[3]["status"] == "failed" and "Telefon" in status[3]["message"]
    assert status[4]["status"] == "skipped" and "Acme GmbH" in status[4]["duplicate"]["label"]
    assert status[5]["status"] == "failed"
    acme = Organization.objects.get(name="Acme GmbH")
    assert acme.status == "kunde" and acme.contact.email == "anna@acme.de"
    assert acme.contact.phone_country == "+49" and acme.contact.phone_number == "301234567"
    echo = Organization.objects.get(name="Echo UG")
    # Ohne Person gehoeren E-Mail und Telefon der Organisation.
    assert echo.email == "info@echo.de" and echo.phone_number == "40555666" and not echo.contacts.exists()


def test_import_ergaenzt_dubletten(client, anna):
    org(anna, name="Acme GmbH", city="")
    text = "Firma;Ort;Vorname;Nachname;E-Mail\nAcme AG;Berlin;Carl;Neu;carl@acme.de\n"
    mapping = client.post("/api/imports/crm.organizations/analyze", {"file": _upload(text)}).json()["mapping"]
    report = client.post("/api/imports/crm.organizations/run",
                         {"file": _upload(text), "mapping": json.dumps(mapping), "duplicates": "update"}).json()
    assert report["counts"]["updated"] == 1
    acme = Organization.objects.get()
    assert acme.name == "Acme GmbH" and acme.city == "Berlin"
    assert acme.contacts.get().email == "carl@acme.de"


def test_import_aus_excel_und_vcard(client, anna):
    data = tabular.write_xlsx(["Unternehmen", "Ort"], [["Zeta GmbH", "Bonn"], ["Zeta GmbH", "Bonn"]])
    mapping = client.post("/api/imports/crm.organizations/analyze", {"file": _upload(data, "a.xlsx")}).json()["mapping"]
    report = client.post("/api/imports/crm.organizations/run",
                         {"file": _upload(data, "a.xlsx"), "mapping": json.dumps(mapping)}).json()
    # Die zweite Zeile ist eine Dublette der ersten - auch innerhalb derselben Datei.
    assert report["counts"] == {"created": 1, "updated": 0, "skipped": 1, "failed": 0}
    vcf = "BEGIN:VCARD\nVERSION:3.0\nN:Muster;Max;;;\nORG:Omega AG\nEMAIL:max@omega.de\nEND:VCARD\n"
    mapping = client.post("/api/imports/crm.organizations/analyze", {"file": _upload(vcf, "k.vcf")}).json()["mapping"]
    report = client.post("/api/imports/crm.organizations/run", {"file": _upload(vcf, "k.vcf"), "mapping": json.dumps(mapping)}).json()
    assert report["counts"]["created"] == 1
    assert Contact.objects.get(email="max@omega.de").organization.name == "Omega AG"


def test_import_prueft_zusatzfelder_wie_die_api(client, anna):
    CustomField.objects.create(table="crm_organizations", name="x_kdnr", label_de="Kundennummer", kind="text",
                               required=True)
    text = "Firma;Kundennummer\nAcme;K-1\nBeta;\n"
    mapping = client.post("/api/imports/crm.organizations/analyze", {"file": _upload(text)}).json()["mapping"]
    assert mapping == {"0": "name", "1": "x_kdnr"}
    report = client.post("/api/imports/crm.organizations/run", {"file": _upload(text), "mapping": json.dumps(mapping)}).json()
    assert report["counts"]["created"] == 1 and report["counts"]["failed"] == 1
    assert "Pflichtfeld" in report["rows"][1]["message"]


def test_import_haelt_pruefregeln_ein_auch_ohne_zusatzfeld(client, anna):
    from core.backend.platform.models import CustomCheck

    CustomCheck.objects.create(table="crm_organizations", message_de="Kein Partner",
                               condition={"match": "all", "items": [{"field": "status", "op": "eq", "value": "partner"}]})
    text = "Firma;Status\nAcme;Kunde\nBeta;Partner\n"
    mapping = {"0": "name", "1": "status"}
    report = client.post("/api/imports/crm.organizations/run", {"file": _upload(text), "mapping": json.dumps(mapping)}).json()
    assert report["counts"]["created"] == 1 and report["counts"]["failed"] == 1, report
    assert report["rows"][1]["message"] == "Kein Partner"
    assert not Organization.objects.filter(name="Beta").exists()


def test_import_schickt_keine_webhooks_je_zeile(client, anna, monkeypatch, django_capture_on_commit_callbacks):
    from . import webhook_events

    sent = []
    monkeypatch.setattr(webhook_events, "emit", lambda name, data, **kw: sent.append(name))
    text = "Firma;Vorname;Nachname\nAcme;Anna;Alt\nBeta;Bodo;Bauer\n"
    mapping = {"0": "name", "1": "first_name", "2": "last_name"}
    with django_capture_on_commit_callbacks(execute=True):
        report = client.post("/api/imports/crm.organizations/run", {"file": _upload(text),
                                                                    "mapping": json.dumps(mapping)}).json()
    assert report["counts"]["created"] == 2
    assert sent == []
    # Seit CRM 0.9 nach dem Commit, mit dem alten Ereignis `crm.lead.created` als Alias (bis CRM 1.0).
    with django_capture_on_commit_callbacks(execute=True):
        org(anna, name="Von Hand")
    assert sent == ["crm.organization.created", "crm.lead.created"]


# --- Wiedervorlagen ----------------------------------------------------------------------------------


def test_wiedervorlage_ueber_die_api_und_erledigt_in_der_chronik(client, anna):
    acme = org(anna, name="Acme")
    due = (timezone.now() + timedelta(days=1)).isoformat()
    row = send(client, "post", "/api/db/crm_followups", {"organization_id": str(acme.pk), "title": "Angebot nachfassen",
                                                         "due_at": due, "assigned_to_id": anna.pk}).json()[0]
    assert row["organization_name"] == "Acme"
    response = send(client, "patch", f"/api/db/crm_followups?id=eq.{row['id']}", {"done_at": timezone.now().isoformat()})
    assert response.status_code == 200
    entry = Activity.objects.get(organization=acme, kind=Activity.FOLLOWUP)
    assert entry.summary == "Angebot nachfassen" and entry.user == anna
    assert FollowUp.objects.get().done_by == anna
    # Noch einmal speichern schreibt keinen zweiten Eintrag.
    send(client, "patch", f"/api/db/crm_followups?id=eq.{row['id']}", {"notes": "x"})
    assert Activity.objects.filter(kind=Activity.FOLLOWUP).count() == 1
    assert send(client, "post", "/api/db/crm_followups", {"organization_id": str(acme.pk), "title": "",
                                                          "due_at": due}).status_code == 400


def test_meldung_am_morgen_einmal_am_tag_und_ueber_zeitzonen(anna, settings):
    settings.TIME_ZONE = "Europe/Berlin"
    acme = org(anna, name="Acme")
    berlin = timezone.get_default_timezone()
    morgen_acht = datetime(2026, 11, 3, 8, 0, tzinfo=berlin)
    with acting_as(anna):
        # 23:30 Berlin am selben Tag ist in UTC schon 22:30 - faellig heute, nicht morgen.
        FollowUp.objects.create(user=anna, organization=acme, title="Spät", due_at=datetime(2026, 11, 3, 23, 30, tzinfo=berlin))
        FollowUp.objects.create(user=anna, organization=acme, title="Gestern", due_at=morgen_acht - timedelta(days=1))
        # 00:30 Berlin am naechsten Tag ist 23:30 UTC heute - trotzdem erst morgen faellig.
        FollowUp.objects.create(user=anna, organization=acme, title="Morgen",
                                due_at=datetime(2026, 11, 3, 23, 30, tzinfo=dt_timezone.utc))
        FollowUp.objects.create(user=anna, organization=acme, title="Erledigt", due_at=morgen_acht,
                                done_at=morgen_acht)
    assert followups.due(morgen_acht).count() == 2
    assert followups.send_reminders(morgen_acht.replace(hour=6)) == "Noch zu früh am Tag"
    followups.send_reminders(morgen_acht)
    followups.send_reminders(morgen_acht + timedelta(hours=2))
    meldung = Notification.objects.get(user=anna)
    assert meldung.key == "crm.followups.notify" and meldung.params == {"count": 2}
    assert meldung.href == "/crm/wiedervorlagen"


def test_wiedervorlage_gehoert_dem_unternehmen_und_getrennt_sieht_das_andere_sie_nicht(client, anna, zwei_unternehmen):
    erste, zweite = zwei_unternehmen
    cora = get_user_model().objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=cora, company=zweite)
    acme = org(anna, name="Acme", company=erste)
    with acting_as(anna):
        FollowUp.objects.create(user=anna, organization=acme, title="Intern", due_at=timezone.now(), company=erste)
    states.set_mode("separate")
    client.logout()
    assert client.login(username="cora", password=PASSWORD)
    assert client.get("/api/db/crm_followups").json() == []
    assert send(client, "post", "/api/db/crm_followups", {"organization_id": str(acme.pk), "title": "x",
                                                          "due_at": timezone.now().isoformat()}).status_code == 400
    states.set_mode("shared")


# --- Zustaendige nur aus dem Team ------------------------------------------------------------------


@pytest.fixture
def kunde(anna):
    """Ein Portal-Konto (Kunde) mit Benutzernamen - darf nie zustaendig werden."""
    from core.backend.platform.models import PortalAccount

    user = get_user_model().objects.create_user("kunde", password=PASSWORD, email="kunde@kunde.de")
    PortalAccount.objects.create(user=user, module="kundenportal", subject="x", company=companies.first_company())
    return user


def test_import_teilt_keine_portal_konten_zu(client, anna, kunde):
    text = "Firma;Zuständig\nAcme;kunde\nBeta;anna\n"
    mapping = {"0": "name", "1": "assigned_to"}
    report = client.post("/api/imports/crm.organizations/run", {"file": _upload(text), "mapping": json.dumps(mapping)}).json()
    assert report["counts"] == {"created": 1, "updated": 0, "skipped": 0, "failed": 1}
    assert Organization.objects.get(name="Beta").assigned_to_id == anna.pk


def test_zustaendig_ueber_die_api_nur_aus_dem_team(client, anna, kunde):
    acme = org(anna, name="Acme")
    response = send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"assigned_to_id": kunde.pk})
    assert response.status_code == 400
    assert send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"assigned_to_id": anna.pk}).status_code == 200
    with pytest.raises(DataRuleError):
        states.clean(acme, {"assigned_to_id": kunde.pk})


def test_wiedervorlage_nur_fuer_das_team(client, anna, kunde):
    from core.backend.database.errors import DataRuleError as Fehler

    from .mcp_tools import McpToolError, crm_create_followup

    acme = org(anna, name="Acme")
    due = (timezone.now() + timedelta(days=1)).isoformat()
    assert send(client, "post", "/api/db/crm_followups", {"organization_id": str(acme.pk), "title": "x", "due_at": due,
                                                          "assigned_to_id": kunde.pk}).status_code == 400
    with pytest.raises(McpToolError):
        crm_create_followup(anna, {"organization_id": str(acme.pk), "title": "x", "due_at": due[:10],
                                   "assigned_to": "kunde"})
    with acting_as(anna):
        row = FollowUp.objects.create(user=anna, organization=acme, title="Alt", due_at=timezone.now())
    row.assigned_to = kunde
    with pytest.raises(Fehler):
        row.save()
    # Eine alte Zeile, die schon so dasteht: die Glocke laeutet trotzdem nur beim Team.
    FollowUp.objects.filter(pk=row.pk).update(assigned_to=kunde)
    followups.send_reminders(timezone.now().replace(hour=12))
    assert not Notification.objects.filter(user=kunde).exists()


# --- Suche, Ohne Skript -------------------------------------------------------------------------------


def test_suche_findet_organisation_kontakt_und_telefon(client, anna):
    acme = org(anna, name="Acme GmbH", phone_area="30", phone_number="1234567")
    with acting_as(anna):
        Contact.objects.create(user=anna, organization=acme, first_name="Clara", last_name="Weiß")
    groups = client.get("/api/search", {"q": "030 1234567"}).json()["groups"]
    crm = next(g for g in groups if g["module"] == "crm")
    assert crm["hits"][0]["href"] == f"/crm/organisation/{acme.pk}"
    groups = client.get("/api/search", {"q": "Clara"}).json()["groups"]
    assert next(g for g in groups if g["module"] == "crm")["hits"][0]["kind"] == "crm.search.contact"


def test_das_crm_haengt_nicht_mehr_vom_skript_modul_ab():
    from pathlib import Path

    module = json.loads((Path(__file__).resolve().parents[1] / "module.json").read_text())
    assert "scripts" not in module["depends_on"]
    field = Activity._meta.get_field("script_id")
    assert not field.is_relation


def test_anruf_mit_fremdem_skript_speichert_keine_kennung(client, anna):
    """`script_id` ist kein Fremdschluessel mehr - die Anrufe pruefen selbst, ob das Konto das Skript sieht."""
    Script = apps.get_model("scripts", "Script")
    bert = get_user_model().objects.create_user("bert", password=PASSWORD)
    fremd = Script.objects.create(user=bert, title="Fremd")
    eigen = Script.objects.create(user=anna, title="Eigen")
    acme = org(anna, name="Acme")
    for script, erwartet in ((fremd, None), (eigen, eigen.pk)):
        response = send(client, "post", "/api/crm/anrufe/calls", {"organization_id": str(acme.pk), "reached": True,
                                                                  "script_id": str(script.pk), "script_title": "x"})
        assert response.status_code == 200, response.content
        assert Activity.objects.filter(kind=Activity.CALL).order_by("-created_at").first().script_id == erwartet
    # Ueber /api/db laesst sich die Kennung nicht setzen.
    row = send(client, "post", "/api/db/crm_activities", {"organization_id": str(acme.pk), "kind": "note",
                                                          "script_id": str(fremd.pk)}).json()[0]
    assert row["script_id"] is None
