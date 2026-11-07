"""
Mehrere Unternehmen (Core 1.3.5, Stufe 1): Zugehoerigkeit, Wahl je Sitzung, `X-Company`, der Baustein
`Table(company_scoped=True)` auf `/api/db` (lesen, aendern, loeschen, anlegen), Sicherung,
Zusatzfelder, Rueckverweise, eigene Tabellen je Unternehmen und gemeinsam, MCP, Migration und die
Pruefung von Kurzzeichen, Farbe, Portal-Adresse und Absender.

Als Tabelle eines Moduls dient `CustomRecord` unter einem eigenen Namen (`probe`) - der Core kennt
kein Modul, und `CustomRecord` erbt `CompanyOwned` wie kuenftig jede Fachtabelle.
"""

import importlib
import json

import pytest
from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend import registry
from core.backend.database import companies, custom_tables
from core.backend.database.errors import DataRuleError
from core.backend.database.tables import Table
from core.backend.platform import backup as backup_io
from core.backend.platform.models import (BugReport, Company, CompanyMember, CustomField, CustomFieldValue,
                                          CustomRecord, CustomTable, PortalAccount)

PASSWORD = "Richtig-2026-x"


def call(client, method, path, body=None, **headers):
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json", **headers)


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


def konto(name, *, staff=False, groups=()):
    user = get_user_model().objects.create_user(name, password=PASSWORD, is_staff=staff)
    for group in groups:
        user.groups.add(Group.objects.get_or_create(name=group)[0])
    return user


@pytest.fixture
def firmen(db):
    """Zwei Unternehmen: das erste (aus der Migration) nur noch fuer Mitglieder, dazu OpenMoto."""
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    return erste, zweite


@pytest.fixture
def leute(firmen):
    erste, zweite = firmen
    anna = konto("anna")            # nur das erste
    bert = konto("bert")            # beide
    cora = konto("cora", groups=["om-team"])  # nur das zweite, ueber eine Gruppe
    chefin = konto("chefin", staff=True)       # Admin: alle
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=bert, company=erste)
    CompanyMember.objects.create(user=bert, company=zweite)
    zweite.groups = ["om-team"]
    zweite.save()
    return {"anna": anna, "bert": bert, "cora": cora, "chefin": chefin}


@pytest.fixture
def probe(firmen, monkeypatch):
    """Eine Tabelle je Unternehmen, wie ein Modul sie anmeldet - mit einer Zeile je Unternehmen."""
    erste, zweite = firmen
    definition = CustomTable.objects.create(name="t_probe", label_de="Probe", plural_de="Proben",
                                            read_groups=["*"], write_groups=["*"], per_company=True)
    table = Table(CustomRecord, ("id", "number", "display_id", "title", "user_id", "created_at"),
                  readonly=("id", "number", "display_id", "user_id", "created_at"),
                  fixed={"table_id": definition.id}, scope="shared", search=("title",), company_scoped=True)
    monkeypatch.setitem(registry.TABLES, "probe", table)
    a = CustomRecord.objects.create(table=definition, title="bei A", company=erste)
    b = CustomRecord.objects.create(table=definition, title="bei B", company=zweite)
    return {"definition": definition, "a": a, "b": b}


def titles(response):
    assert response.status_code == 200, response.content
    return sorted(row["title"] for row in response.json())


# --- Baustein --------------------------------------------------------------------------------------


def test_table_braucht_das_feld_company():
    with pytest.raises(ValueError):
        Table(BugReport, ("id", "what"), company_scoped=True)
    table = Table(CustomRecord, ("id", "title"), company_scoped=True)
    assert table.columns[-2:] == ("company_id", "company_name")
    assert "company_id" in table.writable() and "company_name" not in table.writable()


def test_lesen_nur_eigene_unternehmen(client, leute, probe):
    login(client, leute["anna"])
    assert titles(client.get("/api/db/probe")) == ["bei A"]
    login(client, leute["cora"])
    assert titles(client.get("/api/db/probe")) == ["bei B"]
    # Mitglied in beiden, ohne Wahl: alle eigenen - mit Spalte und Name des Unternehmens.
    login(client, leute["bert"])
    rows = client.get("/api/db/probe?order=title.asc").json()
    assert [(r["title"], r["company_name"]) for r in rows] == [("bei A", probe["a"].company.name),
                                                                ("bei B", "OpenMoto")]
    assert rows[1]["company_id"] == str(probe["b"].company_id)
    # Filtern nach Unternehmen.
    assert titles(client.get(f"/api/db/probe?company_id=eq.{probe['b'].company_id}")) == ["bei B"]


def test_admin_sieht_alle(client, leute, probe):
    login(client, leute["chefin"])
    assert titles(client.get("/api/db/probe")) == ["bei A", "bei B"]


def test_aendern_und_loeschen_fremder_zeilen_trifft_nichts(client, leute, probe):
    login(client, leute["anna"])
    fremd = probe["b"]
    response = call(client, "patch", f"/api/db/probe?id=eq.{fremd.pk}", {"title": "gekapert"})
    assert response.status_code == 200 and response.json() == []
    assert CustomRecord.objects.get(pk=fremd.pk).title == "bei B"
    response = call(client, "delete", f"/api/db/probe?id=eq.{fremd.pk}")
    assert response.json() == {"deleted": 0}
    assert CustomRecord.objects.filter(pk=fremd.pk).exists()
    # Verschieben in ein fremdes Unternehmen: 404.
    eigen = probe["a"]
    response = call(client, "patch", f"/api/db/probe?id=eq.{eigen.pk}", {"company_id": str(fremd.company_id)})
    assert response.status_code == 404
    assert CustomRecord.objects.get(pk=eigen.pk).company_id == eigen.company_id


def test_anlegen_im_gewaehlten_unternehmen(client, leute, probe):
    erste, zweite = probe["a"].company, probe["b"].company
    login(client, leute["anna"])
    row = call(client, "post", "/api/db/probe", {"title": "neu"}).json()[0]
    assert row["company_id"] == str(erste.pk)
    # Ein fremdes Unternehmen gibt es nicht - und eine Kennung, die keine ist, auch nicht.
    assert call(client, "post", "/api/db/probe", {"title": "x", "company_id": str(zweite.pk)}).status_code == 404
    assert call(client, "post", "/api/db/probe", {"title": "x", "company_id": "nichts"}).status_code == 404

    login(client, leute["bert"])
    # Unter „Alle“ das genannte …
    row = call(client, "post", "/api/db/probe", {"title": "om", "company_id": str(zweite.pk)}).json()[0]
    assert row["company_id"] == str(zweite.pk)
    # … sonst das Haupt-Unternehmen: das zuletzt einzeln gewaehlte.
    assert call(client, "put", "/api/companies/active", {"company": str(zweite.pk)}).status_code == 200
    assert call(client, "put", "/api/companies/active", {"company": "all"}).json()["home"] == str(zweite.pk)
    row = call(client, "post", "/api/db/probe", {"title": "ohne"}).json()[0]
    assert row["company_id"] == str(zweite.pk)


def test_wahl_der_sitzung(client, leute, probe):
    erste, zweite = probe["a"].company, probe["b"].company
    login(client, leute["bert"])
    overview = client.get("/api/companies").json()
    assert [c["short"] for c in overview["companies"]] == [erste.short, "OM"] and overview["active"] == "all"
    assert "members" not in overview["companies"][0]  # Mitglieder nur in /admin

    assert call(client, "put", "/api/companies/active", {"company": str(zweite.pk)}).json()["active"] == str(zweite.pk)
    assert titles(client.get("/api/db/probe")) == ["bei B"]
    assert client.get("/api/companies").json()["active"] == str(zweite.pk)
    assert call(client, "put", "/api/companies/active", {"company": "all"}).status_code == 200
    assert titles(client.get("/api/db/probe")) == ["bei A", "bei B"]

    # Fremd oder Unsinn: 404. „Alle“ erst ab zwei.
    login(client, leute["anna"])
    assert call(client, "put", "/api/companies/active", {"company": str(zweite.pk)}).status_code == 404
    assert call(client, "put", "/api/companies/active", {"company": None}).status_code == 404
    assert call(client, "put", "/api/companies/active", {"company": "all"}).status_code == 400
    assert client.get("/api/companies").json()["active"] == str(erste.pk)


def test_x_company_nur_eigene(client, leute, probe):
    erste, zweite = probe["a"].company, probe["b"].company
    login(client, leute["anna"])
    assert client.get("/api/db/probe", HTTP_X_COMPANY=str(zweite.pk)).status_code == 403
    assert client.get("/api/db/probe", HTTP_X_COMPANY="kaputt").status_code == 403
    assert titles(client.get("/api/db/probe", HTTP_X_COMPANY=str(erste.pk))) == ["bei A"]
    login(client, leute["bert"])
    assert titles(client.get("/api/db/probe", HTTP_X_COMPANY=str(zweite.pk))) == ["bei B"]


def schluessel(user):
    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import ApiKey

    secret = new_secret()
    ApiKey.objects.create(user=user, name="k", key_hash=digest(secret), prefix=secret[:8], scope=ApiKey.WRITE)
    return secret


def test_x_company_mit_schluessel_und_mcp(client, leute, probe, monkeypatch):
    # Schluessel ruhen ohne das Recht „Daten exportieren“ - hier hat anna es.
    monkeypatch.setattr("core.backend.platform.exports.can_export", lambda user: True)
    erste, zweite = probe["a"].company, probe["b"].company
    client.logout()
    secret = schluessel(leute["anna"])
    auth = {"HTTP_AUTHORIZATION": f"Bearer {secret}"}
    assert titles(client.get("/api/db/probe", **auth)) == ["bei A"]
    assert client.get("/api/db/probe", HTTP_X_COMPANY=str(zweite.pk), **auth).status_code == 403
    assert titles(client.get("/api/db/probe", HTTP_X_COMPANY=str(erste.pk), **auth)) == ["bei A"]
    # Liste der eigenen Unternehmen ja, waehlen und verwalten nein.
    assert [c["id"] for c in client.get("/api/companies", **auth).json()["companies"]] == [str(erste.pk)]
    assert call(client, "put", "/api/companies/active", {"company": str(erste.pk)}, **auth).status_code in (401, 403)
    assert client.get("/api/companies/admin", **auth).status_code in (401, 403)

    message = {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}
    response = client.post("/mcp", data=json.dumps(message), content_type="application/json",
                           HTTP_X_COMPANY=str(zweite.pk), **auth)
    assert response.status_code == 403
    response = client.post("/mcp", data=json.dumps(message), content_type="application/json",
                           HTTP_X_COMPANY=str(erste.pk), **auth)
    assert response.status_code == 200, response.content


# --- Eigene Tabellen ----------------------------------------------------------------------------


def eigene_tabelle(client, *, per_company):
    response = call(client, "post", "/api/custom-tables", {
        "name": "t_kunden", "label_de": "Kunde", "plural_de": "Kunden", "per_company": per_company})
    assert response.status_code == 200, response.content
    assert response.json()["per_company"] is per_company
    response = call(client, "post", "/api/custom-fields", {"table": "t_kunden", "name": "x_name", "kind": "text",
                                                           "label_de": "Name"})
    assert response.status_code == 200, response.content
    return response


def test_eigene_tabelle_je_unternehmen_und_gemeinsam(client, leute, firmen):
    erste, zweite = firmen
    login(client, leute["chefin"])
    eigene_tabelle(client, per_company=True)
    definition = CustomTable.objects.get(name="t_kunden")
    with companies.selecting(str(erste.pk)):
        a = CustomRecord.objects.create(table=definition, user=leute["chefin"], company=erste)
    b = CustomRecord.objects.create(table=definition, user=leute["chefin"], company=zweite)
    rows = client.get("/api/db/t_kunden").json()
    assert {r["company_name"] for r in rows} == {erste.name, "OpenMoto"}

    login(client, leute["anna"])
    assert [r["id"] for r in client.get("/api/db/t_kunden").json()] == [str(a.pk)]
    neu = call(client, "post", "/api/db/t_kunden", {"x_name": "Neu"}).json()[0]
    assert neu["company_id"] == str(erste.pk)
    # Zusatzfeld-Werte an einer fremden Zeile: es gibt die Zeile nicht.
    assert call(client, "patch", f"/api/db/t_kunden?id=eq.{b.pk}", {"x_name": "x"}).json() == []
    assert not CustomFieldValue.objects.filter(row_id=b.pk).exists()

    # Gemeinsam: der Schalter aus - jeder sieht alle Datensaetze, ohne Spalte Unternehmen.
    login(client, leute["chefin"])
    assert call(client, "patch", f"/api/custom-tables/{definition.pk}", {"per_company": False}).status_code == 200
    login(client, leute["anna"])
    rows = client.get("/api/db/t_kunden").json()
    assert len(rows) == 3 and "company_id" not in rows[0]
    # Angelegt wird trotzdem mit Unternehmen - schaltet ein Admin auf „je Unternehmen“, passt es.
    neu = call(client, "post", "/api/db/t_kunden", {"x_name": "Gemeinsam"}).json()[0]
    assert CustomRecord.objects.get(pk=neu["id"]).company_id == erste.pk


def test_rueckverweise_und_mcp_je_unternehmen(client, leute, firmen):
    erste, zweite = firmen
    login(client, leute["chefin"])
    eigene_tabelle(client, per_company=True)
    definition = CustomTable.objects.get(name="t_kunden")
    b = CustomRecord.objects.create(table=definition, user=leute["chefin"], company=zweite)
    # Rueckverweis aus einer gemeinsamen Tabelle auf die Zeile des zweiten Unternehmens.
    call(client, "post", "/api/custom-tables", {"name": "t_notizen", "label_de": "Notiz", "plural_de": "Notizen"})
    call(client, "post", "/api/custom-fields", {"table": "t_notizen", "name": "x_kunde", "kind": "reference",
                                                "label_de": "Kunde", "options": {"target": "t_kunden"}})
    notiz = call(client, "post", "/api/db/t_notizen", {"x_kunde": str(b.pk)}).json()[0]
    assert notiz["x_kunde"] == str(b.pk)
    assert client.get(f"/api/custom-fields/backlinks?table=t_kunden&id={b.pk}").status_code == 200

    login(client, leute["anna"])
    # Die Zeile gibt es fuer anna nicht: keine Rueckverweise, kein Verweis darauf.
    assert client.get(f"/api/custom-fields/backlinks?table=t_kunden&id={b.pk}").status_code == 404
    assert call(client, "post", "/api/db/t_notizen", {"x_kunde": str(b.pk)}).status_code == 400

    from core.backend.database.custom_fields_mcp import get_values
    from core.backend.registry import McpToolError

    with companies.selecting(None), pytest.raises(McpToolError):
        get_values(leute["anna"], {"table": "t_kunden", "id": str(b.pk)})
    assert custom_tables.mcp_list(leute["anna"], {"table": "t_kunden"})["rows"] == []
    with pytest.raises(McpToolError):
        custom_tables.mcp_create(leute["anna"], {"table": "t_kunden", "values": {}, "company_id": str(zweite.pk)})
    made = custom_tables.mcp_create(leute["anna"], {"table": "t_kunden", "values": {"x_name": "M"}})
    assert made["company_id"] == str(erste.pk)


# --- Sicherung ----------------------------------------------------------------------------------


def test_sicherung_nur_eigene_unternehmen(client, leute, probe, monkeypatch):
    erste, zweite = probe["a"].company, probe["b"].company
    anna = leute["anna"]

    class Beitrag:
        module = "core"
        order = 500

        def tables(self):
            return ("probe",)

        def files(self, user):
            return iter(())

        def clear(self, user):
            pass

        def restore(self, user, data, open_file, written_paths):
            for row in data.get("probe") or []:
                CustomRecord.objects.create(table=probe["definition"], title=row["title"],
                                            company_id=row["company_id"])
            return {"probe": len(data.get("probe") or [])}

    monkeypatch.setattr(registry, "BACKUPS", [*registry.BACKUPS, Beitrag()])
    exported = {name: [backup_io.row_to_dict(row, table) for row in queryset]
                for name, table, queryset in backup_io.export_tables(anna)}
    assert [row["title"] for row in exported["probe"]] == ["bei A"]
    assert exported["probe"][0]["company_name"] == erste.name
    # Kein Datensatz des zweiten Unternehmens in den eigenen Tabellen.
    assert all(r["company_id"] == str(erste.pk) for r in exported.get("custom_records", []))

    # Einspielen: ein fremdes Unternehmen in der Datei wird das, in dem anna anlegt.
    with companies.selecting(None):
        backup_io.restore_atomically(anna, {"probe": [{"title": "importiert", "company_id": str(zweite.pk)},
                                                      {"title": "ohne"}]}, lambda path: None)
    assert set(CustomRecord.objects.filter(title__in=["importiert", "ohne"]).values_list("company_id", flat=True)) \
        == {erste.pk}

    # Ein Admin behaelt das Unternehmen der Datei - ausser es gibt es hier nicht.
    with companies.selecting(None):
        backup_io.restore_atomically(leute["chefin"], {"probe": [
            {"title": "admin-b", "company_id": str(zweite.pk)},
            {"title": "admin-weg", "company_id": "00000000-0000-0000-0000-000000000000"}]}, lambda path: None)
    assert CustomRecord.objects.get(title="admin-b").company_id == zweite.pk
    assert CustomRecord.objects.get(title="admin-weg").company_id == erste.pk


# --- Verwalten ----------------------------------------------------------------------------------


def test_verwalten_nur_admins(client, leute, firmen):
    erste, zweite = firmen
    login(client, leute["bert"])
    assert client.get("/api/companies/admin").status_code == 403
    assert call(client, "post", "/api/companies/admin", {"name": "X", "short": "XX"}).status_code == 403
    assert call(client, "patch", f"/api/companies/admin/{zweite.pk}", {"name": "Y"}).status_code == 403
    assert client.delete(f"/api/companies/admin/{zweite.pk}").status_code == 403

    login(client, leute["chefin"])
    listed = client.get("/api/companies/admin").json()["companies"]
    assert [c["short"] for c in listed] == [erste.short, "OM"]
    assert str(leute["bert"].pk) in listed[1]["members"] and listed[1]["groups"] == ["om-team"]
    neu = call(client, "post", "/api/companies/admin", {
        "name": "BIT-TAG", "short": "bt", "color": "series-5", "portal_host": "Portal.BIT-TAG.de",
        "mail_from": "BIT-TAG <info@bit-tag.de>", "members": [leute["anna"].pk], "groups": []})
    assert neu.status_code == 200, neu.content
    neu = neu.json()
    assert (neu["short"], neu["portal_host"], neu["members"]) == ("BT", "portal.bit-tag.de", [str(leute["anna"].pk)])
    companies.forget(leute["anna"])
    assert str(neu["id"]) in companies.member_ids(get_user_model().objects.get(pk=leute["anna"].pk))
    # Doppeltes Kurzzeichen, doppelte Portal-Adresse.
    assert call(client, "post", "/api/companies/admin", {"name": "Z", "short": "OM"}).status_code == 400
    assert call(client, "post", "/api/companies/admin", {"name": "Z", "short": "ZZ",
                                                        "portal_host": "portal.bit-tag.de"}).status_code == 400
    # Portal-Konten lassen sich nicht zuordnen.
    kunde = konto("kunde")
    PortalAccount.objects.create(user=kunde, module="kundenportal", subject="x")
    assert call(client, "patch", f"/api/companies/admin/{neu['id']}", {"members": [kunde.pk]}).status_code == 400
    assert call(client, "patch", f"/api/companies/admin/{neu['id']}", {"members": [999999]}).status_code == 400

    # Loeschen: ohne Daten ja, mit Daten nein, das letzte nie.
    assert client.delete(f"/api/companies/admin/{neu['id']}").json() == {"deleted": True}
    definition = CustomTable.objects.create(name="t_x", label_de="X", plural_de="X")
    CustomRecord.objects.create(table=definition, company=zweite)
    assert client.delete(f"/api/companies/admin/{zweite.pk}").status_code == 400
    CustomRecord.objects.all().delete()
    assert client.delete(f"/api/companies/admin/{zweite.pk}").status_code == 200
    assert client.delete(f"/api/companies/admin/{erste.pk}").status_code == 400


def test_portal_adresse_absender_und_mitglieder_nur_frisch_angemeldet(client, leute, firmen):
    """Wer zum Unternehmen gehoert, seine Portal-Adresse und sein Absender - nur mit frischer Anmeldung."""
    from core.backend.accounts.reauth import SESSION_KEY

    erste, zweite = firmen
    login(client, leute["chefin"])
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    url = f"/api/companies/admin/{zweite.pk}"
    for change in ({"portal_host": "portal.om.example"}, {"mail_from": "x@om.example"},
                   {"groups": ["*"]}, {"members": [leute["anna"].pk]}):
        response = call(client, "patch", url, change)
        assert response.status_code == 403 and response.json().get("code") == "reauth_required", change
    zweite.refresh_from_db()
    assert (zweite.portal_host, zweite.mail_from, zweite.groups) == ("", "", ["om-team"])
    assert not CompanyMember.objects.filter(company=zweite, user=leute["anna"]).exists()
    # Name und Farbe gehen ohne - auch wenn die Oberflaeche die unveraenderten Felder mitschickt.
    same = {"name": "OpenMoto 2", "color": "series-2", "portal_host": "", "mail_from": "", "groups": ["om-team"],
            "members": [leute["bert"].pk]}
    assert call(client, "patch", url, same).status_code == 200
    assert call(client, "post", "/api/companies/admin", {"name": "N", "short": "NN",
                                                        "portal_host": "portal.n.example"}).status_code == 403
    assert call(client, "post", "/api/companies/admin", {"name": "N", "short": "NN"}).status_code == 200


def test_portal_link_nur_auf_eine_angenommene_adresse(db, settings):
    """Steht die Portal-Adresse nicht in `ALLOWED_HOSTS`, bauen Links in Mails auf `public_url`."""
    from core.backend.platform.portal_brand import portal_base

    settings.MODULSTACK_PUBLIC_URL = "https://websuite.example"
    settings.ALLOWED_HOSTS = ["websuite.example"]
    firma = Company(name="X", short="XX", portal_host="portal.x.example")
    assert portal_base(firma) == "https://websuite.example"
    settings.ALLOWED_HOSTS = ["websuite.example", "portal.x.example"]
    assert portal_base(firma) == "https://portal.x.example"


@pytest.mark.parametrize("short,ok", [("BT", True), ("om", True), ("ABC123", True), ("A", False), ("ABCDEFG", False),
                                      ("A-B", False), ("ÄB", False), ("", False), (None, False), (12, False)])
def test_kurzzeichen(short, ok):
    if ok:
        assert companies.clean_short(short) == short.upper()
    else:
        with pytest.raises(DataRuleError):
            companies.clean_short(short)


@pytest.mark.parametrize("host,ok", [
    ("portal.openmoto.de", True), ("Portal.Example.COM.", True), ("a-b.example.de", True),
    ("localhost", False), ("https://portal.de", False), ("portal.de:443", False), ("portal.de/x", False),
    ("-a.de", False), ("a-.de", False), ("a..de", False), ("1.2.3.4", False), ("a b.de", False),
    ("ä.de", False), ("a" * 64 + ".de", False), (7, False),
])
def test_portal_adresse(host, ok):
    if ok:
        assert companies.clean_host(host) == host.lower().rstrip(".")
    else:
        with pytest.raises(DataRuleError):
            companies.clean_host(host)
    assert companies.clean_host("") == ""


@pytest.mark.parametrize("value,ok", [
    ("info@openmoto.de", True), ("OpenMoto <info@openmoto.de>", True), ("kein-mail", False),
    ("a@b.de\nBcc: x@y.de", False), ("<x@y.de>, z@w.de", False), (5, False),
])
def test_absender(value, ok):
    if ok:
        assert "@" in companies.clean_mail(value)
    else:
        with pytest.raises(DataRuleError):
            companies.clean_mail(value)


@pytest.mark.parametrize("value,ok", [("series-1", True), ("series-8", True), ("#1a2B3c", True), ("series-9", False),
                                      ("red", False), ("#fff", False), ("url(x)", False), ("var(--x)", False)])
def test_farbe(value, ok):
    if ok:
        assert companies.clean_color(value)
    else:
        with pytest.raises(DataRuleError):
            companies.clean_color(value)


# --- Migration ----------------------------------------------------------------------------------


def test_migration_legt_ein_unternehmen_an_und_alle_konten_gehoeren_dazu(db, settings):
    # Die Testdatenbank ist migriert: es gibt genau eines, fuer alle Konten des Teams.
    assert Company.objects.count() == 1
    erste = Company.objects.get()
    assert erste.groups == ["*"] and erste.short
    team = konto("neu")
    assert companies.member_ids(team) == [str(erste.pk)]

    # Die Migration selbst, noch einmal von vorn: bestehende Konten werden Mitglied, Kunden nicht -
    # ein Kunde gehoert nur dem Unternehmen seines Zugangs (Stufe 4).
    kunde = konto("kunde")
    zugang = PortalAccount.objects.create(user=kunde, module="kundenportal", subject="x")
    assert companies.member_ids(kunde) == [str(erste.pk)]
    zugang.delete()
    kunde.delete()
    Company.objects.all().delete()
    migration = importlib.import_module("core.backend.platform.migrations.0020_companies")
    migration.first_company(django_apps, None)
    neu = Company.objects.get()
    assert neu.name == companies.product_company()[0]
    assert set(CompanyMember.objects.values_list("user__username", flat=True)) == {"neu"}
    # Ein Unternehmen: kein „Alle“, alles wie vorher.
    companies.forget(team)
    assert companies.visible_ids(team) == [str(neu.pk)]


def test_kurzzeichen_aus_dem_namen():
    assert companies.short_of("WebSuite") == "WS"
    assert companies.short_of("OpenMoto") == "OM"
    assert companies.short_of("bit-tag") == "BIT"
    assert companies.short_of("x") == "CO"


def test_team_eines_unternehmens_ohne_portal_konten(leute, firmen):
    erste, zweite = firmen
    kunde = konto("kunde")
    PortalAccount.objects.create(user=kunde, module="kundenportal", subject="x", company=erste)
    CompanyMember.objects.create(user=kunde, company=erste)  # selbst als Mitglied eingetragen: kein Team
    namen = lambda ids: set(companies.team_members(ids).values_list("username", flat=True))  # noqa: E731
    assert namen([erste.pk]) == {"anna", "bert", "chefin"}
    assert namen([zweite.pk]) == {"bert", "cora", "chefin"}
    assert namen([]) == {"chefin"}
    assert companies.is_team_member(leute["cora"].pk, [zweite.pk])
    assert not companies.is_team_member(leute["cora"].pk, [erste.pk])
    assert set(companies.team_members_for(leute["anna"]).values_list("username", flat=True)) == {"anna", "bert", "chefin"}
    erste.groups = ["*"]
    erste.save()
    assert "kunde" not in namen([erste.pk]) and "cora" in namen([erste.pk])
