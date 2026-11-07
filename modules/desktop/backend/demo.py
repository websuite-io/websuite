"""
Demo-Daten des Desktops (Desktop 1.0) - offene Fenster der Demo-Konten, damit man beim ersten
Anmelden sieht, wie der Desktop arbeitet: zwei Seiten nebeneinander angedockt, eine minimiert.

Gespeichert wie jedes Konto seine Fenster speichert (`windows_api.py`, Zeile `desktop` in
`ModuleSettings`) und durch dieselbe Pruefung (`clean_windows`, `clean_snapped`). Nur Seiten der
App, und nur von Modulen, die eingeschaltet sind - keine fremden Adressen (auf einer Demo geht
nichts nach aussen, und ein Besucher soll nicht auf fremden Seiten landen).
"""

from __future__ import annotations

from django.utils import timezone

from core.backend.i18n import tr_later
from core.backend.platform.models import ModuleSettings
from core.backend.registry.state import is_enabled

from .windows_api import MODULE, clean_snapped, clean_windows

#: Die Flaeche unter der Kopfzeile bei 1280 x 800 - der Desktop legt angedockte Fenster beim
#: naechsten Groessenwechsel ohnehin neu an die Zone.
AREA = {"width": 1280, "height": 744}

#: Modul, Pfad, Titel, Symbol, Lage (`left`, `right`, `minimized`).
ADMIN = [
    ("tickets", "/tickets", "Tickets", "Ticket", "left"),
    ("crm", "/crm/organisationen", "Organisationen", "Building2", "right"),
    ("kpi", "/kpi", "Kennzahlen", "ChartColumn", "minimized"),
]
TEAM = [
    ("tickets", "/tickets", "Tickets", "Ticket", "normal"),
]


def _window(href: str, title: str, icon: str, place: str, z: int) -> tuple[dict, dict | None]:
    half = AREA["width"] // 2
    normal = {"x": 80 + 40 * z, "y": 40 + 30 * z, "width": 960, "height": 620}
    rect, snapped = normal, None
    if place in ("left", "right"):
        zone = 0 if place == "left" else 1
        rect = {"x": 0 if zone == 0 else half, "y": 0, "width": half, "height": AREA["height"]}
        snapped = {"zone": {"layout": "halves", "zone": zone}, "restore": normal}
    window = {
        "id": f"page:{href}", "kind": "desktop.page", "title": title, "icon": icon,
        "params": {"href": href}, "state": "minimized" if place == "minimized" else "normal", "z": z,
        **rect, "restore": None,
    }
    return window, snapped


def windows_for(entries) -> dict:
    windows, snapped = [], {}
    for z, (module, href, title, icon, place) in enumerate((e for e in entries if is_enabled(e[0])), start=1):
        window, snap = _window(href, title, icon, place, z)
        windows.append(window)
        if snap:
            snapped[window["id"]] = snap
    windows = clean_windows(windows)
    return {"windows": windows, "snapped": clean_snapped(snapped, {w["id"] for w in windows}), "shortcuts": True,
            "saved_at": timezone.now().isoformat()}


def _save(user, values: dict) -> None:
    row, _ = ModuleSettings.objects.get_or_create(user=user, module=MODULE, defaults={"values": {}})
    row.values = {**(row.values or {}), **values}
    row.save(update_fields=["values", "updated_at"])


def create(context) -> dict:
    count = 0
    for user, entries in ((context.admin, ADMIN), (context.team, TEAM)):
        values = windows_for(entries)
        _save(user, values)
        count += len(values["windows"])
    return {"summary": tr_later("{count} offene Fenster", count=count)}


def clear(context) -> None:
    ModuleSettings.objects.filter(module=MODULE, user__in=[context.admin, context.team]).delete()
