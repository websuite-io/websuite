"""Import aus CSV, Excel und vCard und Export einer Liste (Core 1.3.8, `imports.py`, `list_export.py`, `tabular.py`)."""

import io
import json
import zipfile

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend import registry
from core.backend.database.errors import DataRuleError
from core.backend.platform import tabular


# --- Dateien lesen und schreiben ------------------------------------------------------------------


def test_csv_mit_semikolon_und_umlauten_aus_excel():
    data = "Firma;Ort\r\nMüller GmbH;Köln\r\n;\r\nAcme;Berlin\r\n".encode("cp1252")
    headers, rows = tabular.read_table("kunden.csv", data)
    assert headers == ["Firma", "Ort"]
    assert rows == [["Müller GmbH", "Köln"], ["Acme", "Berlin"]]


def test_csv_mit_komma_und_bom():
    headers, rows = tabular.read_table("x.csv", "﻿Name,E-Mail\nAcme,info@acme.de\n".encode())
    assert headers == ["Name", "E-Mail"] and rows == [["Acme", "info@acme.de"]]


def test_xlsx_hin_und_zurueck():
    data = tabular.write_xlsx(["Name", "PLZ", "Notiz"], [["Acme & Söhne", "01067", "<b>fett</b>"], ["=1+1", None, ""]])
    headers, rows = tabular.read_table("liste.xlsx", data)
    assert headers == ["Name", "PLZ", "Notiz"]
    assert rows[0] == ["Acme & Söhne", "01067", "<b>fett</b>"]
    # Eine Formel aus den Daten wird Text.
    assert rows[1][0] == "'=1+1"


def _xlsx(sheet: str, shared: str = "") -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
        if shared:
            archive.writestr("xl/sharedStrings.xml", shared)
    return out.getvalue()


def test_xlsx_aus_excel_mit_geteilten_texten_und_zahlen():
    shared = '<sst><si><t>Name</t></si><si><r><t>Te</t></r><r><t>lefon</t></r></si><si><t>Acme</t></si></sst>'
    sheet = ('<worksheet><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="C1" t="s"><v>1</v></c></row>'
             '<row r="2"><c r="A2" t="s"><v>2</v></c><c r="C2"><v>301234567</v></c></row></sheetData></worksheet>')
    headers, rows = tabular.read_table("a.xlsx", _xlsx(sheet, shared))
    assert headers == ["Name", "Spalte 2", "Telefon"]
    assert rows == [["Acme", "", "301234567"]]


def test_kaputte_dateien_melden_sich_mit_einem_satz():
    with pytest.raises(tabular.TableError):
        tabular.read_table("a.xlsx", b"kein zip")
    with pytest.raises(tabular.TableError):
        tabular.read_table("a.pdf", b"%PDF")
    with pytest.raises(tabular.TableError):
        tabular.read_table("a.csv", b"")


def test_vcard_wird_eine_zeile_je_karte():
    data = (b"BEGIN:VCARD\r\nVERSION:3.0\r\nN:M\xc3\xbcller;Anna;;;\r\nFN:Anna M\xc3\xbcller\r\nORG:Acme GmbH;Vertrieb\r\n"
            b"TITLE:Leitung\r\nEMAIL;TYPE=WORK:anna@acme.de\r\nTEL;TYPE=WORK:+49 30 1234567\r\n"
            b"ADR;TYPE=WORK:;;Hauptstr. 1;Berlin;;10115;Deutschland\r\nURL:https://acme.de\r\n"
            b"NOTE:Erste Zeile\\nzweite\r\n  Zeile\r\nEND:VCARD\r\nBEGIN:VCARD\r\nFN:Bodo Bauer\r\nEND:VCARD\r\n")
    headers, rows = tabular.read_table("kontakte.vcf", data)
    assert len(headers) == 12 and len(rows) == 2
    assert rows[0][:6] == ["Acme GmbH", "Anna", "Müller", "Leitung", "anna@acme.de", "+49 30 1234567"]
    assert rows[0][6:11] == ["Hauptstr. 1", "10115", "Berlin", "Deutschland", "https://acme.de"]
    assert rows[0][11] == "Erste Zeile\nzweite Zeile"
    assert rows[1][1:3] == ["Bodo", "Bauer"]


def test_csv_schreiben_entschaerft_formeln():
    text = tabular.write_csv(["a"], [["=HYPERLINK(1)"], ["@x"], ["ok"], [" =1+1"], ["a;=1"]]).decode("utf-8-sig")
    assert text.splitlines() == ['"a"', '"\'=HYPERLINK(1)"', '"\'@x"', '"ok"', '"\' =1+1"', '"a;=1"']
    # Zurueckgelesen bleibt jede Zelle eine Zelle.
    assert tabular.read_table("x.csv", text.encode())[1][-1] == ["a;=1"]


def test_csv_mit_zu_langem_feld_ist_ein_satz_kein_absturz():
    data = b'Name\n"' + b"x" * 200_000 + b'"\n'
    with pytest.raises(tabular.TableError):
        tabular.read_table("lang.csv", data)


def _schnell(data: bytes, name: str = "a.xlsx") -> float:
    import time

    start = time.perf_counter()
    try:
        tabular.read_table(name, data)
    except tabular.TableError:
        pass
    return time.perf_counter() - start


def test_xlsx_ohne_endtags_bleibt_linear():
    """Fehlen die Endtags, darf die Zerlegung nicht quadratisch werden (gepackt winzig, entpackt gross)."""
    for sheet, shared in ((b"<sheetData>" + b"<row>" * 100_000, b""),
                          (b"<row><c>" + b"<c><v>" * 50_000, b""),
                          (b"<row><c t=\"inlineStr\"><is>" + b"<t>" * 100_000, b""),
                          (b"<row/>", b"<sst>" + b"<si><t>" * 100_000),
                          (b"<row/>", b"<sst><si>" + b"<rPh>" * 100_000),
                          (b"<row><c " + b"a" * 300_000 + b"></c></row>", b"")):
        assert _schnell(_xlsx(sheet.decode(), shared.decode())) < 1.0


def test_xlsx_mit_namensraum_und_selbst_schliessenden_zellen():
    sheet = ('<x:worksheet><x:sheetData><x:row r="1"><x:c r="A1" t="inlineStr"><x:is><x:t>Name</x:t></x:is></x:c>'
             '<x:c r="B1"/><x:c r="C1" t="inlineStr"><x:is><x:t>Ort</x:t></x:is></x:c></x:row>'
             '<x:row r="2"><x:c r="A2" t="inlineStr"><x:is><x:t>Acme &amp; Co</x:t></x:is></x:c>'
             '<x:c r="C2" t="b"><x:v>1</x:v></x:c></x:row></x:sheetData></x:worksheet>')
    headers, rows = tabular.read_table("a.xlsx", _xlsx(sheet))
    assert headers == ["Name", "Spalte 2", "Ort"] and rows == [["Acme & Co", "", "TRUE"]]


def test_xlsx_lautschrift_faellt_weg():
    shared = '<sst><si><t>東京</t><rPh sb="0" eb="2"><t>トウキョウ</t></rPh></si></sst>'
    sheet = '<sheetData><row><c t="s"><v>0</v></c></row><row><c t="s"><v>0</v></c></row></sheetData>'
    assert tabular.read_table("a.xlsx", _xlsx(sheet, shared)) == (["東京"], [["東京"]])


# --- Der Import ueber die API ---------------------------------------------------------------------


@pytest.fixture
def anna(client, db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    user = get_user_model().objects.create_user("anna", password="Richtig-2026-x")
    assert client.login(username="anna", password="Richtig-2026-x")
    return user


@pytest.fixture
def ziel(monkeypatch):
    """Ein Import, wie ein Modul ihn anmeldet - schreibt in eine Liste statt in eine Tabelle."""
    stored: list[dict] = []

    def prepare(values, user):
        if values.get("email") and "@" not in values["email"]:
            raise DataRuleError("E-Mail ungültig.")
        return {"name": values["name"], "email": values.get("email", "")}

    def find(prepared, user):
        for index, row in enumerate(stored):
            if prepared["email"] and row["email"] == prepared["email"]:
                return {"id": str(index), "label": row["name"]}
        return None

    def write(prepared, user, existing):
        if existing is not None:
            stored[int(existing)].update({k: v for k, v in prepared.items() if not stored[int(existing)].get(k)})
            return {"id": existing, "label": prepared["name"], "action": "updated"}
        stored.append(dict(prepared))
        return {"id": str(len(stored) - 1), "label": prepared["name"], "action": "created"}

    target = registry.ImportTarget(
        name="core.probe", module="core", label="probe", table="user_settings",
        fields=(registry.ImportField("name", "Name", required=True, aliases=("firma",)),
                registry.ImportField("email", "E-Mail", aliases=("mail", "e-mail"))),
        prepare=prepare, find=find, write=write)
    monkeypatch.setattr(registry, "IMPORTS", {"core.probe": target})
    return stored


CSV = "Firma;E-Mail;Egal\nAcme;info@acme.de;x\nBeta;kaputt;y\n;leer@x.de;z\nAcme Zwei;info@acme.de;w\n"


def _datei(text=CSV, name="liste.csv"):
    return SimpleUploadedFile(name, text.encode(), content_type="text/csv")


def test_analyse_schlaegt_die_zuordnung_vor(client, anna, ziel):
    body = client.post("/api/imports/core.probe/analyze", {"file": _datei()}).json()
    assert body["headers"] == ["Firma", "E-Mail", "Egal"]
    assert body["mapping"] == {"0": "name", "1": "email"}
    assert body["total"] == 4 and body["sample"][0] == ["Acme", "info@acme.de", "x"]


def test_probe_lauf_schreibt_nichts_und_berichtet_wie_der_echte(client, anna, ziel):
    mapping = json.dumps({"0": "name", "1": "email"})
    probe = client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping, "dry_run": "1"}).json()
    assert probe["dry_run"] is True
    assert probe["counts"] == {"created": 1, "updated": 0, "skipped": 1, "failed": 2}
    ziel.clear()  # die Liste des Probe-Ziels ist keine Datenbank - dort rollt die Transaktion zurueck
    echt = client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping}).json()
    assert echt["counts"] == probe["counts"]
    assert [r["status"] for r in echt["rows"]] == ["created", "failed", "failed", "skipped"]
    assert echt["rows"][1]["row"] == 3 and "E-Mail" in echt["rows"][1]["message"]
    assert echt["rows"][3]["duplicate"]["label"] == "Acme"


def test_dubletten_ergaenzen_oder_trotzdem_anlegen(client, anna, ziel):
    mapping = json.dumps({"0": "name", "1": "email"})
    body = client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping, "duplicates": "update"}).json()
    assert body["counts"]["updated"] == 1 and len(ziel) == 1
    body = client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping, "duplicates": "create"}).json()
    assert body["counts"]["created"] == 2


def test_falsche_zuordnung_und_unbekannter_import(client, anna, ziel):
    assert client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": json.dumps({"0": "passwort"})}).status_code == 400
    assert client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": json.dumps({"9": "name"})}).status_code == 400
    assert client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": json.dumps({"0": "name", "1": "name"})}).status_code == 400
    assert client.post("/api/imports/gibts.nicht/analyze", {"file": _datei()}).status_code == 404
    assert client.post("/api/imports/core.probe/analyze", {"file": _datei(name="a.exe")}).status_code == 400


def test_bremse(client, anna, ziel, monkeypatch):
    from core.backend.platform import imports

    monkeypatch.setattr(imports, "RUN_LIMIT", 1)
    mapping = json.dumps({"0": "name"})
    assert client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping}).status_code == 200
    assert client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping}).status_code == 429


def test_liste_zeigt_nur_was_das_konto_nutzen_darf(client, anna, ziel):
    names = [i["name"] for i in client.get("/api/imports").json()["items"]]
    assert names == ["core.probe"]


# --- Export einer Liste ---------------------------------------------------------------------------


def test_export_nur_mit_recht(client, anna):
    assert client.get("/api/export/team_members?format=csv").status_code == 403


def test_export_als_csv_und_excel(client, anna, db):
    from core.backend.platform.exports import grant_export

    grant_export("anna")
    response = client.get("/api/export/team_members", {"format": "csv", "columns": "id,username",
                                                       "labels": json.dumps(["Nr", "Konto"])})
    assert response.status_code == 200 and response["Content-Disposition"].startswith("attachment")
    lines = response.content.decode("utf-8-sig").splitlines()
    assert lines[0] == '"Nr";"Konto"' and any(line.endswith(';"anna"') for line in lines[1:])
    response = client.get("/api/export/team_members", {"format": "xlsx", "username": "eq.anna"})
    headers, rows = tabular.read_table("x.xlsx", response.content)
    assert "username" in headers and rows[0][headers.index("username")] == "anna"
    assert client.get("/api/export/team_members", {"format": "pdf"}).status_code == 400
    assert client.get("/api/export/team_members", {"format": "csv", "columns": "passwort"}).status_code == 400


def test_zu_gross_scheitert_vor_dem_einlesen(client, anna, ziel):
    from core.backend.platform.imports import MAX_BYTES

    huge = str(MAX_BYTES + 2 * 1024 * 1024)
    for step in ("analyze", "run"):
        response = client.post(f"/api/imports/core.probe/{step}", {"file": _datei()}, CONTENT_LENGTH=huge)
        assert response.status_code == 413


# --- Aus heisst aus: Export und Import folgen dem Modul -------------------------------------------


@pytest.mark.parametrize("owner, state, access", [
    ("probe", {"disabled": frozenset({"probe"})}, {}),
    ("probe.zusatz", {"disabled": frozenset({"probe.zusatz"})}, {}),
    ("probe", {}, {"probe": ("vertrieb",)}),
])
def test_export_einer_tabelle_eines_abgeschalteten_oder_fremden_moduls(client, anna, settings, monkeypatch,
                                                                       owner, state, access):
    from django.test import RequestFactory

    from core.backend.platform import list_export
    from core.backend.platform.exports import grant_export
    from core.backend.registry.access import write_access
    from core.backend.registry.state import ModuleState, write_state

    grant_export("anna")
    assert client.get("/api/export/team_members", {"format": "csv"}).status_code == 200
    monkeypatch.setitem(registry.TABLE_OWNERS, "team_members", owner)
    if state:
        write_state(settings.DATA_DIR, ModuleState(modules=("probe",), **state))
    if access:
        write_access(settings.DATA_DIR, access)
    assert client.get("/api/export/team_members", {"format": "csv"}).status_code in (403, 404)
    # Auch am Endpunkt selbst, ohne die Tuer davor.
    request = RequestFactory().get("/api/export/team_members", {"format": "csv"})
    request.user = anna
    from ninja.errors import HttpError

    with pytest.raises(HttpError) as raised:
        list_export.export_list(request, "team_members")
    assert raised.value.status_code == 404


def test_import_eines_abgeschalteten_moduls_ist_zu(client, anna, ziel, settings, monkeypatch):
    from core.backend.registry.state import ModuleState, write_state

    import dataclasses

    target = dataclasses.replace(registry.IMPORTS["core.probe"], module="probe.zusatz")
    monkeypatch.setitem(registry.IMPORTS, "core.probe", target)
    write_state(settings.DATA_DIR, ModuleState(modules=("probe",), disabled=frozenset({"probe.zusatz"})))
    assert client.post("/api/imports/core.probe/analyze", {"file": _datei()}).status_code == 404
    assert client.get("/api/imports").json()["items"] == []


# --- Probe begrenzt, Demo kleiner ------------------------------------------------------------------


def test_probe_lauf_prueft_nur_den_anfang_und_sagt_es(client, anna, ziel):
    from core.backend.platform.imports import DRY_RUN_ROWS

    text = "Firma;E-Mail\n" + "".join(f"Firma {i};f{i}@x.de\n" for i in range(DRY_RUN_ROWS + 50))
    report = client.post("/api/imports/core.probe/run", {"file": _datei(text), "dry_run": "1",
                                                          "mapping": json.dumps({"0": "name", "1": "email"})}).json()
    assert sum(report["counts"].values()) == DRY_RUN_ROWS
    assert report["limited"] is True and report["checked"] == DRY_RUN_ROWS and report["total"] == DRY_RUN_ROWS + 50


def test_demo_konten_kleinere_dateien_und_bremse(client, anna, ziel, monkeypatch):
    from core.backend.platform import demo, imports

    monkeypatch.setattr(demo, "demo_locked", lambda user: True)
    text = "Firma;E-Mail\n" + "".join(f"Firma {i};f{i}@x.de\n" for i in range(imports.DEMO_ROWS + 1))
    mapping = json.dumps({"0": "name", "1": "email"})
    assert client.post("/api/imports/core.probe/run", {"file": _datei(text), "mapping": mapping}).status_code == 400
    assert ziel == []
    for _ in range(imports.DEMO_RUN_LIMIT - 1):  # einer ist schon gezaehlt
        assert client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping}).status_code == 200
    assert client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping}).status_code == 429


def test_felder_mit_eigenem_recht_nur_mit_dem_recht(client, anna, ziel, monkeypatch):
    """Wie `/api/db`: ein Feld, das das Konto weder sehen noch setzen darf, laesst sich im Import nicht zuordnen."""
    import dataclasses

    from core.backend.database import db_api

    tables = dict(registry.TABLES)
    tables["user_settings"] = dataclasses.replace(registry.TABLES["user_settings"],
                                                  write_rights={"email": "probe.mail"})
    monkeypatch.setattr(registry, "TABLES", tables)
    monkeypatch.setattr(db_api, "TABLES", tables)
    body = client.post("/api/imports/core.probe/analyze", {"file": _datei()}).json()
    assert [f["key"] for f in body["fields"]] == ["name"]
    mapping = json.dumps({"0": "name", "1": "email"})
    antwort = client.post("/api/imports/core.probe/run", {"file": _datei(), "mapping": mapping})
    assert antwort.status_code == 400
    assert ziel == []
