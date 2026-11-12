# Frappe 0.2 — jede Frappe-App in der WebSuite

**Status:** ○ geplant. Gewünscht am 26.10.2026 (genannt: Frappe Insights, Lending, Helpdesk, CRM, Learning, HR und ERPNext): Die wichtigen Frappe-Apps sollen alle
erreichbar sein. In der WebSuite sieht man die einfachsten Einstellungen und springt von dort in
die App. Braucht [Frappe 0.1](../v0-1/index.md) (Instanz, Nachinstallieren, Anmeldung über
`modulstack_base`, „Öffnen in …“).

## Zwei Arten

| Art | Wann | Wie |
|---|---|---|
| **Anbieter eines Moduls** | Die WebSuite hat für die Aufgabe ein eigenes Modul | Erweiterung des Moduls (`crm.frappe_crm`, `tickets.helpdesk`, `buchhaltung.erpnext`, `hr.erpnext`). Die Daten erscheinen in der WebSuite, Feinheiten macht man in der App — wie bisher geplant |
| **Frappe-App für sich** | Es gibt kein Modul dafür, und eines zu bauen lohnt nicht | Erweiterung des Moduls `frappe` (`frappe.<app>`). Sie bringt eine Kachel im App-Menü, eine Einstellungsseite mit dem Nötigsten und den Knopf „In <App> öffnen“ (Tab oder Fenster, angemeldet über `modulstack_base`) |

Eine App-Kachel ist **kein eigenes Store-Paket.** Sie kommt mit dem Modul `frappe` und wird in
seinen Einstellungen eingeschaltet ([Grundsatz](../../../../konzept/erweiterungen.md)). Einschalten
installiert die Frappe-App nach (Frappe 0.1), Ausschalten blendet sie aus, die Daten bleiben.

## Was die Einstellungsseite zeigt

Nur, was man beim Einrichten braucht und ohne Lesen versteht:

- Stand (läuft, Version, letzte Sicherung) als Punkt mit Tooltip.
- Die zwei bis fünf Einstellungen, die jeder setzt (z. B. bei HRMS Urlaubstage und Feiertagsliste,
  bei Frappe Learning Name der Lernplattform), geschrieben über die API der App.
- Wer darf: Rollen der App aus den Konten der WebSuite (`modulstack_base`).
- „In <App> öffnen“ als primärer Knopf, dazu Sprünge zu den häufigsten Seiten der App.

Alles Weitere bleibt in der App. Die WebSuite baut ihre Oberfläche nicht nach.

## Welche Apps

Ob eine App für Frappe 16 bereitsteht, prüft der Bau des Image. Die Reihenfolge ergibt sich aus
dem Bedarf.

| App | Wofür | Art | Status |
|---|---|---|---|
| ERPNext | Buchhaltung, Lager, Einkauf, Verkauf, Fertigung | Anbieter: [Buchhaltung](../../../erpnext/roadmap/index.md), [Warenwirtschaft](../../../warenwirtschaft/roadmap/index.md) | ○ geplant dort |
| Frappe HR (HRMS) | Personal, Urlaub, Gehalt | Anbieter: [Buchhaltung 0.4](../../../erpnext/roadmap/v0-4/index.md) (später Modul HR) | ○ geplant dort |
| Frappe CRM | Vertrieb | Anbieter: `crm.frappe_crm` | ✅ |
| Frappe Helpdesk | Tickets | Anbieter: `tickets.helpdesk` | ✅ |
| Frappe Insights | Auswertungen über alle Frappe-Daten | Anbieter: [KPI 0.2](../../../kpi/roadmap/v0-2/index.md) (`kpi.insights`) | ○ geplant dort |
| Drive | Dateien in Frappe | `frappe.drive` (Nextcloud bleibt der Standard) | ○ |
| Frappe Learning (früher LMS) | Schulungen, Kurse | `frappe.lms` | ○ |
| Frappe Lending | Kreditverwaltung für Kunden, die selbst Geld verleihen (Leasing, Finanzierung): Anträge, Auszahlung, Tilgung, Zinsen; braucht ERPNext. **Nicht** für Ratenzahlung eigener Kunden, die geht über [Leistungen 0.3](../../../leistungen/roadmap/v0-3/index.md) (*Payment Schedule* in ERPNext) | `frappe.lending`, nur auf Wunsch eines Kunden | ○ |
| Builder | Webseiten aus Frappe-Daten | `frappe.builder` (neben dem Modul Webseiten) | ○ |
| Gameplan | Abstimmung im Team, Diskussionen | `frappe.gameplan` | ○ |
| Wiki | Wissensdatenbank – Inhalte auch als Quelle in [Wissen in Learn](../../../learn/wissen.md) (`learn.erpnext`) | `frappe.wiki` | ○ |
| Raven | Chat im Team | `frappe.raven` (Matrix bleibt der Standard) | ○ |
| Print Designer | Druckvorlagen für Rechnungen und Angebote | `frappe.print_designer` (Einstellung bei der Buchhaltung) | ○ |
| Payments | Zahlungsanbieter für ERPNext und Webshop | `frappe.payments` | ○ |

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Baustein in `public/` des Moduls `frappe`: Kachel, Einstellungsseite (Stand, Rollen, Öffnen), Einstellungen der App über ihre API lesen und schreiben — eine Erweiterung je App beschreibt nur noch ihre Felder | 2 Tage | ○ |
| Erste Kachel: Frappe Learning | ½ Tag | ○ |
| Weitere Kacheln je Bedarf | je ½ Tag | ○ |
| Prüfen im Bau des Image, welche Apps zu Frappe 16 passen; Speicherbedarf je App im Store anzeigen | ½ Tag | ○ |
