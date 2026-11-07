"""
Produkte und Leistungen aus dem NocoDB-Spiegel (Nummern Stufe 4, CRM 0.7).

Gelesen wird der Spiegel von `crm.nocodb` über `crm/public` (`mirrored_records`), nie NocoDB selbst.
Eine zweite Übernahme legt nichts doppelt an: jede Zeile trägt ihre Kennung drüben
(`external_id` - beim Produkt die Id, bei der Leistung `Sales/<Id>` bzw. `Abos/<Id>`) und wird beim
nächsten Mal angeglichen. NocoDB gilt, bis umgestellt ist: was sich dort geändert hat, kommt mit.

**Produkte** („Produkte“): `ProduktID` → Nummer `P{ProduktID}` (wenn frei, sonst die nächste - im
Bericht), `Produktname` → Name, `ProduktKatekorie` → Kategorie (ohne die Zahl in Klammern),
`Vorlagen-Ordner` → Vorlagen.

**Leistungen** („Sales“ und „Abos“): ein Verkauf mit `Zahlungsart` „Wiederkehrend“ und ein Abo mit
derselben Nummer (`SalesID` = `AboID`) sind dieselbe Leistung - so steht es in NocoDB; sie wird
einmal übernommen, mit der Zahlweise aus dem Abo. Ein Abo ohne Verkauf wird eine eigene Leistung.
Angebote (Lexware „quotation“, Belegnummer `AG…`) sind keine Leistung und bleiben weg, außer mit
`with_quotes` (dann „Geplant“). Die Organisation kommt aus der Verknüpfung im Spiegel (die Organisation
der Verknüpfung), sonst aus einem Namen (Kontakt, „Kunden“, der Name hinter „ - “ in der Bezeichnung) - nur,
wenn er genau eine Organisation trifft. Geraten wird nicht; was nicht passt, steht im Bericht.
Je Unternehmen (Core 1.3.5, Stufe 3): neue Leistungen kommen ins Unternehmen von `--unternehmen` (ohne:
das erste); der Katalog (Produkte) ist gemeinsam.
Übernommene Leistungen stehen nicht im Kunden-Portal (`portal_visible` aus), bis jemand sie freigibt.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from django.db import transaction

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry.state import is_enabled
from modules.crm.public import (
    OrganizationFinder, TakeoverError, TakeoverReport, UserFinder, as_date, as_int, as_moment, contact_by_name,
    takeover_records as records, takeover_text as text,
)
from modules.leistungen.public import (
    INSTALLMENTS, MONTHLY, ONE_TIME, QUARTERLY, YEARLY, Product, Service,
)
from modules.projekte.public import project_by_external_id

EXTENSION = "leistungen.nocodb"
Report = TakeoverReport

#: Was aus welcher Spalte wird - der Rest steht im Bericht als „nicht übernommen“.
PRODUCT_COLUMNS = {"Id", "CreatedAt", "UpdatedAt", "ProduktID", "Produktname", "ProduktKatekorie", "Vorlagen-Ordner"}
SALES_COLUMNS = {
    "Id", "CreatedAt", "UpdatedAt", "SalesID", "Bezeichnung", "Preis (Netto)", "Zahlungsart", "Anzahl Raten",
    "Verkaufsdatum", "Startdatum", "Vertragstatus", "Zahlstatus", "Letze Rechnung-Datum", "Lexware-Belegnummer",
    "Kontakt", "Kontakte", "Mitarbeiter", "Produkte", "Projekte",
}
ABO_COLUMNS = {
    "Id", "CreatedAt", "UpdatedAt", "AboID", "Produkt Name", "Preis", "Startdatum", "Kunden", "Zahlweise", "Status",
    "Domain", "Setter - Closer", "Produkte",
}

BILLING = {"Einmalzahlung": ONE_TIME, "Ratenzahlung": INSTALLMENTS}
FREQUENCY = {"Monatlich": MONTHLY, "Jährlich": YEARLY, "Quatalsweise": QUARTERLY, "Quartalsweise": QUARTERLY}
CONTRACT = {"Aktive": Service.ACTIVE, "Inaktive": Service.ENDED, "Gekündigt": Service.CANCELLED,
            "Aktiv": Service.ACTIVE, "Inaktiv": Service.ENDED}
PAYMENT = {"Bezahlt": Service.PAID, "Nicht bezahlt": Service.OPEN, "Teilzahlung": Service.OPEN, "Abgebrochen": ""}

#: Was beim Angleichen verglichen wird - `created_at` und `user` bleiben, wie sie beim Anlegen waren.
SERVICE_FIELDS = ("organization_id", "contact_id", "product_id", "title", "price_net", "billing", "installments",
                  "sold_on", "start_date", "status", "payment_status", "sold_by_id", "notes", "external_ref",
                  "project_id")
PRODUCT_FIELDS = ("name", "category", "template_url")


def check_enabled() -> None:
    if not is_enabled(EXTENSION):
        raise TakeoverError(tr("Die Erweiterung {name} ist aus.", name=EXTENSION))


def _stamp(model, pk, moment) -> None:
    """Das Anlegedatum aus NocoDB - ohne `updated_at` zu bewegen und ohne Signale."""
    if moment is not None:
        model.objects.filter(pk=pk).update(created_at=moment)


# --- Produkte ----------------------------------------------------------------------------


def category(value) -> str:
    """`Marketing (1)` → `Marketing` - die Zahl in Klammern ist die Nummer der Kategorie in NocoDB."""
    return re.sub(r"\s*\(\d+\)\s*$", "", text(value))[:80]


def _number_free(row: dict) -> bool:
    wanted = as_int(row["data"].get("ProduktID"))
    return bool(wanted) and not Product.objects.filter(number=wanted).exists()


def import_products(rows: list[dict], report: Report, *, user=None) -> None:
    # Erst wer seine Nummer bekommen kann, dann die anderen - so nimmt keines einem späteren die seine.
    rows = sorted(rows, key=lambda row: not _number_free(row))
    for row in rows:
        data, ext = row["data"], row["id"]
        report.columns(data, PRODUCT_COLUMNS, "Produkte")
        name = (text(data.get("Produktname")) or text(row["title"]))[:200]
        if not name:
            report.skipped.append((f"Produkte {ext}", tr("ohne Namen")))
            continue
        url = text(data.get("Vorlagen-Ordner"))[:500]
        if url and not url.lower().startswith(("https://", "http://")):
            report.notes[tr("Produkt {name}: Vorlagen-Ordner ist keine Web-Adresse - leer gelassen.", name=name)] += 1
            url = ""
        values = {"name": name, "category": category(data.get("ProduktKatekorie")), "template_url": url}
        product = Product.objects.filter(external_id=ext).first()
        if product is None:
            wanted = as_int(data.get("ProduktID"))
            product = Product(external_id=ext, user=user, number=wanted if wanted and wanted > 0 else None, **values)
            product.save()
            _stamp(Product, product.pk, as_moment(data.get("CreatedAt")))
            if wanted and product.number != wanted:
                report.notes[tr("{name}: P{wanted} ist schon vergeben - bekommt {got}.", name=name,
                                wanted=wanted, got=product.display_id)] += 1
            report.created.append(f"{product.display_id} {name}")
            continue
        changed = [k for k in PRODUCT_FIELDS if getattr(product, k) != values[k]]
        if not changed:
            report.unchanged += 1
            continue
        for key in changed:
            setattr(product, key, values[key])
        product.save()
        report.updated.append(f"{product.display_id} {name} ({', '.join(changed)})")


# --- Leistungen --------------------------------------------------------------------------


def is_quote(data: dict) -> bool:
    """Ein Angebot aus Lexware („quotation“, Belegnummer `AG…`) - kein Verkauf."""
    return "quotation" in text(data.get("Bezeichnung")).lower() or text(data.get("Lexware-Belegnummer")).upper().startswith("AG")


def name_in_title(title: str) -> str:
    """`Lexware invoice RE0047 - Ingo Rettgen` → `Ingo Rettgen`."""
    match = re.search(r"\s-\s(.+)$", title or "")
    return match.group(1).strip() if match else ""


class Context:
    """Was jede Zeile braucht - einmal gelesen."""

    def __init__(self, products: list[dict], projects: list[dict]):
        self.finder = OrganizationFinder()
        self.users = UserFinder()
        self.products_by_number = {}
        self.products_by_name = {}
        for row in products:
            found = Product.objects.filter(external_id=row["id"]).values_list("pk", flat=True).first()
            if found:
                number = as_int(row["data"].get("ProduktID"))
                if number:
                    self.products_by_number[number] = found
                self.products_by_name[text(row["data"].get("Produktname")).lower()] = found
        self.projects_by_name: dict[str, list] = {}
        for row in projects:
            self.projects_by_name.setdefault(text(row["data"].get("Projekt Name") or row["title"]).lower(), []).append(row["id"])

    def product(self, value):
        """`Produkte` einer Zeile (Anzeigewert: die ProduktID oder der Name) → Produkt hier."""
        value = text(value)
        if not value or "," in value:
            return None
        number = as_int(value)
        return self.products_by_number.get(number) if number else self.products_by_name.get(value.lower())

    def project(self, value):
        value = text(value)
        if not value or "," in value:
            return None
        ids = self.projects_by_name.get(value.lower(), [])
        found = project_by_external_id(ids[0]) if len(ids) == 1 else None
        return found


def _organization(row: dict, names: list[str], ctx: Context, report: Report, label: str):
    """Organisation einer Zeile: die verknüpfte, sonst über einen Namen. `(kennung, grund_wenn_keine)`."""
    linked = row["organization_ids"]
    if len(linked) == 1:
        report.notes[tr("Organisation über die Verknüpfung in NocoDB")] += 1
        return linked[0], ""
    if len(linked) > 1:
        return None, tr("mit mehreren Organisationen verknüpft")
    reason = tr("keine Organisation gefunden")
    for name in names:
        if not name:
            continue
        org, how = ctx.finder.find(name)
        if org:
            report.notes[tr("Organisation über den Namen gefunden (bitte prüfen)")] += 1
            report.matched.append((label, name, ctx.finder.label(org)))
            return org, ""
        if how == "ambiguous":
            reason = tr("{name} passt auf mehrere Organisationen", name=name)
        else:
            reason = tr("keine Organisation zu {name}", name=name)
    return None, reason


def _service_values(row: dict, abo: dict | None, org: str, ctx: Context, report: Report, *, quote: bool) -> dict:
    data = row["data"]
    a = abo["data"] if abo else {}
    label = f"Sales {row['id']}" if row.get("table") != "Abos" else f"Abos {row['id']}"
    notes = []

    kind = text(data.get("Zahlungsart"))
    rates = as_int(data.get("Anzahl Raten"))
    if kind == "Wiederkehrend" or (not kind and abo):
        frequency = text(a.get("Zahlweise"))
        billing = FREQUENCY.get(frequency)
        if billing is None:
            billing = MONTHLY
            report.notes[tr("Wiederkehrend ohne Zahlweise - monatlich angenommen")] += 1
    elif kind in BILLING:
        billing = BILLING[kind]
    elif rates and rates > 1:
        billing = INSTALLMENTS
        report.notes[tr("Zahlungsart fehlt - aus der Anzahl Raten: in Raten")] += 1
    else:
        billing = ONE_TIME
        report.notes[tr("Zahlungsart fehlt - einmalig angenommen")] += 1

    if quote:
        status = Service.PLANNED
    else:
        contract = text(data.get("Vertragstatus")) or text(a.get("Status"))
        status = CONTRACT.get(contract)
        if status is None:
            status = Service.ACTIVE
            report.notes[tr("Vertragstatus fehlt - „Läuft“ angenommen")] += 1

    paid = text(data.get("Zahlstatus"))
    payment = PAYMENT.get(paid, "")
    if paid in ("Teilzahlung", "Abgebrochen"):
        notes.append(tr("Zahlstatus in NocoDB: {value}", value=paid))
    elif paid and paid not in PAYMENT:
        notes.append(tr("Zahlstatus in NocoDB: {value}", value=paid))
        report.notes[tr("Zahlstatus {value} unbekannt - leer gelassen", value=paid)] += 1
    last = as_date(data.get("Letze Rechnung-Datum"))
    if last:
        notes.append(tr("Letzte Rechnung: {date}", date=last.isoformat()))
    if text(a.get("Domain")):
        notes.append(tr("Domain: {value}", value=text(a.get("Domain"))))

    seller_name = text(data.get("Mitarbeiter")) or text(a.get("Setter - Closer"))
    seller = ctx.users.find(seller_name) if seller_name else None
    if seller_name and seller is None:
        report.notes[tr("Verkauft von {name}: kein Konto mit diesem Namen - leer gelassen", name=seller_name)] += 1

    product_value = data.get("Produkte") or a.get("Produkte")
    product = ctx.product(product_value)
    if text(product_value) and product is None:
        report.notes[tr("Produkt {value} nicht gefunden - leer gelassen", value=text(product_value))] += 1

    project = ctx.project(data.get("Projekte"))
    if text(data.get("Projekte")) and project is None:
        report.notes[tr("Projekt {value} nicht übernommen - leer gelassen", value=text(data.get("Projekte")))] += 1
    if project and project["organization_id"] and project["organization_id"] != org:
        report.notes[tr("{row}: Projekt gehört zu einer anderen Organisation - leer gelassen", row=label)] += 1
        project = None

    person = text(data.get("Kontakt")) or text(data.get("Kontakte")) or name_in_title(text(data.get("Bezeichnung")))
    title = (text(data.get("Bezeichnung")) or text(a.get("Produkt Name"))
             or tr("Verkauf {number}", number=text(data.get("SalesID")) or row["id"]))
    return {
        "organization_id": org,
        "contact_id": contact_by_name(org, person) if person else None,
        "product_id": product,
        "title": title[:200],
        "price_net": data.get("Preis (Netto)") if data.get("Preis (Netto)") not in (None, "") else a.get("Preis"),
        "billing": billing,
        "installments": rates if billing == INSTALLMENTS and rates and rates > 0 else None,
        "sold_on": as_date(data.get("Verkaufsdatum")),
        "start_date": as_date(data.get("Startdatum")) or as_date(a.get("Startdatum")),
        "status": status,
        "payment_status": payment,
        "sold_by_id": seller,
        "notes": "\n".join(notes),
        "external_ref": text(data.get("Lexware-Belegnummer"))[:120],
        "project_id": project["id"] if project else None,
    }


def _same(service: Service, key: str, value) -> bool:
    current = getattr(service, key)
    if key == "price_net":
        try:
            return (current is None and value in (None, "")) or (
                current is not None and value not in (None, "") and Decimal(str(value)) == current)
        except (InvalidOperation, ValueError):
            return False
    if key in ("organization_id", "contact_id", "product_id", "project_id"):
        return str(current or "") == str(value or "")
    return current == value


def _upsert(external_id: str, values: dict, moment, report: Report, *, user, label: str, company=None) -> None:
    service = Service.objects.filter(external_id=external_id).first()
    try:
        with transaction.atomic():
            if service is None:
                # Nicht ins Portal: die Organisation kann über einen Namen zugeordnet sein - freigegeben
                # wird von Hand. `portal_visible` steht nicht in `SERVICE_FIELDS`, ein zweiter Lauf lässt es.
                service = Service(external_id=external_id, user=user, portal_visible=False,
                                  company_id=company or None, **values)
                service.save()
                _stamp(Service, service.pk, moment)
                report.created.append(f"{label}: {values['title']}")
                return
            changed = [k for k in SERVICE_FIELDS if not _same(service, k, values[k])]
            if not changed:
                report.unchanged += 1
                return
            for key in changed:
                setattr(service, key, values[key])
            service.save()
            report.updated.append(f"{label}: {values['title']} ({', '.join(changed)})")
    except DataRuleError as error:
        report.skipped.append((label, str(error)))


def import_services(sales: list[dict], abos: list[dict], ctx: Context, report: Report, *, user=None,
                    with_quotes: bool = False, company=None) -> None:
    abos_by_number = {as_int(a["data"].get("AboID")): a for a in abos if as_int(a["data"].get("AboID"))}
    used_abos = set()
    for row in sales:
        data = row["data"]
        label = f"Sales {row['id']}"
        report.columns(data, SALES_COLUMNS, "Sales")
        quote = is_quote(data)
        if quote and not with_quotes:
            report.skipped.append((f"{label} ({text(data.get('Bezeichnung'))})", tr("Angebot, kein Verkauf")))
            continue
        abo = None
        if text(data.get("Zahlungsart")) == "Wiederkehrend":
            abo = abos_by_number.get(as_int(data.get("SalesID")))
            if abo is not None:
                used_abos.add(abo["id"])
        names = [text(data.get("Kontakt")), text(data.get("Kontakte")), name_in_title(text(data.get("Bezeichnung"))),
                 text(abo["data"].get("Kunden")) if abo else ""]
        org, reason = _organization(row, names, ctx, report, label)
        if org is None:
            report.skipped.append((f"{label} ({text(data.get('Bezeichnung')) or text(data.get('SalesID'))})", reason))
            continue
        values = _service_values(row, abo, org, ctx, report, quote=quote)
        _upsert(f"Sales/{row['id']}", values, as_moment(data.get("CreatedAt")), report, user=user, label=label, company=company)

    for abo in abos:
        data = abo["data"]
        report.columns(data, ABO_COLUMNS, "Abos")
        if abo["id"] in used_abos:
            continue
        label = f"Abos {abo['id']}"
        org, reason = _organization(abo, [text(data.get("Kunden")), text(data.get("Produkt Name"))], ctx, report, label)
        if org is None:
            report.skipped.append((f"{label} ({text(data.get('Produkt Name'))})", reason))
            continue
        # Ein Abo ohne Verkauf: seine Spalten heissen anders - auf die eines Verkaufs gebracht.
        as_sale = {"id": abo["id"], "table": "Abos", "organization_ids": abo["organization_ids"],
                   "data": {"Zahlungsart": "Wiederkehrend", "Bezeichnung": data.get("Produkt Name")}}
        values = _service_values(as_sale, abo, org, ctx, report, quote=False)
        _upsert(f"Abos/{abo['id']}", values, as_moment(data.get("CreatedAt")), report, user=user, label=label, company=company)


# --- Ein Lauf ----------------------------------------------------------------------------


def run(*, only: str = "", probe: bool = False, user=None, with_quotes: bool = False, company=None) -> dict[str, Report]:
    """
    Übernehmen - `only` = `produkte` oder `leistungen`, sonst beides (erst die Produkte). `probe`
    rechnet alles durch und nimmt es zurück. Rückgabe: `{"Produkte": Report, "Leistungen": Report}`.
    """
    check_enabled()
    products = records("Produkte")
    reports: dict[str, Report] = {}
    with transaction.atomic():
        if only in ("", "produkte"):
            reports["Produkte"] = Report()
            import_products(products, reports["Produkte"], user=user)
        if only in ("", "leistungen"):
            reports["Leistungen"] = Report()
            ctx = Context(products, records("Projekte"))
            import_services(records("Sales"), records("Abos"), ctx, reports["Leistungen"], user=user,
                            with_quotes=with_quotes, company=company)
        if probe:
            transaction.set_rollback(True)
    return reports
