# Frappe

**Aktuelle Version:** v0.1.0 (Beta)

**Status:** 🚧 erste Version am 26.10.2026 (gewünscht am 20.10.2026) · **Art:** System-Modul mit Einstellungsseite (Einstellungen → Module → Frappe) ·
**Repository:** eigenes, sobald es Code gibt; die Frappe-Apps und das Image in `modulstack-frappe`

Teil des Plans [Module für Aufgaben, Apps als Anbieter](../../roadmap/v1-3/anbieter.md); zuerst
gebraucht von [ERPNext 0.2](../erpnext/roadmap/v0-2/index.md).

**Das Modul `frappe` ist die gemeinsame Stelle für alles, was auf Frappe läuft** (entschieden am
20.10.2026): die Verbindung, die Installation und das Nachinstallieren von Frappe-Apps. Es hat
keine eigenen Seiten. Die Erweiterungen der Module (`buchhaltung.erpnext`, `crm.frappe_crm` …)
hängen mit `depends_on` davon ab und sagen über seine Schnittstelle (`public/`), welche
Frappe-Apps sie brauchen. Der Core kennt Frappe nicht.

**Eine Frappe-Instanz je Server, die mehreren Modulen dient.** ERPNext ist nur eine von vielen
Frappe-Apps. Frappe CRM, Helpdesk und HRMS laufen auf demselben Framework. Statt „ERPNext
installieren“ gibt es eine Frappe-Instanz. Auf ihr ist nur installiert, was die gewählten
Erweiterungen der Module brauchen. Standardmässig ist das nichts ausser Frappe selbst.

## Wie Frappe aufgebaut ist

| Begriff | Was |
|---|---|
| **Frappe** | das Framework (Python, MariaDB, Redis) |
| **Frappe-App** | ERPNext, HRMS, Frappe CRM, Helpdesk, Drive, Insights … und unsere eigenen ([ERPNext anpassen](../erpnext/roadmap/v0-2/anpassen.md)) |
| **Bench** | der Code aller Apps, die zur Verfügung stehen |
| **Site** | eine Datenbank; auf ihr sind nur die Apps *installiert*, die man ihr gibt (`bench --site … install-app <app>`) |

Frappe CRM und Helpdesk brauchen kein ERPNext. HRMS braucht ERPNext. Alle Apps einer Bench
müssen zur selben Hauptversion von Frappe passen (heute 16). Dass Frappe CRM und Helpdesk
für diese Version bereitstehen, wird beim Bau des Image geprüft.

## Container

Wie im offiziellen `frappe_docker` laufen **mehrere Container aus einem Image**: Web (gunicorn),
nginx, websocket, zwei Worker (kurz, lang) und Planer, dazu MariaDB und Redis. Das sind rund acht
Container, beschrieben in einer Compose-Datei.

**Unser Image enthält den Code aller angebotenen Apps.** Auf der Site ist zuerst nur Frappe
installiert. Kommt eine App dazu, reicht `install-app` und `migrate`, ohne neues Image und ohne
Neustart der Container. Ein neues Image braucht es nur für eine neue Version oder eine App, die
noch nicht im Katalog war.

## Wahl über die Erweiterungen

Man wählt nicht Frappe-Apps, sondern **Erweiterungen der Module**. Jede meldet beim Modul `frappe`, welche Apps sie braucht (`require_apps([...])` aus `modules/frappe/public/`, in ihrem `ready()`); die Installation leitet die Liste daraus ab:

| Modul der WebSuite | Erweiterung (Anbieter) | Frappe-Apps auf der Site |
|---|---|---|
| Buchhaltung | `buchhaltung.erpnext` (heute Modul `erpnext`) | `erpnext`, `modulstack_erp` |
| HR | `hr.erpnext` | `erpnext`, `hrms`, `modulstack_erp` |
| CRM | `crm.frappe_crm` — oder `crm.erpnext` (Kunden, Angebote) | `crm` bzw. `erpnext` |
| Tickets | `tickets.helpdesk` — gibt es schon ([Ticket 0.3](../tickets/roadmap/v0-3/index.md#frappe-helpdesk-als-quelle)), vorerst mit eigener Verbindungsart `frappe` | `helpdesk` |
| alle | — | `modulstack_base` (Anmeldung, Konten, `api.info`) |

Ohne Erweiterung arbeitet jedes Modul allein, mit eigenen Daten in modulstack.app.

## Wo gewählt wird

- **In der Einrichtung** (Schritte der Module, gibt es schon): je Modul „allein“ oder ein
  Anbieter. Braucht eine Wahl Frappe, kommt die Frage nach Firma, Kontenrahmen, Branchenpaket
  und Demo-Daten dazu, und Frappe wird mit genau diesen Apps installiert.
- **Später** unter Einstellungen → Module: eine Erweiterung einschalten installiert ihre
  Frappe-Apps auf der vorhandenen Site nach. Das läuft als Aufgabe, mit Sicherung davor.
  Ausschalten deinstalliert nichts, die Daten bleiben in Frappe.
- **Fremdes Frappe** (nur „Verbinden“): das Modul liest die installierten Apps
  (`frappe.client.get_installed_apps` bzw. `api.info`) und bietet nur Erweiterungen an, deren
  Apps da sind.

## Eine Verbindung für alle

Die Verbindungsart heisst **`frappe`**: Adresse intern, Adresse für den Browser, API-Schlüssel.
Alle Erweiterungen teilen sie. **Seit 20.10.2026 geht das ohne eigenes Modul:** der Core lässt
mehrere Module dieselbe Art anmelden ([Eine Art für mehrere Module](../../backend/verbindungen.md#eine-art-für-mehrere-module)),
heute `tickets.helpdesk` und `crm.frappe_crm`. Die heutige Art `erpnext` zieht dorthin um.

## Was es heute gibt (20.10.2026)

- **Repository `modulstack-frappe`** (lokal neben `modulstack-dev`, auf Forgejo noch anzulegen):
  `Containerfile` (nach `frappe_docker`, Frappe 16), `apps.json` (Helpdesk, Telephony, Frappe CRM,
  WhatsApp), `compose.yaml` (zehn Dienste), `resources/create-site.sh`.
- **Installieren über Libre Workspace:** Server → Apps → „Eigene App“ → Quelle Git, Datei
  `compose.yaml`, Subdomain etwa `frappe`, Port 8095. Libre Workspace baut das Image selbst.
- **Erster Start:** Site `frontend`, die Apps aus `INSTALL_APPS` (Vorgabe `helpdesk,crm`),
  Zeitzone Europe/Berlin, Sprache Deutsch, „Skip Email Workflow“ im Helpdesk; das Passwort des
  Administrators steht im Protokoll des Dienstes `create-site` (oder vorher `ADMIN_PASSWORD` in `.env`).
- **Nachinstallieren:** App in `INSTALL_APPS` eintragen, neu starten - `create-site` installiert
  fehlende Apps und migriert. Das ist der Vorläufer des Nachinstallierens aus der WebSuite.
- **Geprüft** lokal in Docker (20.10.2026): Bau, erster Start, Helpdesk 1.31 und Frappe CRM 1.88
  auf Frappe 16.52, beide Erweiterungen gegen diese Instanz.

Was geplant ist: [Roadmap](roadmap/index.md).
