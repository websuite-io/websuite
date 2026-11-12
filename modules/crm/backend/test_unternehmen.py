"""
Mehrere Unternehmen im CRM (CRM 0.8, Core 1.3.5 Stufe 2): die Kundenkartei gemeinsam oder getrennt.

- **getrennt:** eine Organisation eines fremden Unternehmens gibt es nicht - auf keinem Weg (`/api/db`,
  `/api/crm`, MCP, Anrufe, Verweise).
- **gemeinsam:** dieselbe Organisation, ihr Status je Unternehmen unabhaengig - samt Filter, Zaehler,
  Chronik (seit CRM 0.9 ohne Leads).
- Der Schalter aendert keine Daten; Sicherung im Rundlauf; `X-Company` bei MCP; die Migration.
"""

import json
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.exports import grant_export
from core.backend.platform.models import Company, CompanyMember

from . import states
from .models import Activity, Contact, LeadAlias, Organization, OrganizationState

PASSWORD = "Richtig-2026-x"


def send(client, method, path, body=None, **headers):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json", **headers)


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


@pytest.fixture
def welt(db):
    """Zwei Unternehmen; anna nur im ersten, cora nur in OpenMoto, bert in beiden. Eine Organisation je Unternehmen."""
    states.forget()
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD)
    bert = User.objects.create_user("bert", password=PASSWORD)
    cora = User.objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=bert, company=erste)
    CompanyMember.objects.create(user=bert, company=zweite)
    CompanyMember.objects.create(user=cora, company=zweite)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", status="kunde", company=erste)
        kontakt = Contact.objects.create(user=anna, organization=acme, last_name="Weiß")
        # Ein alter Lead von Acme (seit CRM 0.9 nur noch seine Kennung).
        lead = LeadAlias.objects.create(lead_id=uuid.uuid4(), organization=acme).lead_id
    with acting_as(cora):
        moto = Organization.objects.create(user=cora, name="Moto GmbH", company=zweite)
    yield {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "acme": acme,
           "kontakt": kontakt, "lead": lead, "moto": moto}
    states.forget()


def names(response):
    assert response.status_code == 200, response.content
    return sorted(row["name"] for row in response.json())


def org_row(client, org, **headers):
    response = client.get(f"/api/db/crm_organizations?id=eq.{org.pk}", **headers)
    assert response.status_code == 200, response.content
    rows = response.json()
    return rows[0] if rows else None


# --- Schalter ---------------------------------------------------------------------------------------


def test_vorgabe_gemeinsam_und_nur_admins_schalten(client, welt):
    login(client, welt["anna"])
    assert client.get("/api/crm/settings").json() == {"customer_file": "shared"}
    assert send(client, "put", "/api/crm/settings", {"customer_file": "separate"}).status_code == 403
    chefin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    login(client, chefin)
    assert send(client, "put", "/api/crm/settings", {"customer_file": "kaputt"}).status_code == 400
    assert send(client, "put", "/api/crm/settings", {"customer_file": "separate"}).json() == {
        "customer_file": "separate"}
    assert states.mode() == "separate"


# --- getrennt ---------------------------------------------------------------------------------------


def test_getrennt_fremde_organisation_gibt_es_nicht(client, welt):
    states.set_mode("separate")
    acme, lead = welt["acme"], welt["lead"]
    login(client, welt["cora"])
    assert names(client.get("/api/db/crm_organizations")) == ["Moto GmbH"]
    assert org_row(client, acme) is None
    assert client.get(f"/api/db/crm_contacts?organization_id=eq.{acme.pk}").json() == []
    assert client.get(f"/api/db/crm_activities?organization_id=eq.{acme.pk}").json() == []
    # Aendern trifft nichts, die eigenen Endpunkte sagen 404.
    assert send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"status": "lead"}).json() == []
    assert client.get(f"/api/crm/organizations/{acme.pk}/states").status_code == 404
    assert send(client, "put", f"/api/crm/organizations/{acme.pk}/states/{welt['zweite'].pk}",
                {"status": "lead"}).status_code == 404
    assert client.get(f"/api/crm/lead-aliases/{lead}").status_code == 404
    # Kein Verweis auf eine fremde Organisation.
    assert send(client, "post", "/api/db/crm_contacts", {"organization_id": str(acme.pk), "last_name": "X"}
                ).status_code == 400
    # Anrufe: nicht die Organisation, und ohne Organisation (nur mit alter Lead-Kennung) gar nicht.
    assert send(client, "post", "/api/crm/anrufe/calls", {"organization_id": str(acme.pk), "reached": False}
                ).status_code == 404
    assert send(client, "post", "/api/crm/anrufe/calls", {"lead_id": str(lead), "reached": False}
                ).status_code == 400
    Organization.objects.get(pk=acme.pk, status="kunde")
    # Wer in beiden ist, sieht unter „Alle“ beide - je mit dem Stand ihres Eigentuemers.
    login(client, welt["bert"])
    rows = client.get("/api/db/crm_organizations?order=name.asc").json()
    assert [(r["name"], r["status"], r["company_name"]) for r in rows] == [
        ("Acme", "kunde", welt["erste"].name), ("Moto GmbH", "lead", "OpenMoto")]


def test_getrennt_anlegen_im_gewaehlten_unternehmen(client, welt):
    states.set_mode("separate")
    login(client, welt["bert"])
    # Unter „Alle“ mit `company_id` - ein fremdes Unternehmen gibt es nicht.
    fremd = Company.objects.create(name="Fremd", short="FR")
    assert send(client, "post", "/api/db/crm_organizations", {"name": "X", "company_id": str(fremd.pk)}
                ).status_code == 404
    created = send(client, "post", "/api/db/crm_organizations",
                   {"name": "Neu bei OM", "company_id": str(welt["zweite"].pk)}).json()[0]
    assert created["company_id"] == str(welt["zweite"].pk)
    # Kontakte gehen mit ihrer Organisation, gleich was mitkommt.
    contact = send(client, "post", "/api/db/crm_contacts", {"organization_id": created["id"], "last_name": "K",
                                                             "company_id": str(welt["erste"].pk)}).json()[0]
    assert contact["company_id"] == str(welt["zweite"].pk)
    # Das Unternehmen einer Organisation wechselt nicht.
    response = send(client, "patch", f"/api/db/crm_organizations?id=eq.{created['id']}",
                    {"company_id": str(welt["erste"].pk)})
    assert response.status_code == 400
    # Person anlegen: die Firma wird nur im gewaehlten Unternehmen gesucht.
    person = send(client, "post", "/api/crm/people", {"first_name": "Ina", "last_name": "Moto", "company": "Acme",
                                                      "company_id": str(welt["zweite"].pk)}).json()
    assert person["organization_id"] != str(welt["acme"].pk)
    assert Organization.objects.get(pk=person["organization_id"]).company_id == welt["zweite"].pk


# --- gemeinsam --------------------------------------------------------------------------------------


def test_gemeinsam_status_je_unternehmen(client, welt):
    acme = welt["acme"]
    login(client, welt["cora"])
    assert names(client.get("/api/db/crm_organizations")) == ["Acme", "Moto GmbH"]
    row = org_row(client, acme)
    assert row["status"] == "" and row["contact_first_name"] == "" and row["company_id"] == str(welt["erste"].pk)
    # Kontakte der Organisation sieht jedes Unternehmen; die Chronik nur die eigene.
    assert len(client.get(f"/api/db/crm_contacts?organization_id=eq.{acme.pk}").json()) == 1
    assert client.get(f"/api/db/crm_activities?organization_id=eq.{acme.pk}").json() == []

    changed = send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}",
                   {"status": "quali_call", "contact_id": str(welt["kontakt"].pk), "source": "Messe"}).json()
    assert changed[0]["status"] == "quali_call" and changed[0]["contact_last_name"] == "Weiß"
    assert changed[0]["source"] == "Messe"
    state = OrganizationState.objects.get(organization=acme, company=welt["zweite"])
    assert (state.status, state.source) == ("quali_call", "Messe")
    acme.refresh_from_db()
    assert (acme.status, acme.source) == ("kunde", "")  # der Stand des Eigentuemers bleibt
    # Filter und Zaehler je Unternehmen.
    assert names(client.get("/api/db/crm_organizations?status=eq.quali_call")) == ["Acme"]
    assert client.get("/api/db/crm_organizations?status=eq.kunde").json() == []
    response = client.get("/api/db/crm_organizations?status=in.(kunde,gekuendigt)&count=exact&limit=1")
    assert response["X-Total-Count"] == "0"
    # Die Chronik: der Wechsel steht beim Unternehmen, das ihn machte.
    entry = Activity.objects.get(organization=acme, kind=Activity.STATUS_CHANGE)
    assert (entry.company_id, entry.status_to, entry.user_id) == (welt["zweite"].pk, "quali_call", welt["cora"].pk)
    assert len(client.get(f"/api/db/crm_activities?organization_id=eq.{acme.pk}").json()) == 2

    login(client, welt["anna"])
    assert org_row(client, acme)["status"] == "kunde"
    assert names(client.get("/api/db/crm_organizations?status=eq.kunde")) == ["Acme"]
    response = client.get("/api/db/crm_organizations?status=in.(kunde,gekuendigt)&count=exact&limit=1")
    assert response["X-Total-Count"] == "1"
    assert not any(a["kind"] == "status_change"
                   for a in client.get(f"/api/db/crm_activities?organization_id=eq.{acme.pk}").json())
    # Sortieren nach dem berechneten Status geht.
    assert client.get("/api/db/crm_organizations?order=status.desc").status_code == 200


def test_gemeinsam_ansprechpartner_ohne_eigenen_stand_vom_eigentuemer(client, welt):
    """Ein Unternehmen ohne Stand an der Organisation sieht ihren Ansprechpartner trotzdem (Liste nicht leer)."""
    acme = welt["acme"]
    Organization.objects.filter(pk=acme.pk).update(contact=welt["kontakt"])
    login(client, welt["cora"])
    row = org_row(client, acme)
    assert row["status"] == "" and row["contact_last_name"] == "Weiß"
    assert row["contact_id"] == str(welt["kontakt"].pk)
    # Mit eigenem Stand (ohne Ansprechpartner) gilt dieser.
    OrganizationState.objects.create(organization=acme, company=welt["zweite"], status="lead")
    assert org_row(client, acme)["contact_last_name"] == ""
    # Das Eigentuemer-Unternehmen sieht weiter seinen eigenen.
    login(client, welt["anna"])
    assert org_row(client, acme)["contact_last_name"] == "Weiß"


def test_gemeinsam_alle_und_stand_je_unternehmen(client, welt):
    acme = welt["acme"]
    login(client, welt["bert"])
    # Unter „Alle“: der Stand des Haupt-Unternehmens (ohne Wahl das erste).
    assert org_row(client, acme)["status"] == "kunde"
    described = client.get(f"/api/crm/organizations/{acme.pk}/states").json()
    assert described["customer_file"] == "shared"
    assert [(s["company_name"], s["status"], s["owner"]) for s in described["states"]] == [
        (welt["erste"].name, "kunde", True), ("OpenMoto", "", False)]
    described = send(client, "put", f"/api/crm/organizations/{acme.pk}/states/{welt['zweite'].pk}",
                     {"status": "lead", "assigned_to_id": welt["cora"].pk}).json()
    assert [(s["status"], s["assigned_to_username"]) for s in described["states"]] == [("kunde", ""), ("lead", "cora")]
    assert send(client, "put", f"/api/crm/organizations/{acme.pk}/states/{welt['zweite'].pk}",
                {"status": "kaputt"}).status_code == 400
    assert send(client, "put", f"/api/crm/organizations/{acme.pk}/states/{welt['zweite'].pk}",
                {"contact_id": str(Contact.objects.create(organization=welt["moto"], last_name="Z").pk)}
                ).status_code == 400
    fremd = Company.objects.create(name="Fremd", short="FR")
    assert send(client, "put", f"/api/crm/organizations/{acme.pk}/states/{fremd.pk}",
                {"status": "lead"}).status_code == 404
    # OpenMoto gewaehlt: dessen Stand.
    assert send(client, "put", "/api/companies/active", {"company": str(welt["zweite"].pk)}).status_code == 200
    assert org_row(client, acme)["status"] == "lead"
    assert org_row(client, acme)["assigned_to_id"] == welt["cora"].pk
    # Mit `X-Company` je Anfrage.
    assert org_row(client, acme, HTTP_X_COMPANY=str(welt["erste"].pk))["status"] == "kunde"


def test_schalter_wechsel_ohne_datenverlust(client, welt):
    acme = welt["acme"]
    login(client, welt["cora"])
    send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"status": "closing_call"})
    vorher = (Organization.objects.count(), OrganizationState.objects.count(), Activity.objects.count())

    states.set_mode("separate")
    assert names(client.get("/api/db/crm_organizations")) == ["Moto GmbH"]
    assert client.get("/api/db/crm_organization_states").json() == []

    states.set_mode("shared")
    assert org_row(client, acme)["status"] == "closing_call"
    assert len(client.get("/api/db/crm_organization_states").json()) == 1
    assert (Organization.objects.count(), OrganizationState.objects.count(), Activity.objects.count()) == vorher
    login(client, welt["anna"])
    assert org_row(client, acme)["status"] == "kunde"
    # Der Stand anderer Unternehmen ist nur zu lesen.
    assert client.get("/api/db/crm_organization_states").json() == []
    assert send(client, "post", "/api/db/crm_organization_states", {"organization_id": str(acme.pk)}
                ).status_code == 405


# --- Anrufe, Person anlegen, public -----------------------------------------------------------------


def test_anruf_setzt_den_stand_des_anrufenden_unternehmens(client, welt):
    acme = welt["acme"]
    login(client, welt["cora"])
    send(client, "patch", f"/api/db/crm_organizations?id=eq.{acme.pk}", {"status": "mehrwert_call"})
    assert OrganizationState.objects.get(organization=acme, company=welt["zweite"]).status == "mehrwert_call"
    answer = send(client, "post", "/api/crm/anrufe/calls",
                  {"organization_id": str(acme.pk), "reached": True, "status": "kunde"}).json()
    assert (answer["status_from"], answer["status_to"]) == ("mehrwert_call", "kunde")
    state = OrganizationState.objects.get(organization=acme, company=welt["zweite"])
    assert state.status == "kunde" and state.last_contacted_at is not None
    acme.refresh_from_db()
    assert acme.status == "kunde" and acme.last_contacted_at is None  # der Eigentuemer bleibt
    assert Activity.objects.get(organization=acme, kind=Activity.CALL).company_id == welt["zweite"].pk


def test_person_anlegen_in_gefundener_fremder_organisation(client, welt):
    """Gemeinsame Kartei: eine Person zu einer Organisation eines anderen Unternehmens - Stand nur im eigenen."""
    acme = welt["acme"]
    login(client, welt["cora"])
    person = send(client, "post", "/api/crm/people", {"first_name": "Ina", "last_name": "Rad", "company": "acme",
                                                      "status": "quali_call", "source": "Messe"}).json()
    assert person["organization_id"] == str(acme.pk)
    state = OrganizationState.objects.get(organization=acme, company=welt["zweite"])
    assert (state.status, state.source, str(state.contact_id)) == ("quali_call", "Messe", person["contact_id"])
    acme.refresh_from_db()
    assert (acme.status, acme.source) == ("kunde", "")


def test_organization_outcomes_mit_abfrage_wie_mit_liste(welt):
    """
    Kampagnen-Uebersicht (Leistungstest 30.10.2026): die Kennungen duerfen eine Abfrage sein - das Ergebnis ist
    dasselbe wie mit der Liste, je Unternehmen (eigener Stand, Stand im anderen, Termin nur dort, Papierkorb).
    """
    from modules.crm import public

    acme, moto, erste, zweite = welt["acme"], welt["moto"], welt["erste"], welt["zweite"]
    with acting_as(welt["anna"]):
        weg = Organization.objects.create(name="Weg", company=erste)
    public.set_organization_status(acme.pk, "gekuendigt", company=zweite.pk)
    Activity.objects.create(organization=moto, kind=Activity.CALL, appointment=True, company=zweite)
    Activity.objects.create(organization=acme, kind=Activity.CALL, appointment=False, company=erste)
    weg.delete()  # Papierkorb: fehlt in beiden Wegen
    pks = [acme.pk, moto.pk, weg.pk]
    abfrage = Organization.all_objects.filter(pk__in=pks).values("pk")
    for company in (None, erste.pk, zweite.pk):
        mit_liste = public.organization_outcomes(pks, company)
        assert public.organization_outcomes(abfrage, company) == mit_liste
        assert set(mit_liste) == {str(acme.pk), str(moto.pk)}
    assert public.organization_outcomes(abfrage, zweite.pk)[str(acme.pk)] == {
        "status": "gekuendigt", "appointment": False, "customer": True}
    assert public.organization_outcomes(abfrage, zweite.pk)[str(moto.pk)]["appointment"] is True
    assert public.organization_outcomes(abfrage, erste.pk)[str(moto.pk)] == {
        "status": "", "appointment": False, "customer": False}
    assert public.organization_outcomes(Organization.objects.none().values("pk")) == {}


def test_public_je_unternehmen(welt):
    from modules.crm import public

    acme, zweite = welt["acme"], welt["zweite"]
    assert public.organization_summary(acme.pk)["status"] == "kunde"
    assert public.organization_summary(acme.pk, zweite.pk)["status"] == ""
    assert public.set_organization_status(acme.pk, "quali_call", company=zweite.pk)
    assert public.organization_state(acme.pk, zweite.pk)["status"] == "quali_call"
    assert public.organization_state(acme.pk)["status"] == "kunde"  # ohne Anfrage: der Eigentuemer
    assert public.organization_outcomes([acme.pk], zweite.pk)[str(acme.pk)]["status"] == "quali_call"
    assert public.organization_outcomes([acme.pk])[str(acme.pk)]["customer"] is True
    # Formular: ins genannte Unternehmen, sonst ins erste.
    got = public.organization_from_form(user=welt["cora"], first_name="Ina", company="Acme", email="ina@x.de",
                                        company_id=zweite.pk)
    assert got["organization_id"] == str(acme.pk)  # gemeinsam: dieselbe Firma
    assert "lead_id" not in got
    state = OrganizationState.objects.get(organization=acme, company=zweite)
    # Der Stand von OpenMoto stand schon (Quali-Call) - der Ansprechpartner fehlte und kommt dazu.
    assert (state.status, str(state.contact_id)) == ("quali_call", got["contact_id"])
    assert Organization.objects.get(pk=acme.pk).status == "kunde"  # der Eigentuemer bleibt
    states.set_mode("separate")
    got = public.organization_from_form(user=welt["cora"], first_name="Ida", company="Acme", email="ida@x.de",
                                        company_id=zweite.pk)
    assert got["organization_id"] != str(acme.pk)
    assert Organization.objects.get(pk=got["organization_id"]).company_id == zweite.pk
    # Getrennt zaehlt nur der Eigentuemer - auch wenn ein Unternehmen genannt ist.
    assert public.set_organization_status(acme.pk, "lead", company=zweite.pk)
    assert Organization.objects.get(pk=acme.pk).status == "lead"


# --- Sicherung, MCP, Migration --------------------------------------------------------------------


def test_sicherung_rundlauf_mit_stand_je_unternehmen(welt):
    acme, zweite, bert = welt["acme"], welt["zweite"], welt["bert"]
    states.write(acme, zweite.pk, {"status": "closing_call", "source": "Messe"}, author=bert)
    data = {}
    for name, table, queryset in export_tables(bert):
        data[name] = [row_to_dict(row, table) for row in queryset]
    assert [r["status"] for r in data["crm_organization_states"]] == ["closing_call"]
    assert {r["company_id"] for r in data["crm_organizations"]} == {str(welt["erste"].pk), str(zweite.pk)}
    Organization.all_objects.all().hard_delete()  # leer, nicht im Papierkorb (Core 1.3.8)

    # Ohne Adminrecht: Organisationen samt Stand des Eigentuemers ja, die Tabelle des Stands anderer
    # Unternehmen nicht (`read_only` - wie `/api/db`).
    written = restore_atomically(bert, data, lambda path: None)
    assert written["Organisationen"] == 2 and not OrganizationState.objects.exists()
    Organization.all_objects.all().hard_delete()  # leer, nicht im Papierkorb (Core 1.3.8)
    chefin = get_user_model().objects.create_user("chefin", password=PASSWORD, is_staff=True)
    restore_atomically(chefin, data, lambda path: None)

    acme = Organization.objects.get(name="Acme")
    assert acme.company_id == welt["erste"].pk and acme.status == "kunde"
    assert Contact.objects.get(organization=acme).company_id == welt["erste"].pk
    state = OrganizationState.objects.get(organization=acme)
    assert (state.company_id, state.status, state.source) == (zweite.pk, "closing_call", "Messe")
    # cora sieht nur OpenMoto: ihre Sicherung traegt den Stand des ersten nicht.
    data = {name: [row_to_dict(r, t) for r in q] for name, t, q in export_tables(welt["cora"])}
    assert [r["company_id"] for r in data["crm_organization_states"]] == [str(zweite.pk)]
    assert "crm_leads" not in data


@pytest.fixture
def schluessel(client, welt):
    """Ein MCP-Schluessel fuer bert (beide Unternehmen) und einer fuer cora (nur OpenMoto)."""
    keys = {}
    for name in ("bert", "cora"):
        grant_export(name)
        login(client, welt[name])
        keys[name] = send(client, "post", "/api/api-keys", {"name": "t"}).json()["secret"]
    client.logout()
    return keys


def mcp(client, secret, name, arguments, **headers):
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": name, "arguments": arguments}}
    return client.post("/mcp", data=json.dumps(body), content_type="application/json",
                       HTTP_AUTHORIZATION=f"Bearer {secret}", **headers)


def test_mcp_mit_x_company(client, welt, schluessel):
    acme, erste, zweite = welt["acme"], welt["erste"], welt["zweite"]
    states.write(acme, zweite.pk, {"status": "quali_call"})
    bert = schluessel["bert"]

    def status(**headers):
        response = mcp(client, bert, "crm_get_organization", {"organization_id": str(acme.pk)}, **headers)
        assert response.status_code == 200, response.content
        return response.json()["result"]["structuredContent"]["status"]

    assert status(HTTP_X_COMPANY=str(erste.pk)) == "kunde"
    assert status(HTTP_X_COMPANY=str(zweite.pk)) == "quali_call"
    # Aendern ueber MCP: im Unternehmen des Kopfs.
    mcp(client, bert, "crm_update_organization", {"organization_id": str(acme.pk), "status": "kunde"},
        HTTP_X_COMPANY=str(zweite.pk))
    assert OrganizationState.objects.get(organization=acme).status == "kunde"
    listed = mcp(client, bert, "crm_list_organizations", {"status": "kunde"}, HTTP_X_COMPANY=str(zweite.pk))
    assert [o["name"] for o in listed.json()["result"]["structuredContent"]["organizations"]] == ["Acme"]
    # Ein fremdes Unternehmen im Kopf: 403.
    assert mcp(client, schluessel["cora"], "crm_search", {"query": "Acme"},
               HTTP_X_COMPANY=str(erste.pk)).status_code == 403
    # Getrennt: cora findet Acme nicht, auf keinem Werkzeug.
    states.set_mode("separate")
    found = mcp(client, schluessel["cora"], "crm_search", {"query": "Acme"}).json()["result"]["structuredContent"]
    assert found["organizations"] == [] and found["contacts"] == []
    result = mcp(client, schluessel["cora"], "crm_get_organization", {"organization_id": str(acme.pk)}).json()["result"]
    assert result.get("isError")


@pytest.mark.django_db(transaction=True)
def test_migration_alles_gehoert_dem_ersten_unternehmen():
    executor = MigrationExecutor(connection)
    executor.migrate([("crm", "0012_vor_dem_entfernen")])
    old = executor.loader.project_state([("crm", "0012_vor_dem_entfernen")]).apps
    OldOrg = old.get_model("crm", "Organization")
    OldContact = old.get_model("crm", "Contact")
    orgs = OldOrg.objects.bulk_create([OldOrg(name=f"O{i}", number=i, display_id=f"O{i}") for i in range(1, 51)])
    OldContact.objects.bulk_create([OldContact(organization_id=o.pk, last_name="K") for o in orgs])

    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())

    erste = companies.first_company()
    assert Organization.objects.filter(company=erste).count() == 50
    assert Contact.objects.filter(company=erste).count() == 50
    assert OrganizationState.objects.count() == 0
    assert Organization.objects.filter(status="lead").count() == 50


def test_getrennt_sicherung_haengt_nichts_an_eine_fremde_organisation(welt):
    """
    Eine Sicherung prueft ihre Verweise wie `/api/db`: ein Kontakt oder eine Wiedervorlage an einer Organisation, die
    das Konto nicht aendern darf (getrennte Kartei, fremdes Unternehmen), kommt nicht hinein - auch mit ihrer Kennung.
    """
    from .models import FollowUp

    states.set_mode("separate")
    moto = welt["moto"]
    datei = {
        "crm_contacts": [{"id": str(uuid.uuid4()), "organization_id": str(moto.pk), "last_name": "Untergeschoben"}],
        "crm_followups": [{"id": str(uuid.uuid4()), "organization_id": str(moto.pk), "title": "Anrufen",
                           "due_at": "2026-11-09T09:00:00+00:00"}],
    }
    restore_atomically(welt["anna"], datei, lambda path: None)
    assert not Contact.objects.filter(organization=moto).exists()
    assert not FollowUp.objects.filter(organization=moto).exists()
