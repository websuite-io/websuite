"""
Die Projekte **einmal** auf das ID-Schema umstellen (Nummern Stufe 2, CRM 0.7).

Bis dahin zaehlte `PR{n}` je Organisation (`O13418PR1`, `O13418PR2`, bei der naechsten wieder
`PR1`). Jetzt zaehlt es ueber alle, mit dem Produkt davor: `O13418P1PR4`. Das Umstellen

- nummeriert alle Projekte in der Reihenfolge ihres Anlegens neu (`PR1`, `PR2` …);
- setzt das Produkt eines Projekts ohne Produkt, wenn alle seine Leistungen dasselbe haben (das
  weiss die Erweiterung `projekte.leistungen`); sonst bleibt es ohne;
- schickt je Projekt `project_renumbered` (`project_id`, `old`, `new` - die Kennungen davor und
  danach), damit andere ihre gespeicherten Nummern umschreiben - die Tickets an Projekten ziehen so
  mit (`O13418PR1T2` -> `O13418PR4T2`);
- schickt zum Schluss einmal `projects_renumbered`: die Erweiterung `projekte.tickets` haengt dann
  die Tickets ohne Projekt an das Projekt „Support“ ihrer Organisation und gibt Tickets, deren
  Nummer nicht mit ihrem Projekt beginnt, eine Nummer darunter.

Ein Empfaenger gibt `{was: anzahl}` zurueck; das steht im Bericht. Die Projekte werden
**nacheinander** umgezogen, jedes auf eine Kennung, die in dem Moment frei ist - so stossen die
Nummern der Tickets (`display_id` eindeutig) nicht zusammen. Ein Ring geht ueber eine Kennung auf
Zeit.

Ohne `updated_at` zu bewegen: es ist keine Aenderung durch einen Menschen. Danach steht ein Merker
in `DATA_DIR/projekte_nummern.json`; ein zweites Umstellen braucht `again=True`.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.dispatch import Signal
from django.utils import timezone

from core.backend.i18n import tr

from . import products
from .models import Project, ProjectCounter, compose, lock_counter

#: Das Kurzzeichen eines Unternehmens vor der Nummer (Core 1.3.5, Stufe 6).
COMPANY_PREFIX = re.compile(r"^[A-Z0-9]{2,6}-")

#: Ein Projekt hat eine neue Kennung. Argumente: `project_id` (str), `old`, `new` (`O5PR2`,
#: `O10012P1PR7`). In der Transaktion des Umstellens; wirft ein Empfaenger, wird nichts umgestellt.
project_renumbered = Signal()
#: Alle Projekte sind umgestellt - einmal, am Ende, in derselben Transaktion. Keine Argumente.
projects_renumbered = Signal()

MARKER = "projekte_nummern.json"


class RenumberError(Exception):
    """Etwas, das man dem Menschen am Befehl zeigen kann."""


@dataclass
class Plan:
    #: `[(project_id, name, alt, neu)]` - nur, wer sich aendert, in der neuen Reihenfolge.
    changes: list = field(default_factory=list)
    #: `[(project_id, name, produkt_id)]` - Projekte, die ihr Produkt aus ihren Leistungen bekommen.
    products: list = field(default_factory=list)
    unchanged: int = 0
    total: int = 0
    #: Die hoechste Nummer danach - dort zaehlt der Zaehler weiter.
    highest: int = 0


def plan() -> Plan:
    """Was `renumber()` aendern wuerde - ohne etwas zu aendern."""
    rows = list(Project.all_objects.select_related("organization").order_by("created_at", "number", "pk"))
    provider = products.provider()
    derived = {}
    if provider is not None:
        without = [str(p.pk) for p in rows if not p.product_id]
        derived = {str(k): v for k, v in (provider.products_of_projects(without) or {}).items() if v}
    result = Plan(total=len(rows), highest=len(rows))
    for number, project in enumerate(rows, start=1):
        product_id = project.product_id or derived.get(str(project.pk))
        if product_id and not project.product_id:
            result.products.append((str(project.pk), project.name, str(product_id)))
        product = (provider.product_number(product_id) or "") if (provider is not None and product_id) else ""
        organization = project.organization.display_id if project.organization_id and project.organization else ""
        # Das Kurzzeichen eines Unternehmens vorn (Stufe 6) bleibt stehen.
        found = COMPANY_PREFIX.match(project.display_id or "")
        new = (found.group(0) if found else "") + compose(organization, product, number)
        if new == project.display_id and project.number == number:
            result.unchanged += 1
        else:
            result.changes.append((str(project.pk), project.name, project.display_id, new))
    return result


def _moves(changes: list) -> list:
    """`[(project_id, alt, neu)]` in einer Reihenfolge, in der jede neue Kennung gerade frei ist."""
    holder = {display: str(pk) for pk, display in Project.all_objects.values_list("pk", "display_id") if display}
    pending = {pk: (old, new) for pk, _, old, new in changes}
    moves = []
    while pending:
        progressed = False
        for pk, (old, new) in list(pending.items()):
            if holder.get(new, pk) != pk:
                continue
            moves.append((pk, old, new))
            if holder.get(old) == pk:
                del holder[old]
            holder[new] = pk
            del pending[pk]
            progressed = True
        if not progressed:
            # Ein Ring: ein Projekt erst auf eine Kennung auf Zeit, die niemand hat.
            pk, (old, new) = next(iter(pending.items()))
            spare = f"X{pk.replace('-', '')[:20]}"
            moves.append((pk, old, spare))
            if holder.get(old) == pk:
                del holder[old]
            holder[spare] = pk
            pending[pk] = (spare, new)
    return moves


def _number(display: str) -> int:
    return int(display.rsplit("PR", 1)[1])


def _marker_path() -> Path:
    return Path(settings.DATA_DIR) / MARKER


def renumbered_at() -> dict | None:
    """Der Merker des letzten Umstellens - `{"at", "changed"}` - oder `None`."""
    try:
        data = json.loads(_marker_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _write_marker(data: dict) -> None:
    path = _marker_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def _collect(answers, counts: dict) -> None:
    for _, answer in answers:
        for label, count in (answer or {}).items():
            counts[label] = counts.get(label, 0) + int(count)


def renumber(*, probe: bool = False, again: bool = False) -> dict:
    """
    Die Projekte umnummerieren (Regeln oben). `probe`: alles durchrechnen und zuruecknehmen - auch
    die Empfaenger laufen und zaehlen mit. Ohne `again` bricht ein zweites Umstellen ab.

    Rueckgabe: `{"plan": Plan, "moves": n, "others": {was: n}}`.
    """
    done = renumbered_at()
    if done and not again and not probe:
        raise RenumberError(tr("Die Projektnummern wurden am {at} schon umgestellt.", at=done.get("at", "?")))
    others: dict = {}
    with transaction.atomic():
        # Niemand legt waehrenddessen ein Projekt an (`reserve_number` sperrt ebenso).
        lock_counter()
        result = plan()
        derived = {pk: product for pk, _, product in result.products}
        moves = _moves(result.changes)
        final = {pk: new for pk, _, _, new in result.changes}
        for pk, old, new in moves:
            values = {"display_id": new}
            if new == final[pk]:
                values["number"] = _number(new)
                if pk in derived:
                    values["product_id"] = derived[pk]
            Project.all_objects.filter(pk=pk).update(**values)
            _collect(project_renumbered.send(sender=Project, project_id=pk, old=old, new=new), others)
        # Unveraendert, aber mit Produkt aus den Leistungen (Kennung passte schon) - selten.
        for pk, product in derived.items():
            if pk not in final:
                Project.all_objects.filter(pk=pk).update(product_id=product)
        ProjectCounter.objects.filter(pk=1).update(value=result.highest)
        _collect(projects_renumbered.send(sender=Project), others)
        if probe:
            transaction.set_rollback(True)
    if not probe:
        _write_marker({"at": timezone.now().isoformat(timespec="seconds"), "changed": len(result.changes),
                       "highest": result.highest})
    return {"plan": result, "moves": len(moves), "others": others}
