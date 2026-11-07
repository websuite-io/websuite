"""
Zusatzfelder (Core 1.3.4): Definitionen, Typpruefung, Pflicht, Filter, Sortierung, Rechte,
Loeschen, Sicherung, Anpassungspaket und MCP - jeder Weg prueft gleich.

Als Tabelle dient `BugReport` (UUID-Schluessel, eigenes Konto) unter dem Namen `bugs` - der Core
kennt kein Modul, also testet er mit einem eigenen Modell.
"""

import json
import time

import pytest
from django.contrib.auth import get_user_model
from django.db.models.signals import post_delete

from core.backend import registry
from core.backend.accounts.reauth import SESSION_KEY
from core.backend.database import custom_fields
from core.backend.database.tables import Table
from core.backend.platform.models import BugReport, CustomField, CustomFieldValue

COLUMNS = ("id", "user_id", "created_at", "what", "expected", "page", "state")


@pytest.fixture
def bugs(monkeypatch):
    monkeypatch.setitem(registry.TABLES, "bugs", Table(BugReport, COLUMNS, customizable=True, label="bugs",
                                                       label_columns=("what",), search=("what",)))
    custom_fields.watch_deletes(BugReport)
    yield "bugs"
    post_delete.disconnect(sender=BugReport, dispatch_uid="custom_fields_core.bugreport")


@pytest.fixture
def admin(client, db, bugs):
    user = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    return user


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def patch(client, path, body):
    return client.patch(path, data=json.dumps(body), content_type="application/json")


def define(client, **spec):
    body = {"table": "bugs", "label_de": spec.get("name", "Feld"), **spec}
    response = post(client, "/api/custom-fields", body)
    assert response.status_code == 200, response.content
    return response.json()


@pytest.fixture
def felder(client, admin):
    define(client, name="x_kunde", kind="text", options={"max_length": 10})
    define(client, name="x_menge", kind="number", options={"min": 0, "max": 100})
    define(client, name="x_faellig", kind="date")
    define(client, name="x_stufe", kind="choice",
           options={"choices": [{"value": "a", "label_de": "A"}, {"value": "b", "label_de": "B"}]})
    define(client, name="x_eilt", kind="boolean")
    define(client, name="x_vorher", kind="reference", options={"target": "bugs"})
    return admin


def anlegen(client, **values):
    response = post(client, "/api/db/bugs", {"what": values.pop("what", "Fehler"), **values})
    assert response.status_code == 200, response.content
    return response.json()[0]


# --- Definitionen --------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["kunde", "x_", "x_Kunde", "x__a", "x_a__b", "x_a-b", "x_a b", "x_a;drop",
                                  "x_" + "a" * 39, "x_ä", "x_a\n"])
def test_nur_saubere_namen(client, admin, name):
    response = post(client, "/api/custom-fields", {"table": "bugs", "name": name, "kind": "text", "label_de": "X"})
    assert response.status_code == 400
    assert not CustomField.objects.exists()


def test_name_und_art_sind_fest(client, admin):
    feld = define(client, name="x_kunde", kind="text")
    assert patch(client, f"/api/custom-fields/{feld['id']}", {"kind": "number"}).status_code == 400
    assert patch(client, f"/api/custom-fields/{feld['id']}", {"name": "x_anders"}).status_code == 400
    response = patch(client, f"/api/custom-fields/{feld['id']}", {"label_de": "Kunde", "required": True})
    assert response.status_code == 200 and response.json()["required"] is True


def test_nur_anpassbare_tabellen(client, admin):
    response = post(client, "/api/custom-fields", {"table": "team_members", "name": "x_a", "kind": "text",
                                                   "label_de": "A"})
    assert response.status_code == 400


def test_auswahl_braucht_saubere_werte(client, admin):
    for choices in ([], [{"value": "A B", "label_de": "x"}], [{"value": "a", "label_de": "x"}] * 2):
        response = post(client, "/api/custom-fields", {"table": "bugs", "name": "x_s", "kind": "choice",
                                                       "label_de": "S", "options": {"choices": choices}})
        assert response.status_code == 400, choices


def test_nicht_admin_legt_keine_felder_an(client, db, bugs):
    get_user_model().objects.create_user("team", password="Richtig-2026-x")
    assert client.login(username="team", password="Richtig-2026-x")
    response = post(client, "/api/custom-fields", {"table": "bugs", "name": "x_a", "kind": "text", "label_de": "A"})
    assert response.status_code == 403
    assert client.post("/api/custom-fields/import", data=json.dumps({"fields": []}),
                       content_type="application/json").status_code == 403
    # Lesen darf jedes Konto - die Tabelle `bugs` liest es ja auch.
    response = client.get("/api/custom-fields?table=bugs")
    assert response.status_code == 200 and response.json()["tables"][0]["name"] == "bugs"


def test_reihenfolge(client, admin):
    a = define(client, name="x_a", kind="text")
    b = define(client, name="x_b", kind="text")
    assert post(client, "/api/custom-fields/order", {"table": "bugs", "ids": [a["id"]]}).status_code == 400
    assert post(client, "/api/custom-fields/order", {"table": "bugs", "ids": [b["id"], a["id"]]}).status_code == 200
    names = [f["name"] for f in client.get("/api/custom-fields?table=bugs").json()["tables"][0]["fields"]]
    assert names == ["x_b", "x_a"]


def test_feld_mit_werten_loeschen_nur_frisch_angemeldet(client, felder):
    zeile = anlegen(client, x_kunde="Muster")
    feld = CustomField.objects.get(name="x_kunde")
    session = client.session
    session[SESSION_KEY] = 0  # die Anmeldung liegt lange zurueck
    session.save()
    response = client.delete(f"/api/custom-fields/{feld.id}")
    assert response.status_code == 403 and response.json().get("code") == "reauth_required"
    session = client.session
    session[SESSION_KEY] = time.time()
    session.save()
    assert client.delete(f"/api/custom-fields/{feld.id}").status_code == 200
    assert not CustomFieldValue.objects.filter(row_id=zeile["id"]).exists()
    # Ohne Werte geht es ohne frische Anmeldung.
    leer = CustomField.objects.get(name="x_eilt")
    session[SESSION_KEY] = 0
    session.save()
    assert client.delete(f"/api/custom-fields/{leer.id}").status_code == 200


# --- Werte in /api/db --------------------------------------------------------------------


def test_werte_kommen_als_spalten_mit(client, felder):
    zeile = anlegen(client, x_kunde="Muster", x_menge=5, x_faellig="2026-10-26", x_stufe="a", x_eilt=True)
    assert (zeile["x_kunde"], zeile["x_menge"], zeile["x_faellig"], zeile["x_stufe"], zeile["x_eilt"]) == (
        "Muster", 5, "2026-10-26", "a", True)
    assert zeile["x_vorher"] is None
    liste = client.get("/api/db/bugs").json()
    assert liste[0]["x_kunde"] == "Muster"


@pytest.mark.parametrize("werte", [
    {"x_kunde": 12},
    {"x_kunde": "zu lang für zehn"},
    {"x_menge": "viel"},
    {"x_menge": 101},
    {"x_menge": -1},
    {"x_menge": True},
    {"x_faellig": "26.10.2026"},
    {"x_faellig": "2026-13-01"},
    {"x_stufe": "c"},
    {"x_eilt": "ja"},
    {"x_vorher": "keine-uuid"},
    {"x_vorher": "00000000-0000-0000-0000-000000000000"},
    {"x_gibtsnicht": "x"},
])
def test_typpruefung_am_server(client, felder, werte):
    response = post(client, "/api/db/bugs", {"what": "Fehler", **werte})
    assert response.status_code == 400, werte
    # Nichts halb angelegt - die Zeile gibt es nicht.
    assert not BugReport.objects.exists()


def test_pflicht_beim_anlegen_und_aendern(client, felder):
    feld = CustomField.objects.get(name="x_kunde")
    feld.required = True
    feld.save()
    assert post(client, "/api/db/bugs", {"what": "ohne"}).status_code == 400
    zeile = anlegen(client, x_kunde="Muster")
    assert patch(client, f"/api/db/bugs?id=eq.{zeile['id']}", {"x_kunde": ""}).status_code == 400
    # Ein Aendern ohne das Feld laesst es stehen.
    assert patch(client, f"/api/db/bugs?id=eq.{zeile['id']}", {"what": "neu"}).status_code == 200
    assert CustomFieldValue.objects.get(row_id=zeile["id"]).value_text == "Muster"


def test_aendern_und_leeren(client, felder):
    zeile = anlegen(client, x_menge=3)
    response = patch(client, f"/api/db/bugs?id=eq.{zeile['id']}", {"x_menge": 7.5, "x_eilt": False})
    assert response.status_code == 200
    assert response.json()[0]["x_menge"] == 7.5 and response.json()[0]["x_eilt"] is False
    response = patch(client, f"/api/db/bugs?id=eq.{zeile['id']}", {"x_menge": None})
    assert response.json()[0]["x_menge"] is None


def test_verweis_nur_auf_sichtbare_zeilen(client, felder):
    eigene = anlegen(client, what="eigene")
    fremd = BugReport.objects.create(user=get_user_model().objects.create_user("andere"), what="fremd")
    assert post(client, "/api/db/bugs", {"what": "x", "x_vorher": str(fremd.id)}).status_code == 400
    assert anlegen(client, x_vorher=eigene["id"])["x_vorher"] == eigene["id"]


@pytest.fixture
def liste(client, felder):
    anlegen(client, what="eins", x_kunde="Alpha", x_menge=1, x_faellig="2026-01-01", x_stufe="a", x_eilt=True)
    anlegen(client, what="zwei", x_kunde="Beta", x_menge=20, x_faellig="2026-06-15", x_stufe="b", x_eilt=False)
    anlegen(client, what="drei", x_menge=3)
    anlegen(client, what="vier")
    return client


def namen(response):
    assert response.status_code == 200, response.content
    return sorted(row["what"] for row in response.json())


@pytest.mark.parametrize("abfrage, erwartet", [
    ("x_kunde=eq.Alpha", ["eins"]),
    ("x_kunde=ilike.ET", ["zwei"]),
    ("x_kunde=eq.null", ["drei", "vier"]),
    ("x_kunde=neq.null", ["eins", "zwei"]),
    ("x_kunde=neq.Alpha", ["drei", "vier", "zwei"]),
    ("x_menge=gte.3", ["drei", "zwei"]),
    ("x_menge=gt.2&x_menge=lt.10", ["drei"]),
    ("x_faellig=gte.2026-03-01&x_faellig=lte.2026-12-31T23:59:59.999", ["zwei"]),
    ("x_stufe=in.(a,b)", ["eins", "zwei"]),
    ("x_eilt=eq.true", ["eins"]),
    ("x_eilt=eq.false", ["zwei"]),
])
def test_filter(liste, abfrage, erwartet):
    assert namen(liste.get(f"/api/db/bugs?{abfrage}")) == erwartet


def test_suche_findet_text_zusatzfelder(liste):
    assert namen(liste.get("/api/db/bugs?q=alpha")) == ["eins"]


def test_sortierung_leer_am_ende(liste):
    auf = [row["what"] for row in liste.get("/api/db/bugs?order=x_menge.asc").json()]
    ab = [row["what"] for row in liste.get("/api/db/bugs?order=x_menge.desc").json()]
    assert auf == ["eins", "drei", "zwei", "vier"]
    assert ab == ["zwei", "drei", "eins", "vier"]


@pytest.mark.parametrize("abfrage", [
    "x_menge=gt.viel",
    "x_eilt=eq.vielleicht",
    "x_faellig=gt.gestern",
    "x_menge=ilike.1",
    "x_menge=like.1",
    "x_unbekannt=eq.1",
    "x_menge__gt=eq.1",
    "x_a;DROP TABLE core_customfield=eq.1",
    "x_menge')--=eq.1",
    "order=x_unbekannt.asc",
    "order=x_menge;drop.asc",
])
def test_kein_unsinn_ueber_feldnamen(liste, abfrage):
    assert liste.get(f"/api/db/bugs?{abfrage}").status_code == 400
    assert CustomField.objects.count() == 6


def test_werte_mit_sql_zeichen_sind_nur_werte(client, felder):
    anlegen(client, what="eins", x_kunde="a'; --")
    assert namen(client.get("/api/db/bugs?x_kunde=eq.a'; --")) == ["eins"]


def test_x_spalten_nur_an_anpassbaren_tabellen(client, felder):
    assert client.get("/api/db/module_settings?x_kunde=eq.1").status_code == 400


# --- Rechte -------------------------------------------------------------------------------


def test_fremde_zeilen_bleiben_fremd(client, felder):
    zeile = anlegen(client, x_kunde="Meins")
    get_user_model().objects.create_user("team", password="Richtig-2026-x")
    client.logout()
    assert client.login(username="team", password="Richtig-2026-x")
    response = patch(client, f"/api/db/bugs?id=eq.{zeile['id']}", {"x_kunde": "Fremd"})
    assert response.status_code == 200 and response.json() == []
    assert CustomFieldValue.objects.get(row_id=zeile["id"]).value_text == "Meins"
    # Auch der Filter verraet nichts: fremde Zeilen sind nicht da.
    assert client.get("/api/db/bugs?x_kunde=eq.Meins").json() == []


def test_nur_lesbare_tabelle_schreibt_keine_werte(client, felder, monkeypatch):
    zeile = anlegen(client, x_kunde="A")
    tabelle = registry.TABLES["bugs"]
    monkeypatch.setitem(registry.TABLES, "bugs", Table(BugReport, COLUMNS, customizable=True, read_only=True))
    assert patch(client, f"/api/db/bugs?id=eq.{zeile['id']}", {"x_kunde": "B"}).status_code == 405
    monkeypatch.setitem(registry.TABLES, "bugs", tabelle)


def test_ohne_leserecht_keine_felder(client, felder, monkeypatch):
    monkeypatch.setitem(registry.TABLES, "bugs", Table(BugReport, COLUMNS, customizable=True,
                                                       read_right="core.export"))
    get_user_model().objects.create_user("team", password="Richtig-2026-x")
    client.logout()
    assert client.login(username="team", password="Richtig-2026-x")
    assert client.get("/api/custom-fields?table=bugs").status_code == 404
    assert "bugs" not in [t["name"] for t in client.get("/api/custom-fields").json()["tables"]]


# --- Loeschen ------------------------------------------------------------------------------


def test_loeschen_nimmt_die_werte_mit(client, felder):
    eins = anlegen(client, x_kunde="A", x_menge=1)
    zwei = anlegen(client, x_kunde="B")
    assert client.delete(f"/api/db/bugs?id=eq.{eins['id']}").status_code == 200
    assert not CustomFieldValue.objects.filter(row_id=eins["id"]).exists()
    # Auch auf anderen Wegen (ORM, Kaskade) - das Signal haengt am Modell.
    BugReport.objects.filter(pk=zwei["id"]).delete()
    assert not CustomFieldValue.objects.exists()


# --- MCP -----------------------------------------------------------------------------------


def test_mcp_prueft_wie_die_api(client, felder):
    from core.backend.database import custom_fields_mcp as mcp
    from core.backend.database.errors import DataRuleError
    from core.backend.registry import McpToolError

    zeile = anlegen(client)
    beschreibung = mcp.describe(felder, {"table": "bugs"})
    assert [f["name"] for f in beschreibung["tables"][0]["fields"]][:2] == ["x_kunde", "x_menge"]
    with pytest.raises(DataRuleError):
        mcp.set_values(felder, {"table": "bugs", "id": zeile["id"], "values": {"x_menge": 500}})
    with pytest.raises(DataRuleError):
        mcp.set_values(felder, {"table": "bugs", "id": zeile["id"], "values": {"x_neu": 1}})
    assert mcp.set_values(felder, {"table": "bugs", "id": zeile["id"], "values": {"x_menge": 5}})["values"] == {
        "x_menge": 5}
    assert mcp.get_values(felder, {"table": "bugs", "id": zeile["id"]})["values"]["x_menge"] == 5
    andere = get_user_model().objects.create_user("andere")
    with pytest.raises(McpToolError):
        mcp.set_values(andere, {"table": "bugs", "id": zeile["id"], "values": {"x_menge": 1}})
    with pytest.raises(McpToolError):
        mcp.get_values(felder, {"table": "team_members", "id": zeile["id"]})


# --- Sicherung -------------------------------------------------------------------------------


@pytest.fixture
def gesichert(monkeypatch, bugs):
    """Ein Beitrag fuer `bugs`, wie ihn ein Modul haette - der Core kennt sonst keine Zeilen."""
    from core.backend.platform import backup

    class BugsBackup:
        module = "core"
        order = 50

        def tables(self):
            return ("bugs",)

        def files(self, user):
            return iter(())

        def clear(self, user):
            BugReport.objects.filter(user=user).delete()

        def restore(self, user, data, open_file, paths):
            for row in data.get("bugs") or []:
                BugReport.objects.update_or_create(id=row["id"], defaults={"user": user, "what": row["what"]})
            return {}

    monkeypatch.setattr(registry, "BACKUPS", [*registry.BACKUPS, BugsBackup()])
    return backup


def sicherung(user, backup):
    data = {}
    for name, table, queryset in backup.export_tables(user):
        data[name] = [backup.row_to_dict(row, table) for row in queryset]
    return json.loads(json.dumps(data))


def test_sicherung_rundlauf(client, felder, gesichert):
    zeile = anlegen(client, x_kunde="Muster", x_menge=2.5, x_faellig="2026-10-26", x_stufe="b", x_eilt=True)
    data = sicherung(felder, gesichert)
    assert {f["name"] for f in data["custom_fields"]} >= {"x_kunde", "x_menge"}
    assert len(data["custom_field_values"]) == 5

    gesichert.restore_atomically(felder, data, lambda path: None, replace=True)
    CustomField.objects.filter(name="x_eilt").delete()
    gesichert.restore_atomically(felder, data, lambda path: None)
    assert CustomField.objects.filter(name="x_eilt").exists()
    zurueck = client.get(f"/api/db/bugs?id=eq.{zeile['id']}").json()[0]
    assert (zurueck["x_kunde"], zurueck["x_menge"], zurueck["x_faellig"], zurueck["x_stufe"], zurueck["x_eilt"]) == (
        "Muster", 2.5, "2026-10-26", "b", True)


def test_sicherung_prueft_werte_und_definitionen(client, felder, gesichert):
    anlegen(client, x_menge=2)
    data = sicherung(felder, gesichert)
    data["custom_field_values"][0]["value_num"] = 999
    with pytest.raises(ValueError):
        gesichert.restore_atomically(felder, data, lambda path: None)

    # Ein Konto ohne Adminrecht spielt keine Definitionen ein.
    team = get_user_model().objects.create_user("team")
    data = sicherung(felder, gesichert)
    data["custom_fields"].append({**data["custom_fields"][0], "name": "x_eingeschmuggelt"})
    data["custom_field_values"] = []
    gesichert.restore_atomically(team, data, lambda path: None)
    assert not CustomField.objects.filter(name="x_eingeschmuggelt").exists()


def test_sicherung_nur_eigene_werte(client, felder, gesichert):
    anlegen(client, x_kunde="Meins")
    team = get_user_model().objects.create_user("team")
    assert sicherung(team, gesichert)["custom_field_values"] == []


# --- Anpassungspaket ---------------------------------------------------------------------------


def test_paket_rundlauf(client, felder):
    paket = [{k: v for k, v in f.items() if k not in ("id", "position")}
             for f in client.get("/api/custom-fields?table=bugs").json()["tables"][0]["fields"]]
    CustomField.objects.all().delete()
    response = post(client, "/api/custom-fields/import", {"fields": paket})
    assert response.status_code == 200
    assert response.json() == {"created": 6, "updated": 0, "checks": 0, "views": 0}
    paket[0]["label_de"] = "Kundin"
    response = post(client, "/api/custom-fields/import", {"fields": paket})
    assert response.json() == {"created": 0, "updated": 6, "checks": 0, "views": 0}
    assert CustomField.objects.get(name="x_kunde").label_de == "Kundin"


def test_paket_ganz_oder_gar_nicht(client, admin):
    paket = [
        {"table": "bugs", "name": "x_gut", "kind": "text", "label_de": "Gut"},
        {"table": "bugs", "name": "x_Schlecht", "kind": "text", "label_de": "Schlecht"},
    ]
    assert post(client, "/api/custom-fields/import", {"fields": paket}).status_code == 400
    assert not CustomField.objects.exists()
    paket = [{"table": "bugs", "name": "x_a", "kind": "text", "label_de": "A"}]
    post(client, "/api/custom-fields/import", {"fields": paket})
    paket[0]["kind"] = "number"
    assert post(client, "/api/custom-fields/import", {"fields": paket}).status_code == 400


# --- Verweise als Link (row_href) ----------------------------------------------------------------


def test_adresse_einer_zeile_meldet_das_modul(client, admin, monkeypatch):
    monkeypatch.setitem(registry.TABLES, "bugs", Table(BugReport, COLUMNS, customizable=True, label="bugs",
                                                       row_href="/bugs/{id}"))
    tables = {t["name"]: t for t in client.get("/api/custom-fields").json()["tables"]}
    assert tables["bugs"]["row_href"] == "/bugs/{id}"


@pytest.mark.parametrize("href", ["bugs/{id}", "//evil.example/{id}", "/bugs/ohne-id", "/\\evil.example/{id}",
                                  "https://evil.example/{id}"])
def test_adresse_nur_als_pfad_der_app(href):
    with pytest.raises(ValueError):
        Table(BugReport, COLUMNS, customizable=True, row_href=href)


# --- Pflicht auf eigenen Wegen der Module (prepare) ---------------------------------------------


def test_prepare_prueft_vor_dem_speichern(client, admin):
    from core.backend.database.errors import DataRuleError

    define(client, name="x_pflicht", kind="text", required=True)
    with pytest.raises(DataRuleError):
        custom_fields.prepare("bugs", None, admin, creating=True)
    with pytest.raises(DataRuleError):
        custom_fields.prepare("bugs", ["x_pflicht"], admin, creating=True)
    with pytest.raises(DataRuleError):
        custom_fields.prepare("bugs", {"x_tippfehler": "a", "x_pflicht": "b"}, admin, creating=True)
    # Beim Aendern gilt die Pflicht nur fuer das, was die Anfrage leeren will.
    assert custom_fields.prepare("bugs", {}, admin, creating=False) == {}
    with pytest.raises(DataRuleError):
        custom_fields.prepare("bugs", {"x_pflicht": ""}, admin, creating=False)
    cleaned = custom_fields.prepare("bugs", {"x_pflicht": "da"}, admin, creating=True)
    assert [(f.name, v) for f, v in cleaned.items()] == [("x_pflicht", "da")]
    # Eine Tabelle ohne Zusatzfelder: nichts zu pruefen - aber auch kein Wert dafuer.
    assert custom_fields.prepare("gibt_es_nicht", None, admin, creating=True) == {}
    with pytest.raises(DataRuleError):
        custom_fields.prepare("gibt_es_nicht", {"x_a": 1}, admin, creating=True)


# --- Ruhende Felder (Pruefung beim Update, Stufe 1) ----------------------------------------------


def test_felder_ruhen_wenn_die_tabelle_fehlt(client, admin):
    feld = define(client, name="x_kunde", kind="text")
    anlegen(client, x_kunde="K-1")
    assert client.get("/api/custom-fields").json()["resting"] == []
    # Ein Feld an einer Tabelle, die kein Modul (mehr) meldet - etwa nach dem Entfernen eines Moduls.
    weg = CustomField.objects.create(table="weg_tabelle", name="x_alt", label_de="Alt", kind="text")
    CustomFieldValue.objects.create(field=weg, row_id="00000000-0000-0000-0000-000000000001", value_text="a")
    body = client.get("/api/custom-fields").json()
    assert "bugs" in [t["name"] for t in body["tables"]]
    assert body["resting"] == [{
        "table": "weg_tabelle", "module": "", "reason": "removed", "values": 1,
        "fields": [{**custom_fields.describe(weg), "values": 1}],
    }]
    # Werte bleiben, bis ein Admin das Feld loescht (mit Werten: frisch angemeldet).
    session = client.session
    session[SESSION_KEY] = int(time.time())
    session.save()
    assert client.delete(f"/api/custom-fields/{weg.id}").json() == {"deleted": True, "values": 1}
    assert client.get("/api/custom-fields").json()["resting"] == []
    assert CustomField.objects.filter(pk=feld["id"]).exists()


def test_felder_ruhen_wenn_das_modul_aus_ist(client, admin, monkeypatch):
    from core.backend.registry import state

    define(client, name="x_kunde", kind="text")
    monkeypatch.setitem(registry.TABLE_OWNERS, "bugs", "fehler")
    monkeypatch.setattr(state, "is_enabled", lambda module: module != "fehler")
    body = client.get("/api/custom-fields").json()
    assert "bugs" not in [t["name"] for t in body["tables"]]
    assert [(t["table"], t["module"], t["reason"]) for t in body["resting"]] == [("bugs", "fehler", "disabled")]
    # Ruhende Felder werden nicht geprueft und nicht gezeigt - auch nicht ueber /api/db (Modul aus).


def test_ruhende_felder_sehen_nur_admins(client, db, bugs):
    CustomField.objects.create(table="weg_tabelle", name="x_alt", label_de="Alt", kind="text")
    get_user_model().objects.create_user("team", password="Richtig-2026-x")
    assert client.login(username="team", password="Richtig-2026-x")
    assert "resting" not in client.get("/api/custom-fields").json()


def test_riesige_ganzzahl_ist_400(client, felder):
    """Eine Ganzzahl jenseits von float: 400 an jedem Weg, nie OverflowError (500)."""
    from core.backend.database import custom_fields_mcp as mcp
    from core.backend.database.errors import DataRuleError

    zeile = anlegen(client)
    gross = "1" + "0" * 400  # als JSON-Zahl, nicht als Text
    response = client.patch(f"/api/db/bugs?id=eq.{zeile['id']}", data='{"x_menge": %s}' % gross,
                            content_type="application/json")
    assert response.status_code == 400
    response = client.post("/api/db/bugs", data='{"what": "x", "x_menge": %s}' % gross,
                           content_type="application/json")
    assert response.status_code == 400
    with pytest.raises(DataRuleError):
        mcp.set_values(felder, {"table": "bugs", "id": zeile["id"], "values": {"x_menge": 10 ** 400}})
    response = client.post("/api/custom-fields", data='{"table": "bugs", "name": "x_gross", "kind": "number", '
                           '"label_de": "G", "options": {"min": %s}}' % gross, content_type="application/json")
    assert response.status_code == 400
