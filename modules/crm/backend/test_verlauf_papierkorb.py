"""
Verlauf je Feld und Papierkorb (Core 1.3.8) am CRM: Organisationen und Kontakte.

- **Verlauf** ueber jeden Schreibweg (Oberflaeche, API-Schluessel, MCP, Import, Massenaenderung,
  `QuerySet.update`, Sicherung), mit Rechten je Zeile, Spalte und Unternehmen, und der Aufbewahrung.
- **Papierkorb:** ausgeblendet ueberall (`/api/db`, Suche, Export, MCP, Zaehlungen), wiederherstellen
  (mit Kontakten), endgueltig nur Administratoren, Frist, Nummern bleiben vergeben, Zusammenfuehren
  und Demo loeschen wirklich.
"""

import dataclasses
import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from core.backend import registry
from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database import history, trash
from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.exports import grant_export
from core.backend.platform.models import CustomField, FieldChange, RecordSettings

from . import states
from .test_unternehmen import welt  # noqa: F401 - die Welt mit zwei Unternehmen
from .models import Contact, Organization

PASSWORD = "Richtig-2026-x"


def send(client, method, path, body=None, **headers):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json", **headers)


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def changes(table, row, **filters):
    return list(FieldChange.objects.filter(table=table, row_id=str(row.pk), **filters).order_by("id"))


@pytest.fixture
def anna(db, client):
    states.forget()
    user = get_user_model().objects.create_user("anna", password=PASSWORD)
    login(client, user)
    yield user
    states.forget()


@pytest.fixture
def chefin(db):
    return get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)


@pytest.fixture
def acme(anna):
    with acting_as(anna):
        org = Organization.objects.create(user=anna, name="Acme", phone_area="30", phone_number="1234567")
        Contact.objects.create(user=anna, organization=org, first_name="Clara", last_name="Weiß")
    return org


def fresh(client, at=None):
    session = client.session
    session[SESSION_KEY] = timezone.now().timestamp() if at is None else at
    session.save()


def history_of(client, table, row, **headers):
    response = client.get(f"/api/history/{table}/{row.pk}", **headers)
    assert response.status_code == 200, response.content
    return response.json()["entries"]


# --- Verlauf: die Schreibwege -----------------------------------------------------------------------


def test_oberflaeche_wer_hat_die_telefonnummer_geaendert(client, anna, acme):
    response = send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"phone_number": "7654321"})
    assert response.status_code == 200, response.content
    entries = history_of(client, "crm_organizations", acme)
    change = next(e for e in entries if e["field"] == "phone_number")
    assert (change["old"], change["new"], change["actor"], change["via"]) == ("1234567", "7654321", "anna", "ui")
    assert change["label"]  # der Name des Felds kommt mit
    assert entries[-1]["action"] == "created"
    # Unveraendertes erzeugt nichts.
    send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"phone_number": "7654321"})
    assert len(changes("crm_organizations", acme, field="phone_number")) == 1


def test_mit_schluessel_ist_der_weg_api(client, anna, acme):
    grant_export("anna")
    secret = send(client, "post", "/api/api-keys", {"name": "t"}).json()["secret"]
    client.logout()
    response = send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"city": "Köln"},
                    HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200, response.content
    change = changes("crm_organizations", acme, field="city")[0]
    assert (change.via, change.actor_name, change.new) == ("api", "anna", "Köln")
    # Lesen geht mit dem Schluessel auch - es ist dasselbe, was `/api/db` von der Zeile zeigt.
    assert history_of(client, "crm_organizations", acme, HTTP_AUTHORIZATION=f"Bearer {secret}")


def test_mcp_legt_an_und_der_weg_ist_mcp(client, anna, acme):
    grant_export("anna")
    secret = send(client, "post", "/api/api-keys", {"name": "t"}).json()["secret"]
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "crm_create_contact", "arguments": {"organization_id": str(acme.pk), "last_name": "Neu"}}}
    response = client.post("/mcp", data=json.dumps(body), content_type="application/json",
                           HTTP_AUTHORIZATION=f"Bearer {secret}")
    assert response.status_code == 200 and not response.json()["result"].get("isError"), response.content
    neu = Contact.objects.get(last_name="Neu")
    created = changes("crm_contacts", neu)[0]
    assert (created.action, created.via, created.actor_name) == ("created", "mcp", "anna")


def test_import_traegt_den_weg_import(anna, acme):
    from core.backend.platform.imports import run_rows

    from .importing import TARGET

    with transaction.atomic():
        result = run_rows(TARGET, anna, [["Neue GmbH", "Bonn"]], {0: "name", 1: "city"}, mode="create")
    assert result["counts"]["created"] == 1, result
    neu = Organization.objects.get(name="Neue GmbH")
    assert changes("crm_organizations", neu)[0].via == "import"


def test_massenaenderung_und_queryset_update(client, anna, acme):
    with acting_as(anna):
        zweite = Organization.objects.create(user=anna, name="Zweite")
    ids = f"{acme.pk},{zweite.pk}"
    response = send(client, "patch", f"/api/db/crm_organizations?id=in.({ids})", {"industry": "Handel"})
    assert response.status_code == 200, response.content
    assert {c.row_id for c in FieldChange.objects.filter(field="industry")} == {str(acme.pk), str(zweite.pk)}
    # `QuerySet.update` (Abgleiche, Code eines Moduls) laeuft an `save()` vorbei - und landet trotzdem im Verlauf.
    Organization.objects.filter(pk__in=[acme.pk, zweite.pk]).update(city="Hamburg")
    entries = FieldChange.objects.filter(field="city")
    assert entries.count() == 2 and {e.via for e in entries} == {"system"} and {e.new for e in entries} == {"Hamburg"}


def test_zusatzfelder_kommen_in_den_verlauf(client, anna, acme):
    CustomField.objects.create(table="crm_organizations", name="x_kundennr", kind="text", label_de="Kundennummer")
    send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"x_kundennr": "K-1"})
    send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"x_kundennr": "K-2"})
    entries = [e for e in history_of(client, "crm_organizations", acme) if e["field"] == "x_kundennr"]
    assert [(e["old"], e["new"], e["label"]) for e in entries] == [("K-1", "K-2", "Kundennummer"), ("", "K-1", "Kundennummer")]


def test_sicherung_holt_aus_dem_papierkorb_mit_dem_weg_sicherung(anna, acme):
    data = {name: [row_to_dict(r, t) for r in q] for name, t, q in export_tables(anna)}
    acme.delete()
    with acting_as(anna):  # wie in der Anfrage: der Verlauf nennt, wer einspielt
        written = restore_atomically(anna, data, lambda path: None)
    assert written.get("Aus dem Papierkorb geholt") == 1
    assert Organization.objects.filter(pk=acme.pk).exists() and Contact.objects.filter(organization=acme).exists()
    restored = changes("crm_organizations", acme, action="restored")[0]
    assert (restored.via, restored.actor_name) == ("restore", "anna")


def test_geheimes_und_servergesetztes_kommt_nicht_hinein(anna, acme):
    tracked = history.tracked_fields(registry.TABLES["crm_organizations"])
    assert "phone_number" in tracked
    for skipped in ("id", "created_at", "updated_at", "deleted_at", "display_id", "number", "status", "external_data"):
        assert skipped not in tracked, skipped


# --- Verlauf: wer ihn sieht -------------------------------------------------------------------------


def test_spalte_ohne_leserecht_fehlt_im_verlauf(client, anna, acme, monkeypatch):
    send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"phone_number": "7654321", "city": "Bonn"})
    table = registry.TABLES["crm_organizations"]
    monkeypatch.setitem(registry.TABLES, "crm_organizations",
                        dataclasses.replace(table, read_rights={"phone_number": "crm.geheim"}))
    history.forget()
    fields = {e["field"] for e in history_of(client, "crm_organizations", acme)}
    assert "city" in fields and "phone_number" not in fields
    history.forget()


def test_fremdes_unternehmen_sieht_keinen_verlauf_und_holt_nichts_zurueck(client, welt):
    states.set_mode("separate")
    acme, cora = welt["acme"], welt["cora"]
    login(client, cora)
    assert client.get(f"/api/history/crm_organizations/{acme.pk}").status_code == 404
    acme.delete()
    counts = {t["name"]: t["count"] for t in client.get("/api/trash").json()["tables"]}
    assert counts["crm_organizations"] == 0
    assert client.get("/api/trash/crm_organizations").json()["rows"] == []
    assert send(client, "post", "/api/trash/crm_organizations/restore", {"ids": [str(acme.pk)]}).json() == {"restored": 0}
    assert Organization.all_objects.get(pk=acme.pk).in_trash
    # anna (erstes Unternehmen) holt sie zurueck.
    login(client, welt["anna"])
    assert send(client, "post", "/api/trash/crm_organizations/restore", {"ids": [str(acme.pk)]}).json() == {"restored": 1}


def test_unbekannte_tabelle_kaputte_kennung_und_ohne_verlauf_sind_404(client, anna, acme):
    assert client.get(f"/api/history/crm_gibts_nicht/{acme.pk}").status_code == 404
    assert client.get("/api/history/crm_organizations/kaputt").status_code == 404
    assert client.get("/api/history/gibts_nicht/1").status_code == 404
    acme.delete()
    # Eine Zeile im Papierkorb hat keinen Verlauf zu zeigen - sie ist fuer `/api/db` weg.
    assert client.get(f"/api/history/crm_organizations/{acme.pk}").status_code == 404


def test_aufbewahrung_raeumt_alten_verlauf_auf(anna, acme):
    old = FieldChange.objects.filter(row_id=str(acme.pk)).first()
    FieldChange.objects.filter(pk=old.pk).update(at=timezone.now() - timedelta(days=800))
    assert history.cleanup() == "1"
    assert not FieldChange.objects.filter(pk=old.pk).exists()


# --- Papierkorb: ausgeblendet ueberall ------------------------------------------------------------------


def test_geloeschtes_ist_ueberall_weg(client, anna, acme):
    grant_export("anna")
    kontakt = Contact.objects.get(organization=acme)
    response = client.delete(f"/api/db/crm_organizations?id=eq.{acme.pk}")
    assert response.status_code == 200 and response.json()["deleted"] == 2  # die Organisation und ihr Kontakt
    assert Organization.all_objects.get(pk=acme.pk).deleted_by == anna
    assert Contact.all_objects.get(pk=kontakt.pk).in_trash
    assert client.get("/api/db/crm_organizations").json() == []
    assert client.get("/api/db/crm_contacts").json() == []
    groups = client.get("/api/search", {"q": "Acme"}).json()["groups"]
    assert not any(g["module"] == "crm" and g["hits"] for g in groups)
    exported = client.get("/api/export/crm_organizations", {"format": "csv"})
    assert exported.status_code == 200 and "Acme" not in exported.content.decode("utf-8-sig")
    assert not any(name == "crm_organizations" and q.exists() for name, _, q in export_tables(anna))
    from .mcp_tools import crm_search

    assert crm_search(anna, {"query": "Acme"})["organizations"] == []
    deleted = changes("crm_organizations", acme, action="deleted")[0]
    assert (deleted.actor_name, deleted.via) == ("anna", "ui")


def test_chronik_einer_organisation_im_papierkorb_ist_aus_der_sicht(client, anna, acme):
    assert client.get("/api/db/crm_activities").json() != []
    acme.delete()
    assert client.get("/api/db/crm_activities").json() == []
    # Die Chronik bleibt (sie hat keinen Papierkorb) und kommt mit der Organisation zurueck.
    trash.restore(Organization, [acme.pk])
    assert client.get("/api/db/crm_activities").json() != []


# --- Papierkorb: wiederherstellen und endgueltig ----------------------------------------------------------


def test_wiederherstellen_holt_die_kontakte_mit(client, anna, acme):
    assert client.delete(f"/api/db/crm_organizations?id=eq.{acme.pk}").status_code == 200
    overview = client.get("/api/trash").json()
    counts = {t["name"]: t["count"] for t in overview["tables"] if t["count"]}
    assert counts == {"crm_organizations": 1, "crm_contacts": 1} and overview["trash_days"] == 30
    rows = client.get("/api/trash/crm_organizations").json()["rows"]
    assert [r["label"] for r in rows] == ["Acme"] and rows[0]["deleted_by"] == "anna"
    assert send(client, "post", "/api/trash/crm_organizations/restore", {"ids": [str(acme.pk)]}).json() == {"restored": 1}
    assert Organization.objects.filter(pk=acme.pk).exists()
    assert Contact.objects.filter(organization=acme).count() == 1
    assert changes("crm_contacts", Contact.objects.get(), action="restored")


def test_ein_kontakt_kommt_nicht_ohne_seine_organisation(client, anna, acme):
    kontakt = Contact.objects.get(organization=acme)
    acme.delete()
    response = send(client, "post", "/api/trash/crm_contacts/restore", {"ids": [str(kontakt.pk)]})
    assert response.status_code == 409 and "Acme" in response.json()["detail"]


def test_ein_einzeln_geloeschter_kontakt_bleibt_wenn_die_organisation_zurueckkommt(anna, acme):
    kontakt = Contact.objects.get(organization=acme)
    kontakt.delete()
    acme.delete()
    trash.restore(Organization, [acme.pk])
    # Er ging vorher und fuer sich - er bleibt im Papierkorb.
    assert Contact.all_objects.get(pk=kontakt.pk).in_trash


def test_endgueltig_nur_ein_administrator(client, anna, chefin, acme):
    acme.delete()
    assert send(client, "post", "/api/trash/crm_organizations/purge", {"ids": [str(acme.pk)]}).status_code == 403
    assert Organization.all_objects.filter(pk=acme.pk).exists()
    login(client, chefin)
    assert send(client, "post", "/api/trash/crm_organizations/purge", {"ids": [str(acme.pk)]}).json() == {"deleted": 1}
    assert not Organization.all_objects.filter(pk=acme.pk).exists()
    assert not Contact.all_objects.exists()
    # Mit der Zeile geht ihr Verlauf.
    assert not FieldChange.objects.filter(row_id=str(acme.pk)).exists()


def test_leeren_braucht_frische_anmeldung(client, chefin, acme):
    acme.delete()
    login(client, chefin)
    fresh(client, at=0)
    assert send(client, "post", "/api/trash/empty", {}).status_code == 403
    assert Organization.all_objects.exists()
    fresh(client)
    response = send(client, "post", "/api/trash/empty", {})
    assert response.status_code == 200, response.content
    assert not Organization.all_objects.exists()


def test_fristen_nur_administratoren_frisch_und_in_grenzen(client, anna, chefin):
    assert send(client, "put", "/api/trash/settings", {"trash_days": 5}).status_code == 403
    login(client, chefin)
    fresh(client, at=0)  # die Anmeldung ist alt
    # Eine kuerzere Frist loescht endgueltig - nur frisch angemeldet (Sicherheits-Review 29.10.2026).
    response = send(client, "put", "/api/trash/settings", {"trash_days": 1})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    assert RecordSettings.load().trash_days == 30
    fresh(client)
    assert send(client, "put", "/api/trash/settings", {"trash_days": 0}).status_code == 400
    assert send(client, "put", "/api/trash/settings", {"history_days": True}).status_code == 400
    assert send(client, "put", "/api/trash/settings", {"trash_days": 7}).json()["trash_days"] == 7


def test_nach_der_frist_geht_es_endgueltig(anna, acme):
    RecordSettings.objects.update_or_create(pk=1, defaults={"trash_days": 10})
    with acting_as(anna):
        frisch = Organization.objects.create(user=anna, name="Frisch")
    acme.delete()
    frisch.delete()
    Organization.all_objects.filter(pk=acme.pk).update(deleted_at=timezone.now() - timedelta(days=11))
    trash.purge_expired()
    assert not Organization.all_objects.filter(pk=acme.pk).exists()
    assert Organization.all_objects.get(pk=frisch.pk).in_trash


def test_die_nummer_bleibt_vergeben(anna, acme):
    assert acme.display_id == "O1"
    acme.delete()
    with acting_as(anna):
        neu = Organization.objects.create(user=anna, name="Neu")
    assert neu.display_id == "O2"
    trash.restore(Organization, [acme.pk])
    assert sorted(Organization.objects.values_list("display_id", flat=True)) == ["O1", "O2"]
    # Und ein Kontakt an der zurueckgekommenen zaehlt dort weiter.
    with acting_as(anna):
        kontakt = Contact.objects.create(user=anna, organization=acme, last_name="Zwei")
    assert kontakt.display_id == "O1M2"


def test_zusammenfuehren_loescht_die_quelle_endgueltig(client, anna, acme):
    from . import merge

    with acting_as(anna):
        quelle = Organization.objects.create(user=anna, name="Acme GmbH")
    merge.merge(acme, [quelle], {}, anna)
    # Nicht in den Papierkorb - die Quelle ging im Ziel auf, ein Alias fuehrt weiter.
    assert not Organization.all_objects.filter(pk=quelle.pk).exists()


def test_demo_zuruecksetzen_loescht_auch_den_papierkorb(anna, acme, settings):
    from core.backend.platform import demo

    from . import demo as crm_demo

    settings.DEMO = True
    acme.delete()
    with trash.deleting_for_real():
        crm_demo.clear(None)
    assert not Organization.all_objects.exists() and not Contact.all_objects.exists()
    assert demo.inventory("crm")["organization"] == 0


def test_signale_merken_den_papierkorb(anna, acme):
    from core.backend.database.trash import restored, trashed

    seen = []

    def heard(sender, ids, **kwargs):
        seen.append((sender.__name__, len(ids)))

    trashed.connect(heard)
    restored.connect(heard)
    try:
        with acting_as(anna):
            acme.delete()
            trash.restore(Organization, [acme.pk])
    finally:
        trashed.disconnect(heard)
        restored.disconnect(heard)
    assert seen.count(("Organization", 1)) == 2 and seen.count(("Contact", 1)) == 2


def test_kein_neuer_verweis_auf_eine_zeile_im_papierkorb(client, anna, acme):
    acme.delete()
    response = send(client, "post", "/api/db/crm_contacts", {"organization_id": str(acme.pk), "last_name": "Neu"})
    assert response.status_code in (400, 403, 404), response.content
    assert not Contact.all_objects.filter(last_name="Neu").exists()
