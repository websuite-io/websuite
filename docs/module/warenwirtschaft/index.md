# Warenwirtschaft

**Aktuelle Version:** — (noch kein Code)

Bestand, Produktion und Lieferungen auf einen Blick — gerechnet und gepflegt in **ERPNext**, gezeigt
in der WebSuite. Gewünscht am 22.10.2026; Gesamtbild:
[ERPNext als Rückgrat](../frappe/roadmap/v0-1/erpnext-rueckgrat.md).

| Seite | Was | aus ERPNext |
|---|---|---|
| Bestand | Artikel mit Bestand je Lager, unter Meldebestand zuerst | `Item`, `Bin`, `Warehouse` |
| Produktion | Fertigungsaufträge mit Status, Termin, Fortschritt | `Work Order`, `Job Card` |
| Lieferungen | Aufträge und Lieferungen mit Lieferstatus | `Sales Order`, `Delivery Note` |

Ein Klick öffnet den Datensatz in ERPNext (Tab oder Fenster, wählbar). Am Kunden im CRM stehen
seine offenen Aufträge und Lieferungen. Die WebSuite pflegt nichts davon doppelt; sie fragt live ab.

Das Modul gibt es nur mit ERPNext (Anbieter `warenwirtschaft.erpnext`); Produktion und Lieferungen
lassen sich als Teile abschalten. [Roadmap](roadmap/index.md).
