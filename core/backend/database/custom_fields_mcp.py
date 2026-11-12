"""
Zusatzfelder ueber MCP (Core 1.3.4) - lesen, was es gibt, und Werte an einer Zeile setzen.

Die Werkzeuge der Module („Organisation anlegen“) kennen die Zusatzfelder nicht; diese drei
schliessen die Luecke fuer jede anpassbare Tabelle. Sie pruefen wie `/api/db`: die Tabelle muss
das Konto lesen duerfen (Modul an, fuer seine Gruppen frei, `read_right`), schreiben nur, wenn sie
nicht `read_only` ist, und nur an Zeilen, die das Konto sieht. Die Werte prueft
`custom_fields.clean` - dieselbe Funktion wie fuer die Oberflaeche.

Die Werkzeuge der Module, die Zeilen anlegen oder aendern („Organisation anlegen“, „Ticket
anlegen“), nehmen einen Parameter `custom` (`CUSTOM`) und pruefen ihn mit `checked` **vor** dem
Speichern, schreiben ihn mit `written` danach - so gilt die Pflicht auch dort (Pflicht - auf welchen
Wegen: `custom_fields.py`).
"""

import uuid

from core.backend.database import custom_fields
from core.backend.i18n import tr
from core.backend.registry import McpTool, McpToolError


def _table(user, arguments: dict):
    name = arguments.get("table")
    table = custom_fields.customizable(name) if isinstance(name, str) else None
    if table is None or not custom_fields.readable(name, user):
        raise McpToolError(tr("Die Tabelle {table} hat keine Zusatzfelder. Erst custom_fields_describe aufrufen.",
                              table=repr(name)))
    return name, table


def _row(user, name: str, table, arguments: dict, *, write: bool = False):
    """Die Zeile, die das Konto sieht - mit `write` nur, wenn es sie aendern darf (wie `/api/db` PATCH)."""
    from core.backend.database.db_api import base_queryset

    try:
        pk = uuid.UUID(str(arguments.get("id")))
    except (ValueError, TypeError):
        pk = None
    row = base_queryset(table, user, write=write).filter(pk=pk).first() if pk else None
    if row is None:
        raise McpToolError(tr("In {table} gibt es keine Zeile mit der id {id}.", table=name,
                              id=repr(arguments.get("id"))))
    return row


def describe(user, arguments):
    names = custom_fields.customizable_names()
    if arguments.get("table"):
        names = [_table(user, arguments)[0]]
    out = []
    for name in names:
        if not custom_fields.readable(name, user):
            continue
        out.append({"table": name, "fields": [custom_fields.describe(f) for f in custom_fields.fields_for(name)]})
    return {"tables": out}


def get_values(user, arguments):
    name, table = _table(user, arguments)
    row = _row(user, name, table, arguments)
    values = custom_fields.values_for(name, [row.pk]).get(str(row.pk), {})
    return {"table": name, "id": str(row.pk),
            "values": {f.name: values.get(f.name) for f in custom_fields.fields_for(name)}}


def set_values(user, arguments):
    name, table = _table(user, arguments)
    if table.read_only:
        raise McpToolError(tr("{name} kann nur gelesen werden.", name=repr(name)))
    if not custom_fields.writable(name, user):
        # Gruppen je Tabelle (`Table.access`, eigene Tabellen): lesen allein reicht nicht.
        raise McpToolError(tr("In diese Tabelle darfst du nicht schreiben."))
    values = arguments.get("values")
    if not isinstance(values, dict) or not values:
        raise McpToolError(tr("values muss ein Objekt mit Feldern x_… sein."))
    row = _row(user, name, table, arguments, write=True)
    stored = custom_fields.set_values(name, row, values, user)
    # Die Zeile gilt als geaendert - wie ein PATCH ueber `/api/db`. Frisch gelesen: was nach den Werten
    # an der Zeile nachgefuehrt wurde (Titel einer eigenen Tabelle), soll der alte Stand nicht ueberschreiben.
    row.refresh_from_db()
    row.save()
    return {"table": name, "id": str(row.pk), "values": stored}


# --- Fuer die Werkzeuge der Module ---------------------------------------------------------------

#: Der Parameter `custom` eines Werkzeugs, das Zeilen einer anpassbaren Tabelle anlegt oder aendert.
CUSTOM = {
    "type": "object",
    "description": "Zusatzfelder als {\"x_feld\": wert} - welche es gibt und welche Pflicht sind, sagt "
                   "custom_fields_describe. Zahl als Zahl, Datum als JJJJ-MM-TT, Ja/Nein als true/false, "
                   "Auswahl als ihr value, Verweis als UUID; null leert ein Feld.",
}


def checked(name: str, arguments: dict, user, *, creating: bool) -> dict:
    """`arguments["custom"]` pruefen - vor dem Speichern; ein Fehler wird zur Meldung an die KI."""
    from core.backend.database.errors import DataRuleError

    try:
        return custom_fields.prepare(name, arguments.get("custom"), user, creating=creating)
    except DataRuleError as error:
        raise McpToolError(str(error)) from error


def written(name: str, row, cleaned: dict) -> dict:
    """
    Die geprueften Werte schreiben und die Regeln anwenden (berechnete Felder, „Pflicht wenn“,
    Pruefungen) - auch ohne Werte, wenn sie aus `checked` kommen: eine geaenderte Spalte kann eine
    Bedingung treffen. Ein schlichtes `{}` heisst nur lesen (Werkzeuge, die eine Zeile zeigen). Dann
    alle Zusatzfelder der Zeile fuer die Antwort. Das Werkzeug laeuft in einer Transaktion
    (`server.py`): scheitert eine Regel, bleibt nichts gespeichert.
    """
    from core.backend.database.errors import DataRuleError

    if not custom_fields.customizable(name):
        return {}
    if isinstance(cleaned, custom_fields.Checked) or cleaned:
        try:
            custom_fields.write(row.pk, cleaned if isinstance(cleaned, custom_fields.Checked)
                                else custom_fields.Checked(cleaned, table=name))
        except DataRuleError as error:
            raise McpToolError(str(error)) from error
    return custom_fields.stored(name, row.pk)


TABLE = {"type": "string", "description": "Name der Tabelle, etwa crm_organizations"}
ID = {"type": "string", "description": "UUID der Zeile"}

TOOLS = [
    McpTool(
        name="custom_fields_describe", title="Zusatzfelder ansehen",
        description="Welche Zusatzfelder (x_…) es an welchen Tabellen gibt - Art, Pflicht, Auswahlen, Verweisziel.",
        input_schema={"type": "object", "properties": {"table": TABLE}},
        handler=describe,
    ),
    McpTool(
        name="custom_fields_get", title="Zusatzfelder einer Zeile lesen",
        description="Die Werte der Zusatzfelder einer Zeile.",
        input_schema={"type": "object", "properties": {"table": TABLE, "id": ID}, "required": ["table", "id"]},
        handler=get_values,
    ),
    McpTool(
        name="custom_fields_set", title="Zusatzfelder einer Zeile setzen",
        description="Werte von Zusatzfeldern setzen: values = {\"x_feld\": wert}; null leert ein Feld. "
                    "Zahl als Zahl, Datum als JJJJ-MM-TT, Ja/Nein als true/false, Auswahl als ihr value, "
                    "Verweis als UUID.",
        input_schema={
            "type": "object",
            "properties": {"table": TABLE, "id": ID, "values": {"type": "object"}},
            "required": ["table", "id", "values"],
        },
        handler=set_values,
        writes=True,
    ),
]
