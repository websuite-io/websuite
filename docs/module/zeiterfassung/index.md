# Zeiterfassung

**Aktuelle Version:** — (noch kein Code)

**Status:** ○ geplant · **Art:** App · **Repository:** eigenes, sobald es Code gibt

Arbeitszeit festhalten (Time Tracking): wer wie lange woran gearbeitet hat — an einer
Organisation aus dem [CRM](../crm/index.md), einem [Ticket](../tickets/index.md) oder später
einem [Projekt](../projekte/index.md). Grundlage für Abrechnung und für den Überblick, wohin
die Zeit geht.

## Was dazugehört

- **Stoppuhr** — starten, anhalten, eine läuft je Konto; sichtbar in der Kopfzeile, solange sie läuft
- **Einträge von Hand** — Datum, Dauer oder von/bis, Beschreibung
- **Bezug** — Organisation, optional Ticket (später Projekt); „abrechenbar“ ja/nein
- **Übersicht** — eigene Woche, Summen je Tag und je Organisation; Admins sehen das Team
- **Auf anderen Seiten** — Zeiten und „Zeit starten“ auf dem Ticket und der Organisation
  (Beiträge zu `crm.organization` und einem Platz der Tickets), ohne dass CRM oder Tickets
  die Zeiterfassung kennen
- **Export** als CSV für die Abrechnung

## Offen

- Sehen alle im Team die Zeiten der anderen, oder nur Admins? (Vorschlag: eigene immer, fremde
  nur Admins)
- Stundensätze und Rechnungen im Modul, oder nur Export an ein Rechnungsprogramm?
- Sollen Kunden im [Kunden-Portal](../kunden-portal/index.md) die abrechenbaren Zeiten sehen?

**Tagesspur** ([0.3](roadmap/v0-3/index.md)): was jemand in der WebSuite getan hat, kommt aus dem
[Ereignisspeicher](../../roadmap/v1-3/ereignisspeicher.md) als Vorschlag in seinen Tag — die rohe
Spur sieht nur die Person selbst. Auswertungen über Abläufe und Teams macht das Modul
[KPI](../kpi/index.md).

Was geplant ist: [Roadmap](roadmap/index.md).
