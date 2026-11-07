"""
Was jede Übernahme aus dem Spiegel braucht (Nummern Stufe 4, CRM 0.7) - für `leistungen.nocodb`,
`projekte.nocodb` und `tickets.nocodb`, über `crm/public`.

Die drei Erweiterungen dürfen nicht voneinander importieren; was sie gemeinsam haben, steht darum
hier: der Bericht (`TakeoverReport`, `write_takeover_report`), Werte aus NocoDB lesen (`text`,
`as_int`, `as_date`, `as_moment`), Konten nach Namen finden (`UserFinder`) und die Zeilen einer
gespiegelten Tabelle - oder eine Meldung, wenn der Spiegel aus ist (`takeover_records`).
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime

from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.i18n import tr

from .mirror import mirror_module, mirrored_records

EXAMPLES = 5


class TakeoverError(Exception):
    """Die Übernahme kann nicht laufen - die Meldung sagt, warum (für den Befehl)."""


@dataclass
class TakeoverReport:
    created: list = field(default_factory=list)
    updated: list = field(default_factory=list)
    unchanged: int = 0
    #: `[(zeile, grund)]` - nicht übernommen.
    skipped: list = field(default_factory=list)
    #: Hinweise, gezählt (`{text: anzahl}`) - was angenommen oder leer gelassen wurde.
    notes: Counter = field(default_factory=Counter)
    #: Spalten, die es gab, aber nicht übernommen wurden (`{"Tabelle: Spalte": anzahl zeilen}`).
    unused: Counter = field(default_factory=Counter)
    #: `[(zeile, name, organisation)]` - über einen Namen zugeordnet, zum Nachsehen.
    matched: list = field(default_factory=list)

    def columns(self, data: dict, known: set, table: str) -> None:
        """Spalten mit Wert, die nicht übernommen werden, zählen."""
        for key, value in data.items():
            if key not in known and value not in (None, "", [], {}):
                self.unused[f"{table}: {key}"] += 1


def write_takeover_report(out, style, name: str, report: TakeoverReport) -> None:
    """Der Bericht eines Befehls: Zahlen, Beispiele, alles Übersprungene, Hinweise."""
    out(style.MIGRATE_HEADING(name))
    out(tr("Neu: {created} · aktualisiert: {updated} · unverändert: {unchanged} · übersprungen: {skipped}",
           created=len(report.created), updated=len(report.updated), unchanged=report.unchanged,
           skipped=len(report.skipped)))
    for label, items in ((tr("Neu"), report.created), (tr("Aktualisiert"), report.updated)):
        for line in items[:EXAMPLES]:
            out(f"  {label}: {line}")
        if len(items) > EXAMPLES:
            out("  " + tr("… und {count} weitere", count=len(items) - EXAMPLES))
    for line, reason in report.skipped:
        out(style.WARNING(tr("  Nicht übernommen: {row} - {reason}", row=line, reason=reason)))
    for line, name_, organization in report.matched:
        out(tr("  Über den Namen zugeordnet: {row} - {name} → {organization}", row=line, name=name_,
               organization=organization))
    for note, count in sorted(report.notes.items()):
        out(f"  {note} ({count}×)")
    for column, count in sorted(report.unused.items()):
        out(tr("  Spalte nicht übernommen: {column} ({count} Zeilen)", column=column, count=count))


def takeover_records(table: str) -> list[dict]:
    """Die Zeilen einer gespiegelten Tabelle (`mirrored_records`) - oder `TakeoverError`, wenn der Spiegel aus ist."""
    rows = mirrored_records(table)
    if rows is None:
        raise TakeoverError(tr("Der NocoDB-Spiegel des CRM ist aus - erst die Erweiterung {name} einschalten.",
                               name=mirror_module() or "crm.nocodb"))
    return rows


def text(value) -> str:
    """Ein Wert als Text ohne doppelte Leerzeichen - leer bleibt leer."""
    return " ".join(str(value).split()) if value not in (None, "") else ""


def as_int(value):
    if isinstance(value, bool):
        return None
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def as_date(value):
    raw = text(value)[:10]
    try:
        return date.fromisoformat(raw) if raw else None
    except ValueError:
        return None


def as_moment(value):
    """`2026-08-17 20:01:02+00:00` aus NocoDB als Zeitpunkt - oder `None`."""
    raw = text(value)
    if not raw:
        return None
    try:
        moment = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return moment if timezone.is_aware(moment) else timezone.make_aware(moment, timezone.utc)


class UserFinder:
    """Konten nach Namen: voller Name, Anmeldename oder E-Mail - nur ein eindeutiger Treffer zählt."""

    def __init__(self):
        self.index: dict[str, set] = {}
        for user in get_user_model().objects.filter(is_active=True):
            for key in (user.get_full_name(), user.get_username(), user.email):
                key = text(key).lower()
                if key:
                    self.index.setdefault(key, set()).add(user.pk)

    def find(self, name: str):
        hits = self.index.get(text(name).lower(), set())
        return next(iter(hits)) if len(hits) == 1 else None
