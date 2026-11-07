"""Der NocoDB-Spiegel in der Sicherung: alles hinaus, nur Fehlendes herein, Verweise geprueft, aus heisst aus."""

import json
import uuid

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import Connection
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import Contact, Organization

from .models import ExternalLink, ExternalRecord, ExternalTable


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def spiegel(db):
    chef = get_user_model().objects.create_user("chef", is_staff=True)
    org = Organization.objects.create(name="Beispiel GmbH")
    ben = Contact.objects.create(organization=org, first_name="Ben", last_name="Muster")
    tabelle = ExternalTable.objects.create(name="Sales", label="Verkäufe", external_id="mSales", in_sidebar=False,
                                           columns=[{"title": "Betrag", "type": "Currency"}], rows=1, position=2)
    satz = ExternalRecord.objects.create(table="Sales", external_id="7", title="Angebot 7", data={"Betrag": 1200})
    link = ExternalLink.objects.create(record=satz, organization=org, contact=ben)
    Connection.objects.create(kind="nocodb", label="NocoDB", url="https://n.example", secret="streng-geheim")
    return {"chef": chef, "org": org, "ben": ben, "tabelle": tabelle, "satz": satz, "link": link}


def sicherung(user) -> dict:
    data = {name: [row_to_dict(row, table) for row in queryset] for name, table, queryset in export_tables(user)}
    return json.loads(json.dumps(data))


def test_rundlauf(spiegel):
    data = sicherung(spiegel["chef"])
    assert "streng-geheim" not in json.dumps(data)  # die Zugangsdaten bleiben in der Verbindung
    ExternalTable.objects.all().delete()
    ExternalRecord.objects.all().delete()  # mit den Zuordnungen

    written = restore_atomically(spiegel["chef"], data, lambda path: None)

    assert (written["NocoDB-Tabellen"], written["NocoDB-Datensätze"], written["NocoDB-Zuordnungen"]) == (1, 1, 1)
    tabelle = ExternalTable.objects.get(pk=spiegel["tabelle"].pk)
    assert (tabelle.name, tabelle.label, tabelle.external_id, tabelle.in_sidebar, tabelle.columns, tabelle.rows,
            tabelle.position) == ("Sales", "Verkäufe", "mSales", False, [{"title": "Betrag", "type": "Currency"}], 1, 2)
    satz = ExternalRecord.objects.get(pk=spiegel["satz"].pk)
    assert (satz.table, satz.external_id, satz.title, satz.data) == ("Sales", "7", "Angebot 7", {"Betrag": 1200})
    link = ExternalLink.objects.get(pk=spiegel["link"].pk)
    assert (link.record_id, link.organization_id, link.contact_id) == (satz.pk, spiegel["org"].pk, spiegel["ben"].pk)
    # Noch einmal: nichts doppelt.
    again = restore_atomically(spiegel["chef"], data, lambda path: None)
    assert (again["NocoDB-Tabellen"], again["NocoDB-Datensätze"], again["NocoDB-Zuordnungen"]) == (0, 0, 0)


def test_vorhandenes_bleibt_und_verweise_werden_geprueft(spiegel):
    data = sicherung(spiegel["chef"])
    ExternalTable.objects.update(label="seitdem geändert")
    fremd = Organization.objects.create(name="Andere AG")
    anderer = Contact.objects.create(organization=fremd, last_name="Fremd")
    neu = str(uuid.uuid4())
    data["crm_external_tables"].append({**data["crm_external_tables"][0], "id": str(uuid.uuid4())})  # gleicher Name
    data["crm_external_records"] += [
        {**data["crm_external_records"][0], "id": str(uuid.uuid4())},  # gleiches Paar (Sales, 7)
        {"id": neu, "table": "Sales", "external_id": "8", "title": "Angebot 8", "data": "kein Objekt"},
    ]
    data["crm_external_links"] += [
        {"id": str(uuid.uuid4()), "record_id": neu, "organization_id": str(fremd.pk), "contact_id": str(spiegel["ben"].pk)},
        {"id": str(uuid.uuid4()), "record_id": neu, "organization_id": str(uuid.uuid4())},  # keine Organisation
        {"id": str(uuid.uuid4()), "record_id": str(uuid.uuid4()), "organization_id": str(fremd.pk)},  # kein Datensatz
        {"id": str(uuid.uuid4()), "record_id": neu, "organization_id": str(fremd.pk)},  # Paar doppelt
    ]

    written = restore_atomically(spiegel["chef"], data, lambda path: None)

    assert (written["NocoDB-Tabellen"], written["NocoDB-Datensätze"], written["NocoDB-Zuordnungen"]) == (0, 1, 1)
    assert ExternalTable.objects.get().label == "seitdem geändert"
    assert ExternalRecord.objects.get(pk=neu).data == {}
    link = ExternalLink.objects.get(record_id=neu)
    # Ben gehoert zur anderen Organisation - die Zuordnung bleibt, ohne ihn.
    assert (link.organization_id, link.contact_id) == (fremd.pk, None)
    assert anderer.organization_id == fremd.pk


def test_ohne_adminrecht_nicht_eingespielt(spiegel):
    anna = get_user_model().objects.create_user("anna")
    data = {name: rows for name, rows in sicherung(spiegel["chef"]).items() if name.startswith("crm_external_")}
    ExternalTable.objects.all().delete()
    ExternalRecord.objects.all().delete()
    written = restore_atomically(anna, data, lambda path: None)
    assert written["Nur lesbar, nicht eingespielt"] == 3
    assert not ExternalTable.objects.exists() and not ExternalRecord.objects.exists()


def test_abgeschaltet_nicht_in_der_sicherung(spiegel, settings):
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.nocodb"})))
    data = sicherung(spiegel["chef"])
    assert not {"crm_external_tables", "crm_external_records", "crm_external_links"} & set(data)
    ExternalTable.objects.all().delete()
    restore_atomically(spiegel["chef"], {"crm_external_tables": [{"id": str(uuid.uuid4()), "name": "X"}]},
                       lambda path: None)
    assert not ExternalTable.objects.exists()
