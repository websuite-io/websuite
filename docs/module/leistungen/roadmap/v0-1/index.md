# Leistungen 0.1 — Produkte und Leistungen

**Status:** 🚧 in Arbeit (Beta), seit 25.10.2026. Braucht Core 1.3.2.

## Neu in dieser Version

- **Neu:** **Produktkatalog:** Ihre Produkte mit Kategorie, Preis und Zahlungsart als Vorgabe, jedes mit eigener Nummer (P1, P2 …).
- **Neu:** **Rechnungen zuordnen:** Im Formular einer Leistung wählen Sie die Rechnungen aus der Buchhaltung, die dazugehören – beim Retainer jede Monatsrechnung.
- **Neu:** **Leistungen je Kunde:** Was eine Organisation gekauft hat – einmalig, monatlich, jährlich oder in Raten – mit Start, Ende, Kündigungsfrist und Stand; an der Organisation im CRM und als Liste über alle Kunden.

| Punkt | Status |
|---|---|
| Modelle `Product` (`P{n}`, über alle gezählt, nie geändert) und `Service` (an Organisation, Kontakt, Produkt) | ✅ |
| Datenbank-API, Sicherung, öffentliche Schnittstelle `customer_services` für das Portal | ✅ |
| Seiten `/leistungen` und `/leistungen/produkte`, Sheet zum Anlegen und Ändern (Produkt belegt Bezeichnung, Preis, Zahlungsart vor) | ✅ |
| Beitrag an der Organisation im CRM | ✅ |
| Tests (Nummer, Kontakt einer fremden Organisation, Anlegen über die API, Sicherung, Portal-Auswahl) | ✅ |
| Projekt an einer Leistung: `project_id` (ohne Fremdschlüssel - das Modul kennt Projekte nicht), Auswahl im Formular über den Platz `leistungen.service.project`, den Projekte füllt; das Portal gruppiert danach | ✅ |
| Rechnungen an einer Leistung: `invoice_numbers` (Nummern aus ERPNext, geprüft); im Formular der Platz `leistungen.service.invoices` (`{ organizationId, values }`, der Beitrag schreibt `values.numbers`), den die Buchhaltung mit ihren gebuchten Rechnungen der Organisation füllt; das Modul kennt ERPNext nicht | ✅ |
| Rechnungen nur aus der Company des Unternehmens der Leistung ([Core 1.3.5 Stufe 5](../../../../roadmap/v1-3-5/index.md#stufe-5-erpnext-je-unternehmen)): der Platz bekommt `companyId`, die Buchhaltung bietet nur deren Rechnungen an | ✅ (27.10.2026) |

Dabei im Core: die Sicherung schreibt Beträge (`Decimal`) als Text (`platform/backup.py`
`serialize_value`) - sonst bräche jede Sicherung mit einem Preis ab.

Entschieden beim Bau: wer das Modul sieht, liest und schreibt alles (wie Projekte); eine gelöschte
Organisation nimmt ihre Leistungen mit; Produkte werden abgeschaltet statt gelöscht; bei Raten ist
der Preis der Gesamtpreis, das Sheet zeigt die Rate.

## Offen

- **Nummer einer Leistung:** das ID-Schema lässt „SalesID“ offen („Zusammensetzung?“). Vorschlag:
  `O{id}L{n}` - erst mit dem Okay des Betreibers.
- **Übernahme aus NocoDB** (40 Sales, 6 Abos, 3 Produkte): ein Befehl wie `crm_nocodb_import` -
  eigener Punkt, wenn gewünscht.
