"""
CRM 0.9: das Lead-Modell ist weg (`migrations/0019_lead_entfernen.py`).

1. Die Migration fuellt vorher auf - samt den Migrationen anderer Module, die vorher laufen
   (`run_before`): Kampagnen, NocoDB, Frappe CRM, Umami. Echt: zurueck auf den Stand davor, mit den
   historischen Modellen anlegen, wieder vorwaerts.
2. Eine alte Sicherung mit `crm_leads` geht in die Organisationen auf (`backup_io.py`) - als Nicht-Admin
   ohne Merkmale, NocoDB-Zeilen und fremde Unternehmen.
3. Sicherheit: die alten Routen sind weg, `lead-aliases` zeigt nur, was das Konto sieht, `people` prueft
   zustaendig wie jeder andere Weg.
4. Ereignisse: die alten Lead-Ereignisse kommen als Alias der Organisation; das Signal
   `organization_status_changed` fuer jeden Stand, nicht beim Import.
"""

import json
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.platform import events
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import Company, CompanyMember, WebhookDelivery

from . import states
from .events import organization_status_changed
from .models import Activity, Contact, LeadAlias, Organization, OrganizationState
from .rollup import lead_note
from .signals import importing

PASSWORD = "Richtig-2026-x"

#: Der Stand vor `crm 0019` - und vor den Migrationen, die per `run_before` davor laufen.
VORHER = [
    ("crm", "0018_kontakt_sprache"),
    ("kampagnen", "0009_unternehmen_pflicht"),
    ("crm_nocodb", "0002_verknuepfung_an_der_organisation"),
    ("crm_frappe_crm", "0002_alter_outbox_kind_alter_recordref_kind"),
    ("kampagnen_umami", "0002_weg_je_organisation"),
]


def send(client, method, path, body=None, **headers):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json", **headers)


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


# --- 1. Die Migration ---------------------------------------------------------------------------------


def neuester_stand():
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(executor.loader.graph.leaf_nodes())


@pytest.mark.django_db(transaction=True)
def test_migration_fuellt_auf_bevor_die_leads_gehen():
    erste = companies.first_company()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    executor = MigrationExecutor(connection)
    executor.migrate(VORHER)
    try:
        old = executor.loader.project_state(VORHER).apps
        Org, Kontakt, Lead = (old.get_model("crm", name) for name in ("Organization", "Contact", "Lead"))
        Attribution = old.get_model("kampagnen", "Attribution")
        Record, Link = old.get_model("crm_nocodb", "ExternalRecord"), old.get_model("crm_nocodb", "ExternalLink")
        Ref = old.get_model("crm_frappe_crm", "RecordRef")

        acme = Org.objects.create(name="Acme", number=1, display_id="O1", company_id=erste.pk, status="quali_call",
                                  notes="Alte Notiz")
        anna = Kontakt.objects.create(organization=acme, last_name="Anna", display_id="O1M1", company_id=erste.pk)
        ben = Kontakt.objects.create(organization=acme, last_name="Ben", display_id="O1M2", company_id=erste.pk)
        # Zwei Leads an Acme mit Notizen und Titel - einer mit Person, einer ohne.
        mit = Lead.objects.create(
            organization=acme, contact=anna, company_id=erste.pk, status="quali_call", title="Kasse",
            notes="Ruft zurück", external_data={"Id": 1, "KontaktID": 10012},
            attributes={"kampagnen.utm_campaign": "herbst"})
        ohne = Lead.objects.create(organization=acme, company_id=erste.pk, status="lead", title="Schulung",
                                   notes="Ohne Person")
        # Ein Lead eines anderen Unternehmens, das noch keinen Stand an Acme hat.
        fremd = Lead.objects.create(organization=acme, contact=ben, company_id=zweite.pk, status="kunde",
                                    source="Messe")
        # Kampagnen: eine Herkunft am Lead.
        herkunft = Attribution.objects.create(organization=acme, lead=mit, company_id=erste.pk, utm_source="x")
        # NocoDB: zwei Leads derselben Organisation am selben Datensatz - es bleibt eine Verknuepfung.
        record = Record.objects.create(table="personen", external_id="1", title="Anna")
        Link.objects.create(record=record, lead=ohne, organization=acme)
        Link.objects.create(record=record, lead=mit, organization=acme)
        # Frappe CRM: zwei Deals je Lead - der zuletzt geschickte wird der der Organisation.
        Ref.objects.create(kind="lead", record_id=mit.pk, remote_name="CRM-DEAL-1",
                           pushed_updated_at="2026-10-02 10:00:00")
        Ref.objects.create(kind="lead", record_id=ohne.pk, remote_name="CRM-DEAL-2",
                           pushed_updated_at="2026-10-01 10:00:00")
        ids = {"mit": mit.pk, "ohne": ohne.pk, "fremd": fremd.pk, "acme": acme.pk, "anna": anna.pk,
               "ben": ben.pk, "herkunft": herkunft.pk}
    finally:
        neuester_stand()

    from django.apps import apps

    # LeadAlias fuer jeden Lead.
    assert dict(LeadAlias.objects.values_list("lead_id", "organization_id")) == {
        ids["mit"]: ids["acme"], ids["ohne"]: ids["acme"], ids["fremd"]: ids["acme"]}
    from modules.crm.public import organization_for_lead

    assert organization_for_lead(ids["ohne"]) == str(ids["acme"])
    # Notizen: die mit Person am Kontakt, die ohne an der Organisation - angehaengt.
    acme = Organization.objects.get(pk=ids["acme"])
    assert Contact.objects.get(pk=ids["anna"]).notes == lead_note("Kasse", "Ruft zurück")
    assert acme.notes == "Alte Notiz\n\n" + lead_note("Schulung", "Ohne Person")
    # NocoDB-Zeilen und Merkmale an der Organisation; ihr eigener Stand bleibt.
    assert [row["Id"] for row in acme.external_data["rows"]] == [1]
    assert acme.attributes["kampagnen.utm_campaign"] == "herbst"
    assert acme.status == "quali_call"
    # Der Stand des anderen Unternehmens.
    state = OrganizationState.objects.get(organization=acme, company=zweite)
    assert (state.status, state.source, state.contact_id) == ("kunde", "Messe", ids["ben"])
    assert not OrganizationState.objects.filter(organization=acme, company=erste).exists()
    # Kampagnen: die Herkunft zeigt auf die Person.
    assert apps.get_model("kampagnen", "Attribution").objects.get(pk=ids["herkunft"]).contact_id == ids["anna"]
    # NocoDB: eine Verknuepfung je Datensatz und Organisation, die mit Person.
    links = list(apps.get_model("crm_nocodb", "ExternalLink").objects.values_list("organization_id", "contact_id"))
    assert links == [(ids["acme"], ids["anna"])]
    # Frappe CRM: ein Deal je Organisation; der Deal des anderen Leads wird drueben geloescht.
    Ref = apps.get_model("crm_frappe_crm", "RecordRef")
    Outbox = apps.get_model("crm_frappe_crm", "Outbox")
    deal = Ref.objects.get(kind="deal")
    assert (deal.record_id, deal.remote_name) == (ids["acme"], "CRM-DEAL-1")
    gone = Outbox.objects.get(kind="lead", record_id=ids["ohne"])
    assert gone.deleted is True
    assert not Outbox.objects.filter(kind="lead", deleted=False).exists()
    # Die Tabelle ist weg.
    assert "crm_lead" not in connection.introspection.table_names()


# --- 2. Alte Sicherung mit Leads ---------------------------------------------------------------------


@pytest.fixture
def zwei_unternehmen(db):
    states.forget()
    erste = companies.first_company()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD)
    CompanyMember.objects.create(user=anna, company=erste)
    chefin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    CompanyMember.objects.create(user=chefin, company=erste)
    CompanyMember.objects.create(user=chefin, company=zweite)
    yield {"erste": erste, "zweite": zweite, "anna": anna, "chefin": chefin}
    states.forget()


def alte_sicherung(user, zweite):
    """Eine Datei wie vor CRM 0.7/0.9: Organisation ohne Status, Kontakte, Leads, Chronik mit `lead_id`."""
    with acting_as(user):
        org = Organization.objects.create(user=user, name="Alt GmbH")
        anna = Contact.objects.create(user=user, organization=org, first_name="Anna", last_name="Alt")
        ben = Contact.objects.create(user=user, organization=org, first_name="Ben", last_name="Alt")
        Activity.objects.create(user=user, organization=org, kind=Activity.NOTE, summary="Notiz")
    data = {name: [row_to_dict(row, table) for row in queryset] for name, table, queryset in export_tables(user)}
    for row in data["crm_organizations"]:
        for name in ("status", "source", "assigned_to_id", "last_contacted_at", "contact_id"):
            row.pop(name)
    leads = {"a": str(uuid.uuid4()), "b": str(uuid.uuid4()), "c": str(uuid.uuid4())}
    data["crm_leads"] = [
        {"id": leads["a"], "organization_id": str(org.pk), "contact_id": str(anna.pk), "status": "quali_call",
         "title": "Kasse", "notes": "Ruft zurück", "updated_at": "2026-10-01T10:00:00+00:00",
         "company_id": str(org.company_id),
         "attributes": {"kampagnen.utm_campaign": "herbst"}, "external_data": {"Id": 7, "KontaktID": 10012}},
        {"id": leads["b"], "organization_id": str(org.pk), "contact_id": str(ben.pk), "status": "closing_call",
         "title": "", "notes": "", "updated_at": "2026-10-02T10:00:00+00:00", "company_id": str(org.company_id)},
        # Ein Lead eines anderen Unternehmens.
        {"id": leads["c"], "organization_id": str(org.pk), "contact_id": None, "status": "kunde", "title": "OM",
         "notes": "", "updated_at": "2026-10-03T10:00:00+00:00", "company_id": str(zweite.pk)},
    ]
    for row in data["crm_activities"]:
        row["lead_id"] = leads["a"]
        row["lead_title"] = "Kasse"
    ids = {"org": org.pk, "anna": anna.pk, "ben": ben.pk, **leads}
    Organization.all_objects.all().hard_delete()  # leer, nicht im Papierkorb (Core 1.3.8)
    return data, ids


def test_alte_sicherung_mit_leads_als_admin(zwei_unternehmen):
    from modules.crm.public import organization_for_lead

    chefin, zweite = zwei_unternehmen["chefin"], zwei_unternehmen["zweite"]
    data, ids = alte_sicherung(chefin, zweite)

    written = restore_atomically(chefin, data, lambda path: None)
    assert written["Organisationen"] == 1
    org = Organization.objects.get(pk=ids["org"])
    # Status nach der Regel: der am weitesten gekommene Lead des Eigentuemers, sein Kontakt Ansprechpartner.
    assert (org.status, org.contact_id) == ("closing_call", ids["ben"])
    assert set(LeadAlias.objects.values_list("lead_id", flat=True)) == {
        uuid.UUID(ids["a"]), uuid.UUID(ids["b"]), uuid.UUID(ids["c"])}
    assert organization_for_lead(ids["a"]) == str(org.pk)
    assert Contact.objects.get(pk=ids["anna"]).notes == lead_note("Kasse", "Ruft zurück")
    assert lead_note("OM", "") in org.notes  # ohne Kontakt: an der Organisation
    # Die Chronik kommt mit (ihr Verweis auf den Lead nicht).
    assert Activity.objects.filter(organization=org, kind=Activity.NOTE).exists()
    # Als Admin: Merkmale, NocoDB-Zeilen und der Stand des anderen Unternehmens.
    assert org.attributes == {"kampagnen.utm_campaign": "herbst"}
    assert [row["Id"] for row in org.external_data["rows"]] == [7]
    assert OrganizationState.objects.get(organization=org, company=zweite).status == "kunde"


def test_alte_sicherung_mit_leads_ohne_adminrecht(zwei_unternehmen):
    """Sicherheit: was am Lead nur lesbar war, und ein fremdes Unternehmen, kommen nicht ueber eine Datei herein."""
    from modules.crm.public import organization_for_lead

    anna, erste, zweite = zwei_unternehmen["anna"], zwei_unternehmen["erste"], zwei_unternehmen["zweite"]
    data, ids = alte_sicherung(anna, zweite)
    for row in data["crm_organizations"]:
        row["company_id"] = str(zweite.pk)  # anna gehoert nicht zu OpenMoto

    restore_atomically(anna, data, lambda path: None)
    org = Organization.objects.get(pk=ids["org"])
    assert org.company_id == erste.pk
    assert organization_for_lead(ids["b"]) == str(org.pk)
    assert Contact.objects.get(pk=ids["anna"]).notes == lead_note("Kasse", "Ruft zurück")
    assert org.attributes == {} and org.external_data == {}
    # Der Lead von OpenMoto zaehlt wie jede Zeile mit fremdem Unternehmen (`restore_company`) zu dem, in dem
    # anna anlegt: kein Stand fuer OpenMoto - sein Status geht nach der Regel in den des Eigentuemers.
    assert not OrganizationState.objects.exists()
    assert (org.status, org.contact_id) == ("kunde", None)


def test_alte_sicherung_aendert_vorhandene_organisationen_nicht(zwei_unternehmen):
    anna, zweite = zwei_unternehmen["anna"], zwei_unternehmen["zweite"]
    data, ids = alte_sicherung(anna, zweite)
    restore_atomically(anna, data, lambda path: None)
    Organization.objects.filter(pk=ids["org"]).update(status="partner", notes="")
    Contact.objects.filter(pk=ids["anna"]).update(notes="")
    data["crm_leads"].append({"id": str(uuid.uuid4()), "organization_id": str(ids["org"]), "status": "kunde",
                              "title": "Neu", "notes": "Neu"})

    restore_atomically(anna, data, lambda path: None)
    org = Organization.objects.get(pk=ids["org"])
    assert (org.status, org.notes) == ("partner", "")
    assert Contact.objects.get(pk=ids["anna"]).notes == ""
    # Die Kennung loest trotzdem auf.
    assert LeadAlias.objects.filter(lead_id=data["crm_leads"][-1]["id"], organization_id=org.pk).exists()


# --- 3. Sicherheit --------------------------------------------------------------------------------------


@pytest.fixture
def welt(db):
    """Zwei Unternehmen: anna im ersten, cora in OpenMoto; ein alter Lead von Acme (erstes)."""
    states.forget()
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    User = get_user_model()
    anna = User.objects.create_user("anna", password=PASSWORD)
    cora = User.objects.create_user("cora", password=PASSWORD)
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=cora, company=zweite)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
    alt = LeadAlias.objects.create(lead_id=uuid.uuid4(), organization=acme).lead_id
    yield {"erste": erste, "zweite": zweite, "anna": anna, "cora": cora, "acme": acme, "alt": alt}
    states.forget()


def test_die_alten_routen_gibt_es_nicht_mehr(client, welt):
    login(client, welt["anna"])
    assert send(client, "post", "/api/crm/leads", {"last_name": "X", "company": "Y"}).status_code == 404
    assert client.get(f"/api/crm/leads/{welt['alt']}/organization").status_code == 404
    assert client.get("/api/db/crm_leads").status_code in (400, 404)
    assert not Organization.objects.filter(name="Y").exists()


def test_lead_alias_nur_fuer_sichtbare_organisationen(client, welt):
    pfad = f"/api/crm/lead-aliases/{welt['alt']}"
    login(client, welt["cora"])
    # Gemeinsame Kartei: OpenMoto sieht Acme.
    assert client.get(pfad).json() == {"organization_id": str(welt["acme"].pk)}
    states.set_mode("separate")
    assert client.get(pfad).status_code == 404
    login(client, welt["anna"])
    assert client.get(pfad).json() == {"organization_id": str(welt["acme"].pk)}


def test_lead_alias_nicht_fuer_ein_portal_konto(client, welt):
    from core.backend.platform.models import PortalAccount

    kunde = get_user_model().objects.create_user("kunde", password=PASSWORD, email="kunde@kunde.de")
    PortalAccount.objects.create(user=kunde, module="kundenportal", subject="x", company=welt["erste"])
    login(client, kunde)
    status = client.get(f"/api/crm/lead-aliases/{welt['alt']}").status_code
    assert status in (403, 404)
    # Wie die anderen Endpunkte des CRM.
    assert client.get(f"/api/crm/organizations/{welt['acme'].pk}/states").status_code == status
    assert send(client, "post", "/api/crm/people", {"last_name": "X"}).status_code in (403, 404)
    assert not Contact.objects.exists()


def test_people_zustaendig_nur_aus_dem_team(client, welt):
    from core.backend.platform.models import PortalAccount

    login(client, welt["anna"])
    # cora gehoert nicht zum ersten Unternehmen.
    response = send(client, "post", "/api/crm/people", {"last_name": "X", "company": "Neu AG",
                                                        "assigned_to_id": welt["cora"].pk})
    assert response.status_code == 400
    # Auch nicht an einer gefundenen Organisation ohne Zustaendigen.
    response = send(client, "post", "/api/crm/people", {"last_name": "X", "company": "Acme",
                                                        "assigned_to_id": welt["cora"].pk})
    assert response.status_code == 400
    kunde = get_user_model().objects.create_user("kunde", password=PASSWORD)
    PortalAccount.objects.create(user=kunde, module="kundenportal", subject="x", company=welt["erste"])
    assert send(client, "post", "/api/crm/people", {"last_name": "X", "assigned_to_id": kunde.pk}).status_code == 400
    # Nichts angelegt - auch kein halber Zug.
    assert list(Organization.objects.values_list("name", flat=True)) == ["Acme"]
    assert not Contact.objects.exists()
    ok = send(client, "post", "/api/crm/people", {"last_name": "X", "company": "Neu AG",
                                                  "assigned_to_id": welt["anna"].pk})
    assert ok.status_code == 200, ok.content


# --- 4. Ereignisse ----------------------------------------------------------------------------------------


@pytest.fixture
def abo(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    return events.subscribe("https://hooks.example.org/in", [
        "crm.organization.created", "crm.lead.created", "crm.organization.status_changed", "crm.lead.status_changed",
    ], label="n8n")


def sent(name: str) -> list[dict]:
    return [d.payload["data"] for d in WebhookDelivery.objects.filter(event=name).order_by("created_at")]


def test_lead_created_kommt_mit_der_organisation_samt_ansprechpartner(abo, django_capture_on_commit_callbacks):
    from modules.crm.public import organization_from_form

    chefin = get_user_model().objects.create_user("chefin", is_staff=True)
    with django_capture_on_commit_callbacks(execute=True):
        got = organization_from_form(user=chefin, first_name="Clara", last_name="Weiß", company="Beispiel GmbH",
                                     email="clara@beispiel.de", source="Formular")
    created, alias = sent("crm.organization.created"), sent("crm.lead.created")
    assert len(created) == 1 and len(alias) == 1
    # Nach dem Commit: der Ansprechpartner aus demselben Zug steht darin.
    assert (created[0]["contact_id"], created[0]["contact_name"], created[0]["contact_email"]) == (
        got["contact_id"], "Clara Weiß", "clara@beispiel.de")
    assert (created[0]["status"], created[0]["source"]) == ("lead", "Formular")
    assert alias[0] == {**created[0], "title": "Beispiel GmbH", "organization_id": got["organization_id"],
                        "organization_name": "Beispiel GmbH"}
    assert alias[0]["id"] == got["organization_id"]


def test_lead_status_changed_kommt_mit_der_organisation(abo, django_capture_on_commit_callbacks):
    org = Organization.objects.create(name="Muster GmbH")
    with django_capture_on_commit_callbacks(execute=True):
        org.status = "kunde"
        org.save()
    changed, alias = sent("crm.organization.status_changed"), sent("crm.lead.status_changed")
    assert len(changed) == 1 and len(alias) == 1
    assert alias[0] == {**changed[0], "title": "Muster GmbH", "organization_id": str(org.pk),
                        "organization_name": "Muster GmbH"}


@pytest.fixture
def gemeldet():
    seen = []

    def hoeren(sender, organization_id, company_id, old, new, **kwargs):
        seen.append((organization_id, company_id, old, new))

    organization_status_changed.connect(hoeren, dispatch_uid="test_lead_entfernen")
    yield seen
    organization_status_changed.disconnect(dispatch_uid="test_lead_entfernen")


def test_signal_fuer_eigentuemer_und_anderes_unternehmen(welt, gemeldet, django_capture_on_commit_callbacks):
    acme, erste, zweite = welt["acme"], welt["erste"], welt["zweite"]
    with django_capture_on_commit_callbacks(execute=True):
        states.write(acme, erste.pk, {"status": "quali_call"})
        states.write(acme, zweite.pk, {"status": "kunde"})
        states.write(acme, zweite.pk, {"source": "Messe"})  # kein Statuswechsel
    assert gemeldet == [(str(acme.pk), str(erste.pk), "lead", "quali_call"),
                        (str(acme.pk), str(zweite.pk), "", "kunde")]


def test_kein_signal_im_import(welt, gemeldet, django_capture_on_commit_callbacks):
    from modules.crm.public import set_organization_status, write_organization_state

    acme, zweite = welt["acme"], welt["zweite"]
    with django_capture_on_commit_callbacks(execute=True), importing():
        assert write_organization_state(acme.pk, {"status": "kunde"})
        assert set_organization_status(acme.pk, "partner", company=zweite.pk)
    assert gemeldet == []
    acme.refresh_from_db()
    assert acme.status == "kunde"
    assert OrganizationState.objects.get(organization=acme, company=zweite).status == "partner"
