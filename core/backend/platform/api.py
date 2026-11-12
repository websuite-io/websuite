"""
Die eine API-Instanz - und die Stelle, an der die Module hineinkommen.

Vorher wohnte sie in der Fach-App, und `core/backend/config/urls.py` holte sie von
dort. Damit war die Fachlichkeit nicht entfernbar, sondern nur austauschbar mit
etwas, das genauso heisst.

Zwei Dinge haengen hier zusammen, und ihre Reihenfolge ist der ganze Trick:
Django ruft erst jedes `AppConfig.ready()` - dort tragen sich die Module ein -
und baut danach die URLs. Wenn `urls.py` diese Datei importiert, steht die
Registry also schon voll.
"""

from django.contrib.admin.views.decorators import staff_member_required
from django.db import IntegrityError
from ninja import NinjaAPI
from ninja.security import django_auth

from core.backend.accounts.auth_api import auth_router
from core.backend.accounts.avatar_api import router as avatar_router
from core.backend.accounts.two_factor_api import router as two_factor_router
from core.backend.accounts.groups_api import groups_router
from core.backend.accounts.reauth import ReauthRequired, TwoFactorRequired
from core.backend.database.db_api import db
from core.backend.registry import ROUTERS, RegistryError
from core.backend.registry.activation import core_version
from core.backend.platform.access import ApiKeyAuth
from core.backend.platform.access import router as keys_router
from core.backend.platform.account import account_router
from core.backend.platform.brand_api import router as brand_router
from core.backend.platform.apps_api import router as apps_router
from core.backend.platform.looks_api import router as looks_router
from core.backend.platform.bugreport_api import router as bugreport_router
from core.backend.platform.retention import router as retention_router
from core.backend.platform.media import router as media_router
from core.backend.platform.connections_api import router as connections_router
from core.backend.platform.mcp_connections_api import router as mcp_connections_router
from core.backend.platform.custom_fields_api import router as custom_fields_router
from core.backend.platform.custom_tables_api import router as custom_tables_router
from core.backend.platform.companies_api import router as companies_router
from core.backend.platform.views_api import router as views_router
from core.backend.platform.shares_api import router as shares_router
from core.backend.platform.notifications import router as notifications_router
from core.backend.platform.search import router as search_router
from core.backend.platform.imports import router as imports_router
from core.backend.platform.list_export import router as list_export_router
from core.backend.platform.terms_api import router as terms_router
from core.backend.platform.records_api import history_router, trash_router
from core.backend.platform.events_api import router as events_router
from core.backend.platform.info import router as info_router
from core.backend.platform.edition import router as edition_router
from core.backend.platform.license import router as license_router
from core.backend.platform.modules_api import router as modules_router
from core.backend.platform.settings_api import router as settings_router
import logging

# django-ninja 1.x enforces CSRF as part of session auth, so there is no
# separate switch for it any more.
# Die Version kommt aus core/core.json - eine Quelle statt einer zweiten Zahl hier.
#
# `/api/docs` und `/api/openapi.json` nur fuer Admins. Ohne `docs_decorator`
# liefert django-ninja beide ohne Anmeldung aus - die vollstaendige Landkarte
# jedes Endpunkts samt Feldnamen fuer jeden, der den Server erreicht. Wer sie
# braucht, entwickelt am System und hat ein Admin-Konto.
# Zwei Wege hinein: die Sitzung des Browsers, und ein Schluessel fuer Programme
# (`Authorization: Bearer ms_…`, siehe `access.py` - dort auch, was ein
# Schluessel nicht erreicht).
#
# Der Schluessel zuerst: `django_auth` prueft CSRF schon, bevor es nach der Sitzung
# sieht - stand es vorn, scheiterte jede schreibende Anfrage mit Schluessel an
# „CSRF check Failed“. Ohne Kopf `Authorization` gibt `ApiKeyAuth` None, und die
# Sitzung samt CSRF-Pruefung ist dran. Den Kopf kann eine fremde Seite im Browser
# nicht setzen; CSRF braucht der Schluessel deshalb nicht.
logger = logging.getLogger(__name__)

api = NinjaAPI(
    title="modulstack.app",
    version=core_version(),
    auth=[ApiKeyAuth(), django_auth],
    docs_decorator=staff_member_required,
)

@api.get("/health", auth=None)
def health(request):
    """
    Lebt der Server? - ohne Anmeldung und ohne Datenbank.

    Das Verbindungs-Banner fragt hier nach, solange die Verbindung weg ist,
    und der Installer, bis der Server nach dem Neustart wieder steht. Eine
    Antwort mit Anmeldung waere die falsche Frage: auch abgemeldet ist der
    Server da.
    """
    return {"ok": True}


# Was die Plattform selbst mitbringt.
api.add_router("/auth", auth_router)
api.add_router("/auth/avatar", avatar_router)
# Der zweite Faktor (Core 1.3.8) - `accounts/two_factor.py`.
api.add_router("/auth/2fa", two_factor_router)
api.add_router("/db", db)
# Konto- und Modul-Einstellungen in einem Schreibvorgang - siehe die
# Begruendung in `settings_api.py`.
api.add_router("/settings", settings_router)
# Das Konto als Ganzes sichern und zurueckspielen.
api.add_router("/account", account_router)
api.add_router("/connections", connections_router)
# MCP-Verbindungen (Core 1.3.6): Werkzeuge, Freigaben, Protokoll - nur Admins, nur mit Sitzung.
api.add_router("/mcp-connections", mcp_connections_router)
# Die Ereignisse der Module (`events.py`); Webhooks bringt die Erweiterung `core.webhooks`.
api.add_router("", events_router)
api.add_router("/brand", brand_router)
# Eigener Name und eigenes Symbol je App (Einstellungen → Module und Apps).
api.add_router("/looks", looks_router)
api.add_router("/apps", apps_router)
api.add_router("/bugreports", bugreport_router)
api.add_router("/groups", groups_router)
# Schluessel fuer API und MCP anlegen und widerrufen - nur mit Sitzung.
api.add_router("/keys", keys_router)
# Was auf diesem Server läuft: Core, Produkt, Module, Erweiterungen.
api.add_router("/info", info_router)
# Die Lizenz, einmal je Installation bestaetigt - in der Einrichtung.
api.add_router("/license", license_router)
# Die Edition: Community oder Business, Schluessel eintragen - nur Administratoren, nur mit Sitzung.
api.add_router("/edition", edition_router)
# Module ein- und ausschalten, installieren, deinstallieren.
api.add_router("/modules", modules_router)
# Zusatzfelder an Tabellen, die Module freigeben (Core 1.3.4) - verwalten nur Admins, nur mit Sitzung.
api.add_router("/custom-fields", custom_fields_router)
# Eigene Tabellen (Core 1.3.4, Stufe 4) - verwalten nur Admins, nur mit Sitzung; Daten ueber `/api/db/t_…`.
api.add_router("/custom-tables", custom_tables_router)
# Mehrere Unternehmen (Core 1.3.5): die eigenen lesen (auch mit Schluessel), waehlen und verwalten nur
# mit Sitzung (`SESSION_ONLY`), verwalten nur Admins.
api.add_router("/companies", companies_router)
# Gespeicherte Ansichten der Listen (Core 1.3.4) - eigene je Konto, fuer alle nur Admins; nur mit Sitzung.
api.add_router("/views", views_router)
# Teilen mit Gruppen (Core 1.3.8): Freigaben einer Zeile - nur der Besitzer, nur mit Sitzung.
api.add_router("/shares", shares_router)
# Meldungen an Konten (Core 1.3.8): die Glocke in der Kopfzeile - nur eigene, nur mit Sitzung.
api.add_router("/notifications", notifications_router)
# Suche ueber alle Module (Core 1.3.8): die Treffer liefern die Module selbst (`register_search`).
api.add_router("/search", search_router)
# Import aus CSV, Excel und vCard (Core 1.3.8): was importierbar ist, melden die Module an (`register_import`).
api.add_router("/imports", imports_router)
# Export einer Liste als CSV oder Excel (Core 1.3.8) - nur mit dem Recht „Daten exportieren“.
api.add_router("/export", list_export_router)
# Begriffe der Oberflaeche ueberschreiben (Core 1.3.4) - lesen ohne Anmeldung, aendern nur Admins mit Sitzung.
api.add_router("/i18n", terms_router)
# Verlauf je Feld und Papierkorb (Core 1.3.8): lesen mit Recht auf Zeile und Spalte; der Papierkorb nur mit Sitzung.
api.add_router("/history", history_router)
api.add_router("/trash", trash_router)
api.add_router("/retention", retention_router)
# Medien im Core (Core 1.3.11) - `/api/media` gehoert dem Skript-Modul, bis es umzieht.
api.add_router("/core-media", media_router)

# Und was die Module angemeldet haben. Eine Schleife statt einer handgeschriebenen
# Liste - das ist der Unterschied zwischen „ein zweites Modul geht" und „ein
# zweites Modul muss diese Datei aendern".
def _has_permission(module: str, permission: str) -> bool:
    if module == "core":
        return True
    from django.conf import settings

    product = settings.PRODUCT
    spec = product.extension(module) if "." in module else product.spec(module)
    return spec is not None and permission in spec.permissions


def _may_be_public(module: str) -> bool:
    """
    Hat das Modul (oder die Erweiterung) die Berechtigung `public` angefordert?

    Der Core selbst braucht keine; ein Modul muss sie in `module.json` nennen,
    damit Installer und Store sie zeigen. Ohne sie startet der Server nicht -
    ein offener Endpunkt, von dem niemand weiss, ist schlimmer als ein Fehler.
    """
    if module == "core":
        return True
    from django.conf import settings

    product = settings.PRODUCT
    spec = product.extension(module) if "." in module else product.spec(module)
    return spec is not None and "public" in spec.permissions


for entry in ROUTERS:
    if entry.public and not _may_be_public(entry.module):
        raise RegistryError(
            f"{entry.module!r} meldet {entry.prefix!r} ohne Anmeldung an, nennt aber "
            "die Berechtigung „public\" nicht in module.json."
        )
    if entry.portal and not _has_permission(entry.module, "portal"):
        raise RegistryError(
            f"{entry.module!r} gibt {entry.prefix!r} fuer Portal-Konten frei, nennt aber "
            "die Berechtigung „portal\" nicht in module.json."
        )
    api.add_router(entry.prefix, entry.router)


@api.exception_handler(ReauthRequired)
def on_reauth_required(request, exc):
    """Noch einmal anmelden (`accounts/reauth.py`) - mit Code, damit die Seite den Dialog zeigt."""
    return api.create_response(request, {"detail": exc.message, "code": "reauth_required"}, status=403)


@api.exception_handler(TwoFactorRequired)
def on_two_factor_required(request, exc):
    """Frisch anmelden: das Passwort stimmt, der Code fehlt - der Dialog zeigt dann sein Feld."""
    return api.create_response(request, {"detail": exc.message, "code": "two_factor_required"}, status=403)


@api.exception_handler(IntegrityError)
def on_integrity_error(request, exc):
    """
    A constraint the browser never had.

    The old storage had no constraints at all, so a shape mismatch between
    the two shows up here first - and as a five-hundred with a stack trace it
    is unreadable from the page, which only sees "Fehler beim Erstellen".
    """
    # Eine Regel des Modells meldet sich mit einem Satz fuer Menschen (`DataRuleError`); sonst ohne
    # den Text der Datenbank: der verriete Tabellen, Spalten und ob es eine Zeile mit einer fremden
    # id schon gibt (Sicherheits-Review 21.10.2026). Im Protokoll steht er (`integrity_message`).
    from core.backend.database.errors import integrity_message

    return api.create_response(request, {"detail": integrity_message(exc)}, status=400)
