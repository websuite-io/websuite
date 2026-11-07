"""
Tickets aus dem NocoDB-Spiegel (Nummern Stufe 4, CRM 0.7).

Gelesen wird der Spiegel von `crm.nocodb` über `crm/public`, nie NocoDB selbst. Je Zeile der
Tabelle „Tickets“:

- Das Projekt: die Id hinter dem letzten `-` von `ProjektID` (`13398-1002-2` → Projekt 2), sonst
  über den Namen (`Projekt`); es muss schon übernommen sein (`projekte_nocodb_import`). Das Ticket
  bekommt dessen Organisation.
- Die Nummer: je Projekt fortlaufend - `{Projekt}T{n}`, etwa `O13398P1002PR2T1`, in der
  Reihenfolge der Ids drüben. Das letzte Glied von `TicketID` (`…-2-79`) ist in NocoDB die Id über
  alle Tickets statt einer Zählung je Projekt - ein Fehler dort (Dustin, 26.10.2026); es wird
  darum nicht übernommen.
  Die Nummer im Projekt vergibt die Erweiterung `projekte.tickets`; ohne sie läuft nichts.
- `Betreff` (sonst `TicketName`) → Titel, `Inhalt` → Beschreibung, `CreatedAt` → angelegt. Einen
  Status kennt NocoDB nicht: „Offen“.
- Ohne Projekt (`TicketID` `-10`) nennt NocoDB keine Organisation - solche Tickets bleiben weg (die
  Regel „Support-Projekt der Organisation“ braucht eine Organisation). Mit `without_project` kommen
  sie ohne Organisation als `T{n}`.
- Eine Karte, die schon aus Nextcloud Deck da ist (`DeckCardId`), wird nicht ein zweites Mal angelegt.

Je Unternehmen (Core 1.3.5, Stufe 3): ein Ticket kommt ins Unternehmen seines Projekts; ohne Projekt
in das von `--unternehmen` (ohne: das erste). Gehoert das Projekt einem anderen Unternehmen als dem
genannten, bleibt das Ticket weg.

Angelegt wird unter `importing("nocodb")`: der Verlauf trägt die Herkunft, und Deck oder Helpdesk
schicken nichts davon zurück. Kennung drüben: `external_source = "nocodb"`, `external_id` = Id.
"""

from __future__ import annotations

from django.db import transaction

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry.state import is_enabled
from modules.crm.public import (
    TakeoverError, TakeoverReport, as_int, as_moment, takeover_records as records, takeover_text as text,
)
from modules.projekte.public import project_by_external_id
from modules.tickets.public import Ticket, importing

EXTENSION = "tickets.nocodb"
#: Wer Tickets in Projekte einordnet und ihre Nummer im Projekt vergibt.
PLACER = "projekte.tickets"
SOURCE = "nocodb"
DECK = "nextcloud_deck"
COLUMNS = {"Id", "CreatedAt", "UpdatedAt", "TicketName", "Betreff", "Inhalt", "Datum", "TicketID", "Projekt",
           "ProjektID", "DeckCardId"}
MAX_TITLE, MAX_TEXT = 300, 20_000


def check_enabled() -> None:
    if not is_enabled(EXTENSION):
        raise TakeoverError(tr("Die Erweiterung {name} ist aus.", name=EXTENSION))
    if not is_enabled(PLACER):
        raise TakeoverError(tr("Die Erweiterung {name} ist aus - ohne sie bekommen Tickets keine Nummer im Projekt.",
                               name=PLACER))


def last_part(value) -> str:
    """`13398-1002-2-1` → `1`, `-10` → `10`."""
    return text(value).rsplit("-", 1)[-1]


def _project(data: dict, projects_by_name: dict):
    """Das übernommene Projekt eines Tickets - `(projekt, ob_eines_genannt_ist)`."""
    pid = last_part(data.get("ProjektID"))
    if pid:
        return project_by_external_id(pid), True
    name = text(data.get("Projekt")).lower()
    if name:
        ids = projects_by_name.get(name, [])
        return (project_by_external_id(ids[0]) if len(ids) == 1 else None), True
    return None, False


def import_tickets(rows: list[dict], projects_rows: list[dict], report: TakeoverReport, *, user=None,
                   without_project: bool = False, company=None) -> None:
    projects_by_name: dict[str, list] = {}
    for row in projects_rows:
        projects_by_name.setdefault(text(row["data"].get("Projekt Name") or row["title"]).lower(), []).append(row["id"])

    new = []
    for row in rows:
        data = row["data"]
        report.columns(data, COLUMNS, "Tickets")
        number = as_int(last_part(data.get("TicketID")))
        label = f"Tickets {row['id']} ({text(data.get('TicketID')) or row['title']})"
        title = (text(data.get("Betreff")) or text(data.get("TicketName"))
                 or tr("Ticket {number} aus NocoDB", number=text(data.get("TicketID")) or row["id"]))[:MAX_TITLE]
        description = str(data.get("Inhalt") or "")[:MAX_TEXT]

        ticket = Ticket.objects.filter(external_source=SOURCE, external_id=row["id"]).first()
        if ticket is None and Ticket.all_objects.filter(external_source=SOURCE, external_id=row["id"]).exists():
            # Papierkorb (Core 1.3.8): hier geloescht - der Abgleich holt es nicht neu herein.
            report.skipped.append((label, tr("liegt im Papierkorb")))
            continue
        if ticket is not None:
            changed = [k for k, v in (("title", title), ("description", description)) if getattr(ticket, k) != v]
            if not changed:
                report.unchanged += 1
                continue
            for key in changed:
                setattr(ticket, key, dict(title=title, description=description)[key])
            with importing(SOURCE):
                ticket.save()
            report.updated.append(f"{ticket.display_id} {ticket.title} ({', '.join(changed)})")
            continue

        card = as_int(data.get("DeckCardId"))
        if card and Ticket.objects.filter(external_source=DECK, external_id=str(card)).exists():
            report.skipped.append((label, tr("schon aus Nextcloud Deck da (Karte {card})", card=card)))
            continue

        project, named = _project(data, projects_by_name)
        if project is None and named:
            report.skipped.append((label, tr("Projekt nicht übernommen - erst projekte_nocodb_import")))
            continue
        if project is None and not without_project:
            report.skipped.append((label, tr("ohne Projekt - NocoDB nennt keine Organisation")))
            continue
        if project and company and project["company_id"] != str(company):
            report.skipped.append((label, tr("Projekt gehört zu einem anderen Unternehmen")))
            continue
        new.append((row, project, number, label, title, description))

    # Je Projekt fortlaufend, in der Reihenfolge der Ids drüben.
    new.sort(key=lambda item: item[2] or 0)
    for row, project, number, label, title, description in new:
        data = row["data"]
        ticket = Ticket(title=title, description=description, user=user, number=None,
                        company_id=project["company_id"] if project else (company or None),
                        organization_id=project["organization_id"] if project else None,
                        external_source=SOURCE, external_id=row["id"])
        if project:
            ticket.project_id = project["id"]
        try:
            with transaction.atomic(), importing(SOURCE):
                ticket.save()
        except DataRuleError as error:
            report.skipped.append((label, str(error)))
            continue
        moment = as_moment(data.get("CreatedAt"))
        if moment is not None:
            Ticket.objects.filter(pk=ticket.pk).update(created_at=moment)
        if not text(data.get("Betreff")) and not text(data.get("TicketName")):
            report.notes[tr("Ohne Betreff - Titel „Ticket … aus NocoDB“")] += 1
        if not project:
            report.notes[tr("Ohne Projekt und ohne Organisation übernommen - bitte zuordnen")] += 1
        report.notes[tr("Status fehlt in NocoDB - „Offen“ angenommen")] += 1
        report.created.append(f"{ticket.display_id} {ticket.title}")


def run(*, probe: bool = False, user=None, without_project: bool = False, company=None) -> dict[str, TakeoverReport]:
    check_enabled()
    rows, projects = records("Tickets"), records("Projekte")
    report = TakeoverReport()
    with transaction.atomic():
        import_tickets(rows, projects, report, user=user, without_project=without_project, company=company)
        if probe:
            transaction.set_rollback(True)
    return {"Tickets": report}
