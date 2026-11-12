"""
Der Rahmen einer Sicherung - ohne zu wissen, was darin steht.

Vorher war das Einlesen eine einzige Funktion von 330 Zeilen, die jedes Modell
der Fachlichkeit beim Namen kannte, und die Liste der Tabellen war ein Literal.
Beides waere mit jedem neuen Modul linear gewachsen.

Jetzt liefert jedes Modul seinen **Beitrag** (`BackupContribution`), und diese
Datei ordnet sie, haelt die Transaktion und raeumt im Fehlerfall auf. Was in
einem Modul passiert, geht sie nichts an.

Das Format bleibt, wie es war: `format`/`version`/`data`/`files`, lesbar fuer
`manage.py import_backup` wie bisher.
"""

import base64
import decimal
import json
import uuid
from typing import Callable, Protocol

from django.db import models, transaction
from django.utils.dateparse import parse_datetime

from core.backend.database.tables import resolve
from core.backend.i18n import tr

FORMAT = "modulstack-backup"

#: Was vor der Umbenennung in jede Sicherung geschrieben wurde.
#:
#: Dieselbe Haltung wie bei `READABLE_VERSIONS` eine Zeile weiter: geschrieben
#: wird **eine** Fassung, gelesen werden **alle**. Ohne diese Zeile waere jede
#: Sicherung, die ein Benutzer vor der Umbenennung exportiert hat, nicht mehr
#: einzulesen - und zwar mit der Meldung, sie sei gar keine Sicherung. Das ist
#: die irreführendste Form von Datenverlust: die Datei ist in Ordnung, nur der
#: Name darin hat sich geaendert.
READABLE_FORMATS = (FORMAT, "textflow-backup")

#: Version 2 unterscheidet sich von 1 nur darin, dass die Dateien neben dem JSON
#: liegen koennen (ZIP) statt als Data-URL darin. Beide werden gelesen.
VERSION = 2
READABLE_VERSIONS = (1, 2)

# Ids die der Browser vor crypto.randomUUID() geschrieben hat sind keine uuids.
# Sie muessen weiter auf dieselbe Zeile zeigen, werden also deterministisch in
# eine uuid gefaltet statt durch eine neue ersetzt.
ID_NAMESPACE = uuid.UUID("6f9619ff-8b86-d011-b42d-00c04fc964ff")


class BackupContribution(Protocol):
    """
    Was ein Modul zur Sicherung beitraegt.

    `order` entscheidet die Reihenfolge beim Schreiben und - umgekehrt - beim
    Loeschen. Innerhalb eines Moduls loest das Modul seine Vorwaertsverweise
    selbst auf; ueber Modulgrenzen hinweg gibt es keine, weil Module einander
    nicht per Fremdschluessel kennen duerfen.
    """

    module: str
    order: int

    def tables(self) -> tuple[str, ...]:
        """Die Namen aus der Registry, die in die Datei sollen."""

    def files(self, user):
        """`(pfad, FieldFile)` je Datei dieses Moduls."""

    def file_stats(self, user) -> tuple[int, int]:
        """
        `(anzahl, bytes)` der Dateien dieses Moduls - fuer die Schaetzung vor dem Export.

        Optional. Wer es nicht liefert, zaehlt als `(0, 0)`. Gezaehlt wird aus
        der Datenbank und nicht von der Platte, damit die Schaetzung auch bei
        Gigabytes sofort da ist.
        """

    def clear(self, user) -> None:
        """Die Zeilen dieses Benutzers loeschen - nur fuer `replace`."""

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        """Schreiben, was in `data` zu diesem Modul gehoert."""


def as_uuid(value):
    if value in (None, ""):
        return None
    try:
        return uuid.UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return uuid.uuid5(ID_NAMESPACE, str(value))


def as_time(value):
    if not value:
        return None
    return parse_datetime(value) if isinstance(value, str) else None


def as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def as_int(value, default=0):
    try:
        return int(float(value))
    except (TypeError, ValueError, OverflowError):  # `1e400` aus einer Datei ist unendlich
        return default


def decode_data_url(value):
    """`data:audio/webm;base64,AAAA...` zurueck in Bytes."""
    if not isinstance(value, str) or "," not in value:
        return None
    header, payload = value.split(",", 1)
    try:
        return base64.b64decode(payload) if ";base64" in header else payload.encode()
    except (ValueError, TypeError):
        return None


def files_from_data_urls(files: list) -> Callable[[str], bytes | None]:
    """Der Dateizugang des Kommandos: alles steckt als Data-URL in der Datei."""
    index = {entry["id"]: entry for entry in files or [] if entry.get("id")}

    def open_file(path: str) -> bytes | None:
        entry = index.get(path)
        return decode_data_url(entry.get("dataUrl")) if entry else None

    return open_file


def check_header(backup: dict) -> None:
    """Wirft `ValueError` mit einem Satz, der in die Oberflaeche darf."""
    if backup.get("format") not in READABLE_FORMATS:
        raise ValueError(
            f"Das ist keine modulstack.app-Sicherung (format={backup.get('format')!r})."
        )
    if as_int(backup.get("version"), 0) > VERSION:
        raise ValueError(
            "Die Sicherung stammt aus einer neueren Version als dieser Import kennt."
        )


def serialize_value(value):
    """Zeilen verlassen das System so, wie der Browser sie gespeichert hat."""
    import datetime

    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime.datetime, datetime.date)):
        return value.isoformat()
    if isinstance(value, models.fields.files.FieldFile):
        return value.name or ""
    # Betraege (`DecimalField`) als Text wie in `/api/db` - `json.dumps` kennt kein `Decimal`.
    if isinstance(value, decimal.Decimal):
        return str(value)
    return value


def export_tables(user):
    """
    Je Tabelle `(name, table, queryset)`, in der Reihenfolge der Beitraege.

    `.iterator()` beim Lesen und nicht `list()`: bei zehntausend Versuchen ist
    das der Unterschied zwischen „laeuft" und „der Server schwillt auf ein
    Gigabyte an". Das macht der Aufrufer, hier wird nur das Queryset gereicht.
    """
    from dataclasses import replace

    from ninja.errors import HttpError

    from core.backend.database.companies import member_ids
    from core.backend.database.db_api import hidden_columns
    from core.backend.registry import TABLES

    for contribution in contributions(user):
        # Ein Beitrag, dessen Zeilen in keiner angemeldeten Tabelle stehen (die Zusatzfelder des
        # Core), liefert sie selbst - in derselben Form `(name, table, queryset)`.
        exporter = getattr(contribution, "export", None)
        if exporter is not None:
            yield from exporter(user)
            continue
        for name in contribution.tables():
            table = TABLES[name]
            # Spalten und Tabellen ohne Leserecht (`read_right`, `read_rights`) fehlen - wie in `/api/db`.
            try:
                hidden = hidden_columns(table, user)
            except HttpError:
                continue
            if hidden:
                table = replace(table, columns=tuple(c for c in table.columns if c not in hidden))
            # Gemeinsame Tabellen ganz: jedes Konto darf sie ohnehin lesen, und
            # eine Sicherung nur der selbst angelegten Zeilen waere eine
            # Chronik mit Loechern.
            queryset = table.model.objects.all() if table.shared else table.model.objects.filter(user=user)
            if table.fixed:
                queryset = queryset.filter(**table.fixed)
            if table.company_scoped:
                # Je Unternehmen (Core 1.3.5): alle Unternehmen des Kontos, gleich welches gerade gewaehlt ist.
                queryset = table.limit_companies(queryset, member_ids(user))
                if table.owns_company:
                    queryset = queryset.select_related("company")
            yield name, table, queryset


def export_files(user):
    """Jede Datei jedes Moduls als `(pfad, FieldFile)`."""
    for contribution in contributions(user):
        yield from contribution.files(user)


def export_file_stats(user) -> tuple[int, int]:
    """`(anzahl, bytes)` ueber alle Module - die Plattform zaehlt nicht selbst."""
    count = size = 0
    for contribution in contributions(user):
        stats = getattr(contribution, "file_stats", None)
        if stats is None:
            continue
        c, b = stats(user)
        count += c or 0
        size += b or 0
    return count, size


def contributions(user=None):
    """
    Die Beitraege, nach `order` sortiert - stabil bei gleichem Wert.

    Mit `user` nur die Module, die eingeschaltet sind und die dieses Konto sehen darf
    (Einstellungen → Gruppen). `/api/account` gehoert dem Core, die Tuer der Module
    (`module_gate.py`) greift dort nicht - ohne diesen Filter exportierte ein Konto ohne
    Freigabe fuer das CRM trotzdem alle gemeinsamen Zeilen und schriebe beim Einspielen
    hinein (Sicherheits-Review 21.10.2026).
    """
    from core.backend.registry import BACKUPS
    from core.backend.registry.access import is_allowed
    from core.backend.registry.state import is_enabled

    found = sorted(BACKUPS, key=lambda c: getattr(c, "order", 100))
    if user is None:
        return found
    allowed = []
    for contribution in found:
        module = getattr(contribution, "module", None) or "core"
        if module == "core" or (is_enabled(module) and is_allowed(user, module)):
            allowed.append(contribution)
    return allowed


def row_to_dict(row, table) -> dict:
    """
    Eine Zeile so, wie die API sie ausliefert - damit der Import sie wiedererkennt.

    Abgeleitete Spalten gehen ueber `column_source`, genau wie in `db_api`:
    die zusammengelegte Aufnahmetabelle fuehrt ihre Datei unter einem anderen
    Namen (`storage_path` in der Datei, `file.name` am Modell). Vorher stand das
    hier als `isinstance(row, Recording)` - die Plattform kannte ein Modell ihres
    Moduls, und beim Herausloesen war genau das die Stelle, die es verriet.
    """
    out = {}
    for column in table.columns:
        source = table.column_source.get(column)
        if source:
            out[column] = serialize_value(resolve(row, source)) or ""
            continue
        out[column] = serialize_value(getattr(row, column, None))
    return out


def restore_atomically(user, data, open_file, *, replace=False) -> dict[str, int]:
    """
    Alles oder nichts, ueber alle Module hinweg.

    Ein halb eingelesenes Skript ist schlimmer als keines, weil es aussieht, als
    haette es geklappt. Dasselbe gilt ueber Modulgrenzen: ein Import, bei dem das
    CRM steht und die Tickets fehlen, waere eine stille Teilwahrheit.

    `transaction.atomic()` rollt Zeilen zurueck, aber `file.save()` schreibt
    Dateien, die davon unberuehrt bleiben - nach einem Rollback laegen Waisen auf
    der Platte. Deshalb fuehren die Beitraege die geschriebenen Pfade mit, und
    hier werden sie im Fehlerfall geloescht.
    """
    from django.core.files.storage import default_storage

    paths: list[str] = []
    written: dict[str, int] = {}

    # Erst die ganze Datei auf Rechte pruefen, dann schreiben - eine Spalte, die das Konto ueber
    # `/api/db` nicht setzen darf, setzt es auch nicht ueber eine Sicherung. Leere Werte zaehlen
    # nicht: die stehen in jeder Sicherung, auch wenn niemand etwas zugeordnet hat.
    check_write_rights(user, data)
    data, dropped = restorable(user, data)
    data = with_companies(user, data)

    from core.backend.database.actor import writing_via

    try:
        with transaction.atomic(), writing_via("restore"):
            # Papierkorb (Core 1.3.8): eine Zeile der Sicherung, die hier im Papierkorb liegt, kommt erst
            # zurueck - sonst legte das Einspielen eine zweite mit derselben Kennung an.
            back = untrash(user, data)
            if replace:
                # Rueckwaerts: was zuletzt geschrieben wuerde, faellt zuerst.
                for contribution in reversed(contributions(user)):
                    contribution.clear(user)

            for contribution in contributions(user):
                written.update(contribution.restore(user, data, open_file, paths))
            if dropped:
                written["Nur lesbar, nicht eingespielt"] = dropped
            if back:
                written["Aus dem Papierkorb geholt"] = back
            return written
    except Exception:
        for path in paths:
            try:
                default_storage.delete(path)
            except OSError:
                # Die Ausnahme unten ist die Nachricht; ein fehlgeschlagenes
                # Aufraeumen darf sie nicht verdecken.
                pass
        raise


def untrash(user, data: dict) -> int:
    """
    Zeilen der Sicherung, die im Papierkorb liegen und die das Konto erreicht, wiederherstellen - die
    Sicherung sagt, dass es sie gibt. Andere (fremde Unternehmen, fremder Besitz) bleiben, wo sie sind.
    """
    from core.backend.database.db_api import base_queryset, writable_table
    from core.backend.database.trash import TrashConflict, restore
    from core.backend.registry import TABLES

    count = 0
    # Zwei Runden: ein Kontakt kommt erst, wenn seine Organisation zurueck ist - gleich, wie die Datei ordnet.
    for _ in range(2):
        for name, rows in (data or {}).items():
            table = TABLES.get(name)
            if table is None or not getattr(table, "trash", False) or not isinstance(rows, list):
                continue
            # Dieselbe Grenze wie der Papierkorb (`/api/trash`): nur Tabellen, in die das Konto schreiben darf.
            if not writable_table(table, user):
                continue
            ids = [as_uuid(row.get("id")) for row in rows if isinstance(row, dict) and row.get("id")]
            found = list(base_queryset(table, user, write=True, trashed=True).filter(pk__in=[i for i in ids if i])
                         .values_list("pk", flat=True))
            if found:
                try:
                    count += restore(table.model, found)
                except TrashConflict:
                    continue
    return count


def restorable(user, data: dict) -> tuple[dict, int]:
    """
    Was ein Konto ohne Adminrecht aus einer Sicherung einspielen darf - und wie viele Zeilen nicht.

    Dieselben Grenzen wie in `/api/db`: Tabellen mit `read_only` (Chronik der Tickets, Herkunft
    der Leads, Pruefungen der Webseiten …) schreibt es dort nicht, also auch nicht ueber eine
    Datei; und `user_id` setzt dort der Server, also steht hier das importierende Konto. Sonst
    stuende eine Zeile „angelegt von Admin X“ da, die ein Teammitglied in die Datei geschrieben
    hat. Ebenso fallen nur lesbare Spalten weg (`Table.readonly`, etwa Kennungen aus einer
    Uebernahme oder Merkmale anderer Module), ausser denen, die das Modul beim Einspielen selbst
    prueft (`Table.restore_checked`). Hier und nicht in jedem Modul, damit es auch fuer das
    naechste Modul gilt.
    Ein Administrator stellt die Datei so wieder her, wie sie ist.
    """
    if user.is_staff:
        return data, 0
    from core.backend.registry import TABLES

    kept, dropped = {}, 0
    for name, rows in data.items():
        table = TABLES.get(name)
        if table is not None and table.read_only:
            dropped += len(rows) if isinstance(rows, list) else 0
            continue
        if isinstance(rows, list):
            drop = table.not_restored() if table is not None else frozenset()
            rows = [{**{k: v for k, v in row.items() if k not in drop}, "user_id": user.pk}
                    if isinstance(row, dict) else row for row in rows]
        kept[name] = rows
    return kept, dropped


def with_companies(user, data: dict) -> dict:
    """
    Je Unternehmen (Core 1.3.5): in Tabellen mit `company_scoped` traegt jede Zeile ein Unternehmen des
    Kontos - das aus der Datei, wenn das Konto dazugehoert, sonst das, in dem es gerade anlegt. Auch
    fuer Administratoren: ein Unternehmen, das es hier nicht gibt, darf keine Zeile tragen. Die
    Beitraege der Module lesen `company_id` aus der Zeile.
    """
    from core.backend.database.companies import restore_company
    from core.backend.registry import TABLES

    out = {}
    for name, rows in data.items():
        table = TABLES.get(name) if isinstance(name, str) else None
        if table is not None and table.owns_company and isinstance(rows, list):
            cache: dict = {}

            def company(value):
                key = str(value) if value not in (None, "") else ""
                if key not in cache:
                    cache[key] = restore_company(user, value)
                return cache[key]

            rows = [{**row, "company_id": company(row.get("company_id"))} if isinstance(row, dict) else row
                    for row in rows]
        out[name] = rows
    return out


def check_write_rights(user, data: dict) -> None:
    """403 fuer die ganze Sicherung, wenn eine Zeile ein geschuetztes Feld setzt (`Table.write_rights`)."""
    from ninja.errors import HttpError

    from core.backend.database.db_api import missing_write_rights
    from core.backend.registry import TABLES

    for contribution in contributions(user):
        for name in contribution.tables():
            table = TABLES.get(name)
            if table is None or not table.write_rights:
                continue
            for row in data.get(name) or []:
                if not isinstance(row, dict):
                    continue
                filled = {key: value for key, value in row.items() if value not in (None, "")}
                missing = missing_write_rights(table, user, filled)
                if missing:
                    raise HttpError(403, tr("Die Sicherung setzt Felder, für die dir das Recht fehlt "
                                            "({name}: {missing}). Nichts wurde eingespielt.",
                                            name=name, missing=", ".join(missing)))


class CoreBackup:
    """
    Was die Plattform zur Sicherung beitraegt: die Konto-Einstellungen.

    `order = 10`, also vor den Modulen. Das ist keine Notwendigkeit - zwischen
    Plattform und Modul gibt es keine Fremdschluessel -, sondern eine Lesbarkeit:
    wer die Datei oeffnet, soll zuerst sehen, wem sie gehoert.
    """

    module = "core"
    order = 10

    def tables(self):
        return ("user_settings", "module_settings")

    def files(self, user):
        # Die Plattform legt heute keine Dateien an; die Aufnahmen gehoeren dem
        # Modul. Ein spaeteres generisches `StoredFile` wuerde hier auftauchen.
        return iter(())

    def clear(self, user) -> None:
        """
        Bewusst ein No-Op, auch bei `mode="replace"`.

        Eine Sicherung, die kein `user_settings` traegt - etwa eine alte Datei
        oder die eines anderen Moduls -, wuerde sonst beim Ersetzen das Design
        und die Helligkeit loeschen. „Alles ersetzen" meint die Daten, nicht die
        Erscheinung des Kontos. Wer sein Design loswerden will, hat dafuer in den
        Einstellungen einen Knopf.
        """

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        from core.backend.platform.models import ModuleSettings, UserSettings

        geschrieben = 0
        for row in data.get("user_settings") or []:
            defaults = {}
            if "theme" in row:
                defaults["theme"] = row.get("theme") or {}
            if row.get("theme_saved_at"):
                defaults["theme_saved_at"] = as_time(row["theme_saved_at"])
            for spalte in ("brightness", "accent", "language"):
                if row.get(spalte):
                    defaults[spalte] = row[spalte]
            UserSettings.objects.update_or_create(user=user, defaults=defaults)
            geschrieben += 1

        module_rows = 0
        for row in data.get("module_settings") or []:
            name = row.get("module")
            if not name:
                continue
            ModuleSettings.objects.update_or_create(
                user=user, module=name, defaults={"values": row.get("values") or {}}
            )
            module_rows += 1

        written = {}
        if geschrieben:
            written["Konto-Einstellungen"] = geschrieben
        if module_rows:
            written["Modul-Einstellungen"] = module_rows
        return written


class CustomFieldsBackup:
    """
    Die Zusatzfelder (Core 1.3.4) in der Sicherung: Definitionen und Werte, als zwei Abschnitte
    `custom_fields` und `custom_field_values`.

    `order = 1000`, also nach allen Modulen: ein Wert haengt an einer Zeile eines Moduls und wird
    erst geschrieben, wenn es sie gibt. Hinaus geht nur, was das Konto auch ueber `/api/db` liest:
    Felder der Tabellen, die es lesen darf, und Werte der Zeilen, die es sieht - nur von Tabellen,
    deren Modul selbst in dieser Sicherung steht. Herein kommen Definitionen nur von einem
    Administrator (wie unter Einstellungen → Zusatzfelder), Werte nur an Zeilen, die das Konto
    sieht und in Tabellen, die es schreiben darf - geprueft wie in `/api/db` (`custom_fields.clean`).
    """

    module = "core"
    order = 1000

    def tables(self):
        return ()

    def _tables(self, user) -> list[str]:
        from core.backend.database import custom_fields

        names = {name for contribution in contributions(user) for name in contribution.tables()}
        return [name for name in custom_fields.customizable_names()
                if name in names and custom_fields.readable(name, user)]

    def export(self, user):
        from core.backend.database.db_api import base_queryset
        from core.backend.database.tables import Table
        from core.backend.platform.models import CustomField, CustomFieldValue

        names = self._tables(user)
        definitions = Table(CustomField, ("table", "name", "label_de", "label_en", "kind", "required", "position",
                                          "in_list", "options"))
        yield "custom_fields", definitions, CustomField.objects.filter(table__in=names).order_by("table", "position")

        from django.db.models import Q

        from core.backend.registry import TABLES

        from core.backend.database.companies import ALL, selecting

        # Je Tabelle nur die Zeilen, die das Konto sieht - dieselbe Grenze wie `/api/db`, ueber alle
        # Unternehmen des Kontos (wie die Zeilen selbst, `export_tables`).
        condition = Q()
        with selecting(ALL):
            for name in names:
                condition |= Q(field__table=name, row_id__in=base_queryset(TABLES[name], user).values("pk"))
        queryset = CustomFieldValue.objects.filter(condition) if names else CustomFieldValue.objects.none()
        values = Table(CustomFieldValue, ("table", "field", "row_id", "value_text", "value_num", "value_date",
                                          "value_bool"), column_source={"table": "field.table", "field": "field.name"})
        yield "custom_field_values", values, queryset.select_related("field").order_by("id")

    def files(self, user):
        return iter(())

    def clear(self, user) -> None:
        """Nichts: die Werte gehen mit ihren Zeilen (`custom_fields.on_row_deleted`), Felder bleiben."""

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        from core.backend.database import custom_fields
        from core.backend.database.db_api import base_queryset
        from core.backend.database.errors import DataRuleError
        from core.backend.platform.models import CustomField
        from core.backend.registry import TABLES

        written: dict[str, int] = {}
        definitions = data.get("custom_fields") or []
        if user.is_staff and definitions:
            specs = [{k: v for k, v in row.items() if k in ("table", "name", "label_de", "label_en", "kind",
                                                              "required", "in_list", "options")}
                     for row in definitions if isinstance(row, dict)]
            try:
                result = custom_fields.import_definitions(specs)
            except DataRuleError as exc:
                raise ValueError(str(exc)) from exc
            if result["created"] or result["updated"]:
                written["Zusatzfelder"] = result["created"] + result["updated"]
            # Das benennende Feld einer eigenen Tabelle gibt es erst jetzt (`CustomTablesBackup` laeuft vorher).
            from core.backend.database.custom_tables import restore_title_fields

            restore_title_fields(data.get("custom_tables") or [])

        # Schreiben wie in `/api/db`: nicht `read_only`, und bei Gruppen je Tabelle (`Table.access`) mit Schreibrecht.
        allowed = {name for name in self._tables(user) if custom_fields.writable(name, user)}
        fields = {(f.table, f.name): f for f in CustomField.objects.filter(table__in=allowed)}
        by_row: dict[tuple, dict] = {}
        for row in data.get("custom_field_values") or []:
            if not isinstance(row, dict):
                continue
            field = fields.get((row.get("table"), row.get("field")))
            row_id = as_uuid(row.get("row_id"))
            if field is None or row_id is None:
                continue
            value = row.get(custom_fields.column_of(field.kind))
            by_row.setdefault((field.table, row_id), {})[field.name] = value
        count = 0
        for (name, row_id), custom in by_row.items():
            if not base_queryset(TABLES[name], user).filter(pk=row_id).exists():
                continue
            try:
                cleaned = custom_fields.clean(name, custom, user, creating=False, team=False)
            except DataRuleError as exc:
                raise ValueError(str(exc)) from exc
            custom_fields.write(row_id, cleaned)
            count += len(cleaned)
        if count:
            written["Werte der Zusatzfelder"] = count
        return written


class CustomTablesBackup:
    """
    Die eigenen Tabellen (Core 1.3.4, Stufe 4) in der Sicherung: Definitionen (`custom_tables`) und
    Datensaetze (`custom_records`); die Felder und Werte bringt `CustomFieldsBackup` danach mit - die
    Tabellen nennt `tables()`, also nimmt jener sie auf.

    `order = 990`: nach den Modulen (ein Verweis aus einer eigenen Tabelle zeigt auf deren Zeilen),
    vor den Zusatzfeldern (deren Werte haengen an den Datensaetzen). Hinaus geht, was das Konto lesen
    darf (`Table.access`); herein kommen Definitionen nur von einem Administrator, Datensaetze nur in
    Tabellen, in die das Konto schreiben darf. Eine Zeile, die es schon gibt, bleibt; eine neue
    behaelt ihre Nummer, wenn sie frei ist und ein Administrator einspielt, sonst bekommt sie die
    naechste. `clear` tut nichts - „Alles ersetzen“ loescht keine Datensaetze, die ein Team pflegt.
    """

    module = "core"
    order = 990

    def tables(self):
        from core.backend import registry
        from core.backend.database.custom_tables import ensure_current

        ensure_current()
        return registry.dynamic_table_names()

    def _readable(self, user):
        from core.backend.database import custom_fields
        from core.backend.platform.models import CustomTable

        return [d for d in CustomTable.objects.all() if custom_fields.readable(d.name, user)]

    def export(self, user):
        from core.backend.database.custom_tables import PACKAGE_KEYS
        from core.backend.database.tables import Table
        from core.backend.platform.models import CustomRecord, CustomTable

        self.tables()
        definitions = self._readable(user)
        # Welche Gruppen lesen und schreiben, sieht nur ein Administrator (er allein spielt sie auch ein).
        keys = PACKAGE_KEYS if user.is_staff else tuple(k for k in PACKAGE_KEYS
                                                         if k not in ("read_groups", "write_groups"))
        yield "custom_tables", Table(CustomTable, keys), CustomTable.objects.filter(
            pk__in=[d.pk for d in definitions])
        records = Table(CustomRecord, ("id", "table", "number", "display_id", "user_id", "company_id", "created_at",
                                       "updated_at"), column_source={"table": "table.name"})
        from django.db.models import Q

        from core.backend.database.companies import member_ids

        # Tabellen je Unternehmen (Core 1.3.5): nur Datensaetze der Unternehmen des Kontos.
        shared = [d for d in definitions if not d.per_company]
        per_company = [d for d in definitions if d.per_company]
        condition = Q(table__in=shared) | Q(table__in=per_company, company_id__in=member_ids(user))
        yield "custom_records", records, CustomRecord.objects.filter(condition).select_related(
            "table").order_by("table__name", "number")

    def files(self, user):
        return iter(())

    def clear(self, user) -> None:
        """Nichts - siehe oben."""

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        from django.db.models import Max

        from core.backend.database import custom_fields
        from core.backend.database.custom_tables import (PACKAGE_KEYS, compose, ensure_current, reserve_number,
                                                         save_definition)
        from core.backend.database.errors import DataRuleError
        from core.backend.platform.models import CustomRecord, CustomTable

        written: dict[str, int] = {}
        definitions = [row for row in data.get("custom_tables") or [] if isinstance(row, dict)]
        if user.is_staff and definitions:
            count = 0
            for row in definitions:
                spec = {k: v for k, v in row.items() if k in PACKAGE_KEYS and k != "title_field"}
                existing = CustomTable.objects.filter(name=spec.get("name")).first() \
                    if isinstance(spec.get("name"), str) else None
                if existing is not None:
                    spec.pop("name", None)
                try:
                    save_definition(spec, existing=existing)
                except DataRuleError as exc:
                    raise ValueError(str(exc)) from exc
                count += 1
            written["Eigene Tabellen"] = count
        ensure_current(force=True)

        by_name = {d.name: d for d in CustomTable.objects.all() if custom_fields.writable(d.name, user)}
        count = 0
        for row in data.get("custom_records") or []:
            if not isinstance(row, dict):
                continue
            definition = by_name.get(row.get("table"))
            pk = as_uuid(row.get("id"))
            if definition is None or pk is None or CustomRecord.objects.filter(pk=pk).exists():
                continue
            from core.backend.database.companies import first_company, restore_company

            # Das Unternehmen aus der Datei, wenn das Konto dazugehoert - sonst das, in dem es anlegt.
            company = restore_company(user, row.get("company_id")) or str(first_company().pk)
            record = CustomRecord(id=pk, table=definition, user=user, company_id=company)
            wanted = as_int(row.get("number"), 0)
            # Mit Kurzzeichen des Unternehmens zaehlt eine Tabelle „je Unternehmen“ in eigenem Kreis (Core 1.3.8).
            from core.backend.database.companies import number_prefix
            from core.backend.platform.models import CustomTableCounter

            own = number_prefix(company) if definition.per_company else ""
            same_circle = CustomRecord.objects.filter(table=definition, **({"company_id": company} if own else {}))
            if user.is_staff and 0 < wanted <= 2_147_483_647 and not same_circle.filter(number=wanted).exists():
                record.number = wanted
                record.display_id = own + compose(definition.prefix, wanted)
                highest = same_circle.aggregate(m=Max("number"))["m"] or 0
                if own:
                    CustomTableCounter.objects.get_or_create(table=definition, company_id=company)
                    CustomTableCounter.objects.filter(table=definition, company_id=company,
                                                      counter__lt=max(wanted, highest)).update(counter=max(wanted, highest))
                else:
                    CustomTable.objects.filter(pk=definition.pk, counter__lt=max(wanted, highest)).update(
                        counter=max(wanted, highest))
            else:
                record.number = reserve_number(definition.pk, company if own else None)
                record.display_id = own + compose(definition.prefix, record.number)
            record.save(force_insert=True)
            count += 1
        if count:
            written["Datensätze eigener Tabellen"] = count
        return written


class TermOverridesBackup:
    """
    Die eigenen Begriffe der Oberflaeche (Core 1.3.4, Einstellungen → Begriffe) als Abschnitt
    `term_overrides` - je Zeile Schluessel, Sprache, Text.

    Hinaus geht es fuer jedes Konto (lesen darf ohnehin jeder, `terms_api.py`), herein nur von einem
    Administrator und mit derselben Pruefung wie in den Einstellungen (`terms_api.clean_changes`).
    „Alles ersetzen“ meint die Daten, nicht die Woerter der Instanz: `clear` laesst sie stehen.
    """

    module = "core"
    order = 20

    def tables(self):
        return ()

    def export(self, user):
        from core.backend.database.tables import Table
        from core.backend.platform.models import TermOverride

        yield "term_overrides", Table(TermOverride, ("key", "lang", "text")), TermOverride.objects.order_by("key", "lang")

    def files(self, user):
        return iter(())

    def clear(self, user) -> None:
        """Nichts - siehe oben."""

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        from ninja.errors import HttpError

        from core.backend.platform.terms_api import apply, clean_changes

        rows = data.get("term_overrides") or []
        if not user.is_staff or not rows:
            return {}
        changes: dict[str, dict] = {}
        for row in rows:
            if isinstance(row, dict) and row.get("text"):
                changes.setdefault(row.get("lang"), {})[row.get("key")] = row.get("text")
        try:
            count = apply(clean_changes(changes))
        except HttpError as exc:
            raise ValueError(str(exc)) from exc
        return {"Begriffe": count} if count else {}
