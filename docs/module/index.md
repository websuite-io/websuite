# Module

Ein Modul ist eine fachliche Anwendung auf dem Core: eigene Seiten, eigene Tabellen, eigene
Einstellungen — angemeldet bei der Plattform, nicht von ihr gekannt. Was ein Modul ist und
was der Core ihm zusagt, steht im [White Paper](../index.md#module) und unter
[Modul und Plattform](../konzept/modul-und-plattform.md).

Jedes Modul hat hier zwei Teile: **Funktionen** — wie es heute arbeitet — und eine **eigene
Roadmap** mit eigenen Versionen. Die [Roadmap von modulstack.app](../roadmap/index.md) plant nur
den Core; braucht ein Modul etwas vom Core, steht es dort als Punkt mit einem Verweis hierher.

## Zwei Arten von Modulen

- **Apps** erscheinen im App-Menü, auf dem Dashboard und mit eigenem Bereich in den
  Einstellungen – Skript, CRM, Ticket und so weiter.
- **System-Module** erscheinen nicht als App, sondern sind Teil der Hülle – die Kopfzeile, das
  Dashboard, der Desktop.

Heute ist jedes Modul eine App; die zweite Art, die Steckplätze in der Hülle und das Abschalten
von Modulen und Erweiterungen in den Einstellungen plant [Core 1.2](../roadmap/v1-2/index.md). Alle
Module liegen im Repository der WebSuite und kommen mit ihrem Update
([1.3.9 — Ein Repository](../roadmap/v1-3-9/index.md)); fremde Module kommen als Community-Module
über den [Store](store/index.md).

### Apps

| Modul | Zweck | Version | Status |
|---|---|---|---|
| [Skript](skript/index.md) | Verkaufsskripte auswendig lernen — Abschnitt für Abschnitt, mit Wiederholung nach Plan | v0.13.0 (Beta) | ✅ in Betrieb |
| [CRM](crm/index.md) | Organisationen mit Status (Lead bis Kunde) und Kontakte; Dubletten, Import aus Excel, Wiedervorlagen; Anrufe mit dem Skript daneben; Erweiterung Frappe CRM | v0.9.0 (Beta) | ✅ in Betrieb |
| [Doku](doku/index.md) | Die Dokumentation als App, im iFrame | v0.1.0 (Beta) | ✅ in Betrieb |
| [Ticket](tickets/index.md) | Anfragen von Kunden an Organisationen, mit Verlauf, Textbausteinen, Warteschlangen (auch reihum) und Fristen in Geschäftszeiten; Aufteilen, Zusammenführen, Massenänderung; Tickets per Mail, Zufriedenheit, Nextcloud Deck, Helpdesk; später Talk, WhatsApp | v0.7.0 (Beta) | ✅ in Betrieb |
| [Projekt](projekte/index.md) | Projekte an einer Organisation mit Aufgaben (Zuständiger, Frist, Board, Anhänge, Import), Meilensteinen, Vorlagen; Tickets am Projekt (Erweiterung); Stand im Kunden-Portal | v0.9.0 (Beta) | ✅ in Betrieb |
| [Webseiten](webseiten/index.md) | Alle WordPress-Seiten mit Status (erreichbar, Zertifikat, Fassung, Updates) und Besuchern aus Umami; Plugin „WebSuite für WordPress“ | v0.2.0 (Beta) | ✅ in Betrieb |
| [Kampagnen](kampagnen/index.md) | Alle Kennzahlen der Werbeanzeigen (Meta, Google, LinkedIn) und Webseiten (Umami), verbunden mit Leads und Kunden im CRM | v0.4.2 (Beta) | ✅ in Betrieb |
| [Buchhaltung](erpnext/index.md) | Rechnungen, offene Posten, Angebote; gerechnet wird in ERPNext (Verbindung), gearbeitet in der WebSuite | v0.1.1 (Beta) | ✅ in Betrieb |
| [KPI](kpi/index.md) | Auswertungen zusammenklicken: Zeitreihe, Trichter, Liegezeit, Häufigkeit über alles, was geschieht; optional aufs Dashboard; Diagramme aus Frappe Insights | v0.2.0 (Beta) | 🚧 in Arbeit |
| [Demo](demo/index.md) | Zweite Installation zum Vorführen: Beispieldaten in allen Modulen, Zugänge, nachts zurücksetzen | v0.1.0 (Beta) | 🚧 in Arbeit |
| [Warenwirtschaft](warenwirtschaft/index.md) | Bestand, Produktion und Lieferungen aus ERPNext; am Kunden im CRM | — | ○ geplant |
| [Testversion](testversion/index.md) | Empfang für Interessenten: eigene Demo je Interessent mit Demo-Daten, Lead ins CRM, nach 24 h gelöscht (nur im Produkt `demo_empfang`) | — | ○ geplant |
| [Zeiterfassung](zeiterfassung/index.md) | Arbeitszeit an Organisation und Ticket festhalten: Stoppuhr, Woche, Export (Time Tracking) | — | ○ geplant |
| [Kunden-Portal](kunden-portal/index.md) | Kunden sehen und eröffnen die Tickets ihrer Organisation, sehen den Stand ihrer Projekte und ihre Rechnungen, laden Dokumente, melden sich mit zweitem Faktor an, verwalten ihr Konto | v0.6.0 (Beta) | ✅ in Betrieb |
| [Store](store/index.md) | Module der WebSuite ein- und ausschalten, Community-Module aus Katalog, Git-Repository oder ZIP installieren, Server-Apps | v0.2.0 (Beta) | 🚧 in Arbeit |
| [Libre Workspace](libreworkspace/index.md) | Der Server unter WebSuite: Apps, Gesundheit, Aufgaben, Einrichtung, Verwaltung — Libre Workspace bleibt unverändert | v0.1.5 (Beta) | 🚧 in Arbeit |
| [Leistungen](leistungen/index.md) | Was ein Kunde gekauft hat (Server, Webseite, Wartung, Rack …) mit Produktkatalog: einmalig, wiederkehrend oder in Raten; Fristen, Rechnungen in ERPNext | v0.1.0 (Beta) | 🚧 in Arbeit |
| [Berichte für Kunden](berichte/index.md) | Monatsbericht je Kunde aus Webseiten, Kampagnen, Tickets, Projekten und Stunden – PDF oder im Kunden-Portal | — | ○ geplant |
| [Angebote](angebote/index.md) | Angebot aus dem Lead, Annahme online, Auftrag, Projekt und Vertrag daraus; gerechnet in ERPNext | — | ○ geplant |
| [Zugänge der Kunden](zugaenge/index.md) | Zugangsdaten sicher teilen (Send von Vaultwarden); WordPress-, Hosting- und DNS-Zugänge je Kunde aus Vaultwarden, mit Recht und Protokoll | v0.1.0 (Beta) | 🚧 Beta |
| [Newsletter](newsletter/index.md) | Newsletter an Kontakte aus dem CRM: Listen, Double-Opt-In, Kampagnen und Zahlen; verschickt in Listmonk | — | ○ geplant |
| [Mail](mail/index.md) | Postfächer abholen, Unterhaltungen lesen, Kunden zuordnen, antworten; Mail-Verlauf im CRM (`crm.mail`), Tickets per Mail (`tickets.mail`) | v0.1.0 (Beta) | 🚧 in Arbeit |
| [VPN](vpn/index.md) | Geräte ins VPN bringen, Zugang über Rechte, Split-DNS; Anbieter NetBird (installiert über Libre Workspace) | — | ○ geplant |
| [Learn](learn/index.md) | Lerninhalte in Akademien, Kursen, Modulen und Lektionen; Editor aus Blöcken, Lektion mit Fortschritt | v0.1.0 (Beta) | 🚧 im Bau |
| [Automationen](automationen/index.md) | Fertige Automationen für die Module hinzufügen, ein- und ausschalten; ausgeführt und bearbeitet in n8n oder Activepieces beim Kunden; eigene Regeln als Formular; Frappe als Auslöser und Ziel | v0.5.0 (Beta) | 🚧 in Arbeit |
| [Software-Dokumentation](software-doku/index.md) | Dokumentation mit AFFiNE und LearningSuite | — | ○ geplant |

### System-Module

| Modul | Zweck | Version | Status |
|---|---|---|---|
| [Kopfzeile](kopfzeile/index.md) | Die Leiste oben: App-Menü, App-Name, Konto | — | ○ geplant |
| [Dashboard](dashboard/index.md) | Die Startseite: Widgets für Apps, Kennzahlen, Server, Diagramme | v0.4.0 (Beta) | ✅ in Betrieb |
| [Frappe](frappe/index.md) | Eine Frappe-Instanz für ERPNext, HRMS, Frappe CRM, Helpdesk, Insights: Verbindung, Stand der Instanz, welche Apps die Erweiterungen brauchen; Einstellungsseite | v0.1.0 (Beta) | 🚧 in Arbeit |
| [KI](ki/index.md) | Chat unten rechts (klein, groß, als Fenster) und Vorschläge an Textfeldern über das KI-Gateway von Libre Workspace oder eine eigene Verbindung; im Kunden-Portal „Fragen Sie uns“ und Antwortentwürfe an Tickets; Werkzeuge der MCP-Verbindungen im Chat | v0.4.0 (Beta) | 🚧 in Arbeit |
| [Desktop](desktop/index.md) | Fenster über jeder Seite, Taskleiste, Fensterliste und Tastenkürzel, Fenster je Konto; Links/Support in der Kopfzeile (Erweiterung) | v1.0.0 (Release) | ✅ in Betrieb |

Das Produkt, das Core und Module zusammensteckt, liegt in `products/websuite/` — im selben Repository.

✅ in Betrieb · 🚧 in Arbeit · ○ geplant

## Wo ein Modul im Code liegt

Jedes Modul in `modules/<name>/`: `module.json` (Name, Version, `requires_core`,
`depends_on`, `npm_dependencies`), `backend/` als Django-App, `frontend/` mit `module.ts`,
`routes/` mit seinen Adressen, `public/` als Schnittstelle für andere Module. Ausgeliefert wird
es mit dem Produkt (`products/<name>/product.json`); installiert, deinstalliert und geschaltet
unter Einstellungen → Module ([Module verwalten](../backend/module-verwalten.md)). Der ganze Baum und die Regeln stehen unter
[Ordnerstruktur](../ordnerstruktur.md).

## Versionen

Jedes Modul zählt seine Versionen selbst; die gültige steht in seiner `module.json`. Jede
Version eines Moduls nennt die Core-Version, die sie braucht — dasselbe, was
`requires_core` beim Start prüft.
