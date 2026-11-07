"""
Regeln ohne Code an Zusatzfeldern (Core 1.3.4, Stufe 3) - mit Datenbank: „Pflicht wenn“, „sichtbar
wenn“, berechnete Werte, Pruefungen beim Speichern, gespeicherte Ansichten, Anpassungspaket.

Wie in `test_custom_fields.py` dient `BugReport` als Tabelle (`bugs`); seine Spalte `state`
(open/done) gibt sie fuer Regeln frei.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models.signals import post_delete, post_save

from core.backend import registry
from core.backend.database import custom_fields
from core.backend.database.errors import DataRuleError
from core.backend.database.tables import Table
from core.backend.platform.models import BugReport, CustomCheck, CustomField, CustomFieldValue, SavedView

COLUMNS = ("id", "user_id", "created_at", "what", "expected", "page", "state")
DONE = {"match": "all", "items": [{"field": "state", "op": "eq", "value": "done"}]}


@pytest.fixture
def bugs(monkeypatch):
    monkeypatch.setitem(registry.TABLES, "bugs", Table(
        BugReport, COLUMNS, customizable=True, label="bugs", label_columns=("what",),
        rule_columns={"state": {"label": "bugs.state", "choices": {"open": "bugs.open", "done": "bugs.done"}}}))
    custom_fields.watch_deletes(BugReport)
    yield "bugs"
    post_delete.disconnect(sender=BugReport, dispatch_uid="custom_fields_core.bugreport")
    post_save.disconnect(sender=BugReport, dispatch_uid="custom_fields_saved_core.bugreport")


@pytest.fixture
def admin(client, db, bugs):
    user = get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    return user


def send(client, method, path, body):
    return getattr(client, method)(path, data=json.dumps(body), content_type="application/json")


def define(client, **spec):
    response = send(client, "post", "/api/custom-fields", {"table": "bugs", "label_de": spec["name"], **spec})
    assert response.status_code == 200, response.content
    return response.json()


def anlegen(client, **values):
    return send(client, "post", "/api/db/bugs", {"what": "Fehler", **values})


def wert(row_id, name):
    value = CustomFieldValue.objects.filter(field__name=name, row_id=row_id).first()
    if value is None:
        return None
    return value.value_text if value.value_text is not None else (
        value.value_num if value.value_num is not None else value.value_date)


# --- Definitionen ------------------------------------------------------------------------------


def test_spalten_und_regeln_in_der_uebersicht(client, admin):
    define(client, name="x_grund", kind="text", rules={"required_if": DONE})
    table = client.get("/api/custom-fields?table=bugs").json()["tables"][0]
    assert table["columns"] == [{"name": "state", "label": "bugs.state", "kind": "choice",
                                 "choices": [{"value": "open", "label": "bugs.open"},
                                             {"value": "done", "label": "bugs.done"}]}]
    assert table["fields"][0]["rules"] == {"required_if": DONE}
    assert table["checks"] == []


@pytest.mark.parametrize("rules", [
    "state == 'done'",
    {"visible_if": {"match": "all", "items": [{"field": "what", "op": "eq", "value": "x"}]}},  # nicht freigegeben
    {"visible_if": {"match": "all", "items": [{"field": "x_feld", "op": "empty"}]}},  # sich selbst
    {"required_if": {"match": "all", "items": [{"field": "state", "op": "gt", "value": "a"}]}},
    {"formula": "__import__('os').system('id')"},
    {"formula": "x_menge + "},
    {"formula": "concat(state)"},  # Text in ein Zahlenfeld
    {"formula": 12},
])
def test_falsche_regeln_werden_abgewiesen(client, admin, rules):
    define(client, name="x_menge", kind="number")
    response = send(client, "post", "/api/custom-fields",
                    {"table": "bugs", "name": "x_feld", "kind": "number", "label_de": "F", "rules": rules})
    assert response.status_code == 400, response.content
    assert not CustomField.objects.filter(name="x_feld").exists()


def test_keine_rechnung_mit_berechneten_feldern(client, admin):
    define(client, name="x_menge", kind="number")
    define(client, name="x_doppelt", kind="number", rules={"formula": "x_menge * 2"})
    response = send(client, "post", "/api/custom-fields", {"table": "bugs", "name": "x_vier", "kind": "number",
                                                            "label_de": "V", "rules": {"formula": "x_doppelt * 2"}})
    assert response.status_code == 400
    # Und ein Feld, mit dem gerechnet wird, wird nicht selbst berechnet.
    menge = CustomField.objects.get(name="x_menge")
    response = send(client, "patch", f"/api/custom-fields/{menge.id}", {"rules": {"formula": "1 + 1"}})
    assert response.status_code == 400


def test_ja_nein_wird_nicht_berechnet(client, admin):
    response = send(client, "post", "/api/custom-fields", {"table": "bugs", "name": "x_ok", "kind": "boolean",
                                                            "label_de": "OK", "rules": {"formula": "1"}})
    assert response.status_code == 400


def test_nur_admins_setzen_regeln(client, db, bugs):
    get_user_model().objects.create_user("team", password="Richtig-2026-x")
    assert client.login(username="team", password="Richtig-2026-x")
    assert send(client, "put", "/api/custom-fields/checks/bugs", {"checks": []}).status_code == 403


# --- Pflicht wenn, sichtbar wenn ---------------------------------------------------------------


def test_pflicht_wenn_beim_anlegen_und_aendern(client, admin):
    define(client, name="x_grund", kind="text", rules={"required_if": DONE})
    assert anlegen(client, state="open").status_code == 200
    response = anlegen(client, state="done")
    assert response.status_code == 400 and "x_grund" in response.json()["detail"]
    assert BugReport.objects.count() == 1  # nichts halb gespeichert
    row = anlegen(client, state="open").json()[0]
    # Der Wechsel auf „done“ verlangt den Grund - und laesst die Zeile, wie sie war.
    response = send(client, "patch", f"/api/db/bugs?id=eq.{row['id']}", {"state": "done"})
    assert response.status_code == 400
    assert BugReport.objects.get(pk=row["id"]).state == "open"
    response = send(client, "patch", f"/api/db/bugs?id=eq.{row['id']}", {"state": "done", "x_grund": "erledigt"})
    assert response.status_code == 200 and response.json()[0]["x_grund"] == "erledigt"


def test_pflicht_zaehlt_nur_wenn_sichtbar(client, admin):
    define(client, name="x_grund", kind="text", required=True, rules={"visible_if": DONE})
    assert anlegen(client, state="open").status_code == 200  # versteckt - nicht Pflicht
    assert anlegen(client, state="done").status_code == 400
    assert anlegen(client, state="done", x_grund="weil").status_code == 200


def test_pflicht_ohne_bedingung_bleibt_wie_bisher(client, admin):
    define(client, name="x_kunde", kind="text", required=True)
    assert anlegen(client).status_code == 400
    row = anlegen(client, x_kunde="A").json()[0]
    # Aendern ohne das Feld geht weiter.
    assert send(client, "patch", f"/api/db/bugs?id=eq.{row['id']}", {"what": "neu"}).status_code == 200


def test_auf_wegen_von_aussen_keine_pflicht_und_keine_pruefung(client, admin):
    """Abgleiche, Portal, Sicherung schreiben ohne `clean` oder mit `team=False` - wie bei der Pflicht."""
    define(client, name="x_grund", kind="text", rules={"required_if": DONE})
    send(client, "put", "/api/custom-fields/checks/bugs", {"checks": [{"condition": DONE, "message_de": "Nein"}]})
    row = BugReport.objects.create(what="von aussen", state="done", user=admin)
    cleaned = custom_fields.clean("bugs", {}, admin, creating=False, team=False)
    custom_fields.write(row.pk, cleaned)  # wirft nicht
    assert BugReport.objects.filter(pk=row.pk).exists()


def test_eigene_wege_der_module_pruefen_nach_dem_speichern(client, admin):
    """`prepare` vor, `write` nach dem Speichern - die Regel wirft, die Transaktion rollt zurueck."""
    define(client, name="x_grund", kind="text", rules={"required_if": DONE})
    cleaned = custom_fields.prepare("bugs", {}, admin, creating=True)
    with pytest.raises(DataRuleError):
        with transaction.atomic():
            row = BugReport.objects.create(what="Modul", state="done", user=admin)
            custom_fields.write(row.pk, cleaned)
    assert not BugReport.objects.filter(what="Modul").exists()


def test_mcp_lesen_wendet_keine_regeln_an(client, admin):
    from core.backend.database.custom_fields_mcp import written

    define(client, name="x_grund", kind="text", rules={"required_if": DONE})
    row = BugReport.objects.create(what="alt", state="done", user=admin)
    assert written("bugs", row, {}) == {"x_grund": None}  # nur lesen - kein Fehler


def test_mcp_schreiben_prueft(client, admin):
    from core.backend.database.custom_fields_mcp import checked, written
    from core.backend.registry import McpToolError

    define(client, name="x_grund", kind="text", rules={"required_if": DONE})
    row = BugReport.objects.create(what="mcp", state="done", user=admin)
    with pytest.raises(McpToolError):
        written("bugs", row, checked("bugs", {"custom": {}}, admin, creating=False))
    assert written("bugs", row, checked("bugs", {"custom": {"x_grund": "da"}}, admin, creating=False)) == {
        "x_grund": "da"}


# --- Berechnete Werte --------------------------------------------------------------------------


def test_berechnet_am_server(client, admin):
    define(client, name="x_menge", kind="number")
    define(client, name="x_preis", kind="number")
    define(client, name="x_summe", kind="number", rules={"formula": "round(x_menge * x_preis * 1.19, 2)"})
    row = anlegen(client, x_menge=3, x_preis=9.99, x_summe=1).json()[0]
    assert row["x_summe"] == 35.66  # der mitgeschickte Wert faellt weg
    row = send(client, "patch", f"/api/db/bugs?id=eq.{row['id']}", {"x_menge": 1}).json()[0]
    assert row["x_summe"] == 11.89
    row = send(client, "patch", f"/api/db/bugs?id=eq.{row['id']}", {"x_preis": None}).json()[0]
    assert row["x_summe"] is None


def test_berechnet_auch_auf_wegen_von_aussen(client, admin):
    define(client, name="x_titel", kind="text", rules={"formula": "concat(state, \" · Fehler\")"})
    row = BugReport.objects.create(what="Abgleich", state="done", user=admin)
    assert wert(row.pk, "x_titel") == "done · Fehler"
    row.state = "open"
    row.save()
    assert wert(row.pk, "x_titel") == "open · Fehler"


def test_neue_formel_rechnet_vorhandene_zeilen(client, admin):
    define(client, name="x_menge", kind="number")
    row = anlegen(client, x_menge=4).json()[0]
    feld = define(client, name="x_doppelt", kind="number")
    send(client, "patch", f"/api/custom-fields/{feld['id']}", {"rules": {"formula": "x_menge * 2"}})
    assert wert(row["id"], "x_doppelt") == 8


def test_datum_berechnet(client, admin):
    define(client, name="x_start", kind="date")
    define(client, name="x_frist", kind="date", rules={"formula": "add_days(x_start, 14)"})
    row = anlegen(client, x_start="2026-12-24").json()[0]
    assert row["x_frist"] == "2027-01-07"


# --- Pruefungen beim Speichern -----------------------------------------------------------------


def test_pruefung_mit_meldung(client, admin):
    define(client, name="x_menge", kind="number")
    checks = [{"condition": {"match": "all", "items": [{"field": "state", "op": "eq", "value": "done"},
                                                       {"field": "x_menge", "op": "gt", "value": 10}]},
               "message_de": "Zu viel für erledigt.", "message_en": "Too much for done."}]
    response = send(client, "put", "/api/custom-fields/checks/bugs", {"checks": checks})
    assert response.status_code == 200 and len(response.json()["checks"]) == 1
    assert anlegen(client, state="done", x_menge=5).status_code == 200
    response = anlegen(client, state="done", x_menge=50)
    assert response.status_code == 400 and response.json()["detail"] == "Zu viel für erledigt."
    response = client.post("/api/db/bugs", data=json.dumps({"what": "x", "state": "done", "x_menge": 50}),
                           content_type="application/json", HTTP_ACCEPT_LANGUAGE="en")
    assert response.json()["detail"] == "Too much for done."
    assert client.get("/api/custom-fields?table=bugs").json()["tables"][0]["checks"][0]["message_de"]


@pytest.mark.parametrize("checks", [
    [{"condition": DONE}],
    [{"condition": None, "message_de": "x"}],
    [{"condition": {"match": "all", "items": [{"field": "what", "op": "empty"}]}, "message_de": "x"}],
    [{"condition": DONE, "message_de": "x" * 201}],
    [{"condition": DONE, "message_de": "x"}] * 31,
])
def test_falsche_pruefungen(client, admin, checks):
    assert send(client, "put", "/api/custom-fields/checks/bugs", {"checks": checks}).status_code == 400
    assert not CustomCheck.objects.exists()


# --- Gespeicherte Ansichten --------------------------------------------------------------------


def view(client, **body):
    return send(client, "post", "/api/views", {"list": "bugs", "name": "Offen", "query": "state=open",
                                               "hidden": ["page"], **body})


@pytest.fixture
def team(db):
    return get_user_model().objects.create_user("team", password="Richtig-2026-x")


def test_ansicht_persoenlich_und_fuer_alle(client, admin, team):
    assert view(client).status_code == 200
    assert view(client, name="Alle offenen", shared=True).status_code == 200
    assert view(client).status_code == 400  # gleicher Name
    mine = client.get("/api/views?list=bugs").json()["views"]
    assert [(v["name"], v["shared"]) for v in mine] == [("Alle offenen", True), ("Offen", False)]

    client.logout()
    assert client.login(username="team", password="Richtig-2026-x")
    seen = client.get("/api/views?list=bugs").json()["views"]
    assert [(v["name"], v["can_edit"]) for v in seen] == [("Alle offenen", False)]
    # Fuer alle legt nur ein Admin an; aendern und loeschen auch.
    assert view(client, name="Meins", shared=True).status_code == 403
    shared_id = seen[0]["id"]
    assert send(client, "patch", f"/api/views/{shared_id}", {"name": "Gekapert"}).status_code == 403
    assert client.delete(f"/api/views/{shared_id}").status_code == 403
    # Die persoenliche Ansicht der Chefin gibt es fuer das Team nicht.
    other = SavedView.objects.get(name="Offen")
    assert client.delete(f"/api/views/{other.id}").status_code == 404
    # Eigene gehen.
    own = view(client, name="Meins").json()
    assert send(client, "patch", f"/api/views/{own['id']}", {"query": "state=done"}).json()["query"] == "state=done"
    assert client.delete(f"/api/views/{own['id']}").status_code == 200
    assert client.get("/api/views/shared").status_code == 403


@pytest.mark.parametrize("body", [
    {"list": "bu gs"}, {"list": ""}, {"name": ""}, {"name": "x" * 81}, {"query": "?state=open"},
    {"query": "a=b#x"}, {"query": "a=b\nc"}, {"query": "a" * 2001}, {"hidden": ["<script>"]}, {"hidden": "page"},
])
def test_ansicht_wird_geprueft(client, admin, body):
    assert view(client, **body).status_code == 400
    assert not SavedView.objects.exists()


def test_ansichten_nur_mit_sitzung():
    from core.backend.platform.access import session_only_paths

    assert any("/api/views".startswith(path) for path in session_only_paths())


# --- Anpassungspaket ---------------------------------------------------------------------------


def test_paket_mit_regeln_pruefungen_und_ansichten(client, admin):
    define(client, name="x_menge", kind="number")
    define(client, name="x_doppelt", kind="number", rules={"formula": "x_menge * 2", "visible_if": DONE})
    send(client, "put", "/api/custom-fields/checks/bugs",
         {"checks": [{"condition": DONE, "message_de": "Nein", "message_en": "No"}]})
    view(client, name="Für alle", shared=True)
    table = client.get("/api/custom-fields?table=bugs").json()["tables"][0]
    fields = [{k: v for k, v in f.items() if k not in ("id", "position")} for f in table["fields"]]
    checks = [{k: v for k, v in c.items() if k != "id"} for c in table["checks"]]
    views = [{k: v for k, v in v.items() if k in ("list", "name", "query", "hidden")}
             for v in client.get("/api/views/shared").json()["views"]]

    CustomField.objects.all().delete()
    CustomCheck.objects.all().delete()
    SavedView.objects.all().delete()
    # Die Reihenfolge im Paket ist egal: das berechnete Feld darf vor dem stehen, mit dem es rechnet.
    response = send(client, "post", "/api/custom-fields/import",
                    {"fields": list(reversed(fields)), "checks": checks, "views": views})
    assert response.status_code == 200, response.content
    assert response.json() == {"created": 2, "updated": 0, "checks": 1, "views": 1}
    assert CustomField.objects.get(name="x_doppelt").rules == {"formula": "x_menge * 2", "visible_if": DONE}
    assert CustomCheck.objects.get().message_en == "No"
    assert SavedView.objects.get().owner is None
    # Ein zweites Mal: Felder geaendert, Pruefungen ersetzt, Ansicht geaendert - nichts doppelt.
    response = send(client, "post", "/api/custom-fields/import", {"fields": fields, "checks": checks, "views": views})
    assert response.json() == {"created": 0, "updated": 2, "checks": 1, "views": 1}
    assert CustomCheck.objects.count() == 1 and SavedView.objects.count() == 1


def test_paket_ganz_oder_gar_nicht_auch_mit_regeln(client, admin):
    paket = {"fields": [{"table": "bugs", "name": "x_a", "kind": "text", "label_de": "A"}],
             "checks": [{"table": "bugs", "condition": {"match": "all", "items": [{"field": "x_weg", "op": "empty"}]},
                         "message_de": "x"}]}
    assert send(client, "post", "/api/custom-fields/import", paket).status_code == 400
    assert not CustomField.objects.exists()
