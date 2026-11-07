# Projekte 0.5 — Projekte aus ERPNext

**Status:** ○ geplant. Gewünscht am 22.10.2026. Braucht [Frappe 0.1](../../../frappe/roadmap/v0-1/index.md)
(Client, Liste aus Beschreibung, Öffnen). Gesamtbild:
[ERPNext als Rückgrat](../../../frappe/roadmap/v0-1/erpnext-rueckgrat.md).

Ist ERPNext angebunden, **führt ERPNext die Projekte**: Projekte, Aufgaben, Termine, Fortschritt
liegen dort. Die WebSuite zeigt die Liste der offenen Projekte mit Status, Terminen und Fortschritt,
an der Organisation im CRM ihre Projekte; ein Klick öffnet das Projekt in ERPNext (Kanban,
Aufgaben, Gantt). Ohne ERPNext arbeitet das Modul wie heute mit eigenen Daten.

| Punkt | Aufwand | Status |
|---|---|---|
| Anbieter-Naht im Modul: die Seiten lesen über eine Schnittstelle (`public/`), nicht direkt aus den eigenen Tabellen; Vorgabe „eigene Daten“ | 1–2 Tage | ○ |
| Erweiterung `projekte.erpnext`: Projekte (`Project`), Aufgaben (`Task`) live aus ERPNext; Liste aus Beschreibung; Status und Fortschritt wie in ERPNext | 2 Tage | ○ |
| Öffnen in ERPNext an jeder Zeile und auf der Projektseite (Tab oder Fenster, [Frappe 0.1](../../../frappe/roadmap/v0-1/index.md)) | Stunden | ○ |
| Organisation ↔ Kunde aus der Buchhaltung: Projekte einer Organisation am CRM (Platz `crm.organization`) | ½ Tag | ○ |
| Kunden-Portal und Tickets am Projekt mit Projekten aus ERPNext (Kennung des Projekts drüben) | 1 Tag | ○ |
| Umzug: vorhandene Projekte der WebSuite einmal nach ERPNext übernehmen | 1 Tag | ○ |

**Fertig, wenn** mit eingeschalteter Erweiterung die Liste die offenen Projekte aus ERPNext zeigt,
ein Klick das Projekt in ERPNext öffnet und ohne die Erweiterung alles wie heute läuft.
