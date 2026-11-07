# Kampagnen 0.3 — Besucher und Leads je Kampagne

**Status:** ✅ fertig (19.10.2026), vor [0.2](../v0-2/index.md) — die Werbe-Kennzahlen warten auf Zugänge der Plattformen. Braucht [Webseiten 0.2](../../../webseiten/roadmap/v0-2/index.md)
(Umami) und [Kampagnen 0.1](../v0-1/index.md).

Die Kennzahlen der Webseiten holt und zeigt das Modul [Webseiten](../../../webseiten/index.md);
hier werden sie mit den Kampagnen und dem CRM zusammengeführt (`depends_on: ["crm", "webseiten"]`,
gelesen über `modules/webseiten/public/`).

## Neu in dieser Version

- **Neu:** **Übersicht der Kampagnen:** Je Kampagne oder Quelle Besucher, Leads, Termine und Kunden – und wie viele Besucher Lead und wie viele Leads Kunde wurden.
- **Neu:** **Zeitraum wählbar:** Zeitraum wählbar (7, 30, 90, 365 Tage); ein Klick auf eine Kampagne zeigt ihre Leads.
- **Geändert:** **Neue Adresse:** „Leads je Kampagne“ liegt jetzt unter `/kampagnen/leads`.

| Punkt | Status |
|---|---|
| Je Kampagne: Besucher und Besuche aus Umami (über `utm_campaign`), daneben Leads, Termine, Kunden aus dem CRM | ✅ (Besucher; Besuche nicht – Umami gruppiert nach Kampagne nur Besucher) |
| Anteil Besucher → Lead und Lead → Kunde je Kampagne, Plattform und Zeitraum | ✅ (Plattform = `utm_source`) |
| In der Übersicht der App eine Spalte „Besucher“ neben Ausgaben und Leads (aus 0.2) | 🚧 Besucher und Leads ✅; Ausgaben mit 0.2 |

**Fertig, wenn** je Kampagne zu sehen ist, wie viele Besucher sie gebracht hat und wie viele davon
Lead und Kunde wurden.

✅ **Erledigt** (19.10.2026):

- `backend/overview.py`: Leads zählen nach dem **ersten Kontakt** (erste Einsendung), im
  Zeitraum, in dem sie einging; Termine und Kunden: was bis heute aus ihnen wurde
  (`lead_outcomes()` in `modules/crm/public/`, Kunde = `kunde` oder `gekuendigt`, Termin = ein Anruf
  mit Ergebnis „Termin“). Besucher live über `visitors_by_campaign()`/`visitors_by_source()` aus
  `modules/webseiten/public/`.
- `depends_on: ["crm", "webseiten"]`. Ohne verbundene Umami-Seite steht bei den Besuchern „–“.
- Tests in `backend/test_kampagnen.py` (Umami ersetzt).

