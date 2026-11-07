"""
Die Nummer einer Organisation (`O{number}`) - frei pruefen und **einmal** umstellen.

**Vergeben** wird sie beim Anlegen (`Organization.save`): die hoechste plus eins, oder eine, die
der Aufrufer mitgibt (der Import aus NocoDB gibt die KontaktID mit, `number_free` vorher).

**Umstellen** (Nummern nach dem ID-Schema, CRM 0.7, Stufe 1): wer neue Nummern kennt - die
Erweiterung `crm.nocodb` kennt die KontaktID -, gibt sie als `{organization_id: nummer}` an
`plan()` und `renumber()`. Das CRM kennt die Quelle nicht. Regeln:

- Eine Organisation bekommt ihre gewuenschte Nummer, wenn keine andere sie auch will; wollen
  mehrere dieselbe, bekommt sie die mit der kleineren bisherigen Nummer, die anderen kommen hinten
  an (`Plan.collisions`).
- Wer keine Nummer gewuenscht hat, zaehlt hinter der hoechsten vergebenen weiter, in der
  Reihenfolge der bisherigen Nummern.
- Kontakte (`O{n}M{k}`) und Chronik (`O{n}KH{k}`) ziehen mit; `k` bleibt.
- Je Organisation geht `organization_renumbered` hinaus (`organization_id`, `old`, `new` - die
  Kennungen `O5`, `O10012`), damit andere Module ihre gespeicherten Nummern umschreiben
  (`replace_prefix`). Ein Empfaenger gibt `{was: anzahl}` zurueck; das steht im Bericht.

Die Organisationen werden **nacheinander** umgezogen, jede auf eine Nummer, die in dem Moment
frei ist - so stossen weder `number` (unique) noch die Kennungen anderer Module (Tickets:
`display_id` unique) zusammen. Ein Ring (A will die von B, B die von A) geht ueber eine freie
Nummer hinter allen; die Empfaenger sehen dann zwei Umzuege.

Ohne `updated_at` zu bewegen und ohne `record_changed`: es ist keine Aenderung durch einen
Menschen, und der Abgleich mit NocoDB soll keinen Konflikt darin sehen. Danach steht ein Merker in
`DATA_DIR/crm_nummern.json`; ein zweites Umstellen braucht `again=True`.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.dispatch import Signal
from django.utils import timezone

from core.backend.i18n import tr

from .models import Activity, Contact, Organization

#: Eine Organisation hat eine neue Nummer. Argumente: `organization_id` (str), `old`, `new` - die
#: Kennungen davor und danach (`O5`, `O10012`). Gesendet in der Transaktion des Umstellens; wirft
#: ein Empfaenger, wird nichts umgestellt. Rueckgabe eines Empfaengers: `{was: anzahl}` oder `None`.
organization_renumbered = Signal()

MARKER = "crm_nummern.json"
#: Die groesste Nummer, die `PositiveIntegerField` ueberall fasst.
HIGHEST = 2_147_483_647


class RenumberError(Exception):
    """Etwas, das man dem Menschen am Befehl zeigen kann."""


#: Das Kurzzeichen eines Unternehmens vor einer Nummer (Core 1.3.5, Stufe 6): `OM-O5PR2T1`.
COMPANY_PREFIX = re.compile(r"^[A-Z0-9]{2,6}-")


def replace_prefix(value: str, old: str, new: str) -> str:
    """
    `old` vorn in `value` durch `new` ersetzen - nur, wenn danach keine Ziffer folgt: `O5T1` ->
    `O10012T1`, `O5PR2T1` -> `O10012PR2T1`, aber `O55T1` bleibt bei `old="O5"`. Steht das
    Kurzzeichen eines Unternehmens davor (`OM-O5T1`), bleibt es stehen: `OM-O10012T1`.
    """
    if not old or not value:
        return value
    if not value.startswith(old):
        found = COMPANY_PREFIX.match(value)
        if found and value[found.end():].startswith(old):
            return found.group(0) + replace_prefix(value[found.end():], old, new)
        return value
    rest = value[len(old):]
    if rest[:1].isdigit():
        return value
    return new + rest


def number_free(number: int) -> bool:
    """Ist diese Nummer noch frei (und eine gueltige)?"""
    return 0 < number <= HIGHEST and not Organization.all_objects.filter(number=number).exists()


@dataclass
class Plan:
    #: `[(organization_id, name, alt, neu)]` - nur, wer sich aendert, nach neuer Nummer.
    changes: list = field(default_factory=list)
    #: `[(organization_id, name, gewuenscht, bekommen, gewuenscht_von)]` - die Nummer wollte eine andere auch.
    collisions: list = field(default_factory=list)
    unchanged: int = 0
    #: Organisationen ohne gewuenschte Nummer.
    without: int = 0
    total: int = 0


def plan(wanted: dict) -> Plan:
    """Was `renumber(wanted)` aendern wuerde - ohne etwas zu aendern."""
    wanted = {str(k): int(v) for k, v in wanted.items() if v and 0 < int(v) <= HIGHEST}
    orgs = list(Organization.all_objects.values_list("pk", "name", "number", "created_at"))
    order = {str(pk): (number is None, number or 0, created) for pk, _, number, created in orgs}
    names = {str(pk): name for pk, name, _, _ in orgs}
    current = {str(pk): number for pk, _, number, _ in orgs}
    result = Plan(total=len(orgs))

    target, owner = {}, {}
    rest = []
    for pk in sorted((pk for pk in names if pk in wanted), key=lambda pk: (wanted[pk], order[pk])):
        number = wanted[pk]
        if number in owner:
            rest.append(pk)
            continue
        target[pk] = number
        owner[number] = pk
    collided = set(rest)
    rest += [pk for pk in names if pk not in wanted]
    result.without = len(names) - len(set(names) & set(wanted))
    following = max(owner, default=0) + 1
    for pk in sorted(rest, key=lambda pk: order[pk]):
        target[pk] = following
        following += 1
    for pk in collided:
        result.collisions.append((pk, names[pk], wanted[pk], target[pk], names[owner[wanted[pk]]]))
    result.collisions.sort(key=lambda c: c[2])

    for pk, number in sorted(target.items(), key=lambda item: item[1]):
        if current[pk] == number:
            result.unchanged += 1
        else:
            result.changes.append((pk, names[pk], current[pk], number))
    return result


def _moves(changes: list) -> list:
    """Die Umzuege in einer Reihenfolge, in der jede Zielnummer gerade frei ist."""
    holder = {number: str(pk) for pk, number in Organization.all_objects.values_list("pk", "number") if number is not None}
    pending = {pk: (old, new) for pk, _, old, new in changes}
    spare = max([*holder, *(new for _, new in pending.values())], default=0) + 1
    moves = []
    while pending:
        progressed = False
        for pk, (old, new) in list(pending.items()):
            if new in holder:
                continue
            moves.append((pk, old, new))
            holder.pop(old, None)
            holder[new] = pk
            del pending[pk]
            progressed = True
        if not progressed:
            # Ein Ring: eine Organisation erst auf eine freie Nummer hinter allen.
            pk, (old, new) = next(iter(pending.items()))
            moves.append((pk, old, spare))
            holder.pop(old, None)
            holder[spare] = pk
            pending[pk] = (spare, new)
            spare += 1
    return moves


def _rewrite(model, organization_id, old: str, new: str) -> int:
    # Auch im Papierkorb (Core 1.3.8): eine Zeile dort behaelt ihre Kennung und kommt mit ihr zurueck.
    manager = getattr(model, "all_objects", model.objects)
    rows = list(manager.filter(organization_id=organization_id).only("pk", "display_id"))
    changed = []
    for row in rows:
        display = replace_prefix(row.display_id, old, new)
        if display != row.display_id:
            row.display_id = display
            changed.append(row)
    # `bulk_update` laesst `updated_at` stehen - es ist keine Aenderung durch einen Menschen.
    manager.bulk_update(changed, ["display_id"], batch_size=500)
    return len(changed)


def _move(pk: str, number: int, counts: dict) -> None:
    old = Organization.all_objects.values_list("display_id", flat=True).get(pk=pk)
    new = f"O{number}"
    Organization.all_objects.filter(pk=pk).update(number=number, display_id=new)
    counts["contacts"] += _rewrite(Contact, pk, old, new)
    counts["activities"] += _rewrite(Activity, pk, old, new)
    for receiver, answer in organization_renumbered.send(sender=Organization, organization_id=pk, old=old, new=new):
        for label, count in (answer or {}).items():
            counts["others"][label] = counts["others"].get(label, 0) + int(count)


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


def renumber(wanted: dict, *, probe: bool = False, again: bool = False) -> dict:
    """
    Die Organisationen umnummerieren (Regeln oben). `probe`: alles durchrechnen und zuruecknehmen -
    auch die Empfaenger laufen und zaehlen mit. Ohne `again` bricht ein zweites Umstellen ab.

    Rueckgabe: `{"plan": Plan, "moves": n, "contacts": n, "activities": n, "others": {was: n}}`.
    """
    done = renumbered_at()
    if done and not again and not probe:
        raise RenumberError(tr("Die Nummern wurden am {at} schon umgestellt.", at=done.get("at", "?")))
    counts = {"contacts": 0, "activities": 0, "others": {}}
    with transaction.atomic():
        # Niemand legt waehrenddessen eine Organisation an (`Organization.save` sperrt ebenso).
        list(Organization.all_objects.select_for_update().values_list("pk", flat=True))
        result = plan(wanted)
        moves = _moves(result.changes)
        for pk, _, number in moves:
            _move(pk, number, counts)
        if probe:
            transaction.set_rollback(True)
    if not probe:
        _write_marker({"at": timezone.now().isoformat(timespec="seconds"), "changed": len(result.changes),
                       "highest": Organization.all_objects.aggregate(m=Max("number"))["m"]})
    return {"plan": result, "moves": len(moves), **counts}
