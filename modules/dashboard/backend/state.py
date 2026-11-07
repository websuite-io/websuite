"""
Die Anordnung eines Dashboards am Server pruefen - fuer jeden Weg gleich.

Das Dashboard speichert je Konto in den Modul-Einstellungen (`ModuleSettings`, Modul
`dashboard`). Dorthin fuehren mehrere Wege: `/api/settings` (die Seite, auch nach einem Import
oder dem Bearbeiten als Text), `/api/db/module_settings`, eine Sicherung. Darum prueft kein
Endpunkt, sondern `pre_save` an der Zeile selbst - wer auch immer schreibt, kommt hier vorbei.

Was der Server prueft, ist die **Form** und die **Grenzen** (dieselben wie `LIMITS` in
`frontend/lib/yamlFormat.ts`): Seiten, Widgets, Laengen, Tiefe, Groesse, Widget-Typen als
`modul.widget` und keine Adressen mit gefaehrlichem Schema (`javascript:`, `data:` …). Welche
Felder ein Widget kennt, steht in seiner Definition im Browser (`configSchema`); die filtert der
Import, und jede Darstellung prueft Adressen noch einmal mit `safeHref`.

Ein Verstoss ist eine `DataRuleError` - die API antwortet mit 400 und dem Satz fuer Menschen.
"""

import json
import re

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

MODULE = "dashboard"

#: Dieselben Grenzen wie im Browser (`LIMITS`), dazu etwas Luft fuer die Kennungen.
MAX_BYTES = 256 * 1024
MAX_PAGES = 20
MAX_WIDGETS = 60
MAX_NAME = 80
MAX_STRING = 2000
MAX_LIST = 200
MAX_DEPTH = 6
MAX_KEY = 64
GRID_COLUMNS = 12
MAX_ROWS = 8

TYPE = re.compile(r"[a-z][a-z0-9_-]*(\.[a-z0-9_-]+){1,3}")
#: Kennungen von Seiten und Widgets (`w-1a2b…`) - kurz und ohne Steuerzeichen. Beide mit
#: `fullmatch`: `$` liesse ein Zeilenende am Schluss durch.
ID = re.compile(r"[^\x00-\x1f\x7f]{1,64}")
#: Ein Text, der mit einem Schema beginnt, das nie ein Link sein darf.
BAD_SCHEME = re.compile(r"^\s*(javascript|vbscript|data|file|blob)\s*:", re.IGNORECASE)


def _check_value(value, depth: int) -> None:
    if depth > MAX_DEPTH:
        raise DataRuleError(tr("Die Einstellungen eines Widgets sind zu tief verschachtelt."))
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, (int, float)):
        return
    if isinstance(value, str):
        if len(value) > MAX_STRING:
            raise DataRuleError(tr("Ein Text in den Einstellungen eines Widgets ist zu lang."))
        if BAD_SCHEME.match(value):
            raise DataRuleError(tr("Eine Adresse in den Einstellungen eines Widgets ist nicht erlaubt."))
        return
    if isinstance(value, list):
        if len(value) > MAX_LIST:
            raise DataRuleError(tr("Eine Liste in den Einstellungen eines Widgets ist zu lang."))
        for item in value:
            _check_value(item, depth + 1)
        return
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or len(key) > MAX_KEY:
                raise DataRuleError(tr("Ein Feld in den Einstellungen eines Widgets hat keinen gültigen Namen."))
            _check_value(item, depth + 1)
        return
    raise DataRuleError(tr("Die Einstellungen eines Widgets enthalten einen unbekannten Wert."))


def _check_widget(widget) -> None:
    if not isinstance(widget, dict):
        raise DataRuleError(tr("Ein Widget des Dashboards ist kein Objekt."))
    if not isinstance(widget.get("id"), str) or not ID.fullmatch(widget["id"]):
        raise DataRuleError(tr("Ein Widget des Dashboards hat keine gültige Kennung."))
    if not isinstance(widget.get("type"), str) or not TYPE.fullmatch(widget["type"]):
        raise DataRuleError(tr("Ein Widget des Dashboards hat keinen gültigen Typ."))
    for key, top in (("w", GRID_COLUMNS), ("h", MAX_ROWS)):
        size = widget.get(key)
        if isinstance(size, bool) or not isinstance(size, (int, float)) or not 1 <= size <= top:
            raise DataRuleError(tr("Ein Widget des Dashboards hat keine gültige Größe."))
    config = widget.get("config")
    if config is not None:
        if not isinstance(config, dict):
            raise DataRuleError(tr("Die Einstellungen eines Widgets sind kein Objekt."))
        _check_value(config, 1)


def check_state(values) -> None:
    """Die gespeicherte Anordnung pruefen - oder `DataRuleError` mit dem Grund."""
    if not isinstance(values, dict):
        raise DataRuleError(tr("Die Anordnung des Dashboards ist kein Objekt."))
    if not values:
        return
    if len(json.dumps(values, ensure_ascii=False).encode("utf-8")) > MAX_BYTES:
        raise DataRuleError(tr("Die Anordnung des Dashboards ist zu groß."))
    unknown = set(values) - {"version", "active", "boards"}
    if unknown:
        raise DataRuleError(tr("Die Anordnung des Dashboards hat unbekannte Felder."))
    if values.get("version", 1) != 1:
        raise DataRuleError(tr("Diese Fassung der Anordnung kennt das Dashboard nicht."))
    if "active" in values and not isinstance(values["active"], str):
        raise DataRuleError(tr("Die aktive Seite des Dashboards ist ungültig."))
    boards = values.get("boards", [])
    if not isinstance(boards, list) or len(boards) > MAX_PAGES:
        raise DataRuleError(tr("Das Dashboard hat zu viele Seiten (höchstens {max}).", max=MAX_PAGES))
    for board in boards:
        if not isinstance(board, dict):
            raise DataRuleError(tr("Eine Seite des Dashboards ist kein Objekt."))
        if not isinstance(board.get("id"), str) or not ID.fullmatch(board["id"]):
            raise DataRuleError(tr("Eine Seite des Dashboards hat keine gültige Kennung."))
        name = board.get("name", "")
        if not isinstance(name, str) or len(name) > MAX_NAME:
            raise DataRuleError(tr("Der Name einer Seite ist zu lang (höchstens {max} Zeichen).", max=MAX_NAME))
        check_widgets(board.get("widgets", []))


def check_widgets(widgets) -> None:
    """Die Widgets einer Seite pruefen - fuer die Anordnung und fuer eine Vorlage (`BoardTemplate`)."""
    if not isinstance(widgets, list) or len(widgets) > MAX_WIDGETS:
        raise DataRuleError(tr("Eine Seite hat zu viele Widgets (höchstens {max}).", max=MAX_WIDGETS))
    for widget in widgets:
        _check_widget(widget)


def check_template(name, description, widgets) -> None:
    """Eine Vorlage pruefen - Name, Beschreibung und dieselben Grenzen wie eine Seite der Anordnung."""
    if not isinstance(name, str) or not name.strip() or len(name) > MAX_NAME:
        raise DataRuleError(tr("Eine Vorlage braucht einen Namen (höchstens {max} Zeichen).", max=MAX_NAME))
    if not isinstance(description, str) or len(description) > 200:
        raise DataRuleError(tr("Die Beschreibung einer Vorlage ist zu lang."))
    check_widgets(widgets)
    if len(json.dumps(widgets, ensure_ascii=False).encode("utf-8")) > MAX_BYTES:
        raise DataRuleError(tr("Die Anordnung des Dashboards ist zu groß."))


def on_template_save(sender, instance, raw=False, **kwargs) -> None:
    """`pre_save` an `BoardTemplate`: jeder Weg (`/api/db`, Sicherung, Demo) kommt hier vorbei."""
    from .models import BoardTemplate

    if raw or sender is not BoardTemplate:
        return
    check_template(instance.name, instance.description, instance.widgets)


def on_module_settings_save(sender, instance, raw=False, **kwargs) -> None:
    """`pre_save` an `ModuleSettings`: nur die Zeile des Dashboards, nicht beim Einspielen roher Daten."""
    from core.backend.platform.models import ModuleSettings

    if raw or sender is not ModuleSettings or instance.module != MODULE:
        return
    check_state(instance.values)
