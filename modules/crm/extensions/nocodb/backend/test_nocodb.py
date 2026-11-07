"""Der Import aus NocoDB - mit erfundenen Zeilen im Aufbau der echten Tabelle. Seit CRM 0.9 ohne Lead."""

import pytest

from modules.crm.public import Activity, Contact, Organization, set_organization_status

from .models import ExternalLink, ExternalRecord, ExternalTable
from .nocodb import clean, import_rows, postal_code, split_name, split_phone


def zeile(id, **felder):
    basis = {
        "Id": id,
        "CreatedAt": "2026-08-08 17:03:08+00:00",
        "UpdatedAt": "2026-08-08 17:03:08+00:00",
        "Name": "Anna Beispiel",
        "Organisation": "Beispiel GmbH",
        "Position": "Geschäftsführerin",
        "Ort": "Berlin",
        "Nummer": "+49 15112345678",
        "LinkedIn URL": "https://www.linkedin.com/in/anna-beispiel",
        "Herkunft": "Linkedin",
        "Status - Vertrieb": "Lead",
        "Notizen": "Zeile eins\nZeile zwei",
        "Branche": "IT & Software",
    }
    return {**basis, **felder}


@pytest.mark.parametrize(
    "roh, erwartet",
    [
        ("+49 15112345678", ("+49", "15112345678")),
        ("+43 6641234567", ("+43", "6641234567")),
        ("+4930123456", ("+49", "30123456")),
        ("0049 30 123456", ("+49", "30123456")),
        ("030 123456", ("+49", "30123456")),
    ],
)
def test_telefon_wird_zerlegt(roh, erwartet):
    teile = split_phone(roh)
    assert (teile["phone_country"], teile["phone_number"]) == erwartet
    assert teile["phone_area"] == ""


@pytest.mark.parametrize("roh", ["", "123", "nicht da", "+999"])
def test_unklare_nummer_bleibt_leer(roh):
    assert split_phone(roh) is None


def test_name_und_plz():
    assert split_name("Anna Maria Schmidt") == ("Anna", "Maria Schmidt")
    assert split_name("Cher") == ("", "Cher")
    assert postal_code(1234) == "01234"
    assert postal_code("10115") == "10115"


def org(name="Beispiel GmbH") -> Organization:
    return Organization.objects.get(name=name)


def zeilen(organisation) -> list:
    """Die Ids der NocoDB-Zeilen an der Organisation (`external_data.rows`)."""
    organisation.refresh_from_db()
    return sorted(row["Id"] for row in organisation.external_data.get("rows", []))


@pytest.mark.django_db
def test_eine_zeile_wird_organisation_und_kontakt():
    report = import_rows([zeile(1, **{"Status - Vertrieb": "Mehrwert-Call"})])
    assert report.created == {"organizations": 1, "contacts": 1, "rows": 1}

    beispiel = org()
    assert (beispiel.status, beispiel.source, beispiel.industry) == ("mehrwert_call", "Linkedin", "IT & Software")
    anna = Contact.objects.get()
    assert (anna.first_name, anna.last_name, anna.organization_id, anna.external_id) == (
        "Anna", "Beispiel", beispiel.pk, "1")
    assert anna.phone_dial == "tel:+4915112345678"
    assert anna.linkedin_url.endswith("anna-beispiel")
    # Die Notizen der Zeile stehen an der Person; sie ist der Ansprechpartner.
    assert anna.notes == "Zeile eins\nZeile zwei"
    assert beispiel.contact_id == anna.pk
    # Die Zeile selbst an der Organisation, nur lesen.
    assert beispiel.external_data["rows"][0]["Status - Vertrieb"] == "Mehrwert-Call"
    # Kein „angelegt" fuer jede importierte Zeile.
    assert not Activity.objects.exists()


@pytest.mark.django_db
def test_zwei_personen_einer_firma_teilen_die_organisation():
    import_rows([zeile(1), zeile(2, Name="Ben Beispiel", Ort=None, Webseite="https://beispiel.example")])
    assert Organization.objects.count() == 1
    assert Contact.objects.count() == 2
    beispiel = org()
    assert (beispiel.city, beispiel.website) == ("Berlin", "https://beispiel.example")
    assert zeilen(beispiel) == [1, 2]  # eine Zeile je Person


@pytest.mark.django_db
def test_status_ist_der_am_weitesten_gekommene_der_zeilen():
    import_rows([zeile(1, **{"Status - Vertrieb": "Quali-Call"}),
                 zeile(2, Name="Ben Beispiel", **{"Status - Vertrieb": "Kunde"}),
                 zeile(3, Name="Cem Beispiel", **{"Status - Vertrieb": "Lead"})])
    beispiel = org()
    assert beispiel.status == "kunde"
    # Ansprechpartner wird die Person der Zeile, die gewinnt.
    assert beispiel.contact.first_name == "Ben"


@pytest.mark.django_db
def test_zweiter_lauf_legt_nichts_doppelt_an():
    import_rows([zeile(1), zeile(2, Name="Ben Beispiel")])
    vorher = org().updated_at
    report = import_rows([zeile(1), zeile(2, Name="Ben Beispiel")])
    assert report.created == {"organizations": 0, "contacts": 0, "rows": 0}
    assert (report.unchanged, report.updated, report.conflicts) == (2, 0, [])
    assert (Organization.objects.count(), Contact.objects.count()) == (1, 2)
    assert org().updated_at == vorher


@pytest.mark.django_db
def test_aenderung_in_nocodb_wird_uebernommen():
    import_rows([zeile(1)])
    report = import_rows([zeile(1, UpdatedAt="2099-01-01 00:00:00+00:00", **{"Status - Vertrieb": "Kunde"})])
    assert (report.updated, report.conflicts) == (1, [])
    assert org().status == "kunde"
    # Der Wechsel steht in der Chronik der Organisation.
    assert Activity.objects.filter(organization=org(), kind="status_change", status_to="kunde").exists()


@pytest.mark.django_db
def test_aenderung_nur_im_crm_bleibt():
    """NocoDB hat den Status nicht geaendert (nur den Ort): der Status aus dem CRM bleibt, ohne Konflikt."""
    import_rows([zeile(1)])
    set_organization_status(org().pk, "closing_call")  # im CRM, z. B. nach einem Anruf
    report = import_rows([zeile(1, Ort="Hamburg")])
    assert (report.updated, report.conflicts) == (1, [])
    beispiel = org()
    assert beispiel.status == "closing_call"
    assert beispiel.external_data["rows"][0]["Ort"] == "Hamburg"  # die Zeile kommt trotzdem


@pytest.mark.django_db
def test_aenderung_auf_beiden_seiten_ist_ein_konflikt():
    import_rows([zeile(1)])
    set_organization_status(org().pk, "closing_call")
    neu = zeile(1, UpdatedAt="2099-01-01 00:00:00+00:00", **{"Status - Vertrieb": "Kunde"})
    report = import_rows([neu])
    assert len(report.conflicts) == 1 and "Status" in report.conflicts[0]
    assert org().status == "closing_call"
    # Die Zeile ist jetzt gespeichert: der naechste Lauf sieht nichts Neues - und keinen Konflikt mehr.
    report = import_rows([neu])
    assert (report.unchanged, report.conflicts) == (1, [])
    assert org().status == "closing_call"


@pytest.mark.django_db
def test_person_wechselt_die_firma():
    import_rows([zeile(1), zeile(2, Name="Ben Beispiel")])
    report = import_rows([zeile(1, Organisation="Andere AG"), zeile(2, Name="Ben Beispiel")])
    assert report.created["organizations"] == 1 and report.updated == 1
    andere = org("Andere AG")
    assert Contact.objects.get(external_id="1").organization_id == andere.pk
    # Die Zeile wandert mit der Person.
    assert (zeilen(org()), zeilen(andere)) == ([2], [1])


@pytest.mark.django_db
def test_papierkorb_bleibt():
    import_rows([zeile(1)])
    org().delete()
    report = import_rows([zeile(1, Ort="Hamburg")])
    assert any("Papierkorb" in c for c in report.conflicts)
    assert not Organization.objects.exists() and Organization.all_objects.count() == 1


@pytest.mark.django_db
def test_ohne_firmennamen_steht_die_person_fuer_die_organisation():
    import_rows([zeile(1, Organisation=None)])
    assert Organization.objects.get().name == "Anna Beispiel"


def test_clean_laesst_hilfsspalten_und_zaehler_weg():
    row = {"Id": 1, "Name": "Anna", "Leer": None, "nc_xyz_m2m": [{"a": 1}], "Sales": 2,
           "Kontakt": {"Id": 3, "Name": "Ben"}, "Projekte": [{"Id": 1, "Projekt Name": "A"}, {"Id": 2, "Projekt Name": "B"}]}
    assert clean(row, skip={"Sales"}) == {"Id": 1, "Name": "Anna", "Kontakt": "Ben", "Projekte": "A, B"}


@pytest.mark.django_db
def test_die_ganze_zeile_steht_an_der_organisation():
    import_rows([zeile(1, KontaktID=10001, TAG=["Webseite-L1"])])
    data = org().external_data["rows"][0]
    assert data["KontaktID"] == 10001
    assert data["TAG"] == "Webseite-L1"


@pytest.mark.django_db
def test_aenderung_einer_zeile_kommt_an_die_organisation():
    import_rows([zeile(1, KontaktID=10001), zeile(2, Name="Ben Beispiel", KontaktID=10002)])
    beispiel = org()
    assert zeilen(beispiel) == [1, 2]
    import_rows([zeile(1, KontaktID=10001, Ort="Hamburg")])
    beispiel.refresh_from_db()
    assert next(row for row in beispiel.external_data["rows"] if row["Id"] == 1)["Ort"] == "Hamburg"
    assert zeilen(beispiel) == [1, 2]  # die andere Zeile bleibt

    from .nocodb import contact_numbers

    assert contact_numbers() == {str(beispiel.pk): 10001}


MAIN = "mMain"
META = {
    f"/api/v2/meta/tables/{MAIN}": {"base_id": "pBase", "columns": []},
    "/api/v2/meta/bases/pBase/tables": {"list": [
        {"id": MAIN, "title": "Organisationen"},
        {"id": "mSales", "title": "Sales"},
        {"id": "mProj", "title": "Projekte"},
        {"id": "mTick", "title": "Tickets"},
        {"id": "mProd", "title": "Produkte"},
    ]},
    "/api/v2/meta/tables/mSales": {"columns": [
        {"title": "Bezeichnung", "uidt": "SingleLineText", "pv": True},
        {"title": "Kontakt", "uidt": "LinkToAnotherRecord", "colOptions": {"fk_related_model_id": MAIN, "type": "mo"}},
    ]},
    "/api/v2/meta/tables/mProj": {"columns": [
        {"title": "Projekt Name", "uidt": "SingleLineText", "pv": True},
        {"title": "Kontakte", "uidt": "LinkToAnotherRecord", "colOptions": {"fk_related_model_id": MAIN, "type": "mo"}},
    ]},
    "/api/v2/meta/tables/mTick": {"columns": [
        {"title": "TicketName", "uidt": "SingleLineText", "pv": True},
        {"title": "Projekt", "uidt": "LinkToAnotherRecord", "colOptions": {"fk_related_model_id": "mProj", "type": "mo"}},
    ]},
    "/api/v2/meta/tables/mProd": {"columns": [
        {"title": "Produktname", "uidt": "SingleLineText", "pv": True},
        {"title": "Sales", "uidt": "LinkToAnotherRecord", "colOptions": {"fk_related_model_id": "mSales", "type": "mm"}},
    ]},
}
ROWS = {
    "mSales": [{"Id": 7, "Bezeichnung": "Webseite", "Kontakt": {"Id": 1, "Name": "Anna Beispiel"}}],
    "mProj": [{"Id": 3, "Projekt Name": "Relaunch", "Kontakte": {"Id": 1, "Name": "Anna Beispiel"}}],
    "mTick": [{"Id": 9, "TicketName": "Fehler", "Projekt": {"Id": 3, "Projekt Name": "Relaunch"}}],
    "mProd": [{"Id": 2, "Produktname": "Hosting", "Sales": [{"Id": 7}]}],
}


def linked(monkeypatch, rows=ROWS):
    from . import nocodb

    monkeypatch.setattr(nocodb, "_get", lambda cfg, path, params=None: META[path])
    monkeypatch.setattr(nocodb, "fetch_table", lambda cfg, table, view="": rows[table])
    nocodb.import_linked({"table": MAIN}, nocodb.Report())


@pytest.mark.django_db
def test_verknuepfte_tabellen_haengen_an_organisation_und_kontakt(monkeypatch):
    from . import nocodb

    import_rows([zeile(1)])
    beispiel, anna = org(), Contact.objects.get()
    monkeypatch.setattr(nocodb, "_get", lambda cfg, path, params=None: META[path])
    monkeypatch.setattr(nocodb, "fetch_table", lambda cfg, table, view="": ROWS[table])
    report = nocodb.Report()
    nocodb.import_linked({"table": MAIN}, report)

    found = {(r.table, r.title) for r in ExternalRecord.objects.filter(links__organization=beispiel)}
    # Sales und Projekt direkt, das Ticket ueber sein Projekt; das Produkt nicht (viele-zu-viele).
    assert found == {("Sales", "Webseite"), ("Projekte", "Relaunch"), ("Tickets", "Fehler")}
    assert set(ExternalLink.objects.values_list("contact_id", flat=True)) == {anna.pk}  # mit der Person
    assert report.linked["Sales"] == [1, 1]
    assert ExternalRecord.objects.get(table="Produkte").data["Sales"] == "7"
    sales = ExternalTable.objects.get(name="Sales")
    assert (sales.rows, sales.external_id) == (1, "mSales")
    assert sales.columns == [
        {"title": "Bezeichnung", "type": "SingleLineText"},
        {"title": "Kontakt", "type": "LinkToAnotherRecord"},
    ]
    assert not ExternalTable.objects.filter(name="Organisationen").exists()  # das sind die Personen

    # Zweiter Lauf: nichts doppelt; ein verschwundener Datensatz geht mit seiner Verknuepfung.
    linked(monkeypatch, {**ROWS, "mTick": []})
    assert ExternalLink.objects.filter(organization=beispiel).count() == 2
    assert not ExternalRecord.objects.filter(table="Tickets").exists()
    assert ExternalTable.objects.get(name="Tickets").rows == 0  # leer, aber noch da


@pytest.mark.django_db
def test_eine_verknuepfung_je_organisation(monkeypatch):
    """Zwei Personen derselben Firma am selben Datensatz: eine Verknuepfung, mit der ersten Person."""
    import_rows([zeile(1), zeile(2, Name="Ben Beispiel")])
    beide = {**ROWS, "mSales": [{"Id": 7, "Bezeichnung": "Webseite",
                                 "Kontakt": [{"Id": 1, "Name": "Anna"}, {"Id": 2, "Name": "Ben"}]}]}
    linked(monkeypatch, beide)
    link = ExternalLink.objects.get(record__table="Sales")
    assert (link.organization_id, link.contact_id) == (org().pk, Contact.objects.get(external_id="1").pk)


@pytest.mark.django_db
def test_verknuepfungen_gehen_mit_wenn_die_person_die_firma_wechselt(monkeypatch):
    from modules.crm.public import mirrored_records

    import_rows([zeile(1)])
    linked(monkeypatch)
    assert set(ExternalLink.objects.values_list("organization_id", flat=True)) == {org().pk}

    import_rows([zeile(1, Organisation="Andere AG")])
    linked(monkeypatch)
    andere = org("Andere AG")
    assert set(ExternalLink.objects.values_list("organization_id", flat=True)) == {andere.pk}
    assert mirrored_records("Sales")[0]["organization_ids"] == [str(andere.pk)]
