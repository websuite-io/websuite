"""
Der Sicherheitsvertrag des Core - Regeln, die fuer jeden Endpunkt gelten, auch fuer kuenftige.

Kein Test einer Funktion, sondern der Grenzen (`docs/konzept/sicherheit.md`):

- **Offen ist nur, was hier steht.** Jeder Endpunkt unter `/api` wird ohne Anmeldung aufgerufen;
  wer nicht mit 401/403 antwortet, muss in `ANONYMOUS` stehen - mit Grund. Ein neuer offener
  Endpunkt laesst den Test scheitern, bis jemand ihn bewusst eintraegt.
- **Fuer ein normales Konto offen ist nur, was hier steht.** Dasselbe angemeldet als Konto ohne
  Adminrecht und ohne Rechte: wer nicht mit 401/403 antwortet, steht in `TEAM` - mit Grund
  (`docs/roadmap/v1-3/rechte.md`). Ein neuer Endpunkt ohne Rechtepruefung faellt so auf.
- **Heikles nur frisch angemeldet.** Die Endpunkte in `FRESH` antworten einer alten Sitzung mit
  `reauth_required`. Die Module pruefen ihre eigenen in ihren Tests.
- **Schluessel nicht an Konto und Server.** `SESSION_ONLY` enthaelt die Pfade, die ein erbeuteter
  Schluessel nie erreichen darf.
- **Dateien nur mit Recht.** Jede Quelldatei, die Dateien ausliefert (`Content-Disposition`,
  `FileResponse`, `as_attachment`), prueft das Recht „Daten exportieren“ (`require_export`)
  oder steht in `DOWNLOADS` - mit Grund, warum es eine Einzeldatei bei der Arbeit ist.

Hier stehen nur die Endpunkte des Core. Die der Module traegt das Produkt ein
(`products/<produkt>/security_contract.py`, `_product_contract`) - geprueft wird beides zusammen.
"""

import json
import re
import socket

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform.access import session_only_paths

#: (Methode, Route) -> warum ohne Anmeldung. Route wie in `router.path_operations`.
ANONYMOUS = {
    ("GET", "/api/health"): "Lebt der Server? - fuer Banner und Installer, ohne Daten",
    ("GET", "/api/auth/config"): "Anmeldeseite: Knopf fuer den Anmeldedienst, CSRF-Keks",
    ("POST", "/api/auth/login"): "Anmelden - mit CSRF (Login-CSRF) und Bremse",
    ("POST", "/api/auth/link"): "Anmeldelink eines Portal-Kontos einloesen - CSRF, Bremse, Geheimnis 256 Bit, nur Portal-Konten",
    ("POST", "/api/auth/portal/start"): "Portal-Anmeldung Schritt 1 - E-Mail; gleiche Antwort für unbekannt und ohne Passwort, CSRF, Bremse je Browser und Adresse",
    ("POST", "/api/auth/portal/password"): "Portal-Anmeldung mit Passwort - wie /login: CSRF, Bremse, host_allows",
    ("POST", "/api/auth/portal/code"): "Portal-Anmeldung mit Code per Mail - CSRF, Bremse, nur Hash, einmal, 5 Versuche, 30 Minuten",
    ("POST", "/api/auth/2fa/verify"): "Zweiter Schritt der Anmeldung (Core 1.3.8) - nur mit offener Anmeldung der Sitzung (erster Faktor bestanden, 5 Minuten, 5 Versuche), CSRF, Bremse je Konto und Adresse und je Konto",
    ("POST", "/api/auth/password-reset"): "Passwort vergessen - immer dieselbe Antwort, Sperrzeit",
    ("POST", "/api/auth/password-reset/confirm"): "Neues Passwort mit einmaligem Token",
    ("GET", "/api/auth/oidc/login"): "Weg zum Anmeldedienst",
    ("GET", "/api/auth/oidc/callback"): "Rueckweg vom Anmeldedienst - state, nonce, PKCE",
    ("GET", "/api/brand"): "Name und Logo fuer die Anmeldeseite",
    ("GET", "/api/brand/file/{slot}"): "Logo-Dateien fuer die Anmeldeseite (nur Bilder)",
    ("GET", "/api/brand/company/{company_id}"): "Logo eines Unternehmens fuer die Anmeldeseite seines Portals (Stufe 4) - nur PNG/JPEG/WebP, nosniff, sandbox",
    ("GET", "/api/i18n/overrides"): "Eigene Begriffe der Oberflaeche - die Anmeldeseite zeigt Texte vor dem Login; nur Woerter, keine Daten",
}

#: (Methode, Route) -> warum ein Konto ohne Adminrecht und ohne Rechte eine Antwort ausser 401/403
#: bekommt. „Eingabe zuerst“: Ninja prueft den Rumpf vor der View (422/400) - die View prueft das
#: Recht danach selbst. „Leere Kennung“: der Test ruft mit einer unbekannten id auf (404/409).
TEAM = {
    ("POST", "/api/account/import"): "Eingabe zuerst; eigene Sicherung, `restorable` begrenzt",
    ("PUT", "/api/core-media"): "Eingabe zuerst (Ort); module_usable und write des Moduls, Grenze vor dem Lesen (Core 1.3.11)",
    ("GET", "/api/core-media/{media_id}"): "Leere Kennung (404); module_usable und read des Moduls, sonst dasselbe 404 (Core 1.3.11)",
    ("GET", "/api/apps"): "Kacheln der Apps, gefiltert nach Gruppen",
    ("POST", "/api/apps/links"): "eigener Link; fuer alle (`shared`) nur require_admin; Abruf nur ins Internet",
    ("POST", "/api/apps/links/check"): "Pruefung eines Links fuer den Dialog - Abruf nur ins Internet (public_only)",
    ("PUT", "/api/apps/links/{link_id}"): "nur eigene Links; die fuer alle nur ein Administrator (may_change)",
    ("DELETE", "/api/apps/links/{link_id}"): "nur eigene Links; die fuer alle nur ein Administrator (may_change)",
    ("GET", "/api/apps/links/{link_id}/favicon"): "Favicon eines sichtbaren Links, als Bild mit sandbox",
    ("GET", "/api/auth/me"): "das eigene Konto",
    ("GET", "/api/onboarding"): "eigener Fortschritt im Onboarding - nur Zeilen des angemeldeten Kontos",
    ("PUT", "/api/onboarding/steps/{step}"): "eigenen Schritt abhaken oder ueberspringen - gibt kein Recht, nur Anzeige",
    ("DELETE", "/api/onboarding"): "eigenen Fortschritt neu starten - nur Zeilen des angemeldeten Kontos",
    ("POST", "/api/auth/password"): "eigenes Passwort - Eingabe zuerst",
    ("GET", "/api/auth/2fa"): "eigener zweiter Faktor - nur der Stand des angemeldeten Kontos",
    ("POST", "/api/auth/2fa/setup"): "eigener zweiter Faktor einrichten - frisch angemeldet, nie mit Schluessel",
    ("POST", "/api/auth/2fa/confirm"): "eigene Einrichtung bestaetigen - Code noetig, Bremse",
    ("POST", "/api/auth/2fa/recovery"): "eigene Wiederherstellungscodes - frisch angemeldet und mit Code",
    ("POST", "/api/auth/2fa/revoke-access"): "eigene Schluessel und OAuth-Tokens widerrufen - frisch angemeldet, nur Sitzung",
    ("DELETE", "/api/auth/2fa"): "eigenen zweiten Faktor abschalten - frisch angemeldet, mit Code, nie gegen die Pflicht",
    ("GET", "/api/auth/avatar"): "eigenes Profilbild - nur das des angemeldeten Kontos",
    ("POST", "/api/auth/avatar"): "eigenes Profilbild - nur PNG, JPEG, WebP, am Inhalt geprüft",
    ("DELETE", "/api/auth/avatar"): "eigenes Profilbild entfernen",
    ("POST", "/api/brand/{slot}"): "Eingabe zuerst, dann require_admin",
    ("POST", "/api/companies/admin/{company_id}/logo"): "Eingabe zuerst, dann require_admin (Logo fuers Portal, Stufe 4)",
    ("POST", "/api/bugreports"): "eigene Fehlermeldung",
    ("GET", "/api/bugreports/mine"): "eigene Fehlermeldungen",
    ("GET", "/api/bugreports/{report_id}/screenshot"): "Leere Kennung; nur eigene oder Admin",
    ("GET", "/api/connections"): "nur Name und Art fuer Auswahlfelder, ohne Adresse und Optionen",
    ("GET", "/api/custom-fields"): "Zusatzfelder nur der Tabellen, die das Konto lesen darf (`custom_fields.readable`); aendern nur require_admin",
    ("GET", "/api/custom-fields/backlinks"): "Rueckverweise nur auf eine Zeile, die das Konto sieht, und nur aus Tabellen und Zeilen, die es lesen darf (`readable`, `base_queryset`)",
    ("GET", "/api/companies"): "nur die eigenen Unternehmen (`companies.member_ids`) und die eigene Wahl; verwalten unter /admin nur require_admin",
    ("GET", "/api/companies/active"): "die eigene Wahl der Sitzung - nur eigene Unternehmen",
    ("PUT", "/api/companies/active"): "Eingabe zuerst; waehlt nur eines der eigenen Unternehmen (sonst 404), „Alle“ erst ab zwei",
    ("GET", "/api/custom-tables"): "nur eigene Tabellen, die das Konto lesen darf (`custom_tables.level`); Gruppen nur Admins; aendern nur require_admin",
    ("GET", "/api/views"): "eigene Ansichten und die fuer alle - nur Adressen einer Liste, keine Daten",
    ("POST", "/api/views"): "eigene Ansicht; fuer alle (`shared`) nur require_admin",
    ("GET", "/api/notifications"): "eigene Meldungen (user=Konto), nur Module, die das Konto sieht",
    ("POST", "/api/notifications/read"): "Eingabe zuerst; quittiert nur eigene Meldungen",
    ("GET", "/api/imports"): "nur Importe eingeschalteter Module, die das Konto sieht und in deren Tabelle es schreiben darf",
    ("POST", "/api/imports/{name}/analyze"): "Leere Kennung (404); Modul an, Konto sieht es, Schreibrecht der Tabelle (check_access); Bremse",
    ("POST", "/api/imports/{name}/run"): "Leere Kennung (404); schreibt ueber prepare/find/write des Moduls (dieselben Pruefungen wie die API), Bremse",
    ("GET", "/api/search"): "Eingabe zuerst; Treffer liefern die Module nur aus dem, was das Konto lesen darf (`register_search`), nur Pfade der App",
    ("GET", "/api/shares/{table_name}/{row_id}"): "Leere Kennung (404); nur teilbare Tabellen, nur Zeilen, die das Konto sieht (`base_queryset`); Freigaben nur dem Besitzer",
    ("PUT", "/api/shares/{table_name}/{row_id}"): "Leere Kennung (404); teilen nur der Besitzer der Zeile, nur fuer eigene Gruppen (Admin: alle)",
    ("PATCH", "/api/views/{view_id}"): "Leere Kennung; nur eigene, die fuer alle nur ein Administrator (may_change)",
    ("DELETE", "/api/views/{view_id}"): "Leere Kennung; nur eigene, die fuer alle nur ein Administrator (may_change)",
    ("DELETE", "/api/db/{table_name}"): "Tabellen-API - eigene Pruefung je Tabelle (read_only, Rechte)",
    ("GET", "/api/db/{table_name}"): "Tabellen-API - eigene Pruefung je Tabelle (read_only, Rechte)",
    ("PATCH", "/api/db/{table_name}"): "Tabellen-API - eigene Pruefung je Tabelle (read_only, Rechte)",
    ("POST", "/api/db/{table_name}"): "Tabellen-API - eigene Pruefung je Tabelle (read_only, Rechte)",
    ("GET", "/api/events"): "Liste der Ereignisarten; Webhooks nur Admin",
    ("GET", "/api/info"): "Versionen fuer „Ueber“",
    ("GET", "/api/keys"): "eigene Schluessel",
    ("DELETE", "/api/keys/{key_id}"): "eigener Schluessel - Leere Kennung",
    ("GET", "/api/license"): "Lizenzstand; annehmen nur Admin",
    ("GET", "/api/license/text/{name}"): "Lizenztexte",
    ("GET", "/api/edition"): "Edition fuer Kopfzeile und Ueber: Community oder Business, nur die Endung des Schluessels; Eintragen und Entfernen nur Admin mit frischer Anmeldung",
    ("GET", "/api/looks"): "Namen und Symbole der Apps",
    ("GET", "/api/looks/{app_id}/image"): "Symbol einer App",
    ("POST", "/api/looks/{app_id}/image"): "Eingabe zuerst, dann require_admin",
    ("GET", "/api/modules"): "Liste der Module fuer die Oberflaeche; aendern nur Admin",
    ("GET", "/api/modules/enabled"): "eingeschaltete Module fuer die Oberflaeche",
    ("POST", "/api/modules/install"): "Eingabe zuerst, dann require_admin und frische Anmeldung",
    ("POST", "/api/modules/update"): "Eingabe zuerst, dann require_admin und frische Anmeldung",
    ("GET", "/api/settings"): "eigene Einstellungen",
    ("POST", "/api/settings"): "eigene Einstellungen (Zeile je Konto)",
    ("PUT", "/api/updates"): "Eingabe zuerst, dann require_admin und frische Anmeldung",
    ("GET", "/api/history/{table_name}/{row_id}"): "Leere Kennung (404); nur Tabellen mit history, Modul an und sichtbar, Zeile aus base_queryset, Spalten ohne Leserecht fehlen (hidden_columns)",
    ("GET", "/api/trash"): "nur Tabellen mit Papierkorb, in die das Konto schreiben darf, gezaehlt ueber base_queryset(trashed=True, write=True)",
    ("GET", "/api/trash/{table_name}"): "Leere Kennung (404); nur mit Schreibrecht der Tabelle, Zeilen aus base_queryset(trashed=True, write=True)",
    ("POST", "/api/trash/{table_name}/restore"): "Leere Kennung (404); wiederherstellen nur mit Schreibrecht, nur Zeilen aus base_queryset(trashed=True, write=True)",
    ("POST", "/api/trash/{table_name}/purge"): "Leere Kennung (404); danach require_admin",
}

#: (Methode, Pfad, Rumpf): verlangen eine frische Anmeldung (`accounts/reauth.py`).
FRESH = [
    ("post", "/api/api-keys", {"name": "x"}),
    ("post", "/api/auth/2fa/setup", {}),
    ("delete", "/api/auth/2fa", {"code": "000000"}),
    ("post", "/api/webhooks", {"url": "https://x.example", "events": []}),
    ("post", "/api/webhooks/00000000-0000-0000-0000-000000000000/secret", {}),
    ("post", "/api/connections", {"kind": "x", "label": "x"}),
    ("put", "/api/connections/00000000-0000-0000-0000-000000000000", {"label": "x"}),
    ("put", "/api/mcp-connections/00000000-0000-0000-0000-000000000000/tools", {"name": "x", "enabled": True}),
    ("post", "/api/mcp-connections/suggestions", {"source": "x", "id": "x"}),
    ("post", "/api/modules/crm/uninstall", {"confirm": "crm"}),
    ("put", "/api/updates", {"channel": "beta", "auto": True}),
    ("post", "/api/updates/run", {}),
    ("post", "/api/companies/admin", {"name": "X", "short": "XX", "portal_host": "portal.x.example"}),
    ("post", "/api/trash/empty", {}),
    # Eine kuerzere Frist loescht endgueltig - wie leeren (Review 29.10.2026).
    ("put", "/api/trash/settings", {"trash_days": 1}),
]

#: Muss in SESSION_ONLY stehen - Konto, Schluessel, Module, Verbindungen, Gruppen, Server, Webhooks.
MUST_NEED_SESSION = ("/api/account/", "/api/keys", "/api/api-keys", "/api/modules", "/api/connections",
                     "/api/mcp-connections", "/api/groups",
                     "/api/webhooks", "/api/settings", "/api/updates", "/api/custom-fields", "/api/custom-tables", "/api/views",
                     "/api/i18n", "/api/companies/active", "/api/companies/admin", "/api/trash",
                     "/api/apps/links/check")


#: Quelldatei -> warum sie Dateien ohne das Recht „Daten exportieren“ ausliefert (Einzeldatei bei
#: der Arbeit, keine Daten). Alle anderen nutzen `require_export` (`platform/exports.py`).
DOWNLOADS = {
    "core/backend/platform/docs_view.py": "Seiten und Bilder der Doku - keine Daten",
    "core/backend/platform/files.py": "Baustein der Anhaenge (Core 1.3.8) - kein Endpunkt; wer was sehen darf, prueft das aufrufende Modul (Tickets: Team und Portal; Projekte: base_queryset, im Portal nur Freigegebenes; Mail: Recht mail.read und Gruppen des Postfachs) - Einzeldatei, Typ am Inhalt, nosniff, sandbox",
    "core/backend/platform/looks_api.py": "Bilder eines Looks (Design) - keine Daten",
    "core/backend/platform/apps_api.py": "Favicon eines App-Links",
    "core/backend/platform/brand_api.py": "Logo der Marke",
    "core/backend/platform/bugreport_api.py": "Bildschirmfoto einer Fehlermeldung - eigene oder Admin",
    "core/backend/accounts/avatar_api.py": "Profilbild",
}


def _product_contract():
    """
    Die Eintraege fuer die Module des laufenden Produkts - `products/<produkt>/security_contract.py`
    mit `ANONYMOUS`, `TEAM` und `MUST_NEED_SESSION` wie hier. Der Core nennt kein Modul; ein Produkt
    ohne Module (`starter`) braucht die Datei nicht.
    """
    import importlib.util

    from django.conf import settings

    from core.backend.registry.activation import REPO_ROOT

    path = REPO_ROOT / "products" / settings.PRODUCT.name / "security_contract.py"
    if not path.is_file():
        return {}, {}, ()
    spec = importlib.util.spec_from_file_location(f"security_contract_{settings.PRODUCT.name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, "ANONYMOUS", {}), getattr(module, "TEAM", {}), tuple(getattr(module, "MUST_NEED_SESSION", ()))


_ANONYMOUS, _TEAM, _SESSION = _product_contract()


def _product_downloads() -> dict:
    """`DOWNLOADS` des Produkts (`products/<produkt>/security_contract.py`) - die Dateien der Module."""
    import importlib.util

    from django.conf import settings

    from core.backend.registry.activation import REPO_ROOT

    path = REPO_ROOT / "products" / settings.PRODUCT.name / "security_contract.py"
    if not path.is_file():
        return {}
    spec = importlib.util.spec_from_file_location(f"security_contract_dl_{settings.PRODUCT.name}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return dict(getattr(module, "DOWNLOADS", {}))


DOWNLOADS = {**DOWNLOADS, **_product_downloads()}
ANONYMOUS = {**ANONYMOUS, **_ANONYMOUS}
TEAM = {**TEAM, **_TEAM}
MUST_NEED_SESSION = (*MUST_NEED_SESSION, *_SESSION)


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def _routes():
    from core.backend.platform.api import api

    for prefix, router in api._routers:
        for path, view in router.path_operations.items():
            for operation in view.operations:
                for method in operation.methods:
                    yield method, ("/api" + prefix + path).replace("//", "/")


def test_offen_ist_nur_was_eingetragen_ist(db):
    client = Client()
    found = set()
    for method, route in _routes():
        url = re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", route)
        call = getattr(client, method.lower())
        # GET und HEAD ohne Rumpf - HEAD hat keinen, und Django machte aus "{}" eine Abfrage.
        response = call(url) if method in ("GET", "HEAD") else call(url, data="{}", content_type="application/json")
        if response.status_code not in (401, 403):
            found.add((method, route))
    neu = sorted(found - set(ANONYMOUS))
    assert not neu, (
        "Diese Endpunkte antworten ohne Anmeldung - absichtlich? Dann mit Grund in ANONYMOUS eintragen "
        f"(und im Review nennen), sonst schuetzen: {neu}"
    )


def test_fuer_normale_konten_offen_ist_nur_was_eingetragen_ist(client, db, monkeypatch):
    def kein_netz(*args, **kwargs):
        raise OSError("kein Netz im Test")

    monkeypatch.setattr(socket.socket, "connect", kein_netz)
    get_user_model().objects.create_user("anna", password="Richtig-2026-x")
    assert client.login(username="anna", password="Richtig-2026-x")
    client.get("/api/auth/config")
    token = client.cookies["csrftoken"].value
    found = set()
    for method, route in sorted(set(_routes())):
        if route == "/api/auth/logout":
            continue  # meldete das Konto fuer alle folgenden Aufrufe ab
        url = re.sub(r"\{[^}]+\}", "00000000-0000-0000-0000-000000000000", route)
        if method in ("GET", "HEAD"):
            response = getattr(client, method.lower())(url)
        else:
            response = getattr(client, method.lower())(url, data="{}", content_type="application/json",
                                                       HTTP_X_CSRFTOKEN=token)
        if response.status_code not in (401, 403):
            found.add((method, route))
    neu = sorted(found - set(ANONYMOUS) - set(TEAM))
    assert not neu, (
        "Diese Endpunkte antworten einem Konto ohne Adminrecht und ohne Rechte - absichtlich? Dann mit "
        f"Grund in TEAM eintragen, sonst require_admin oder ein Recht: {neu}"
    )
    veraltet = sorted(set(TEAM) - found - set(ANONYMOUS))
    assert not veraltet, f"Diese Eintraege in TEAM antworten inzwischen mit 401/403 - streichen: {veraltet}"


def test_heikles_nur_frisch_angemeldet(client, db):
    get_user_model().objects.create_user("chefin", password="Richtig-2026-x", is_staff=True, is_superuser=True)
    assert client.login(username="chefin", password="Richtig-2026-x")
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    for method, path, body in FRESH:
        response = getattr(client, method)(path, data=json.dumps(body), content_type="application/json")
        assert response.status_code == 403 and response.json().get("code") == "reauth_required", (method, path)


def test_schluessel_erreichen_konto_und_server_nicht():
    for prefix in MUST_NEED_SESSION:
        assert any(prefix.startswith(entry) or entry.startswith(prefix) for entry in session_only_paths()), prefix


def test_ein_schluessel_kommt_nicht_an_die_verwaltung_des_servers(client, db):
    """Was ein Modul als `session_only` anmeldet (etwa Libre Workspace), erreicht kein Schluessel."""
    from django.contrib.auth import get_user_model

    from core.backend.platform.access import digest, new_secret
    from core.backend.platform.models import ApiKey

    chef = get_user_model().objects.create_user("chef", password="Richtig-2026-x", is_staff=True)
    secret = new_secret()
    ApiKey.objects.create(user=chef, name="Probe", scope=ApiKey.WRITE, kind=ApiKey.KEY, prefix=secret[:10],
                          key_hash=digest(secret))
    # Direkt an der Anmeldung per Schluessel - die Modul-Sperre davor wiese den Aufruf sonst schon
    # aus anderem Grund ab (Libre Workspace ist nur fuer Administratoren freigegeben).
    from django.test import RequestFactory

    from core.backend.platform.access import ApiKeyAuth

    def accepted(path: str) -> bool:
        return ApiKeyAuth().authenticate(RequestFactory().get(path), secret) is not None

    from core.backend.registry import ROUTERS

    assert accepted("/api/db/probe")  # sonst gilt der Schluessel - die Probe selbst stimmt
    assert not accepted("/api/auth/me")  # Pfad des Core
    assert not accepted("/api/apps/links/check")  # ruft fremde Adressen ab - nur Oberflaeche
    for entry in ROUTERS:
        if entry.session_only:  # selbst angemeldet - von Modulen und Erweiterungen des Core
            assert not accepted(f"/api{entry.prefix}/info"), entry.prefix


# --- Dateien nur mit Recht (`core.export`) ----------------------------------------------------

#: Woran man einen Endpunkt mit Dateiausgabe im Quelltext erkennt.
FILE_OUTPUT = re.compile(r"Content-Disposition|FileResponse\(|as_attachment")


def unprotected_downloads(sources: dict[str, str], allowed: dict) -> list[str]:
    """Quelldateien mit Dateiausgabe, die weder `require_export` nutzen noch in `allowed` stehen."""
    return sorted(path for path, text in sources.items()
                  if FILE_OUTPUT.search(text) and "require_export(" not in text and path not in allowed)


def _download_sources() -> dict[str, str]:
    """Der Quelltext des Core und der Module des Produkts - ohne Tests."""
    from django.conf import settings

    from core.backend.registry.activation import REPO_ROOT

    roots = [REPO_ROOT / "core"] + [REPO_ROOT / "modules" / spec.name for spec in settings.PRODUCT.modules]
    sources = {}
    for root in roots:
        for path in root.rglob("*.py"):
            parts = set(path.parts)
            if path.name.startswith("test_") or {"tests", "test"} & parts or "node_modules" in parts or "migrations" in parts:
                continue
            sources[path.relative_to(REPO_ROOT).as_posix()] = path.read_text(encoding="utf-8")
    return sources


def test_dateien_nur_mit_recht_oder_als_einzeldatei():
    sources = _download_sources()
    neu = unprotected_downloads(sources, DOWNLOADS)
    assert not neu, (
        "Diese Dateien liefern Dateien aus, ohne das Recht „Daten exportieren“ zu pruefen - "
        f"`require_export(request)` nutzen oder als Einzeldatei mit Grund in DOWNLOADS eintragen: {neu}"
    )
    veraltet = sorted(path for path in DOWNLOADS if path not in sources or not FILE_OUTPUT.search(sources[path]))
    assert not veraltet, f"Diese Eintraege in DOWNLOADS liefern keine Dateien mehr aus - streichen: {veraltet}"


def test_ein_neuer_download_ohne_recht_faellt_auf():
    """Die Pruefung selbst: ein neuer Endpunkt mit Dateiausgabe scheitert, bis er geschuetzt ist."""
    neu = 'response["Content-Disposition"] = \'attachment; filename="alle.csv"\'\n'
    assert unprotected_downloads({"modules/x/backend/api.py": neu}, {}) == ["modules/x/backend/api.py"]
    assert unprotected_downloads({"modules/x/backend/api.py": "require_export(request)\n" + neu}, {}) == []
    assert unprotected_downloads({"modules/x/backend/api.py": neu}, {"modules/x/backend/api.py": "Grund"}) == []


#: Adressen ausserhalb von `/api` (`config/urls.py`, `register_urls`) -> warum es sie gibt und wer sie erreicht. Eine
#: neue Adresse (etwa von einem Modul ueber `register_urls`) laesst den Test scheitern, bis sie hier mit Grund steht -
#: ausserhalb von `/api` gilt weder die Anmeldung der API noch dieser Vertrag sonst (Review 8.11.2026).
OUTSIDE_API = {
    "admin/": "Djangos Admin - nur mit MODULSTACK_ADMIN (im Betrieb aus), Anmeldung von Django",
    "^docs/(?P<path>.*)$": "die gebaute Doku - nur angemeldet (docs_view.serve_docs), Pfade im Doku-Ordner",
    "docs": "Weiterleitung auf /docs/",
    "mcp": "MCP (core.mcp) - nur mit Bearer-Token fuer genau diese Ressource",
    "mcp/": "MCP (core.mcp) - wie /mcp",
    "^\\.well-known/oauth-protected-resource(?P<suffix>/.*)?$": "OAuth-Metadaten (RFC 9728) - oeffentlich, nur Adressen",
    "^\\.well-known/oauth-authorization-server(?P<suffix>/.*)?$": "OAuth-Metadaten (RFC 8414) - oeffentlich, nur Adressen",
    "oauth/register": "Clients registrieren (RFC 7591) - offen, gebremst und begrenzt (oauth.register)",
    "oauth/authorize": "Freigabe - Anmeldung wie /api/auth/login, CSRF, frische Anmeldung, Recht Daten exportieren",
    "oauth/token": "Token gegen Code mit PKCE oder Refresh-Token - ohne beides 400",
}


def test_ausserhalb_der_api_ist_nur_was_eingetragen_ist():
    from core.backend.config import urls

    found = {str(pattern.pattern) for pattern in urls.urlpatterns if str(pattern.pattern) != "api/"}
    neu = sorted(found - set(OUTSIDE_API))
    assert not neu, f"Adressen ausserhalb von /api ohne Eintrag in OUTSIDE_API (mit Grund): {neu}"


@pytest.mark.parametrize("path, erwartet", [
    ("/docs/", (302, 401, 403)), ("/docs/index.html", (302, 401, 403)),
    ("/mcp", (401, 403, 404)), ("/oauth/token", (400, 404, 405)),
])
def test_ausserhalb_der_api_ohne_anmeldung_nichts(db, path, erwartet):
    """Was ausserhalb von `/api` Daten oder Inhalte hat, gibt ohne Anmeldung nichts heraus (MCP spricht POST)."""
    client = Client()
    response = client.post(path, data="{}", content_type="application/json") if path == "/mcp" else client.get(path)
    assert response.status_code in erwartet, (path, response.status_code)
