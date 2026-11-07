"""
Teilen mit Gruppen (Core 1.3.8, `database/sharing.py`, `platform/shares_api.py`).

Geprueft an `BugReport`, das fuer den Test als teilbare Tabelle angemeldet wird - der Core hat selbst
keine teilbare Tabelle, und Modelle aus `modules/` darf er nicht importieren. Was an einer geteilten
Zeile haengt (`shared_with`), pruefen die Module (Skript: `test_sharing.py`).
"""

import json

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend import registry
from core.backend.database import sharing
from core.backend.database.tables import Table
from core.backend.platform.models import BugReport, Share

COLUMNS = ("id", "user_id", "created_at", "what", "state")


@pytest.fixture
def geteilt(monkeypatch):
    tables = dict(registry.TABLES)
    tables["geteilt"] = Table(BugReport, COLUMNS, sharable=True)
    monkeypatch.setattr(registry, "TABLES", tables)
    from core.backend.database import db_api

    monkeypatch.setattr(db_api, "TABLES", tables)
    sharing.watch_deletes(BugReport, "geteilt")


@pytest.fixture
def konten(db):
    User = get_user_model()
    vertrieb = Group.objects.create(name="Vertrieb")
    Group.objects.create(name="Technik")
    anna = User.objects.create_user("anna", password="geheim123")
    ben = User.objects.create_user("ben", password="geheim123")
    cleo = User.objects.create_user("cleo", password="geheim123")
    anna.groups.add(vertrieb)
    ben.groups.add(vertrieb)
    return anna, ben, cleo


def anmelden(client, name):
    assert client.login(username=name, password="geheim123")


def patch(client, path, body):
    return client.patch(path, data=json.dumps(body), content_type="application/json")


def put(client, path, body):
    return client.put(path, data=json.dumps(body), content_type="application/json")


def test_ohne_freigabe_sieht_niemand_eine_fremde_zeile(client, geteilt, konten):
    anna, _, _ = konten
    BugReport.objects.create(user=anna, what="Skript")
    anmelden(client, "ben")
    assert client.get("/api/db/geteilt").json() == []


def test_freigabe_zum_lesen_zeigt_die_zeile_nur_der_gruppe(client, geteilt, konten):
    anna, _, _ = konten
    zeile = BugReport.objects.create(user=anna, what="Skript")
    Share.objects.create(table="geteilt", row_id=zeile.pk, group="Vertrieb", level="read")

    anmelden(client, "ben")
    rows = client.get("/api/db/geteilt").json()
    assert [r["id"] for r in rows] == [str(zeile.pk)]
    assert rows[0]["share_level"] == "read"
    assert rows[0]["owner_name"] == "anna"
    # Lesen heisst nicht aendern und nicht loeschen.
    assert patch(client, f"/api/db/geteilt?id=eq.{zeile.pk}", {"what": "x"}).json() == []
    assert client.delete(f"/api/db/geteilt?id=eq.{zeile.pk}").json() == {"deleted": 0}
    zeile.refresh_from_db()
    assert zeile.what == "Skript"

    # Cleo ist nicht im Vertrieb.
    client.logout()
    anmelden(client, "cleo")
    assert client.get("/api/db/geteilt").json() == []


def test_freigabe_zum_bearbeiten_aendert_aber_loescht_nicht(client, geteilt, konten):
    anna, _, _ = konten
    zeile = BugReport.objects.create(user=anna, what="Skript")
    Share.objects.create(table="geteilt", row_id=zeile.pk, group="Vertrieb", level="write")

    anmelden(client, "ben")
    rows = patch(client, f"/api/db/geteilt?id=eq.{zeile.pk}", {"what": "Neu"}).json()
    assert rows[0]["what"] == "Neu" and rows[0]["share_level"] == "write"
    zeile.refresh_from_db()
    assert zeile.user == anna  # Bearbeiten uebertraegt nichts.
    assert client.delete(f"/api/db/geteilt?id=eq.{zeile.pk}").json() == {"deleted": 0}
    assert BugReport.objects.filter(pk=zeile.pk).exists()


def test_der_besitzer_sieht_share_level_owner_und_loescht_mit_freigaben(client, geteilt, konten):
    anna, _, _ = konten
    zeile = BugReport.objects.create(user=anna, what="Skript")
    Share.objects.create(table="geteilt", row_id=zeile.pk, group="Vertrieb", level="read")
    anmelden(client, "anna")
    assert client.get("/api/db/geteilt").json()[0]["share_level"] == "owner"
    assert client.delete(f"/api/db/geteilt?id=eq.{zeile.pk}").json() == {"deleted": 1}
    assert not Share.objects.filter(row_id=zeile.pk).exists()


def test_teilen_nur_der_besitzer_und_nur_fuer_eigene_gruppen(client, geteilt, konten):
    anna, _, _ = konten
    zeile = BugReport.objects.create(user=anna, what="Skript")
    pfad = f"/api/shares/geteilt/{zeile.pk}"

    anmelden(client, "anna")
    state = client.get(pfad).json()
    assert state["level"] == "owner" and state["groups"] == ["Vertrieb"] and state["shares"] == []
    # Technik ist nicht ihre Gruppe.
    assert put(client, pfad, {"shares": [{"group": "Technik", "level": "read"}]}).status_code == 400
    assert put(client, pfad, {"shares": [{"group": "Vertrieb", "level": "admin"}]}).status_code == 400
    state = put(client, pfad, {"shares": [{"group": "Vertrieb", "level": "write"}]}).json()
    assert state["shares"] == [{"group": "Vertrieb", "level": "write"}]

    # Ben sieht, was er darf - aber nicht, wer die Zeile noch sieht, und teilen darf er nicht.
    client.logout()
    anmelden(client, "ben")
    state = client.get(pfad).json()
    assert state == {"level": "write", "owner": "anna", "shares": [], "groups": []}
    assert put(client, pfad, {"shares": []}).status_code == 403

    # Cleo erfaehrt nicht einmal, dass es die Zeile gibt.
    client.logout()
    anmelden(client, "cleo")
    assert client.get(pfad).status_code == 404
    assert put(client, pfad, {"shares": []}).status_code == 404

    # Zurueckgenommen: Ben sieht nichts mehr.
    client.logout()
    anmelden(client, "anna")
    assert put(client, pfad, {"shares": []}).json()["shares"] == []
    client.logout()
    anmelden(client, "ben")
    assert client.get("/api/db/geteilt").json() == []


def test_nur_teilbare_tabellen(client, geteilt, konten):
    anmelden(client, "anna")
    assert client.get("/api/shares/module_settings/00000000-0000-0000-0000-000000000000").status_code == 404
    assert client.get("/api/shares/geteilt/kein-uuid").status_code == 404


def test_ein_administrator_waehlt_jede_gruppe(client, geteilt, konten):
    anna, _, _ = konten
    anna.is_staff = True
    anna.save()
    zeile = BugReport.objects.create(user=anna, what="Skript")
    anmelden(client, "anna")
    assert client.get(f"/api/shares/geteilt/{zeile.pk}").json()["groups"] == ["Technik", "Vertrieb"]


def test_teilen_braucht_eine_tabelle_mit_besitzer():
    from core.backend.platform.models import Company

    with pytest.raises(ValueError):
        Table(Company, ("id", "name"), sharable=True)


def test_verlassene_gruppe_bleibt_stehen_wird_aber_nicht_hochgestuft(client, geteilt, konten):
    anna, _, _ = konten
    zeile = BugReport.objects.create(user=anna, what="Skript")
    pfad = f"/api/shares/geteilt/{zeile.pk}"
    anmelden(client, "anna")
    assert put(client, pfad, {"shares": [{"group": "Vertrieb", "level": "read"}]}).status_code == 200
    anna.groups.clear()
    assert put(client, pfad, {"shares": [{"group": "Vertrieb", "level": "write"}]}).status_code == 400
    assert Share.objects.get(row_id=zeile.pk).level == "read"
    assert put(client, pfad, {"shares": [{"group": "Vertrieb", "level": "read"}]}).status_code == 200


def test_freigaben_folgen_der_gruppe(client, geteilt, konten):
    anna, ben, cleo = konten
    zeile = BugReport.objects.create(user=anna, what="Skript")
    Share.objects.create(table="geteilt", row_id=zeile.pk, group="Vertrieb", level="read")
    vertrieb = Group.objects.get(name="Vertrieb")
    vertrieb.name = "Verkauf"
    vertrieb.save()
    assert Share.objects.get(row_id=zeile.pk).group == "Verkauf"
    anmelden(client, "ben")
    assert [r["id"] for r in client.get("/api/db/geteilt").json()] == [str(zeile.pk)]
    # Geloescht: die Freigabe geht mit - eine neue Gruppe gleichen Namens erbt nichts.
    vertrieb.delete()
    assert not Share.objects.filter(row_id=zeile.pk).exists()
    Group.objects.create(name="Verkauf").user_set.add(cleo)
    client.logout()
    anmelden(client, "cleo")
    assert client.get("/api/db/geteilt").json() == []
