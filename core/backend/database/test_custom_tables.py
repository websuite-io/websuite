"""
Eigene Tabellen (Core 1.3.4, Stufe 4): verwalten nur Admins, Rechte je Gruppe, `/api/db` mit Filter,
Sortierung und Suche, Nummernkreis, Verweise hin und weg, Regeln, MCP, Sicherung, Anpassungspaket,
Namen gegen Einschleusen, Loeschen raeumt alles - und die Registry folgt der Datenbank ohne Neustart.

Als zweite anpassbare Tabelle dient wie in `test_custom_fields.py` `BugReport` unter `bugs` - der
Core kennt kein Modul. Verweise auf das CRM prueft das CRM selbst (`modules/crm/backend/`).
"""

import json
import time

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models.signals import post_delete

from core.backend import registry
from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database import custom_fields, custom_tables
from core.backend.database.tables import Table
from core.backend.platform.models import (BugReport, CustomCheck, CustomField, CustomFieldValue, CustomRecord,
                                          CustomTable, SavedView)

PASSWORD = "Richtig-2026-x"


@pytest.fixture(autouse=True)
def sauber(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    custom_tables.forget()
    yield
    custom_tables.forget()


@pytest.fixture
def bugs(monkeypatch):
    monkeypatch.setitem(registry.TABLES, "bugs", Table(BugReport, ("id", "user_id", "created_at", "what"),
                                                       customizable=True, label="bugs", label_columns=("what",),
                                                       search=("what",)))
    custom_fields.watch_deletes(BugReport)
    yield "bugs"
    post_delete.disconnect(sender=BugReport, dispatch_uid="custom_fields_core.bugreport")


def konto(client, name, *, staff=False, groups=()):
    user = get_user_model().objects.create_user(name, password=PASSWORD, is_staff=staff)
    for group in groups:
        user.groups.add(Group.objects.get_or_create(name=group)[0])
    client.logout()
    assert client.login(username=name, password=PASSWORD)
    return user


def frisch(client):
    session = client.session
    session[SESSION_KEY] = int(time.time())
    session.save()


def call(client, method, path, body=None):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


@pytest.fixture
def admin(client, db):
    return konto(client, "chefin", staff=True)


def tabelle(client, **spec):
    body = {"name": "t_fahrzeuge", "label_de": "Fahrzeug", "plural_de": "Fahrzeuge", "label_en": "Vehicle",
            "plural_en": "Vehicles", "icon": "Wrench", "prefix": "FZ", **spec}
    response = call(client, "post", "/api/custom-tables", body)
    assert response.status_code == 200, response.content
    return response.json()


def feld(client, **spec):
    body = {"table": "t_fahrzeuge", "label_de": spec.get("name", "Feld"), **spec}
    response = call(client, "post", "/api/custom-fields", body)
    assert response.status_code == 200, response.content
    return response.json()


@pytest.fixture
def fahrzeuge(client, admin):
    definition = tabelle(client)
    feld(client, name="x_kennzeichen", kind="text", in_list=True)
    feld(client, name="x_km", kind="number")
    feld(client, name="x_tuev", kind="date")
    feld(client, name="x_art", kind="choice",
         options={"choices": [{"value": "pkw", "label_de": "PKW"}, {"value": "lkw", "label_de": "LKW"}]})
    response = call(client, "patch", f"/api/custom-tables/{definition['id']}", {"title_field": "x_kennzeichen"})
    assert response.status_code == 200, response.content
    return definition


def anlegen(client, table="t_fahrzeuge", **values):
    response = call(client, "post", f"/api/db/{table}", values)
    assert response.status_code == 200, response.content
    return response.json()[0]


# --- Verwalten ---------------------------------------------------------------------------------


def test_anlegen_aendern_loeschen_nur_admin(client, db):
    konto(client, "team")
    body = {"name": "t_x", "label_de": "X", "plural_de": "Xe"}
    assert call(client, "post", "/api/custom-tables", body).status_code == 403
    assert call(client, "post", "/api/custom-tables/import", {"tables": []}).status_code == 403
    definition = CustomTable.objects.create(name="t_x", label_de="X", plural_de="Xe", read_groups=["*"],
                                            write_groups=["*"])
    assert call(client, "patch", f"/api/custom-tables/{definition.id}", {"label_de": "Y"}).status_code == 403
    assert call(client, "delete", f"/api/custom-tables/{definition.id}", {"confirm": "t_x"}).status_code == 403

    konto(client, "chefin", staff=True)
    neu = tabelle(client)
    assert neu["name"] == "t_fahrzeuge" and neu["slug"] == "fahrzeuge" and neu["records"] == 0
    assert neu["read_groups"] == ["*"] and neu["write_groups"] == ["*"]
    assert client.get("/api/db/t_fahrzeuge").json() == []
    response = call(client, "patch", f"/api/custom-tables/{neu['id']}", {"plural_de": "Autos", "name": "t_autos"})
    assert response.status_code == 400  # der Name bleibt
    assert call(client, "patch", f"/api/custom-tables/{neu['id']}", {"plural_de": "Autos"}).json()["plural"] == "Autos"
    # Den Namen gibt es schon - auch der einer Tabelle eines Moduls.
    assert call(client, "post", "/api/custom-tables", {"name": "t_fahrzeuge", "label_de": "A",
                                                       "plural_de": "B"}).status_code == 400
    # Loeschen nur mit dem Namen als Bestaetigung; ohne Datensaetze ohne frische Anmeldung.
    assert call(client, "delete", f"/api/custom-tables/{neu['id']}", {"confirm": "fahrzeuge"}).status_code == 400
    assert call(client, "delete", f"/api/custom-tables/{neu['id']}", {"confirm": "t_fahrzeuge"}).json() == {
        "deleted": True, "records": 0}
    assert client.get("/api/db/t_fahrzeuge").status_code == 404


@pytest.mark.parametrize("name", ["fahrzeuge", "t_", "t_Auto", "t__a", "t_a__b", "t_a-b", "t_a b", "t_a;drop",
                                  "t_1a", "t_a_", "t_" + "a" * 31, "t_ä", "t_a/../b", "t_a%2F", "T_a", " t_a",
                                  "t_a\n", None, 7, ["t_a"]])
def test_nur_saubere_namen(client, admin, name):
    response = call(client, "post", "/api/custom-tables", {"name": name, "label_de": "A", "plural_de": "B"})
    assert response.status_code == 400, name
    assert not CustomTable.objects.exists()


@pytest.mark.parametrize("spec", [
    {"prefix": "fz"}, {"prefix": "1A"}, {"prefix": "A-B"}, {"prefix": "ABCDEFGHI"}, {"prefix": "<b>"},
    {"icon": "<svg onload=x>"}, {"icon": "box"}, {"icon": ""}, {"label_de": ""}, {"plural_de": "a" * 81},
    {"label_de": "A\u0000B"}, {"read_groups": "Team"}, {"read_groups": [1]}, {"write_groups": ["a" * 151]},
    {"in_menu": "ja"}, {"title_field": "x_gibt_es_nicht"},
])
def test_definition_wird_geprueft(client, admin, spec):
    body = {"name": "t_a", "label_de": "A", "plural_de": "B", **spec}
    assert call(client, "post", "/api/custom-tables", body).status_code == 400, spec
    assert not CustomTable.objects.exists()


def test_module_duerfen_keine_t_namen_anmelden():
    with pytest.raises(registry.RegistryError):
        registry.register_table("t_fremd", object(), module="crm")


def test_merker_stehen_allein(client, admin):
    neu = tabelle(client, read_groups=["Team", "*"], write_groups=["@admin", "Team"])
    assert (neu["read_groups"], neu["write_groups"]) == (["*"], ["@admin"])
    neu = tabelle(client, name="t_b", read_groups=[], write_groups=None)
    assert (neu["read_groups"], neu["write_groups"]) == (["@admin"], ["*"])


# --- Rechte je Gruppe ----------------------------------------------------------------------------


def test_rechte_je_gruppe(client, fahrzeuge):
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}",
         {"read_groups": ["Lesen"], "write_groups": ["Schreiben"]})
    zeile = anlegen(client, x_kennzeichen="HH-AB 1")

    konto(client, "fremd")
    assert client.get("/api/db/t_fahrzeuge").status_code == 404
    assert call(client, "post", "/api/db/t_fahrzeuge", {"x_kennzeichen": "X"}).status_code == 404
    assert call(client, "patch", f"/api/db/t_fahrzeuge?id=eq.{zeile['id']}", {"x_km": 1}).status_code == 404
    assert client.delete(f"/api/db/t_fahrzeuge?id=eq.{zeile['id']}").status_code == 404
    assert client.get("/api/custom-tables").json() == {"tables": []}
    assert "t_fahrzeuge" not in [t["name"] for t in client.get("/api/custom-fields").json()["tables"]]
    assert client.get("/api/custom-fields?table=t_fahrzeuge").status_code == 404

    konto(client, "leser", groups=["Lesen"])
    assert [r["x_kennzeichen"] for r in client.get("/api/db/t_fahrzeuge").json()] == ["HH-AB 1"]
    assert call(client, "post", "/api/db/t_fahrzeuge", {"x_kennzeichen": "X"}).status_code == 403
    assert call(client, "patch", f"/api/db/t_fahrzeuge?id=eq.{zeile['id']}", {"x_km": 1}).status_code == 403
    assert client.delete(f"/api/db/t_fahrzeuge?id=eq.{zeile['id']}").status_code == 403
    sichtbar = client.get("/api/custom-tables").json()["tables"]
    assert [(t["name"], t["can_write"]) for t in sichtbar] == [("t_fahrzeuge", False)]
    assert "read_groups" not in sichtbar[0] and "records" not in sichtbar[0]

    konto(client, "schreiber", groups=["Schreiben"])
    assert anlegen(client, x_kennzeichen="HH-CD 2")["display_id"] == "FZ2"
    assert client.get("/api/custom-tables").json()["tables"][0]["can_write"] is True


def test_ansichten_nur_fuer_lesbare_listen(client, fahrzeuge, monkeypatch, settings):
    """Ansichten einer Liste sieht und legt nur an, wer ihre Tabelle lesen darf - wie `/api/db`."""
    from core.backend.registry.access import write_access

    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"read_groups": ["Lesen"], "write_groups": []})
    assert call(client, "post", "/api/views", {"list": "t_fahrzeuge", "name": "Geheim", "query": "x_art=eq.lkw",
                                               "shared": True}).status_code == 200
    # Eine Liste, die einem Modul gehoert (am Namen erkannt), das nur eine Gruppe sieht.
    monkeypatch.setitem(registry.TABLE_OWNERS, "geheim_zeilen", "geheim")
    write_access(settings.DATA_DIR, {"geheim": ("Geheim",)})
    SavedView.objects.create(list_key="geheim-liste", name="Intern", query="", hidden=[], owner=None)

    konto(client, "fremd")
    assert client.get("/api/views?list=t_fahrzeuge").status_code == 404
    assert call(client, "post", "/api/views", {"list": "t_fahrzeuge", "name": "X", "query": ""}).status_code == 404
    assert client.get("/api/views?list=geheim-liste").status_code == 404
    # Listen ohne Tabelle und Modul (Oberflaeche des Core) bleiben offen.
    assert client.get("/api/views?list=einstellungen").json() == {"views": []}

    konto(client, "leser", groups=["Lesen"])
    assert [v["name"] for v in client.get("/api/views?list=t_fahrzeuge").json()["views"]] == ["Geheim"]


def test_nur_admins(client, fahrzeuge):
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"read_groups": ["@admin"], "write_groups": []})
    konto(client, "team", groups=["Team"])
    assert client.get("/api/db/t_fahrzeuge").status_code == 404


# --- /api/db -------------------------------------------------------------------------------------


def test_db_crud_filter_sortierung_suche(client, fahrzeuge):
    a = anlegen(client, x_kennzeichen="HH-AB 1", x_km=12000, x_tuev="2027-03-01", x_art="pkw")
    b = anlegen(client, x_kennzeichen="B-XY 99", x_km=500, x_art="lkw")
    c = anlegen(client, x_kennzeichen="M-QQ 7", x_km=80000)
    assert [a["display_id"], b["display_id"], c["display_id"]] == ["FZ1", "FZ2", "FZ3"]
    assert a["title"] == "HH-AB 1" and a["number"] == 1 and a["user_id"] is not None
    # Nur lesbare Spalten setzt niemand - auch nicht die Nummer oder die Tabelle.
    fremd = anlegen(client, x_kennzeichen="Z", number=99, display_id="XX", table_id="egal", title="Falsch")
    assert (fremd["number"], fremd["display_id"], fremd["title"]) == (4, "FZ4", "Z")

    rows = client.get("/api/db/t_fahrzeuge?x_km=gt.1000&order=x_km.desc").json()
    assert [r["x_kennzeichen"] for r in rows] == ["M-QQ 7", "HH-AB 1"]
    assert [r["display_id"] for r in client.get("/api/db/t_fahrzeuge?order=number.desc&limit=2").json()] == ["FZ4", "FZ3"]
    assert [r["display_id"] for r in client.get("/api/db/t_fahrzeuge?q=xy").json()] == ["FZ2"]
    assert [r["display_id"] for r in client.get("/api/db/t_fahrzeuge?q=fz3").json()] == ["FZ3"]
    assert [r["display_id"] for r in client.get("/api/db/t_fahrzeuge?x_art=eq.lkw").json()] == ["FZ2"]
    assert client.get("/api/db/t_fahrzeuge?x_gibt_es_nicht=eq.1").status_code == 400
    assert client.get("/api/db/t_fahrzeuge?table_id=eq.1").status_code == 400

    response = call(client, "patch", f"/api/db/t_fahrzeuge?id=eq.{a['id']}", {"x_kennzeichen": "HH-NEU 1"})
    assert response.status_code == 200 and response.json()[0]["title"] == "HH-NEU 1"
    assert call(client, "patch", f"/api/db/t_fahrzeuge?id=eq.{a['id']}", {"x_km": "viel"}).status_code == 400
    assert client.delete(f"/api/db/t_fahrzeuge?id=eq.{a['id']}").json() == {"deleted": 1}
    assert not CustomFieldValue.objects.filter(row_id=a["id"]).exists()
    assert client.get("/api/db/t_fahrzeuge?count=exact&limit=1")["X-Total-Count"] == "3"


def test_zwei_tabellen_sehen_nur_ihre_zeilen(client, fahrzeuge):
    tabelle(client, name="t_kunden", label_de="Kunde", plural_de="Kunden", prefix="")
    anlegen(client, x_kennzeichen="A")
    kunde = anlegen(client, "t_kunden")
    assert kunde["display_id"] == "1"
    assert [r["display_id"] for r in client.get("/api/db/t_kunden").json()] == ["1"]
    assert [r["display_id"] for r in client.get("/api/db/t_fahrzeuge").json()] == ["FZ1"]
    # Eine Zeile der einen Tabelle laesst sich ueber die andere weder aendern noch loeschen.
    assert client.delete(f"/api/db/t_fahrzeuge?id=eq.{kunde['id']}").json() == {"deleted": 0}
    assert CustomRecord.objects.filter(pk=kunde["id"]).exists()


def test_vorsilbe_und_titel_aendern(client, fahrzeuge):
    anlegen(client, x_kennzeichen="HH-1", x_art="pkw")
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"prefix": "KFZ", "title_field": "x_art"})
    row = client.get("/api/db/t_fahrzeuge").json()[0]
    assert (row["display_id"], row["title"]) == ("KFZ1", "PKW")
    # Ein Verweis oder Langtext benennt keinen Datensatz.
    feld(client, name="x_notiz", kind="longtext")
    assert call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"title_field": "x_notiz"}).status_code == 400


# --- Nummernkreis --------------------------------------------------------------------------------


def test_nummernkreis_vergibt_nicht_doppelt(client, fahrzeuge):
    ids = [anlegen(client, x_kennzeichen=str(i))["id"] for i in range(3)]
    client.delete(f"/api/db/t_fahrzeuge?id=eq.{ids[-1]}")
    assert anlegen(client, x_kennzeichen="neu")["display_id"] == "FZ4"  # eine Nummer kommt nicht wieder
    # Ein Stand von vorhin (veraltete Zeile im Speicher) vergibt trotzdem die naechste - die Erhoehung
    # steht in der Datenbank, nicht im Objekt.
    definition = CustomTable.objects.get(name="t_fahrzeuge")
    alt = CustomTable.objects.get(name="t_fahrzeuge")
    assert custom_tables.reserve_number(definition.pk) == 5
    assert custom_tables.reserve_number(alt.pk) == 6
    from django.db import IntegrityError, transaction

    with pytest.raises(IntegrityError), transaction.atomic():
        CustomRecord.objects.create(table=definition, number=1, display_id="FZ1")


def test_nummernkreis_in_einer_anweisung(db):
    """Erhoeht wird in der Datenbank (`counter = counter + 1`), nicht gelesen und zurueckgeschrieben -
    so bekommen zwei gleichzeitige Anfragen nie dieselbe Nummer (die zweite wartet auf die Sperre)."""
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    definition = CustomTable.objects.create(name="t_z", label_de="Z", plural_de="Zs")
    with CaptureQueriesContext(connection) as queries:
        assert custom_tables.reserve_number(definition.pk) == 1
    update = [q["sql"] for q in queries.captured_queries if q["sql"].startswith("UPDATE")]
    assert len(update) == 1 and '"counter" = ("core_customtable"."counter" + 1)' in update[0]


@pytest.mark.django_db(transaction=True)
def test_nummernkreis_gleichzeitig(client):
    """Zwei Prozesse legen gleichzeitig an - jede Nummer genau einmal."""
    import threading

    from django.db import close_old_connections, connection

    if connection.vendor == "sqlite" and connection.settings_dict["NAME"].startswith(("file:memorydb", ":memory:")):
        pytest.skip("Eine Datenbank im Speicher teilt keine Sperren zwischen Verbindungen")
    definition = CustomTable.objects.create(name="t_gleich", label_de="A", plural_de="B", prefix="G",
                                            read_groups=["*"], write_groups=["*"])
    fehler = []

    def anlegen_n():
        try:
            for _ in range(10):
                CustomRecord.objects.create(table=definition)
        except Exception as exc:  # pragma: no cover - sichtbar im Test
            fehler.append(exc)
        finally:
            close_old_connections()

    threads = [threading.Thread(target=anlegen_n) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    numbers = list(CustomRecord.objects.filter(table=definition).values_list("number", flat=True))
    assert not [e for e in fehler if "locked" not in str(e)]
    assert len(numbers) == len(set(numbers))


# --- Verweise ------------------------------------------------------------------------------------


def test_verweise_hin_und_weg(client, fahrzeuge, bugs):
    auto = anlegen(client, x_kennzeichen="HH-AB 1")
    bug = BugReport.objects.create(user=client.session and get_user_model().objects.get(username="chefin"),
                                   what="Bremse quietscht")
    # Von einer anderen anpassbaren Tabelle auf die eigene - und von der eigenen weg.
    call(client, "post", "/api/custom-fields", {"table": "bugs", "name": "x_fahrzeug", "kind": "reference",
                                                "label_de": "Fahrzeug", "options": {"target": "t_fahrzeuge"}})
    feld(client, name="x_meldung", kind="reference", options={"target": "bugs"})
    tables = {t["name"]: t for t in client.get("/api/custom-fields").json()["tables"]}
    assert tables["t_fahrzeuge"]["row_href"] == "/daten/fahrzeuge/{id}"
    assert tables["t_fahrzeuge"]["label_columns"] == ["title"]
    assert tables["t_fahrzeuge"]["custom"] is True and tables["t_fahrzeuge"]["label"] == "Fahrzeuge"

    response = call(client, "patch", f"/api/db/t_fahrzeuge?id=eq.{auto['id']}", {"x_meldung": str(bug.id)})
    assert response.status_code == 200 and response.json()[0]["x_meldung"] == str(bug.id)
    assert call(client, "patch", f"/api/db/t_fahrzeuge?id=eq.{auto['id']}",
                {"x_meldung": "00000000-0000-0000-0000-000000000001"}).status_code == 400
    assert custom_fields.clean("bugs", {"x_fahrzeug": auto["id"]}, get_user_model().objects.get(username="chefin"),
                               creating=False)

    # Ohne Leserecht zeigt kein Verweis auf die Tabelle - sonst liesse sich eine Kennung erraten.
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"read_groups": ["@admin"], "write_groups": []})
    team = konto(client, "team")
    from core.backend.database.errors import DataRuleError

    with pytest.raises(DataRuleError):
        custom_fields.clean("bugs", {"x_fahrzeug": auto["id"]}, team, creating=False)

    # Zeigt ein Feld einer anderen Tabelle auf sie, laesst sie sich nicht loeschen.
    konto(client, "chefin2", staff=True)
    response = call(client, "delete", f"/api/custom-tables/{fahrzeuge['id']}", {"confirm": "t_fahrzeuge"})
    frisch(client)
    response = call(client, "delete", f"/api/custom-tables/{fahrzeuge['id']}", {"confirm": "t_fahrzeuge"})
    assert response.status_code == 400 and "bugs.x_fahrzeug" in response.json()["detail"]


def zeigt(field_name, table, row_id, ziel):
    """Ein Verweis-Wert direkt in der Datenbank - ohne die Pruefung, ob das Konto das Ziel sieht."""
    field = CustomField.objects.get(table=table, name=field_name)
    CustomFieldValue.objects.create(field=field, row_id=row_id, value_text=str(ziel))


def rueck(client, table, row_id):
    return client.get(f"/api/custom-fields/backlinks?table={table}&id={row_id}")


def test_rueckverweise_nur_lesbare_zeilen(client, fahrzeuge, bugs):
    chefin = get_user_model().objects.get(username="chefin")
    auto = anlegen(client, x_kennzeichen="HH-AB 1")
    call(client, "post", "/api/custom-fields", {"table": "bugs", "name": "x_fahrzeug", "kind": "reference",
                                                "label_de": "Fahrzeug", "label_en": "Vehicle",
                                                "options": {"target": "t_fahrzeuge"}})
    eigen = BugReport.objects.create(user=chefin, what="Bremse quietscht")
    fremd = BugReport.objects.create(user=get_user_model().objects.create_user("andere"), what="fremd")
    zeigt("x_fahrzeug", "bugs", eigen.id, auto["id"])
    zeigt("x_fahrzeug", "bugs", fremd.id, auto["id"])

    response = rueck(client, "t_fahrzeuge", auto["id"])
    assert response.status_code == 200, response.content
    gruppen = response.json()["groups"]
    # Die Meldung eines anderen Kontos sieht die Chefin auch in `/api/db` nicht - hier ebenso nicht.
    assert [(g["table"], g["field"]["name"], g["total"]) for g in gruppen] == [("bugs", "x_fahrzeug", 1)]
    assert gruppen[0]["rows"] == [{"id": str(eigen.id), "label": "Bremse quietscht", "display_id": ""}]
    assert gruppen[0]["field"]["label_en"] == "Vehicle" and gruppen[0]["label"] == "bugs"

    # Von der eigenen Tabelle auf eine Meldung - ohne Leserecht an der eigenen Tabelle nicht dabei.
    feld(client, name="x_meldung", kind="reference", options={"target": "bugs"})
    team = konto(client, "team")
    meine = BugReport.objects.create(user=team, what="meine")
    record = CustomRecord.objects.get(pk=auto["id"])
    zeigt("x_meldung", "t_fahrzeuge", record.pk, meine.id)
    gruppen = rueck(client, "bugs", meine.id).json()["groups"]
    assert [(g["table"], g["custom"], g["row_href"]) for g in gruppen] == [("t_fahrzeuge", True, "/daten/fahrzeuge/{id}")]
    assert gruppen[0]["rows"][0]["label"] == "HH-AB 1" and gruppen[0]["rows"][0]["display_id"] == "FZ1"
    assert gruppen[0]["label"] == "Fahrzeuge"

    konto(client, "chefin2", staff=True)
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"read_groups": ["@admin"], "write_groups": []})
    client.logout()
    assert client.login(username="team", password=PASSWORD)
    assert rueck(client, "bugs", meine.id).json()["groups"] == []
    # Die Zieltabelle oder -zeile nicht lesbar: 404, nicht leer - sonst liesse sich eine Kennung erraten.
    assert rueck(client, "t_fahrzeuge", auto["id"]).status_code == 404
    assert rueck(client, "bugs", eigen.id).status_code == 404
    assert rueck(client, "bugs", "kein-uuid").status_code == 404
    assert rueck(client, "gibts_nicht", meine.id).status_code == 404


def test_rueckverweise_grenze_und_mehrere_felder(client, fahrzeuge, bugs):
    chefin = get_user_model().objects.get(username="chefin")
    feld(client, name="x_meldung", kind="reference", options={"target": "bugs"})
    feld(client, name="x_zweite", kind="reference", label_de="Zweite", options={"target": "bugs"})
    bug = BugReport.objects.create(user=chefin, what="Bremse")
    autos = [anlegen(client, x_kennzeichen=f"K-{n}", x_meldung=str(bug.id)) for n in range(4)]
    anlegen(client, x_kennzeichen="Z-1", x_zweite=str(bug.id))

    gruppen = rueck(client, "bugs", bug.id).json()
    assert gruppen["limit"] == custom_fields.BACKLINK_LIMIT
    assert [(g["field"]["name"], g["total"], len(g["rows"])) for g in gruppen["groups"]] == [
        ("x_meldung", 4, 4), ("x_zweite", 1, 1)]
    # Neueste zuerst.
    assert gruppen["groups"][0]["rows"][0]["label"] == "K-3"

    begrenzt = custom_fields.backlinks("bugs", bug.id, chefin, limit=2)
    assert begrenzt[0]["total"] == 4 and [r["label"] for r in begrenzt[0]["rows"]] == ["K-3", "K-2"]
    assert {r["id"] for r in begrenzt[0]["rows"]} <= {a["id"] for a in autos}
    # Ein anderer Datensatz bekommt keine fremden Verweise.
    anders = BugReport.objects.create(user=chefin, what="anders")
    assert rueck(client, "bugs", anders.id).json()["groups"] == []


# --- Regeln --------------------------------------------------------------------------------------


def test_regeln_greifen(client, fahrzeuge):
    feld(client, name="x_preis", kind="number", required=True)
    feld(client, name="x_brutto", kind="number", rules={"formula": "round(x_preis * 1.19, 2)"})
    feld(client, name="x_grund", kind="text",
         rules={"required_if": {"match": "all", "items": [{"field": "x_art", "op": "eq", "value": "lkw"}]}})
    response = call(client, "put", "/api/custom-fields/checks/t_fahrzeuge", {"checks": [{
        "condition": {"match": "all", "items": [{"field": "x_km", "op": "lt", "value": 0}]},
        "message_de": "Kilometer sind nie negativ."}]})
    assert response.status_code == 200, response.content

    assert call(client, "post", "/api/db/t_fahrzeuge", {"x_kennzeichen": "A"}).status_code == 400  # Pflicht
    assert anlegen(client, x_kennzeichen="A", x_preis=100)["x_brutto"] == 119
    assert call(client, "post", "/api/db/t_fahrzeuge", {"x_preis": 1, "x_art": "lkw"}).status_code == 400
    response = call(client, "post", "/api/db/t_fahrzeuge", {"x_preis": 1, "x_km": -5})
    assert response.status_code == 400 and response.json()["detail"] == "Kilometer sind nie negativ."
    # Gescheitert heisst: nicht angelegt, Nummer nicht verbraucht.
    assert CustomRecord.objects.count() == 1
    assert anlegen(client, x_preis=1)["display_id"] == "FZ2"


# --- MCP -----------------------------------------------------------------------------------------


def test_mcp(client, fahrzeuge):
    from core.backend.database import custom_fields_mcp
    from core.backend.registry import McpToolError

    chefin = get_user_model().objects.get(username="chefin")
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"read_groups": ["Lesen"], "write_groups": []})
    beschreibung = custom_tables.mcp_describe(chefin, {})
    assert [t["name"] for t in beschreibung["tables"]] == ["t_fahrzeuge"]
    assert "x_km" in [f["name"] for f in beschreibung["tables"][0]["fields"]]
    neu = custom_tables.mcp_create(chefin, {"table": "t_fahrzeuge", "values": {"x_kennzeichen": "KI-1", "x_km": 3}})
    assert (neu["display_id"], neu["x_km"], neu["title"]) == ("FZ1", 3, "KI-1")
    with pytest.raises(McpToolError):
        custom_tables.mcp_create(chefin, {"table": "t_fahrzeuge", "values": {"x_km": "viel"}})
    assert [r["display_id"] for r in custom_tables.mcp_list(chefin, {"table": "t_fahrzeuge", "q": "ki"})["rows"]] == ["FZ1"]
    custom_fields_mcp.set_values(chefin, {"table": "t_fahrzeuge", "id": neu["id"], "values": {"x_kennzeichen": "KI-2"}})
    assert CustomRecord.objects.get(pk=neu["id"]).title == "KI-2"

    leser = get_user_model().objects.create_user("leser")
    leser.groups.add(Group.objects.get_or_create(name="Lesen")[0])
    assert custom_tables.mcp_list(leser, {"table": "t_fahrzeuge"})["rows"]
    for werkzeug, argumente in ((custom_tables.mcp_create, {"table": "t_fahrzeuge", "values": {}}),
                                (custom_tables.mcp_delete, {"table": "t_fahrzeuge", "id": neu["id"]})):
        with pytest.raises(McpToolError):
            werkzeug(leser, argumente)
    with pytest.raises(McpToolError):
        custom_fields_mcp.set_values(leser, {"table": "t_fahrzeuge", "id": neu["id"], "values": {"x_km": 1}})
    fremd = get_user_model().objects.create_user("fremd")
    assert custom_tables.mcp_describe(fremd, {}) == {"tables": []}
    with pytest.raises(McpToolError):
        custom_tables.mcp_list(fremd, {"table": "t_fahrzeuge"})
    assert custom_tables.mcp_delete(chefin, {"table": "t_fahrzeuge", "id": neu["id"]})["deleted"] is True
    assert not CustomFieldValue.objects.filter(row_id=neu["id"]).exists()


# --- Sicherung -----------------------------------------------------------------------------------


def sicherung(user):
    from core.backend.platform import backup

    data = {}
    for name, table, queryset in backup.export_tables(user):
        data[name] = [backup.row_to_dict(row, table) for row in queryset]
    return json.loads(json.dumps(data))


def test_sicherung_rundlauf(client, fahrzeuge):
    from core.backend.platform import backup

    chefin = get_user_model().objects.get(username="chefin")
    a = anlegen(client, x_kennzeichen="HH-AB 1", x_km=12000, x_art="pkw")
    anlegen(client, x_kennzeichen="B-XY 2")
    data = sicherung(chefin)
    assert [t["name"] for t in data["custom_tables"]] == ["t_fahrzeuge"]
    assert [r["display_id"] for r in data["custom_records"]] == ["FZ1", "FZ2"]
    assert {f["name"] for f in data["custom_fields"] if f["table"] == "t_fahrzeuge"} >= {"x_kennzeichen", "x_km"}
    assert len([v for v in data["custom_field_values"] if v["table"] == "t_fahrzeuge"]) == 4

    frisch(client)
    assert call(client, "delete", f"/api/custom-tables/{fahrzeuge['id']}", {"confirm": "t_fahrzeuge"}).json() == {
        "deleted": True, "records": 2}
    assert not CustomField.objects.filter(table="t_fahrzeuge").exists()
    backup.restore_atomically(chefin, data, lambda path: None)
    definition = CustomTable.objects.get(name="t_fahrzeuge")
    assert (definition.prefix, definition.title_field) == ("FZ", "x_kennzeichen")
    zurueck = client.get(f"/api/db/t_fahrzeuge?id=eq.{a['id']}").json()[0]
    assert (zurueck["display_id"], zurueck["x_km"], zurueck["x_art"], zurueck["title"]) == ("FZ1", 12000, "pkw",
                                                                                           "HH-AB 1")
    assert anlegen(client, x_kennzeichen="neu")["display_id"] == "FZ3"
    # Noch einmal: was es gibt, bleibt - nichts doppelt.
    backup.restore_atomically(chefin, data, lambda path: None)
    assert CustomRecord.objects.count() == 3


def test_sicherung_nach_rechten(client, fahrzeuge):
    from core.backend.platform import backup

    anlegen(client, x_kennzeichen="Geheim")
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"read_groups": ["Lesen"], "write_groups": []})
    data = sicherung(get_user_model().objects.get(username="chefin"))
    fremd = get_user_model().objects.create_user("fremd")
    eigen = sicherung(fremd)
    assert eigen["custom_tables"] == [] and eigen["custom_records"] == []
    assert [v for v in eigen["custom_field_values"] if v["table"] == "t_fahrzeuge"] == []

    # Wer nur lesen darf, spielt keine Datensaetze ein; Definitionen nur Admins.
    leser = get_user_model().objects.create_user("leser")
    leser.groups.add(Group.objects.get_or_create(name="Lesen")[0])
    CustomRecord.objects.all().delete()
    data["custom_tables"][0]["plural_de"] = "Eingeschmuggelt"
    backup.restore_atomically(leser, data, lambda path: None)
    assert not CustomRecord.objects.exists()
    assert CustomTable.objects.get().plural_de == "Fahrzeuge"


def test_sicherung_ohne_adminrecht_ohne_gruppen(client, fahrzeuge):
    """Welche Gruppen lesen und schreiben, sieht nur ein Administrator - auch nicht ueber die Sicherung."""
    call(client, "patch", f"/api/custom-tables/{fahrzeuge['id']}", {"read_groups": ["Lesen"],
                                                                     "write_groups": ["Interne-Gruppe"]})
    chefin = sicherung(get_user_model().objects.get(username="chefin"))
    assert chefin["custom_tables"][0]["write_groups"] == ["Interne-Gruppe"]
    leser = get_user_model().objects.create_user("leser")
    leser.groups.add(Group.objects.get_or_create(name="Lesen")[0])
    eigen = sicherung(leser)
    assert [t["name"] for t in eigen["custom_tables"]] == ["t_fahrzeuge"]
    assert "read_groups" not in eigen["custom_tables"][0] and "write_groups" not in eigen["custom_tables"][0]


# --- Anpassungspaket -----------------------------------------------------------------------------


def test_paket_rundlauf(client, fahrzeuge):
    feld(client, name="x_preis", kind="number")
    call(client, "put", "/api/custom-fields/checks/t_fahrzeuge", {"checks": [{
        "condition": {"match": "all", "items": [{"field": "x_km", "op": "lt", "value": 0}]}, "message_de": "Nie negativ."}]})
    call(client, "post", "/api/views", {"list": "t_fahrzeuge", "name": "LKW", "query": "x_art=eq.lkw", "shared": True})
    tabellen = [{k: v for k, v in t.items() if k in custom_tables.PACKAGE_KEYS}
                for t in client.get("/api/custom-tables").json()["tables"]]
    entry = client.get("/api/custom-fields?table=t_fahrzeuge").json()["tables"][0]
    felder = [{k: v for k, v in f.items() if k not in ("id", "position")} for f in entry["fields"]]
    checks = [{**c, "table": "t_fahrzeuge"} for c in entry["checks"]]
    views = [{"list": v["list"], "name": v["name"], "query": v["query"], "hidden": v["hidden"]}
             for v in client.get("/api/views/shared").json()["views"]]
    paket = {"tables": tabellen, "fields": felder, "checks": checks, "views": views}

    frisch(client)
    call(client, "delete", f"/api/custom-tables/{fahrzeuge['id']}", {"confirm": "t_fahrzeuge"})
    assert not SavedView.objects.exists() and not CustomCheck.objects.exists()
    response = call(client, "post", "/api/custom-tables/import", paket)
    assert response.status_code == 200, response.content
    assert response.json() == {"tables_created": 1, "tables_updated": 0, "created": 5, "updated": 0, "checks": 1,
                               "views": 1}
    assert CustomTable.objects.get().title_field == "x_kennzeichen"
    assert anlegen(client, x_kennzeichen="A", x_km=1)["title"] == "A"
    paket["tables"][0]["plural_de"] = "Autos"
    response = call(client, "post", "/api/custom-tables/import", paket)
    assert response.json()["tables_updated"] == 1 and CustomTable.objects.get().plural_de == "Autos"


def test_paket_ganz_oder_gar_nicht(client, admin):
    paket = {"tables": [{"name": "t_gut", "label_de": "Gut", "plural_de": "Gute"}],
             "fields": [{"table": "t_gut", "name": "x_Schlecht", "kind": "text", "label_de": "S"}]}
    assert call(client, "post", "/api/custom-tables/import", paket).status_code == 400
    assert not CustomTable.objects.exists()
    assert client.get("/api/db/t_gut").status_code == 404
    paket = {"tables": [{"name": "t_a;drop", "label_de": "A", "plural_de": "B"}]}
    assert call(client, "post", "/api/custom-tables/import", paket).status_code == 400
    assert call(client, "post", "/api/custom-tables/import", {"tables": "t_a"}).status_code == 400


# --- Loeschen ------------------------------------------------------------------------------------


def test_loeschen_raeumt_alles(client, fahrzeuge):
    anlegen(client, x_kennzeichen="A", x_km=1)
    call(client, "put", "/api/custom-fields/checks/t_fahrzeuge", {"checks": [{
        "condition": {"match": "all", "items": [{"field": "x_km", "op": "lt", "value": 0}]}, "message_de": "Nie."}]})
    call(client, "post", "/api/views", {"list": "t_fahrzeuge", "name": "Meine", "query": ""})
    andere = CustomField.objects.create(table="t_andere", name="x_a", label_de="A", kind="text")
    # Mit Datensaetzen nur frisch angemeldet.
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = call(client, "delete", f"/api/custom-tables/{fahrzeuge['id']}", {"confirm": "t_fahrzeuge"})
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    frisch(client)
    assert call(client, "delete", f"/api/custom-tables/{fahrzeuge['id']}", {"confirm": "t_fahrzeuge"}).json() == {
        "deleted": True, "records": 1}
    assert not CustomRecord.objects.exists() and not CustomTable.objects.exists()
    assert not CustomField.objects.filter(table="t_fahrzeuge").exists()
    assert not CustomFieldValue.objects.exists()
    assert not CustomCheck.objects.exists() and not SavedView.objects.exists()
    assert CustomField.objects.filter(pk=andere.pk).exists()
    assert "t_fahrzeuge" not in registry.TABLES


# --- Registry ------------------------------------------------------------------------------------


def test_registry_folgt_der_datenbank(client, admin):
    """Ein anderer Prozess legt an oder loescht - die naechste Anfrage hier kennt es, ohne Neustart."""
    assert client.get("/api/db/t_fremd").status_code == 404
    definition = CustomTable.objects.create(name="t_fremd", label_de="F", plural_de="Fs", read_groups=["*"],
                                            write_groups=["*"])
    assert client.get("/api/db/t_fremd").status_code == 200
    assert "t_fremd" in registry.TABLES and registry.TABLE_OWNERS["t_fremd"] == "core"
    definition.read_groups, definition.write_groups = ["@admin"], ["@admin"]
    definition.save()
    konto(client, "team")
    assert client.get("/api/db/t_fremd").status_code == 404
    CustomTable.objects.all().delete()
    assert client.get("/api/db/t_fremd").status_code == 404
    assert "t_fremd" not in registry.TABLES


def test_portal_konten_nie(client, fahrzeuge, monkeypatch):
    from core.backend.platform import portal

    team = get_user_model().objects.create_user("kunde")
    monkeypatch.setattr(portal, "is_portal", lambda user: user.username == "kunde")
    assert custom_tables.level(CustomTable.objects.get(), team) is None
