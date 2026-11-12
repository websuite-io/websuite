"""
Import aus CSV, Excel und vCard (Core 1.3.8) - `/api/imports`.

Ein Modul meldet an, was importierbar ist (`register_import`, `registry.ImportTarget`); der Core
liest die Datei (`tabular.py`), schlaegt die Zuordnung der Spalten vor, prueft jede Zeile und
schreibt ueber die Funktionen des Moduls - also ueber dieselben Pruefungen wie die API
(`DataRuleError`, Rechte der Tabelle, Zusatzfelder aus Core 1.3.4). Jeder Weg prueft gleich.

    GET  /api/imports                     was das Konto importieren darf
    POST /api/imports/<name>/analyze      Datei -> Spalten, erste Zeilen, Vorschlag der Zuordnung
    POST /api/imports/<name>/run          Datei + Zuordnung + Umgang mit Dubletten (+ Probe)

- **Ohne Ablage:** die Datei kommt bei jedem Schritt mit und wird nie gespeichert.
- **Probe-Lauf** (`dry_run`): derselbe Lauf in einer Transaktion, die am Ende zurueckgerollt wird -
  der Bericht ist genau der des echten Laufs, nur entsteht nichts (auch keine Ereignisse: die gehen
  erst nach dem Commit hinaus). Geprueft werden die ersten `DRY_RUN_ROWS` Zeilen; der Bericht sagt
  es (`limited`, `checked`).
- **Regeln ohne Code** (Pflichtfelder, Pruefregeln der Zusatzfelder) gelten fuer jede Zeile wie in
  `/api/db` - auch wenn kein Zusatzfeld zugeordnet ist.
- **Massen-Ereignisse:** das Modul haelt sie in `session` zurueck (das CRM: `signals.importing()` -
  keine Webhooks „angelegt“ je Zeile); der Lauf steht einmal im Ereignisspeicher.
- **Dubletten** nach dem Schluessel des Moduls (`find`): `skip` (Vorgabe) ueberspringt, `update`
  ergaenzt die gefundene Zeile (nur leere Felder), `create` legt trotzdem an.
- **Fehler je Zeile:** eine falsche Zeile haelt die anderen nicht auf (Savepoint je Zeile).
- **Bremse:** echte Laeufe 30 je Stunde und Konto, Probe und Analyse 300 - ein Datenweg, kein Werkzeug
  fuer Massenabfragen. Demo-Konten duerfen importieren (`demo_gate.WRITABLE`), mit kleinerer Bremse
  (5 und 50) und hoechstens `DEMO_ROWS` Zeilen je Datei.
- **Protokoll:** jeder echte Lauf steht im Ereignisspeicher (`core.import`, nur Zahlen).
"""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import timedelta

from django.db import transaction
from ninja import Router
from ninja.errors import HttpError

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from . import tabular
from .uploads import upload_limit

router = Router()

MAX_BYTES = 5 * 1024 * 1024
SAMPLE = 20
REPORT_ROWS = 500
RUN_LIMIT, CHECK_LIMIT = 30, 300
#: Ein Probe-Lauf prueft hoechstens so viele Zeilen - er ist ein Blick, kein zweiter Import.
DRY_RUN_ROWS = 1000
#: Auf einer Demo (Demo-Konten, `demo_locked`): kleinere Bremse und kleinere Dateien.
DEMO_RUN_LIMIT, DEMO_CHECK_LIMIT, DEMO_ROWS = 5, 50, 200
MODES = ("skip", "update", "create")


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text or "").lower())
    text = text.replace("ß", "ss")
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in text if not unicodedata.combining(c)))


def _target(name: str, user):
    """Das Ziel, wenn das Modul an ist, das Konto es sieht und in die Tabelle schreiben darf - sonst 404/403."""
    from core.backend.database.db_api import check_access
    from core.backend.registry import IMPORTS, TABLE_OWNERS, TABLES

    from .module_gate import module_usable

    target = IMPORTS.get(name)
    if target is None or not module_usable(user, target.module):
        raise HttpError(404, tr("Diesen Import gibt es nicht."))
    table = TABLES.get(target.table)
    if table is None or not module_usable(user, TABLE_OWNERS.get(target.table)):
        raise HttpError(404, tr("Diesen Import gibt es nicht."))
    check_access(table, user, write=True)
    if table.read_only:
        raise HttpError(403, tr("In diese Tabelle darfst du nicht schreiben."))
    # Wie `/api/db`: ohne Leserecht an der Tabelle kein Import (403 aus `hidden_columns`).
    hidden_columns(table, user)
    return target, table


def hidden_columns(table, user) -> set[str]:
    from core.backend.database.db_api import hidden_columns as hidden

    return hidden(table, user)


def _custom_fields(target, user) -> list:
    """Die Zusatzfelder der Tabelle, die sich zuordnen lassen - ohne berechnete."""
    from core.backend.database import custom_fields

    if custom_fields.customizable(target.table) is None or not custom_fields.writable(target.table, user):
        return []
    return [f for f in custom_fields.fields_for(target.table) if not custom_fields.is_computed(f)]


def _fields(target, user) -> list[dict]:
    """
    Die Felder, denen sich eine Spalte zuordnen laesst - ohne die, die das Konto in `/api/db` weder sehen
    (`Table.read_rights`) noch schreiben duerfte (`Table.write_rights`): ein Import prueft wie jeder andere Weg.
    """
    from core.backend.database import custom_fields
    from core.backend.database.db_api import missing_write_rights
    from core.backend.registry import TABLES

    table = TABLES.get(target.table)
    blocked = set()
    if table is not None:
        blocked = hidden_columns(table, user) | set(missing_write_rights(table, user, {f.key: "" for f in target.fields}))
    fields = [{"key": f.key, "label": f.label, "required": f.required} for f in target.fields if f.key not in blocked]
    for field in _custom_fields(target, user):
        fields.append({"key": field.name, "label": custom_fields.label_of(field), "required": False, "custom": True})
    return fields


def suggest(headers: list[str], target, user) -> dict[str, str]:
    """Spalte -> Feld, wo der Name passt (Schluessel, Aliase, Beschriftung eines Zusatzfelds); jedes Feld einmal."""
    wanted: dict[str, str] = {}
    for field in target.fields:
        for name in (field.key, *field.aliases):
            wanted.setdefault(_norm(name), field.key)
    for field in _custom_fields(target, user):
        wanted.setdefault(_norm(field.label_de), field.name)
        wanted.setdefault(_norm(field.label_en), field.name)
        wanted.setdefault(_norm(field.name), field.name)
    out, used = {}, set()
    for index, header in enumerate(headers):
        key = wanted.get(_norm(header))
        if key and key not in used:
            out[str(index)] = key
            used.add(key)
    return out


def _file(request) -> tuple[list[str], list[list[str]], str]:
    upload = request.FILES.get("file")
    if upload is None:
        raise HttpError(400, tr("Keine Datei."))
    if upload.size > MAX_BYTES:
        raise HttpError(400, tr("Höchstens {max} MB je Datei.", max=MAX_BYTES // (1024 * 1024)))
    data = upload.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HttpError(400, tr("Höchstens {max} MB je Datei.", max=MAX_BYTES // (1024 * 1024)))
    try:
        headers, rows = tabular.read_table(upload.name or "", data)
    except tabular.TableError as error:
        raise HttpError(400, str(error))
    return headers, rows, tabular.kind_of(upload.name or "")


def _brake(user, kind: str, limit: int) -> None:
    from core.backend.accounts import throttle

    if throttle.too_often(f"import-{kind}:{user.pk}", limit, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Importe in kurzer Zeit - bitte später noch einmal."))


@router.get("")
def list_imports(request):
    """Die Importe, die das Konto nutzen darf (eingeschaltetes Modul, Schreibrecht in der Tabelle)."""
    from core.backend.registry import IMPORTS

    out = []
    for name in list(IMPORTS):
        try:
            target, _ = _target(name, request.user)
        except HttpError:
            continue
        out.append({"name": name, "module": target.module, "label": target.label,
                    "duplicate_key": target.duplicate_key, "fields": _fields(target, request.user)})
    return {"items": out}


def _limits(user) -> tuple[int, int, int | None]:
    """(echte Laeufe, Probe und Analyse je Stunde, Zeilen je Datei oder `None`) - Demo-Konten weniger."""
    from .demo import demo_locked

    if demo_locked(user):
        return DEMO_RUN_LIMIT, DEMO_CHECK_LIMIT, DEMO_ROWS
    return RUN_LIMIT, CHECK_LIMIT, None


def _check_rows(rows: list, most: int | None) -> None:
    if most is not None and len(rows) > most:
        raise HttpError(400, tr("Höchstens {max} Zeilen je Datei.", max=most))


@router.post("/{name}/analyze")
@upload_limit(MAX_BYTES)
def analyze(request, name: str):
    target, _ = _target(name, request.user)
    _, check_limit, most = _limits(request.user)
    _brake(request.user, "check", check_limit)
    headers, rows, kind = _file(request)
    _check_rows(rows, most)
    return {"kind": kind, "headers": headers, "sample": rows[:SAMPLE], "total": len(rows),
            "fields": _fields(target, request.user), "mapping": suggest(headers, target, request.user),
            "duplicate_key": target.duplicate_key}


def _mapping(raw, headers: list[str], allowed: set[str]) -> dict[int, str]:
    try:
        mapping = json.loads(raw or "{}")
    except (TypeError, ValueError):
        raise HttpError(400, tr("Die Zuordnung der Spalten ist ungültig."))
    if not isinstance(mapping, dict):
        raise HttpError(400, tr("Die Zuordnung der Spalten ist ungültig."))
    out: dict[int, str] = {}
    for column, field in mapping.items():
        if field in (None, ""):
            continue
        if not str(column).isdigit() or int(column) >= len(headers) or field not in allowed:
            raise HttpError(400, tr("Die Zuordnung der Spalten ist ungültig."))
        if field in out.values():
            raise HttpError(400, tr("Ein Feld ist zwei Spalten zugeordnet."))
        out[int(column)] = field
    if not out:
        raise HttpError(400, tr("Keine Spalte ist einem Feld zugeordnet."))
    return out


def run_rows(target, user, rows: list[list[str]], mapping: dict[int, str], *, mode: str) -> dict:
    """Die Zeilen schreiben - jede in einem Savepoint; der Aufrufer haelt die Transaktion."""
    from core.backend.database import custom_fields
    from core.backend.database.actor import acting_as

    custom_by_name = {f.name: f for f in _custom_fields(target, user)}
    rules = custom_fields.customizable(target.table) is not None
    required = [f for f in target.fields if f.required]
    counts = {"created": 0, "updated": 0, "skipped": 0, "failed": 0}
    report: list[dict] = []

    def note(entry: dict) -> None:
        if len(report) < REPORT_ROWS:
            report.append(entry)

    from contextlib import nullcontext

    with acting_as(user, via="import"), (target.session(user) if target.session else nullcontext()):
        for number, row in enumerate(rows, start=2):  # Zeile 1 ist der Kopf - wie in Excel gezaehlt
            values = {field: row[column].strip() for column, field in mapping.items() if row[column].strip()}
            plain = {k: v for k, v in values.items() if k not in custom_by_name}
            custom = {k: v for k, v in values.items() if k in custom_by_name}
            missing = [f for f in required if not plain.get(f.key)]
            if missing:
                counts["failed"] += 1
                note({"row": number, "status": "failed", "field": missing[0].key,
                      "message": tr("Pflichtfeld fehlt.")})
                continue
            try:
                with transaction.atomic():
                    prepared = target.prepare(plain, user)
                    duplicate = target.find(prepared, user)
                    if duplicate and mode == "skip":
                        counts["skipped"] += 1
                        note({"row": number, "status": "skipped", "duplicate": duplicate})
                        continue
                    existing = duplicate["id"] if duplicate and mode == "update" else None
                    # Immer geprueft, auch ohne zugeordnetes Zusatzfeld: Pflichtfelder und Pruefregeln
                    # der Tabelle gelten wie in `/api/db` (`custom_fields.write` wendet sie an).
                    cleaned = custom_fields.prepare(target.table, custom, user, creating=existing is None) \
                        if rules else {}
                    if existing is not None and cleaned:
                        # Ergaenzen heisst: nur leere Zusatzfelder fuellen.
                        have = custom_fields.stored(target.table, existing)
                        for field in list(cleaned):
                            if have.get(field.name) not in (None, ""):
                                del cleaned[field]
                    result = target.write(prepared, user, existing)
                    if rules:
                        custom_fields.write(result["id"], cleaned)
            except DataRuleError as error:
                counts["failed"] += 1
                note({"row": number, "status": "failed", "message": str(error)[:300]})
                continue
            action = result.get("action", "created")
            counts[action] = counts.get(action, 0) + 1
            entry = {"row": number, "status": action, "id": str(result.get("id")), "label": result.get("label", "")}
            if duplicate:
                entry["duplicate"] = duplicate
            note(entry)
    return {"counts": counts, "rows": report, "total": len(rows), "truncated": len(rows) > REPORT_ROWS}


@router.post("/{name}/run")
@upload_limit(MAX_BYTES)
def run(request, name: str):
    target, _ = _target(name, request.user)
    dry_run = request.POST.get("dry_run") in ("1", "true", "yes")
    run_limit, check_limit, most = _limits(request.user)
    _brake(request.user, "check" if dry_run else "run", check_limit if dry_run else run_limit)
    mode = request.POST.get("duplicates") or "skip"
    if mode not in MODES:
        raise HttpError(400, tr("Unbekannter Umgang mit Dubletten {mode}.", mode=repr(mode)))
    headers, rows, kind = _file(request)
    _check_rows(rows, most)
    allowed = {f["key"] for f in _fields(target, request.user)}
    mapping = _mapping(request.POST.get("mapping"), headers, allowed)
    checked = rows[:DRY_RUN_ROWS] if dry_run else rows
    with transaction.atomic():
        result = run_rows(target, request.user, checked, mapping, mode=mode)
        if dry_run:
            transaction.set_rollback(True)
    result["dry_run"] = dry_run
    if dry_run and len(rows) > len(checked):
        # Der Bericht sagt, dass nur der Anfang geprueft ist - die Zahlen gelten fuer diese Zeilen.
        result.update({"total": len(rows), "checked": len(checked), "limited": True})
    if not dry_run:
        from . import event_log

        event_log.record("core.import", source="core", subject_type="core.import", subject_id=name,
                         actor=request.user, properties={"kind": kind, "rows": len(rows), **result["counts"]})
    return result
