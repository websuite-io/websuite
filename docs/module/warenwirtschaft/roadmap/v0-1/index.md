# Warenwirtschaft 0.1 — Bestand, Produktion, Lieferungen

**Status:** ○ geplant. Gewünscht am 22.10.2026. Braucht Core 1.3 und
[Frappe 0.1](../../../frappe/roadmap/v0-1/index.md) (Client, Liste aus Beschreibung, Öffnen).
Gesamtbild: [ERPNext als Rückgrat](../../../frappe/roadmap/v0-1/erpnext-rueckgrat.md).

| Punkt | Aufwand | Status |
|---|---|---|
| Modul `warenwirtschaft` (App), `depends_on: ["frappe"]`, meldet die Frappe-App `erpnext` an; Seitenleiste Bestand, Produktion, Lieferungen | ½ Tag | ○ |
| Bestand: Artikel mit Menge je Lager, Meldebestand, Suche; Widget „Unter Meldebestand“ | 1 Tag | ○ |
| Erweiterung **Produktion**: Fertigungsaufträge mit Status, Termin, Fortschritt (`Work Order`, `Job Card`) | 1 Tag | ○ |
| Erweiterung **Lieferungen**: Aufträge und Lieferscheine mit Lieferstatus (`Sales Order`, `Delivery Note`) | 1 Tag | ○ |
| Am Kunden im CRM (Platz `crm.organization`): offene Aufträge und Lieferungen, über die Zuordnung Organisation ↔ Kunde der Buchhaltung | ½ Tag | ○ |
| Öffnen in ERPNext an jeder Zeile (Tab oder Fenster) | Stunden | ○ |
| Rechte: Bestand sehen, Produktion sehen (Einstellungen → Gruppen) | Stunden | ○ |

**Fertig, wenn** mit einem ERPNext mit Demo-Daten die drei Seiten Bestand, Fertigungsaufträge und
Lieferungen live zeigen, ein Klick den Datensatz in ERPNext öffnet und am Kunden im CRM seine
offenen Aufträge stehen.
