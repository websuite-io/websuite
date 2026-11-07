"""
Projekte aus dem NocoDB-Spiegel (Nummern Stufe 4, CRM 0.7).

Gelesen wird der Spiegel von `crm.nocodb` über `crm/public`, nie NocoDB selbst. Je Zeile der
Tabelle „Projekte“:

- `Id` → Nummer `PR{Id}`, wenn sie frei ist; sonst die nächste (im Bericht). Erst bekommen alle ihre
  Nummer, deren Nummer frei ist, dann die übrigen - so nimmt keines einem späteren die seine.
- `KontaktID` → Organisation `O{KontaktID}` (Stufe 1); fehlt sie, die verknüpfte Organisation im
  Spiegel. Ohne Organisation wird es nicht übernommen: die Nummer bliebe sonst für immer ohne `O…`.
- `ProduktID` → das übernommene Produkt (`leistungen.nocodb`, gefunden über die Tabelle „Produkte“),
  wenn `projekte.leistungen` an ist; es steht dann in der Nummer (`O10012P1001PR4`).
- `Projekt Name` → Name, `Doamins` und `GIT-URL` → Beschreibung, `Verantwortlicher` → verantwortlich
  (ein Konto mit diesem Namen), `CreatedAt` → angelegt. Einen Status kennt NocoDB nicht: „Läuft“.
  Zugangsdaten in Adressen (`https://user:token@host`) bleiben drüben (`without_credentials`).

Je Unternehmen (Core 1.3.5, Stufe 3): neue Projekte kommen ins Unternehmen von `--unternehmen` (ohne:
das erste); bei getrennter Kundenkartei nur an Organisationen dieses Unternehmens (sonst im Bericht).

`external_id` ist die Id drüben; ein zweiter Lauf gleicht an, legt nichts doppelt an und ändert
keine Nummer (sie bleibt, wie beim Anlegen vergeben).
"""

from __future__ import annotations

import re

from django.db import transaction

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry.state import is_enabled
from modules.crm.public import (
    TakeoverError, TakeoverReport, UserFinder, as_int, as_moment, organization_by_number,
    takeover_records as records, takeover_text as text,
)
from modules.leistungen.public import product_by_external_id
from modules.projekte.public import Project, project_number_free

EXTENSION = "projekte.nocodb"
#: Wer Produkte an Projekte haengt - ohne sie nimmt ein Projekt kein Produkt an.
PRODUCTS = "projekte.leistungen"

COLUMNS = {"Id", "CreatedAt", "UpdatedAt", "Projekt Name", "KontaktID", "ProduktID", "Produkt", "Verantwortlicher",
           "Doamins", "GIT-URL", "Kontakte", "ProjektID", "Tickets", "Sales"}
FIELDS = ("name", "description", "organization_id", "owner_id", "product_id")


def check_enabled() -> None:
    if not is_enabled(EXTENSION):
        raise TakeoverError(tr("Die Erweiterung {name} ist aus.", name=EXTENSION))


#: Der Zugang vor dem Host einer Adresse: `https://user:token@` - bis zum ersten `/`, `@` oder Leerzeichen.
CREDENTIALS = re.compile(r"(?i)\b([a-z][a-z0-9+.-]*://)[^/\s@]+@")


def without_credentials(value: str) -> str:
    """`https://deploy:ghp_x@git.example.org/a.git` → `https://git.example.org/a.git` - ein Token gehört nicht in die Beschreibung."""
    return CREDENTIALS.sub(r"\1", value)


def description(data: dict) -> str:
    lines = []
    if text(data.get("Doamins")):
        lines.append(tr("Domains: {value}", value=without_credentials(" ".join(str(data["Doamins"]).split()))))
    if text(data.get("GIT-URL")):
        lines.append(tr("Git: {value}", value=without_credentials(text(data.get("GIT-URL")))))
    return "\n".join(lines)


def _values(row: dict, products: dict, users: UserFinder, report: TakeoverReport) -> tuple[dict | None, str]:
    data = row["data"]
    contact_id = as_int(data.get("KontaktID"))
    org = organization_by_number(contact_id) if contact_id else None
    if org is None and len(row["organization_ids"]) == 1:
        org = row["organization_ids"][0]
        report.notes[tr("Organisation über die Verknüpfung in NocoDB (KontaktID fehlt oder unbekannt)")] += 1
    if org is None:
        reason = tr("keine Organisation O{number}", number=contact_id) if contact_id else tr("keine Organisation gefunden")
        return None, reason

    product = None
    wanted_product = as_int(data.get("ProduktID")) or as_int(data.get("Produkt"))
    if wanted_product:
        found = products.get(wanted_product)
        if found is None:
            report.notes[tr("Produkt P{number} nicht übernommen - ohne Produkt", number=wanted_product)] += 1
        elif not is_enabled(PRODUCTS):
            report.notes[tr("{name} ist aus - ohne Produkt", name=PRODUCTS)] += 1
        else:
            product = found

    owner_name = text(data.get("Verantwortlicher"))
    owner = users.find(owner_name) if owner_name else None
    if owner_name and owner is None:
        report.notes[tr("Verantwortlich {name}: kein Konto mit diesem Namen - leer gelassen", name=owner_name)] += 1
    name = (text(data.get("Projekt Name")) or text(row["title"]))[:200]
    if not name:
        return None, tr("ohne Namen")
    return {"name": name, "description": description(data), "organization_id": org, "owner_id": owner,
            "product_id": product}, ""


def import_projects(rows: list[dict], products_rows: list[dict], report: TakeoverReport, *, user=None,
                    company=None) -> None:
    # ProduktID (die Nummer in NocoDB) → das übernommene Produkt hier.
    products = {}
    for row in products_rows:
        number = as_int(row["data"].get("ProduktID"))
        found = product_by_external_id(row["id"])
        if number and found:
            products[number] = found["id"]
    users = UserFinder()

    new = []
    for row in rows:
        report.columns(row["data"], COLUMNS, "Projekte")
        values, reason = _values(row, products, users, report)
        label = f"Projekte {row['id']} ({text(row['data'].get('Projekt Name')) or row['title']})"
        if values is None:
            report.skipped.append((label, reason))
            continue
        # `all_objects`: ein uebernommenes Projekt im Papierkorb (Core 1.3.8) kommt nicht neu herein.
        project = Project.all_objects.filter(external_id=row["id"]).first()
        if project is None:
            new.append((row, values, label))
            continue
        if project.in_trash:
            report.unchanged += 1
            continue
        changed = [k for k in FIELDS if str(getattr(project, k) or "") != str(values[k] or "")]
        if not changed:
            report.unchanged += 1
            continue
        try:
            with transaction.atomic():
                for key in changed:
                    setattr(project, key, values[key])
                project.save()
        except DataRuleError as error:
            report.skipped.append((label, str(error)))
            continue
        report.updated.append(f"{project.display_id} {project.name} ({', '.join(changed)})")

    # Erst wer seine Nummer bekommen kann, dann die anderen (`reserve_number` zählt dahinter weiter).
    new.sort(key=lambda item: (not project_number_free(as_int(item[0]["id"])), as_int(item[0]["id"]) or 0))
    for row, values, label in new:
        wanted = as_int(row["id"])
        try:
            with transaction.atomic():
                project = Project(external_id=row["id"], user=user, status=Project.ACTIVE, number=wanted,
                                  company_id=company or None, **values)
                project.save()
        except DataRuleError as error:
            report.skipped.append((label, str(error)))
            continue
        moment = as_moment(row["data"].get("CreatedAt"))
        if moment is not None:
            Project.objects.filter(pk=project.pk).update(created_at=moment)
        if wanted and project.number != wanted:
            report.notes[tr("{name}: PR{wanted} ist schon vergeben - bekommt PR{got}.", name=project.name,
                            wanted=wanted, got=project.number)] += 1
        report.created.append(f"{project.display_id} {project.name}")
    if new:
        report.notes[tr("Status fehlt in NocoDB - „Läuft“ angenommen")] += len(new)


def run(*, probe: bool = False, user=None, company=None) -> dict[str, TakeoverReport]:
    check_enabled()
    rows, products = records("Projekte"), records("Produkte")
    report = TakeoverReport()
    with transaction.atomic():
        import_projects(rows, products, report, user=user, company=company)
        if probe:
            transaction.set_rollback(True)
    return {"Projekte": report}
