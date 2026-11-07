"""
Webseiten auf dem Weg zu 1.0: Sicherung samt Verlauf (ohne Zugangsdaten), Demo-Daten, Suche ueber alle
Module, Messpunkte des Leistungstests.
"""

import json
import uuid
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.database.companies import first_company
from core.backend.platform import demo as core_demo
from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict
from core.backend.platform.models import Connection
from core.backend.registry import LOAD_CHECKS

from . import checks, demo
from .models import Website, WebsiteCheck, WebsiteDay


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


@pytest.fixture
def chef(db):
    return get_user_model().objects.create_user("chef", is_staff=True)


@pytest.fixture
def anna(client, db):
    user = get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    return user


def sicherung(user) -> dict:
    data = {name: [row_to_dict(row, table) for row in queryset] for name, table, queryset in export_tables(user)}
    return json.loads(json.dumps(data))


@pytest.fixture
def bestand(chef):
    wp = Connection.objects.create(kind="wordpress", label="Shop", url="https://shop.example", secret="wp-anwendungspasswort",
                                   options={"username": "websuite"})
    um = Connection.objects.create(kind="umami", label="Umami", url="https://umami.example", secret="umami-api-schluessel")
    site = Website.objects.create(user=chef, name="Shop", url="https://shop.example", connection_id=str(wp.id),
                                  umami_connection_id=str(um.id), umami_website_id="w-1", status=Website.OK)
    now = timezone.now()
    for minutes, status in ((15, Website.OK), (30, Website.DOWN)):
        check = WebsiteCheck.objects.create(website=site, status=status, http_status=200 if status == Website.OK else None,
                                            response_ms=320 if status == Website.OK else None)
        WebsiteCheck.objects.filter(pk=check.pk).update(created_at=now - timedelta(minutes=minutes))
    today = now.date()
    for back in range(3):
        WebsiteDay.objects.create(website=site, day=today - timedelta(days=back), visitors=10 + back, pageviews=20 + back)
    return site


# --- Sicherung -------------------------------------------------------------------------------------


def test_rundlauf_mit_verlauf_und_ohne_zugangsdaten(chef, bestand):
    data = sicherung(chef)
    text = json.dumps(data)
    assert "wp-anwendungspasswort" not in text and "umami-api-schluessel" not in text
    assert (len(data["webseiten_sites"]), len(data["webseiten_checks"]), len(data["webseiten_days"])) == (1, 2, 3)
    vorher = sorted(WebsiteCheck.objects.values_list("pk", "created_at", "status", "http_status", "response_ms"))
    tage = sorted(WebsiteDay.objects.values_list("pk", "day", "visitors", "pageviews"))
    Website.objects.all().delete()  # mit Verlauf und Tagen

    written = restore_atomically(chef, data, lambda path: None)

    assert (written["Webseiten"], written["Webseiten: Prüfungen"], written["Webseiten: Besucher je Tag"]) == (1, 2, 3)
    site = Website.objects.get(pk=bestand.pk)
    # Die Verbindungen nur als Verweis - die Zugangsdaten bleiben, wo sie sind.
    assert (site.connection_id, site.umami_connection_id, site.umami_website_id) == (
        bestand.connection_id, bestand.umami_connection_id, "w-1")
    assert sorted(WebsiteCheck.objects.values_list("pk", "created_at", "status", "http_status", "response_ms")) == vorher
    assert sorted(WebsiteDay.objects.values_list("pk", "day", "visitors", "pageviews")) == tage
    nochmal = restore_atomically(chef, data, lambda path: None)
    assert nochmal["Webseiten: schon vorhanden"] == 1 and "Webseiten: Prüfungen" not in nochmal
    assert WebsiteCheck.objects.count() == 2 and WebsiteDay.objects.count() == 3


def test_verlauf_nur_zu_seiten_die_es_gibt(chef, bestand):
    fremd = str(uuid.uuid4())
    heute = timezone.now()
    data = {
        "webseiten_checks": [
            {"id": str(uuid.uuid4()), "website_id": fremd, "status": "ok", "created_at": heute.isoformat()},
            {"id": str(uuid.uuid4()), "website_id": str(bestand.pk), "status": "erfunden", "created_at": heute.isoformat()},
            {"id": str(uuid.uuid4()), "website_id": str(bestand.pk), "status": "ok"},  # ohne Zeit
            {"id": str(uuid.uuid4()), "website_id": str(bestand.pk), "status": "slow", "http_status": 70000,
             "response_ms": -5, "created_at": heute.isoformat()},
        ],
        "webseiten_days": [
            {"id": str(uuid.uuid4()), "website_id": str(bestand.pk), "day": heute.date().isoformat(), "visitors": 1},  # Tag doppelt
            {"id": str(uuid.uuid4()), "website_id": str(bestand.pk), "day": "kein Datum"},
            {"id": str(uuid.uuid4()), "website_id": fremd, "day": "2026-01-01"},
            {"id": str(uuid.uuid4()), "website_id": str(bestand.pk), "day": "2026-01-01", "visitors": "7", "pageviews": None},
        ],
    }
    written = restore_atomically(chef, data, lambda path: None)
    assert (written["Webseiten: Prüfungen"], written["Webseiten: Besucher je Tag"]) == (1, 1)
    neu = WebsiteCheck.objects.get(status="slow")
    assert (neu.http_status, neu.response_ms) == (None, None)
    assert WebsiteDay.objects.get(day="2026-01-01").visitors == 7


def test_ohne_adminrecht_kein_verlauf_und_ohne_recht_keine_besucher(anna, chef, bestand):
    data = sicherung(chef)
    # Ohne „Besucherzahlen sehen“ nimmt die Sicherung die Tage nicht mit - wie `/api/db`.
    assert "webseiten_days" not in sicherung(anna) and len(sicherung(anna)["webseiten_checks"]) == 2
    Website.objects.all().delete()
    rows = {name: rows for name, rows in data.items() if name in ("webseiten_checks", "webseiten_days")}
    written = restore_atomically(anna, rows, lambda path: None)
    assert written["Nur lesbar, nicht eingespielt"] == 5
    assert not WebsiteCheck.objects.exists() and not WebsiteDay.objects.exists()


# --- Suche ueber alle Module -------------------------------------------------------------------------


def treffer(client, text):
    groups = client.get("/api/search", {"q": text}).json()["groups"]
    return next((g["hits"] for g in groups if g["module"] == "webseiten"), [])


def test_suche_nach_name_und_adresse(client, anna):
    shop = Website.objects.create(name="Gartenbau Krüger", url="https://shop.gartenbau.example")
    Website.objects.create(name="Bäckerei", url="https://baeckerei.example")
    assert [h["href"] for h in treffer(client, "Krüger")] == [f"/webseiten/seite/{shop.pk}"]
    hit = treffer(client, "shop.gartenbau")[0]
    assert (hit["title"], hit["kind"], hit["detail"]) == ("Gartenbau Krüger", "webseiten.search.site", "shop.gartenbau.example")
    assert treffer(client, "nirgends") == []


def test_suche_nur_mit_freigabe_des_moduls(client, anna, settings):
    from core.backend.registry.access import write_access

    Website.objects.create(name="Gartenbau Krüger", url="https://shop.gartenbau.example")
    write_access(settings.DATA_DIR, {"webseiten": ("agentur",)})  # anna ist nicht in „agentur“
    assert client.get("/api/db/webseiten_sites").status_code in (403, 404)
    assert treffer(client, "Krüger") == []


# --- Demo-Daten und Leistungstest ----------------------------------------------------------------------


@pytest.fixture
def kontext(db, settings):
    settings.DEMO, settings.DEMO_OUTBOUND = True, False
    User = get_user_model()
    return core_demo.DemoContext(admin=User.objects.create_user("demo-chef", is_staff=True),
                                 team=User.objects.create_user("demo-team"), companies=[first_company()])


def test_demo_sechs_seiten_in_jedem_zustand(kontext):
    result = demo.create(kontext)
    assert Website.objects.count() == 6 and "summary" in result
    assert {s.status for s in Website.objects.all()} == {Website.OK, Website.SLOW, Website.DOWN, Website.ERROR}
    assert all(s.url.endswith(".example") for s in Website.objects.all())  # nie eine echte Adresse
    assert not Website.objects.exclude(connection_id="").exists()
    assert Website.objects.filter(cert_expires_at__lt=timezone.now() + timedelta(days=14)).count() == 1
    assert WebsiteCheck.objects.count() == 6 * 96 and WebsiteDay.objects.count() == 4 * 30
    # Der Verlauf liegt in der Vergangenheit, ueber 24 Stunden - nicht alles „jetzt“.
    oldest = WebsiteCheck.objects.order_by("created_at").first().created_at
    assert timezone.now() - oldest > timedelta(hours=23)
    down = Website.objects.get(status=Website.DOWN)
    assert down.checks.order_by("-created_at").first().status == Website.DOWN and down.problem_since is not None


def test_demo_ist_wiederholbar_und_die_pruefung_laesst_sie_stehen(kontext):
    demo.create(kontext)
    erst = sorted(Website.objects.values_list("name", "status", "response_ms", "updates_count"))
    assert "Demo" in checks.check_all_reachability()
    assert sorted(Website.objects.values_list("name", "status", "response_ms", "updates_count")) == erst
    core_demo.clear_module("webseiten")
    demo.create(kontext)
    assert sorted(Website.objects.values_list("name", "status", "response_ms", "updates_count")) == erst


def test_demo_masse_mit_faktor(kontext):
    kontext.scale = 3
    demo.create(kontext)
    assert Website.objects.count() == 6 + 3 * demo.BULK_PER_SCALE
    masse = Website.objects.filter(name__startswith="Kundenseite")
    assert WebsiteCheck.objects.filter(website__in=masse).count() == masse.count() * demo.BULK_CHECKS


def test_messpunkte_antworten(client, kontext):
    kontext.scale = 2
    demo.create(kontext)
    mine = [c for c in LOAD_CHECKS if c.module == "webseiten"]
    assert {c.name for c in mine} >= {"webseiten.list", "webseiten.list.search", "webseiten.checks"}
    client.force_login(kontext.admin, backend="django.contrib.auth.backends.ModelBackend")
    for check in mine:
        path = check.path(kontext) if callable(check.path) else check.path
        response = client.get(path)
        assert response.status_code == 200, (check.name, response.content)
    rows = client.get(next(c for c in mine if c.name == "webseiten.checks").path(kontext)).json()
    assert len(rows) == 96 and rows[0]["created_at"] >= rows[-1]["created_at"]
