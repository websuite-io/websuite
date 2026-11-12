# Version 1.3 — WebSuite auf modulstack.app

**Status:** ✅ fertig — Release `v1.3.0` am 22.10.2026 (derselbe Stand wie `v1.3.0-beta.21`). Setzt [1.0.1](../v1-0-1/index.md) voraus; braucht den Server aus
[1.1](../v1-1/index.md) **nicht** — WebSuite läuft auf Libre-Workspace-Servern.

## Neu in dieser Version

- **Neu:** **Neben Libre Workspace:** WebSuite läuft neben Libre Workspace auf demselben Server – ein Befehl installiert sie, angemeldet wird mit dem Konto von Libre Workspace.
- **Neu:** **Updates aus der App:** Kanal Beta oder Release wählen, „Jetzt aktualisieren“ oder nachts von selbst; schlägt ein Update fehl, kommt der vorige Stand zurück.
- **Neu:** **Module einzeln aktualisieren:** Module einzeln aktualisieren, jedes mit eigenem Kanal – unter Einstellungen → Über, mit dem, was neu ist, schon vor dem Update.
- **Neu:** **Gruppen und Rechte:** Je Modul festlegen, wer es sieht, und einzelne Rechte (etwa Besucherzahlen oder Rechnungen) an Gruppen und Konten vergeben.
- **Neu:** **Verbindungen an einer Stelle:** Verbindungen zu anderen Diensten (NocoDB, n8n, Nextcloud, ERPNext …) an einer Stelle; „In … anlegen“ öffnet die richtige Stelle der App als Fenster daneben.
- **Neu:** **Apps als Fenster:** Apps als Fenster oder Vollbild, die offene App und die Fenster oben in der Kopfzeile, dazu ein App-Umschalter mit Suche.
- **Neu:** **Deutsch und Englisch:** Deutsch und Englisch – in der App, in der Einrichtung und jetzt auch im Terminal bei Installation und Update.
- **Neu:** **Kunden-Portal mit Konten:** Kunden-Portal mit eigenen Konten, „Passwort vergessen“ für lokale Konten.
- **Neu:** **Webhooks nach außen:** Ereignisse der Module als Webhooks nach außen und ein Speicher für alles, was geschieht – Grundlage für KPI.
- **Neu:** **Doku als App:** die Doku als App, und nach jedem Update ein Fenster „Neu in …“.
- **Geändert:** **Einstellungen mit Seitenleiste:** Einstellungen mit Seitenleiste und Suche; Helligkeit und Einstellungen im Profilmenü; Farben und Logo von WebSuite.
- **Geändert:** **Frische Anmeldung:** heikle Aktionen fragen nach einer frischen Anmeldung – bei Konten aus Libre Workspace in einem kleinen Fenster, die Seite bleibt stehen.
- **Behoben:** **Speichern im Dialog:** „Speichern“ im Dialog einer Verbindung wirkte gesperrt, ohne zu sagen, warum.

### Backend

- **Sicherheit:** **Sicherheitsprüfungen:** viele Funde aus zwei Sicherheitsprüfungen behoben; die Dienste laufen gehärtet, `/admin` ist im Betrieb aus.

**Abschluss (entschieden am 22.10.2026):** 1.3.0 wird Release mit dem, was hier steht. Große
Vorhaben, die noch offen waren (Anbieter, Docker-Installer der Apps, eigene Repositories der
Module, Testversion, Verbindungen je Konto, Demo auf dem eigenen Server, ERPNext im
Ereignisspeicher), gehen nach [1.3.2](../v1-3-2/index.md); ihre Seiten bleiben hier. Bis zum Release
fehlen: Installation im Terminal auf Englisch, „Was ist neu“ im Store, Markenfarbe, die offenen
Entscheidungen aus dem Sicherheits-Review und die erste Beta auf dem eigenen Server.

Was der Core braucht, damit **WebSuite = modulstack.app + Libre Workspace** wird: das ganze
WebSuite-Frontend als Module, Libre Workspace unverändert darunter. Der Plan mit Zielbild,
Skizzen und Phasen steht auf einer eigenen Seite: **[WebSuite zusammenführen](websuite.md)**.
Wie Module eigene Repositories und Versionen bekommen: **[Module aus eigenen Repositories](repositories.md)**.
Lizenzseite, Einrichtung und Englisch: **[Lizenzen, Einrichtung und zwei Sprachen](lizenz-und-sprachen.md)**.
Eine Testversion für Interessenten: **[Testversion (Demo-Modus)](testversion.md)**.
Apps wie Nextcloud, ERPNext, Bitwarden verbinden oder installieren, als Kacheln wie die Module: **[Apps](apps.md)**.
Ereignisse der Module als Webhook nach außen, für das Modul Automationen und n8n: **[Ereignisse und Webhooks](ereignisse.md)**.
Module für Aufgaben (Kalender, Mail, Dateien, Buchhaltung, HR), Nextcloud, ERPNext, Google als Anbieter: **[Anbieter](anbieter.md)**.
Eine Frappe-Instanz für ERPNext, HRMS, Frappe CRM und Helpdesk, Apps nach Wahl — als eigenes Modul: **[Frappe](../../module/frappe/index.md)**.

![WebSuite = modulstack.app + Libre Workspace](diagrams/1-zwei-teile.drawio.svg)

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Versionen angleichen](#versionen-angleichen) | Stunden | alle | ✅ |
| [Anmeldung per OIDC](#anmeldung-per-oidc) | ein bis drei Tage | libreworkspace | ✅ |
| [Rollen und Gruppen](#rollen-und-gruppen) | ein bis drei Tage | dashboard, libreworkspace | ✅ Freigabe je Modul; Vorlagen je Gruppe offen |
| [Rechte der Module](#rechte-der-module) | 1–2 Tage | erpnext (ERPNext öffnen), vpn (VPN nutzen), später alle Module | ✅ `erpnext.open` mit dem Absprung in [ERPNext 0.2](../../module/erpnext/roadmap/v0-2/index.md#wer-erpnext-öffnen-darf) |
| [Fensterarten](#fensterarten) | ein Tag | desktop, libreworkspace | ✅ in [1.0.2](../v1-0-2/index.md) |
| [Öffentliche Seiten](#öffentliche-seiten) | Stunden | libreworkspace (Einrichtung) | ✅ |
| [Zwei Sprachen](#zwei-sprachen) | ein bis drei Tage | alle übernommenen Teile | ✅ Core; Module in ihren eigenen Roadmaps, nach Bedarf |
| [Lizenzen und Einrichtung](#lizenzen-und-einrichtung) | ein Tag | alle | ✅ |
| [Schritte der Module in der Einrichtung](#schritte-der-module-in-der-einrichtung) | Stunden | libreworkspace | ✅ |
| [Beta auf dem Mac](#beta-auf-dem-mac) | ein Tag | alle | ✅ |
| [Betrieb neben Libre Workspace](#betrieb-neben-libre-workspace) | ein bis drei Tage | Modulstack Workspace, WebSuite | ✅ Echtbetrieb, PostgreSQL, Installation, Anbindung (geprüft auf einer Kopie) |
| [Marke aus dem Produkt](#marke-aus-dem-produkt) | Stunden | Modulstack Workspace, WebSuite | ✅ Name, Logo, Symbole, Farbe; Store- und Update-Kanal → [1.3.2](../v1-3-2/index.md) |
| [Fremdcode im Modul](#fremdcode-im-modul) | Stunden | libreworkspace | ✅ |
| [Store: Erweiterungen, Katalog, Quellen](#store-erweiterungen-katalog) | 3–4 Tage | store, alle Module | ✅ |
| [Erweiterungen im Modul](#erweiterungen-im-modul) — Grundsatz „Funktionen als Erweiterungen“: schalten in den Einstellungen des Moduls, mitgeliefert im Paket, nicht im Store | ein Tag | alle Module, store | ✅ |
| [Doku in der App](#doku-in-der-app) | ein Tag | alle | ✅ |
| [Was ist neu](#was-ist-neu) | ein bis zwei Tage | alle | ✅ |
| [App-Umschalter wie in Nextcloud](#app-umschalter-wie-in-nextcloud) | Stunden | alle | ✅ |
| [Kopfzeile: was offen ist](#kopfzeile-was-offen-ist) — nur das Raster, daneben der Reiter der App und die Fenster | Stunden | alle | ✅ |
| [Einstellungen in Kästen](#einstellungen-in-kästen) | Stunden | alle | ✅ |
| [Seitenleiste statt Reiter](#seitenleiste-statt-reiter) | Stunden | alle | ✅ |
| [Seitenleiste einklappen](#seitenleiste-einklappen) | Stunden | alle | ✅ |
| [Bewegung](#bewegung) | Stunden | alle | ✅ |
| [Designrichtlinie](#designrichtlinie) | Stunden | alle | ✅ |
| [Rechte normaler Benutzer](rechte.md) — vor dem Veröffentlichen: Server nur für Administratoren, Verbindungen und Einstellungen nicht lesbar oder änderbar | 2–3 Tage | alle, Server, Webseiten, CRM | ✅ (offen nur DNS-Rebinding bei ausgehenden Abrufen) |
| [Node ohne Debian-Pakete](#node-ohne-debian-pakete) — Installation in Sekunden statt bis zu 40 Minuten | Stunden | Installation | ✅ |
| [Installation im Terminal auf Englisch](#installation-im-terminal-auf-englisch) — `get.sh`, `install.sh`, `modulstack-update` sprechen Deutsch und Englisch | ein Tag | Installation, libreworkspace | ✅ |
| [Update-Kanäle: Alpha, Beta, Release](kanaele.md) — Kanal bei der Installation oder in den Einstellungen wählen und wechseln; ersetzt die Beta auf dem Mac | 3–5 Tage | alle, Store | ✅ Werkzeug, Server und App; erste Beta (`v1.3.0-beta.20`) freigegeben |
| [Module aus eigenen Repositories](repositories.md) | 1½–2 Wochen | alle Produkte | 🚧 Schritt 1 ✅; Rest → [1.3.2](../v1-3-2/index.md) |
| [Ereignisse und Webhooks](ereignisse.md) — Module melden Ereignisse an, der Core schickt sie unterschrieben an Abonnements | 4–5 Tage | automationen, CRM, Tickets | ✅ |
| [Ereignisspeicher](ereignisspeicher.md) — alles, was geschieht, allgemein festhalten; Grundlage für KPI und Zeiterfassung; Datenkatalog je Modul | 1–2 Wochen | KPI, Zeiterfassung | 🚧 Basis, Quellen, Datenkatalog, Lesen ✅; ERPNext → [1.3.2](../v1-3-2/index.md) |
| [Sicherheits-Review vom 21.10.2026](#sicherheits-review-vom-21102026) — Funde aus Code-Review und Black-Box-Prüfung behoben; offen sind Entscheidungen | 1–2 Tage | alle | ✅ Behebungen und Entscheidungen; Restschichten → [1.3.2](../v1-3-2/index.md#offenes-aus-dem-sicherheits-review) |
| [Dienste gehärtet, Neustart ohne sudo](#dienste-gehärtet-neustart-ohne-sudo) — Sicherheits-Review vom 22.10.2026 (Betrieb) | Stunden | alle | ✅ |
| [Datentabelle](#datentabelle) | ein bis drei Tage | crm, später alle Listen | ✅ |
| [Verbindungen](#verbindungen) | ein bis drei Tage | crm (NocoDB), später libreworkspace | ✅ |
| [Bestätigen im Popup](#bestätigen-im-popup) — Konten aus Libre Workspace bestätigen heikle Aktionen in einem Popup, die Seite bleibt, die Aktion läuft weiter | Stunden | alle Admins mit Libre Workspace | ✅ |
| [Verbindungen: zur Stelle des Schlüssels](#verbindungen-zur-stelle-des-schlüssels) — Link neben dem Feld öffnet die Stelle der App als Fenster, „Zu … springen“ in der Titelleiste | ein Tag | n8n, NocoDB, Nextcloud, ERPNext, Frappe, WordPress | ✅ |
| [Verbindungen je Konto](#verbindungen-je-konto) | 1–2 Tage | tickets (Nextcloud Talk), später Kalender und Mail | → [1.3.2](../v1-3-2/index.md) |
| [Beiträge zu Seiten anderer Module](#beiträge-zu-seiten-anderer-module) | Stunden | tickets (auf der Organisation im CRM) | ✅ |
| [Portal-Konten](#portal-konten) | ein bis drei Tage | Kunden-Portal | ✅ |
| [Passwort vergessen](#passwort-vergessen) | Stunden | Kunden-Portal, lokale Konten | ✅ |
| [Demo auf dem eigenen Server](demo-server.md) — Helpdesk und Frappe CRM auf einem echten Libre Workspace, Aufgaben in Betrieb und Entwicklung | 1–2 Tage | Tickets, CRM, Libre Workspace | → [1.3.2](../v1-3-2/index.md) |
| [Testversion (Demo-Modus)](testversion.md) | ein bis drei Tage | Testversion | → [1.3.2](../v1-3-2/index.md) |
| [Zeitpläne für Module](#zeitpläne-für-module) | ein Tag | Kampagnen, Webseiten, CRM (NocoDB) | ✅ |
| [Webhooks für Module](#webhooks-für-module) | Stunden | Kampagnen (OpnForm) | ✅ |
| [Spalten und Filter für Listen anderer Module](#spalten-und-filter-für-listen-anderer-module) | Stunden | Kampagnen (Lead-Liste des CRM) | ✅ |
| [Apps: verbinden oder installieren](apps.md) — Docker-Installer, Kacheln wie die Module, Name und Logo änderbar | 1½–2 Wochen | ERPNext, Tickets (Nextcloud), Webseiten (Umami), alle | 🚧 Name und Logo, Apps im Core, Dashboard ✅; Docker-Installer → [1.3.2](../v1-3-2/index.md) |
| [Module für Aufgaben, Apps als Anbieter](anbieter.md) — Kalender, Mail, Aufgaben, Dateien, Buchhaltung, HR; allein oder mit Nextcloud, Paperless-ngx, ERPNext, Google; Oberfläche eigen, im Fenster oder als Link | 4–6 Wochen | Kalender, Dateien, Mail, HR, Buchhaltung (ERPNext), Tickets | → [1.3.2](../v1-3-2/index.md) |

## Node ohne Debian-Pakete

**Gewünscht am 20.10.2026**, nach der ersten Installation auf dem eigenen Server: `install.sh`
holt `nodejs` und `npm` aus Debian. Debian zerlegt npm in einige hundert Einzelpakete
(`node-balanced-match`, `node-brace-expansion` …); bei einer beschäftigten Platte brauchte `dpkg`
4–6 Sekunden je Paket, der Schritt dauerte über 20 Minuten. Node braucht der Server trotz fertig
gebauter Oberfläche, weil der Store beim Installieren eines Moduls die Oberfläche neu baut.

| Punkt | Status |
|---|---|
| Node als ein Archiv von nodejs.org (LTS, Version fest im Installer, Prüfsumme aus `SHASUMS256.txt`) nach `/usr/local/lib/modulstack-node` (root-eigen, nicht in `/opt/modulstack`: root ruft es auf); npm steckt darin | ✅ |
| `install.sh`, `update.sh` und der Installer in der App nehmen dieses Node (`PATH` im Dienst), Debian-Pakete `nodejs`/`npm` nicht mehr | ✅ |
| Bestehende Installationen: beim Update umstellen; die Debian-Pakete bleiben, falls andere sie nutzen | ✅ |
| Prüfen: Installation auf einer frischen Testmaschine, Modul aus dem Store installieren | ✅ |

**Fertig, wenn** der Paketschritt einer Neuinstallation unter einer Minute bleibt und der Store
weiter Module installiert.

✅ **Erledigt:** 22.10.2026 — `core/deploy/linux/node.sh` holt Node 24.22.1 (Prüfsummen für x64 und
arm64 im Skript) und schreibt den Diensten ein Drop-in mit `PATH`; `install.sh` und `update.sh`
binden es ein, `update.sh` aus der root-eigenen Kopie `/usr/local/lib/modulstack/node.sh`. Damit
baut auch der Server selbst wieder (Debian 13 hatte nur Node 20). Geprüft auf einem frischen
Debian 13: Node in 4 s, ganze Installation mit Bau in 62 s, Bau des Store-Installers aus der
Umgebung des Dienstes, `modulstack-update` mit und ohne `node.sh`. Anleitung:
[Betrieb → Node](../../backend/betrieb.md#node).

## Installation im Terminal auf Englisch

**Gewünscht am 22.10.2026.** Gemeint ist, was beim Installieren und Aktualisieren **im Terminal**
erscheint — die Einrichtung im Browser ist schon deutsch und englisch. Die Skripte sprechen nur
deutsch: Prüfung, Fortschritt, Warnungen und Fehler von `get.sh`, `install.sh`,
`modulstack-update` und `uninstall.sh` stehen fest im Skript. Wer WebSuite auf Englisch
installiert, liest im Terminal Deutsch.

| Punkt | Status |
|---|---|
| Sprache wählen: `--lang de|en`, ohne Angabe aus `LANG`/`LC_ALL` der Shell, sonst Englisch | ✅ |
| Texte an Ort und Stelle: `m "deutsch" "english"` in jedem Skript, statt einer `lang.sh` mit Schlüsseln — `get.sh` läuft allein über `curl | bash`, und `update.sh` darf als root nur root-eigene Dateien einbinden; die drei Zeilen der Funktion stehen deshalb in jedem Skript. Weitergereicht wird die Sprache über `MODULSTACK_LANG` in der Umgebung | ✅ (geändert) |
| `get.sh`: Vorabprüfung, Warnung vor einer Vorabversion, Rückfrage („ja“/„yes“, beides gilt), Fehler | ✅ |
| `install.sh`, `update.sh`, `uninstall.sh`, `node.sh`, `auto-updates.sh`: Schritte, Hinweise, Fehler; die Sprache landet als `MODULSTACK_LANG` in der Einstellungsdatei und gilt für spätere Updates (nachts, ohne Shell) | ✅ |
| Die Meldungen von `modulstack-update` für die App bleiben Zustände (`status.json`), die App übersetzt sie selbst — schon so | ✅ |
| `setup-modulstack`, `remove-modulstack` im Modul Libre Workspace: [0.3](../../module/libreworkspace/roadmap/v0-3/index.md#installation-im-terminal-auf-englisch) | ✅ |
| Prüfen: Installation auf einer frischen Testmaschine mit `LANG=en_US.UTF-8` und mit `--lang de` | ✅ Debian 13 mit systemd im Container; auf einem echten Libre-Workspace-Server noch offen |

**Fertig, wenn** eine Installation mit `--lang en` vom ersten bis zum letzten Satz englisch ist
und `--lang de` wie heute aussieht.

✅ **Erledigt** (22.10.2026): alle Skripte für Installation, Update und Entfernen, in einem Container
(Debian 13, systemd) geprüft — Installation mit `LANG=en_US.UTF-8`, zweiter Lauf mit `--lang de`,
danach `modulstack-update` mit der gemerkten Sprache. Was nicht übersetzt ist: Ausgaben fremder
Programme (apt, pip, Django) und die Beschreibungen der systemd-Units. Die Zustände für die App
(`status.json`) übersetzt die App weiter selbst; der Text dazu kommt in der Sprache des Servers.

## Versionen angleichen

Das WebSuite-Frontend ist etwas neuer: Svelte 5.57, SvelteKit 2.70, Vite 8, Vitest 5,
TypeScript 6 (modulstack.app: 5.46, 2.49, 5, 2, 5). Vor dem Übernehmen hochziehen, sonst bricht
beim Portieren Kleinkram an Stellen, die nichts mit WebSuite zu tun haben.

✅ **Erledigt** (17. Oktober 2026): Svelte 5.57, SvelteKit 2.70, TypeScript 6, Vite 8,
`@sveltejs/vite-plugin-svelte` 7, Vitest 5 — in zwei Schritten, weil Vitest 2 noch Vite 5
verlangt und darum mit Vite hochziehen musste. Am Code war nichts zu ändern; `npm run check`,
`npm test`, `pytest` und der Build sind grün, der Proxy meldet weiter 502, wenn Django fehlt.
Vite 8 braucht Node 20.19 oder ab 22.12 (wichtig für
[Betrieb neben Libre Workspace](#betrieb-neben-libre-workspace), wenn dort gebaut wird),
Vitest 5 zum Testen Node 22.12, 24 oder ab 26.

## Anmeldung per OIDC

Libre Workspace hat einen OIDC-Anbieter (wie für Nextcloud). modulstack.app meldet darüber an:
ein Konto für alles, 2FA macht Libre Workspace. Der Gruppen-Claim wird zu Django-Gruppen, die
Admin-Gruppe von Libre Workspace zu `is_staff`. Die lokale Anmeldung bleibt für Produkte ohne
Libre Workspace. Ersetzt den eigenen Login mit TOTP aus WebSuite.

✅ **Erledigt** (17. Oktober 2026): [Anmeldung über Libre Workspace](../../backend/anmeldung.md).
Code-Flow mit PKCE, ohne neue Bibliothek (httpx über den ausgehenden Client). Verknüpft wird
über `sub`, ein gleichnamiges lokales Konto wird nicht übernommen. Eingestellt wird über
`MODULSTACK_OIDC_*`, die lokale Anmeldung bleibt eingeklappt darunter. Auch die Freigabeseite
für claude.ai bietet den Knopf an. Getestet mit einem nachgebauten Anbieter, mit pytest und
im Browser. Gegen die echte Libre-Workspace-VM steht der Test noch aus. Offen bleibt das
Abmelden auch bei Libre Workspace (Single Logout).

## Rollen und Gruppen

Vorgezogen aus [1.2](../v1-2/index.md#rollen-für-kunden-zugänge): Sichtbarkeit von Apps,
Widgets und Dashboard-Vorlagen je Gruppe — WebSuite zeigt Kacheln heute schon je Gruppe.

✅ **Erledigt** (18.10.2026), **Freigabe je Modul:**

- **Gruppen** sind die von Django. Bei Anmeldung über Libre Workspace (OIDC) kommen sie bei
  jeder Anmeldung aus dem Anspruch `groups`; lokale Konten ordnet ein Administrator unter
  Einstellungen → **Gruppen** zu (`accounts/groups_api.py`, `/api/groups`). Konten aus Libre
  Workspace stehen dort nur zum Ansehen. `/api/auth/me` nennt die Gruppen.
- **Freigabe:** Einstellungen → Module → „alle“ bzw. die Gruppen je Modul
  (`registry/access.py`, `DATA_DIR/module_access.json`, `PUT /api/modules/<name>/groups`).
  Ohne Eintrag gilt ein Modul für alle; Administratoren sehen immer alles; eine Erweiterung
  folgt ihrem Modul. Gruppen aus Libre Workspace lassen sich eintippen, bevor sich das erste
  Mitglied angemeldet hat.
- **Durchgesetzt** an der Tür (`module_gate.py`, 403 für Tabellen und Router des Moduls) und
  in MCP. Die Oberfläche blendet aus (`allowed` in `/api/modules`); wer die Adresse direkt
  aufruft, liest „ist für dich nicht freigegeben“.
- Eine gelöschte Gruppe fällt aus allen Freigaben heraus, sonst wäre das Modul still für alle
  zu.

**Offen:** Dashboard-Vorlagen je Gruppe ([Dashboard 0.2](../../module/dashboard/roadmap/index.md));
Abhängigkeiten werden bei der Freigabe nicht geprüft — wer das CRM sieht, aber nicht Skript
üben, bekommt im CRM die Teile aus Skript nicht.

## Rechte der Module

**Status:** ○ geplant. Gewünscht am 20.10.2026 für [ERPNext 0.2](../../module/erpnext/roadmap/v0-2/index.md#wer-erpnext-öffnen-darf).

Die Freigabe je Modul sagt nur, wer ein Modul sieht. Innerhalb eines Moduls braucht es feinere
Rechte, etwa „ERPNext öffnen“ in der Buchhaltung. Man vergibt sie dort, wo man Konten und
Gruppen verwaltet:

- **Ein Modul meldet seine Rechte an** (`register_right("erpnext.open", label=…, module=…)`,
  im Frontend mit `messages` übersetzt). Der Core kennt keine Namen von Modulen.
- **Vergeben** unter Einstellungen → **Gruppen**: je Gruppe ihre Rechte ankreuzen, und je
  Konto im selben Dialog, in dem man seine Gruppen wählt, Rechte direkt dem Konto geben.
- **Wirksam** ist, was das Konto selbst hat, plus alles aus seinen Gruppen. Administratoren
  haben alle Rechte. Ist das Modul nicht freigegeben, gelten seine Rechte nicht.
- **Prüfen:** im Backend `has_right(user, name)`, in der Oberfläche über `rights` in
  `/api/auth/me`. Gespeichert wie die Freigabe in `DATA_DIR` (Rechte je Gruppe und je Konto),
  damit Gruppen aus Libre Workspace gehen, bevor sich ihr erstes Mitglied angemeldet hat.
- Eine gelöschte Gruppe oder ein gelöschtes Konto nimmt seine Rechte mit.

**Entschieden am 20.10.2026:** Was ein normales Konto innerhalb eines Moduls darf, stellt der
Administrator unter **Benutzer und Gruppen** ein — nicht fest im Code. Die ersten Rechte, aus der
[Prüfung der Rechte](rechte.md):

| Recht | Modul | Vorgabe |
|---|---|---|
| `erpnext.invoices` — Rechnungen und offene Posten sehen, PDF laden | Buchhaltung | nur Administratoren |
| `erpnext.open` — ERPNext öffnen | Buchhaltung | nur Administratoren |
| `webseiten.analytics` — Besucherzahlen (Umami) sehen | Webseiten | nur Administratoren |
| `webseiten.connect` — einer Seite WordPress oder Umami zuordnen | Webseiten | nur Administratoren |

Dazu die Stufe **„nur Administratoren“** für ganze Module (`"access": "admin"` in `module.json`,
unter Einstellungen → Module auf Gruppen erweiterbar); das Modul Server hat sie von Haus aus.

✅ **Erledigt** (20.10.2026): `register_right` (`registry/__init__.py`), Speicher und Prüfung
(`registry/rights.py`: `rights_of`, `has_right`, `require_right`; `DATA_DIR/rights.json`), Vergabe
unter Einstellungen → Gruppen je Gruppe und je Konto (`RightsDialog.svelte`,
`PUT /api/groups/<name>/rights`, `PUT /api/groups/accounts/<id>/rights`), `rights` in
`/api/auth/me`. Erstes Recht: `erpnext.invoices` – Rechnungen und offene Posten. Tests in
`registry/test_rights.py`. Dazu `webseiten.analytics` (Besucherzahlen: Endpunkte, Spalten an
`webseiten_sites` kommen ohne Recht leer, `webseiten_days` gar nicht) und `webseiten.connect`
(WordPress- und Umami-Verbindung setzen). Dafür kennt `Table` jetzt `read_right`, `read_rights`
und `write_rights` (`database/tables.py`, geprüft in `db_api.py`). **Offen:** `erpnext.open`
(gibt es erst mit dem Absprung).

## Fensterarten

**Vorgezogen in [1.0.2](../v1-0-2/index.md#fensterarten-anmelden)** — mit den Steckplätzen
`header-start`, `header-end` und `overlay` statt `footer`: die Taskleiste steht in der Kopfzeile.

Wie Widgets ([1.0.1](../v1-0-1/index.md#widgets-anmelden)): ein Modul meldet
`windows: [...]` an — Art, Titel, Komponente (bei Bedarf geladen), Standardgrösse. Das Modul
[desktop](../../module/desktop/index.md) zeichnet sie; der Core bekommt die Steckplätze
`overlay` (Fensterebene) und `footer` (Taskleiste). Heute bildet WebSuite die Arten in einer
festen Liste ab (`WindowLayer.svelte`) — das wird der Vertrag.

## Öffentliche Seiten

Ein Modul darf Routen ohne Anmeldung freigeben — für den Einrichtungs-Assistenten, solange der
Server unkonfiguriert ist. Geprüft wird am Server (Setup-Code), nicht nur in der Oberfläche.

✅ **Erledigt** (18.10.2026): [Seiten ohne Anmeldung](../../backend/registry.md#seiten-ohne-anmeldung).

- **Backend:** `register_router(..., public=True)`; ohne die Berechtigung `public` in
  `module.json` startet der Server nicht. Die Tür lässt öffentliche Router ohne
  Gruppenfreigabe durch, abgeschaltet bleibt zu, und CSRF prüft sie selbst, weil
  django-ninja es ohne Sitzung nicht tut (`test_public_routes.py`).
- **Frontend:** `public` in `register()`, nur unter dem eigenen `href`. Die Hülle zeichnet
  solche Seiten abgemeldet mit Logo, Helligkeit und Lizenzhinweis.
- Den Setup-Code prüft das Modul selbst: [libreworkspace 0.3](../../module/libreworkspace/roadmap/v0-3/index.md)
  ist der erste Nutzer.

## Zwei Sprachen

Der Einrichtungs-Assistent von WebSuite ist deutsch und englisch, modulstack.app bisher nur
deutsch. Für die übernommenen Teile DE/EN; der Rest folgt nach Bedarf.

🚧 **Grundlage und Core erledigt** (18. Oktober 2026): `t()` in `core/frontend/i18n/`, Sprache
am Konto, Core auf Deutsch und Englisch, `messages` in `register()` für die Module. Offen sind
die Module und die Meldungen des Servers. Plan und Stand:
[Lizenzen, Einrichtung und zwei Sprachen](lizenz-und-sprachen.md#zwei-sprachen).

## Schritte der Module in der Einrichtung

Gewünscht am 18. Oktober 2026: Bei der Installation die Wahl „WebSuite mit oder ohne Libre
Workspace".

✅ **Erledigt** (18.10.2026): `setupSteps` in `register()` (`core/frontend/shell/setupSteps.ts`).
Die Einrichtung reiht die Schritte der Module nach der Lizenz und vor „fertig" ein. Der erste
Nutzer ist [libreworkspace 0.1.2](../../module/libreworkspace/roadmap/index.md): *Ohne*
schaltet das Modul ab, *Mit* trägt die Verbindung ein und prüft sie. Es bleibt **ein
Produkt**, die Wahl trifft man in der Einrichtung.

## Beta auf dem Mac

Gewünscht am 18. Oktober 2026: eine Produktivumgebung zum Ausprobieren, gekennzeichnet als
Beta, während weiterentwickelt wird, in zwei Ordnern.

✅ **Erledigt** (18.10.2026): Beta auf dem Mac.

- `modulstack-productive/` als worktree auf dem Zweig `beta`, mit `./prod.sh`.
- Caddy (`Caddyfile.beta`) liefert die Oberfläche auf 8100 aus, Django läuft auf 8101.
- `MODULSTACK_CHANNEL=beta` erscheint als Abzeichen in der Kopfzeile.
- `MODULSTACK_SECRET_KEY` und `MODULSTACK_API_PORT` sind neu.

Das Caddyfile ist zugleich der erste lauffähige Teil von [Core 1.1](../v1-1/index.md).
Gelernt dabei:

- Pfade mit Leerzeichen gehören in Anführungszeichen.
- `header` greift vor `try_files`.

## Lizenzen und Einrichtung

Gewünscht am 18. Oktober 2026: die Lizenzen in den Einstellungen lesen, mit einer Kurzfassung,
und beim Einrichten die Lizenz bestätigen, bevor die Software genutzt wird.

✅ **Erledigt** (18. Oktober 2026): Einstellungen → Über, `/einrichtung` mit Sprache und
Lizenz, Sperre bis zur Zustimmung eines Administrators (`DATA_DIR/license.json`). Gebühren
gibt es nur für die Marke WebSuite. Einzelheiten:
[Lizenzen, Einrichtung und zwei Sprachen](lizenz-und-sprachen.md#lizenzen-und-einrichtung).

## Betrieb neben Libre Workspace

modulstack.app als eigener systemd-Dienst auf dem Libre-Workspace-Server, ein Caddy-Block für
`websuite.$DOMAIN`, `MODULSTACK_RESTART_CMD` für den Installer, Datenordner unter
`/var/lib/…`.

**Entschieden (19.10.2026):** neben Libre Workspace, mit **PostgreSQL**; **Node auf dem
Server** (Debian 13 bringt Node 20 mit) — der Installer der App baut beim Installieren eines
Moduls ohnehin neu.

🚧 **Teilweise erledigt** (19.10.2026) — Anleitung: [Betrieb auf einem Server](../../backend/betrieb.md):

- Schalter `MODULSTACK_ENV=prod` in `settings.py` (DEBUG aus, Pflicht-Schlüssel und
  `https`-Adresse, sichere Kekse, X-Accel, `STATIC_ROOT`), PostgreSQL über `MODULSTACK_DB_*`,
  `gunicorn` und `psycopg[binary]` in den Abhängigkeiten. Test: `config/test_production.py`.
- `core/deploy/linux/`: `install.sh`, `update.sh`, `uninstall.sh`, zwei systemd-Units, der
  Caddy-Block (nach `Caddyfile.beta`, mit X-Accel über `handle_response`).
- Gegen PostgreSQL 17 geprüft: alle Migrationen und die Testsuite. Dabei zwei Stellen behoben:
  ein Test hing an der Sortierung von SQLite; die Prüfung der Webseiten schloss mitten in einer
  Transaktion die Verbindung.
- Anbindung an Libre Workspace: `modules/libreworkspace/server/bin/setup-modulstack` und
  `remove-modulstack` — Domain oder `:23817`, DNS, OIDC-Client, Schlüssel der Erweiterung;
  geprüft auf einer Kopie eines Libre-Workspace-Servers. Das apt-Paket und der Assistent folgen in
  [libreworkspace 0.3](../../module/libreworkspace/roadmap/v0-3/index.md).

## Marke aus dem Produkt

Heute stehen der Name „modulstack.app“ und das Logo fest im Core (`core/frontend/shell/Shell.svelte`,
`core/frontend/design/brand/`). Damit die offene Ausgabe „Modulstack Workspace“ und der
Marken-Build „WebSuite“ aus **demselben Code** entstehen
([Open Source und Marke](repositories.md#open-source-und-marke)), kommen Name, Logo,
Favicon, Markenfarbe und Titel aus dem Produkt (`product.json` und eine Marken-Ablage
daneben). Ohne Angabe gilt die neutrale Vorgabe.

🚧 **Teilweise erledigt** (19.10.2026), gewünscht: in der App soll von **WebSuite** die Rede sein,
der Core heißt weiter modulstack.app und wird auf der Info-Seite als **„Core“** geführt. Name, Logo
(aus den internen Unterlagen), Symbole, App-Manifest und Seitentitel kommen jetzt aus dem
Produkt (`brand` in `product.json`, `core/tools/brand.mjs`) — [Marke](../../frontend/marke.md).
Dazu am selben Tag: Logo und **Hintergrundbilder** (Anmeldeseite, Dashboard) lassen sich unter
Einstellungen → Darstellung ändern (`/api/brand`, nur Admins); auf Wunsch liegt der
Dashboard-Hintergrund hinter allen Apps, und Karten und Tabellen werden leicht durchsichtig.
Einheitliche Rahmen (auch Menüs, Dialoge), Regler „Deckkraft der Flächen“ und ein Design als
Vorgabe für alle — [Design](../../frontend/design.md#rahmen-flächen-design-für-alle). Offen: Markenfarbe (`#0077ED`),
Store- und Update-Kanal, Logo und Hintergründe in der Sicherung. Die Marke liegt bis zum privaten Repository
`websuite-io/websuite` im Produkt `modulstack_app`.

✅ **Markenfarbe erledigt** (22.10.2026): `color` und `color_dark` in `brand` (`#0077ED`/`#4AA0FF` für
WebSuite) werden als `--brand`/`--brand-dark` am `<html>` gesetzt und sind die Vorgabe der Akzentfarbe
„Blau“; ohne Angabe bleibt das Blau aus `app.css`. Nur eine Hex-Farbe wird angenommen (sie steht in
einem `style`-Attribut). Dabei aufgefallen: seit SvelteKit 3 setzt `app.html` nur Variablen ein, die
in `src/env.ts` angemeldet sind — Seitentitel und Version der Symbole waren seither leer; jetzt
angemeldet. Logo und Hintergründe kommen mit der [Voll-Sicherung](../v1-3-2/voll-sicherung.md) (Datenordner),
Store- und Update-Kanal aus dem Produkt erst mit einem zweiten Produkt (1.3.2).

## Fremdcode im Modul

Die LW-Erweiterung liegt in `modules/libreworkspace/server/` und läuft **nicht** in
modulstack.app, sondern als eigener Dienst gegen die Bibliotheken von Libre Workspace. Der Core
muss solchen Code kennen: von pytest, der Schichtprüfung und vom Packen der Module
(`npm run pack`) ausgenommen, mit eigenem Paket.

✅ **Erledigt** (17. Oktober 2026): `modules/<name>/server/` ist ausgenommen von pytest
(`collect_ignore_glob` in `conftest.py`), von beiden Schichtprüfungen (`test_layers.py`,
`check-layers.mjs`), von svelte-check (`tsconfig.json`) und vom Packen (`pack-module.mjs`).
Seine Tests laufen dort, wo der Code läuft. Das eigene Paket kommt mit
[libreworkspace 0.3](../../module/libreworkspace/roadmap/v0-3/index.md).

## Store: Erweiterungen, Katalog

Was der Core für den [Store](../../module/store/roadmap/v0-1/index.md) braucht. Vorgezogen aus
[1.2](../v1-2/index.md#module-und-erweiterungen-abschalten) (Erweiterungen) und aus
[repositories.md](repositories.md) (Schritt 5, Aktualisieren in der App).

| Teil | Was |
|---|---|
| **Erweiterungen laden** | `modules/<m>/extensions/<e>/extension.json`. Installiert ist, was im Ordner liegt. Kennung `<m>.<e>`, Django-Label `<m>_<e>`, Frontend über `extension.ts` (unsichtbar angemeldet, mit Widgets, Fenstern …). Ein- und Ausschalten über `modules.json`. Ist das Modul aus, sind es auch seine Erweiterungen |
| **Installieren aus dem Katalog** | Der Installer lädt ein Paket über den ausgehenden Client, prüft die SHA-256 und läuft weiter wie beim Hochladen. Neu ist der Auftrag `update`: Ordner ersetzen, `extensions/` und Daten behalten, migrieren, zurück bei Fehler. Ein weiteres Ziel ist die Erweiterung |
| **Store-Quellen** | `storeSources` in der Registry: Ein Modul liefert Einträge und Aktionen für den Store, ohne dass der Store es kennt |
| **Beschreibung im Manifest** | `module.json`/`extension.json` dürfen `summary`, `description`, `icon`, `category`, `author`, `homepage` tragen, für Pakete ohne Katalog |

✅ **Erledigt** (17. Oktober 2026):

- **Erweiterungen laden:** in `activation.py`, `state.py`, `src/modules.ts`. Die erste
  Erweiterung ist `dashboard.zitat` (Widget plus eigener Endpunkt). Die Tür nimmt jetzt den
  längsten passenden Präfix, damit eine Erweiterung unter dem Pfad ihres Moduls für sich
  abschaltbar ist.
- **Installer:** Pakete mit `extension.json`, der neue Auftrag `update` (der alte Ordner ist
  der Rückweg, ein Modul behält seine `extensions/`), Erweiterungen deinstallieren,
  `enqueue_package()` für den Store. `npm run pack -- <modul>/<erweiterung>`; Modulpakete
  enthalten keine Erweiterungen mehr. Die Labels von Erweiterungen gelten als belegt.
- **Store-Quellen:** `core/frontend/shell/store.ts` mit Rückfrage (`StoreConfirmError`).
- Die Beschreibung (`summary`, `description`, `icon` …) trägt vorerst der Katalog.
  `extension.json` darf sie mitbringen; `module.json` liest sie noch nicht.

## App-Umschalter wie in Nextcloud

Links in der Kopfzeile steht zuerst das Logo (Link zur Übersicht), dann der App-Umschalter:
Raster, Symbol und Name der App, in der man ist. Er öffnet die Apps als runde Symbole, wie
in Nextcloud. Eine App mit `appStore` (der Store) steht als „+“ am Ende. Den Pfad
„modulstack.app / App“ gibt es nicht mehr; die Reiter der App folgen gleich auf den Umschalter.
„Support“ des Desktops steht ausgeschrieben rechts neben der Taskleiste.

✅ **Erledigt:** 17.10.2026 — `AppLauncher.svelte`, `Shell.svelte`, `appStore` in
`registry.ts`; Desktop `HeaderEnd.svelte`.

**Geändert am 22.10.2026:** Oben eine Suche (Fokus beim Öffnen, Enter öffnet den ersten Treffer);
von den Apps des Servers (Libre Workspace) stehen nur die ersten vier da, „Alle Apps“ zeigt alles
auf dem ganzen Bildschirm (wie die App-Übersicht bei GNOME), getrennt nach Apps und Apps des
Servers, mit eigener Suche. Die Einstellungen stehen im Profilmenü statt unten im App-Menü; das
Menü hat die Rundung der übrigen Menüs, die Symbole bleiben rund.

## Einstellungen in Kästen

Jeder Abschnitt der Einstellungen steht in einem Kasten, heller als der Hintergrund und mit
Rahmen, wie vorher nur auf der Info-Seite. Das macht `SettingsSection` für alle Reiter, auch
für die der Module; Trennlinien zwischen den Abschnitten gibt es nicht mehr. Bringt ein
Abschnitt selbst eine umrahmte Liste mit, setzt er `card={false}`. Die Verwaltung des Servers
(libreworkspace) bekommt dieselben hellen Flächen für Listen und leere Zustände.

**Weniger Text:** Die Beschreibung eines Abschnitts steht nicht mehr als Absatz da, sondern
erscheint beim Überfahren (oder Fokus) der Überschrift; ein ⓘ zeigt, dass es eine gibt. So auch
in der Server-Verwaltung. Selbsterklärende Hinweise sind gestrichen; sichtbar bleiben der
Lizenzhinweis und der Notausgang beim eigenen CSS (`?design=aus`).

✅ **Erledigt:** 17.10.2026.

## Kopfzeile: was offen ist

**Gewünscht am 22.10.2026:** Oben links nicht mehr der Name der App („Übersicht ⌄“), sondern nur der
Knopf mit den Punkten; daneben, was offen ist — die App, in der man ist, und die Fenster (offen oder
minimiert) nebeneinander. Entschieden: ein Reiter für die aktuelle App, dazu die Fenster; was man
verlässt, verschwindet (keine Reiter wie im Browser).

✅ **Erledigt** (22.10.2026): `AppLauncher` nur mit Raster, neuer Reiter `CurrentAppTab` (Strich
unter dem, was vorn liegt; liegen Fenster darüber, holt ein Klick die Seite nach vorn), die
Taskleiste des Desktops sitzt in `header-start` statt rechts. Am Handy zeigt der Reiter nur das
Symbol und „Support“ einen Rettungsring statt des Wortes — vorher überdeckte es die Aufgaben.

## Seitenleiste statt Reiter

Jede App mit mehreren Seiten hat eine Seitenleiste wie die Einstellungen
(`AppSidebarLayout`): Titel, Einträge mit Symbolen, bei Bedarf in Gruppen. Die Reiter in der
Kopfzeile und die Liste im App-Umschalter am Handy sind weg.

- **Server:** Apps, Aufgaben, darunter die Verwaltung in Gruppen; was nur das Portal kann,
  ist ein Link hinaus (↗) statt einer leeren Seite.
- **CRM:** Leads, Organisationen, Handy-Liste.
- **Skript:** Alle Skripte, Fällige Übung, Einstellungen; ein Skript hat seine eigene Leiste
  mit „‹ Skripte“, Titel, Export und neuer Version, dem Durchgangszähler und den Modi.

✅ **Erledigt:** 17.10.2026.

## Designrichtlinie

Eine verbindliche [Designrichtlinie](../../frontend/designrichtlinie.md) für Rahmen,
Typografie, Flächen, Abstände, Text, Meldungen und Bedienung; Danach angeglichen:

- **Einstellungen:** keine leere Spalte rechts mehr (der Inhalt war bei 1280 px schmaler
  statt mittiger), ein Abstand unter dem Kopf für alle Bereiche, keine Abstand-Divs (die
  Skript-Einstellungen hatten 96 px zwischen den Abschnitten), Helligkeit als Pillen, Konto
  in einer Karte, Passwort zweispaltig, Design-Editor ohne Trennlinienbänder, Schnittstellen
  ohne Karte in der Karte.
- **Überall:** ein Seitentitel (`text-2xl font-bold tracking-tight`), der obere Abstand kommt
  aus `PageShell`, Kästen nach einer Regel, der Store im `PageShell`.
- **Meldungen** unten rechts: Toasts, Verbindung und neue Fassung; Fehler beim Speichern als
  Toast statt als Kasten oben.

✅ **Erledigt:** 18.10.2026.

## Doku in der App

Gewünscht am 17. Oktober 2026: Die Doku soll sich **in der App** öffnen lassen, und zwar genau
die, die im Code steht (`docs/`, gebaut mit MkDocs nach `build/docs`). Es soll keine zweite
Fassung und keinen fremden Dienst geben.

- **Ausliefern:** `build/docs` unter `/docs/`, im Betrieb von Caddy, beim Entwickeln von
  Django bzw. über den Proxy von Vite. Nur für Angemeldete, denn die Doku nennt Pfade und
  Interna.
- **Bauen:** `npm run build` baut die Doku mit (`mkdocs build --strict`), damit App und Doku
  immer zum selben Stand gehören. Auch der Installer baut sie nach dem Installieren eines
  Moduls neu, denn die Doku eines Moduls liegt in seinem Ordner (Schritt 3a in
  [repositories.md](repositories.md)).
- **Öffnen:** ein Eintrag „Doku“ im Menü „Links und Support“ (Desktop) bzw. im Kontomenü.
  Mit Desktop öffnet sie als Fenster (`windows.openLink` auf die eigene Adresse), sonst im
  Tab. Eine Seite eines Moduls kann auf ihre Doku verweisen (`docs` in `register()`, z. B.
  `module/crm/index.md`).
- **Offen:** Wie viel davon Endnutzer sehen sollen. Heute ist die Doku für Entwickler und
  Betreiber geschrieben. Denkbar ist ein eigener Bereich „Hilfe“ je Modul.

**Nachtrag 18. Oktober 2026:** Die Doku soll eine **eigene App** in modulstack.app sein — im
App-Menü wie jede andere, mit der fertigen Website (`build/docs`) **unverändert in einem
iFrame** auf der ganzen Fläche. Keine Nachbildung der Navigation in Svelte: was MkDocs baut,
ist, was man sieht. Unter derselben Adresse wie die App (`/docs/`), damit das iFrame nicht an
fremden Ursprüngen scheitert; ein Knopf öffnet sie im eigenen Tab. Mit Desktop als Fenster.

✅ **Erledigt** (19.10.2026): Modul [Doku](../../module/doku/index.md) (`/doku`, iFrame), `/docs/`
aus `build/docs` nur für Angemeldete (`platform/docs_view.py`, `X-Frame-Options: SAMEORIGIN`),
Vite und `Caddyfile.beta` reichen `/docs` an Django, `./prod.sh update` baut die Doku mit.
Offen bleiben Verweise aus den Apps und „Hilfe“ für Endnutzer ([Doku 0.2](../../module/doku/roadmap/index.md)).

## Seitenleiste einklappen

Gewünscht am 18. Oktober 2026: Die Seitenleisten (Symbol und Text) bleiben überall gleich, aber
ein kleiner Knopf klappt sie auf die Symbole ein, und der Inhalt wird breiter.

✅ **Erledigt** (18.10.2026): `SidebarToggle.svelte` links vor dem Titel, `sidebarState.svelte.ts`
(eine Einstellung für alle Leisten, im Browser gemerkt), `SideList` mit `collapsed` — nur die
Symbole, der Name im Tooltip, ein Punkt für „geändert“ oder eine Zahl. Gilt in den
Einstellungen und in jeder App mit `AppSidebarLayout`; in den Einstellungen blendet eingeklappt
die Suche aus. Am Handy ändert sich nichts. Nachgebessert am selben Tag: eingeklappt und
ausgeklappt sind dieselben Zeilen — nur die Spalte wird (animiert) schmaler und der Text blendet
aus, die Symbole bleiben stehen.

## Bewegung

Gewünscht am 18. Oktober 2026: Die App soll sich weicher anfühlen, mit Animationen an
logischen Stellen. Dabei aufgefallen: die Ein- und Ausblendungen der Bausteine aus shadcn
(`animate-in`, `fade-in-0` …) standen im Markup, aber `tw-animate-css` war nie eingebunden —
Dialoge und Menüs sprangen einfach auf.

✅ **Erledigt** (18.10.2026): `tw-animate-css` in `app.css`; `animate-page-in` für jede Seite
(`PageShell`); „Bewegung reduzieren“ für alles in `@layer base`; die Seitenleiste klappt mit
animierter Spalte ein, ohne dass Symbole wandern; Fenster im Desktop öffnen mit Zoom und gleiten
beim Andocken, aber nicht beim Ziehen; Zeilen der Datentabelle dimmen beim Nachladen. Regeln:
[Designrichtlinie, Bewegung](../../frontend/designrichtlinie.md#bewegung).

## Was ist neu

Gewünscht am 18. Oktober 2026: Man soll sehen, was sich geändert hat — in der Doku und in der
App.

**In der Roadmap.** Jede Versionsseite (Core und Module) beginnt mit einer Übersicht:

- **Aktuelle Version** und **nächste Version** — auch auf der `index.md` jeder Roadmap
  (heute nur „Aktuelle Version“).
- **Neu in dieser Version** — ein paar Zeilen in Worten des Nutzers, getrennt nach *neu*,
  *geändert*, *behoben*. Darunter wie bisher die Punkte-Tabelle mit den Einzelheiten.

Die Regel kommt in [Diese Doku](../../doku.md) und in die Projektregeln: Wer eine Version
abschliesst, schreibt die Übersicht. Bestehende Versionsseiten bekommen sie beim nächsten
Anfassen.

**In der App.** Nach einem Update erscheint einmal je Konto ein Fenster **„Neu in Version …“**:
je Teil (Core, jedes geänderte Modul) die Punkte *neu / geändert / behoben*, mit Verweis auf die
Versionsseite in der [Doku-App](#doku-in-der-app).

- **Quelle:** dieselbe Übersicht, nicht ein zweiter Text — maschinenlesbar neben der
  Versionsseite (`neu.json` oder ein Block in der Seite, den der Doku-Build mit auswirft), für
  Module in ihrem Paket, damit der Installer sie mitbringt.
- **Welche Version zuletzt gesehen:** je Konto in den Einstellungen (`UserSettings`); neuer als
  gesehen → Fenster beim nächsten Öffnen. „Später“ und „Gesehen“; alles noch einmal unter
  Einstellungen → Über („Was ist neu“).
- Ein Modul, das im Store eine neuere Version hat, zeigt deren Übersicht schon **vor** dem
  Update (Einstellungen → Module), damit man weiss, was man installiert.

🚧 **Teilweise erledigt** (19.10.2026): Regel in [Diese Doku](../../doku.md) und in den Projektregeln;
Übersicht „## Neu in dieser Version“ auf CRM 0.3, 0.4, Skript 0.11, Desktop 0.2; der Doku-Bau
schreibt `neu.json`; das Fenster „Neu in …“ nach einem Update (`WhatsNewDialog.svelte`,
`whatsNew.ts` mit Tests), gesehen je Konto unter den Einstellungen `core.seen_versions`; „Was ist
neu“ unter Einstellungen → Über. Wer zum ersten Mal kommt, bekommt keine Geschichte. Offen: die
Übersicht im Store vor dem Update; ältere Versionsseiten bekommen sie beim nächsten Anfassen; die
Core-Versionen, sobald 1.3 abgeschlossen ist.

✅ **Store erledigt** (22.10.2026): `npm run module:release` liest „## Neu in dieser Version“ von der
Versionsseite des Moduls (`newInVersion`, `versionPage` in `core/tools/release-module.mjs`, dieselben
Regeln wie `mkdocs_hooks.py`) und schreibt die Zeilen als `news` in den Katalog. Der Store gibt sie
geprüft weiter (`catalog.news`: nur bekannte Arten, höchstens 30 Zeilen à 400 Zeichen, nur Text) und
zeigt sie im Detailblatt („Neu in 0.7.0“) und unter Einstellungen → Über → Module neben „Aktualisieren“
— dieselbe Liste wie das Fenster „Neu in …“ (`ChangeList.svelte`). Dabei das Detailblatt des Stores
übersetzt und am Handy auf volle Breite gebracht. Tests: `releaseModule.test.ts`, `test_api.py`.

## Datentabelle

Gewünscht am 18. Oktober 2026: Listen sollen gleich aussehen und Filter haben. Heute hat nur
die Lead-Liste des CRM Toolbar, Filter, Sortierung, Spaltenwahl und Blättern, von Hand gebaut.
Nutzer: [CRM — NocoDB über die Einstellungen](../../module/crm/roadmap/v0-3/nocodb-einstellungen.md#einheitliche-listen-mit-filtern).

- `core/frontend/design/data-table/`: `DataTable.svelte` und `dataTable.ts` — Toolbar (Suche,
  „Filter (n)“, Spaltenwahl je Liste), Tabelle mit `overflow-x-auto`, sortierbare Köpfe,
  Auswahl mit Massenleiste, Skeleton, leerer Zustand, Blättern, Zustand in der Adresse.
- Filter als Beschreibung: `choice`, `text`, `number`, `date`, `boolean`, `empty`.
- Datenquelle als Adapter: am Server über `/api/db` (die `Step`s aus `crm/lib/leadQuery.ts`
  wandern in den Core) oder im Browser für kleine Listen.
- `/api/db`: Filter in einem JSON-Feld (`data.<Feld>=op.wert`), nur wenn die Tabelle es
  freigibt (`Table.json_filter`); `q=` auch darüber.

✅ **Erledigt** (18.10.2026): [Datentabelle](../../frontend/datentabelle.md). Leads,
Organisationen und die NocoDB-Tabellen des CRM nutzen sie; `crm/lib/leadQuery.ts` ist darin
aufgegangen.

## Verbindungen

Gewünscht am 18. Oktober 2026: Verbindungen zu anderen Diensten (NocoDB, später Nextcloud,
Libre Workspace …) speichert **der Core**; gepflegt unter Einstellungen → Verbindungen, aktiviert
in den Einstellungen einer App, die die Art unterstützt. Nutzer:
[CRM — NocoDB über die Einstellungen](../../module/crm/roadmap/v0-3/nocodb-einstellungen.md#verbindung-aktivieren).

- Modell `core.Connection` (Art, Name, Adresse, Geheimnis, Optionen je Art, letzte Prüfung),
  gemeinsam fürs Team; nicht in `/api/db`, nicht in der Sicherung.
- Arten melden die Module an (`register_connection_kind`: Felder, Prüfung) — der Core kennt
  keinen Dienst. Eine Art erscheint nur, solange ihr Modul an ist.
- `/api/connections`: lesen ohne Geheimnis (`has_secret`), schreiben und prüfen nur Admins;
  leeres Geheimnis behält das alte; nur `https://`. Module holen die Verbindung samt
  Geheimnis am Server (`connections.get`).
- Oberfläche: Reiter „Verbindungen“ in den Einstellungen, dazu `ConnectionPicker` für die
  Einstellungen einer App (wählen oder an Ort und Stelle anlegen).
- Später: die Verbindung von Libre Workspace (`DATA_DIR/libreworkspace.json`) zieht hierher um.

✅ **Erledigt** (18.10.2026): [Verbindungen](../../backend/verbindungen.md), Migration
`core.0006`. Erster Nutzer ist das CRM mit der Art `nocodb`. Libre Workspace zieht noch nicht um.

✅ **Erledigt** (20.10.2026): [Eine Art für mehrere Module](../../backend/verbindungen.md#eine-art-für-mehrere-module)
— `frappe` melden der Helpdesk der Tickets und Frappe CRM an, eine Verbindung für beide. Damit braucht
der Plan [Frappe](../../module/frappe/index.md) kein eigenes Modul nur für die Verbindung.

## Bestätigen im Popup

**Gewünscht am 22.10.2026:** Heikle Aktionen verlangen eine Anmeldung, die höchstens 15 Minuten
alt ist. Konten aus Libre Workspace wurden dafür mit der ganzen Seite zum Anmeldedienst und
zurück geschickt — Eingaben weg, Aktion noch einmal anklicken. Entschieden: weiter bei Libre
Workspace bestätigen (kein zweites Passwort), aber im Popup; „Jetzt aktualisieren“ bleibt geschützt.

✅ **Erledigt** (22.10.2026): Der Dialog öffnet die erneute Anmeldung im Popup; sie endet auf
`/bestaetigt`, das das Ergebnis per `BroadcastChannel` meldet und sich schließt. Danach sendet
die App die Aktion von selbst noch einmal, ohne Neuladen. Scheitert die Bestätigung (anderes
Konto, kein Nachweis, Abbruch), steht der Grund im Dialog statt auf der Anmeldeseite.
Blockiert der Browser das Popup, geht es wie früher im selben Fenster hin und zurück. Konten aus
Libre Workspace sehen unter Konto kein Formular „Passwort ändern“ mehr, das sie nicht nutzen
konnten. Tests: `accounts/test_oidc.py` (Rückweg auf `/bestaetigt`, Fehlercodes, fremdes Ziel),
`auth/reauthPopup.test.ts`; im Browser: Erfolg (403, dann 200, Seite bleibt), fremdes Konto,
Popup geschlossen, Popup blockiert.

## Verbindungen: zur Stelle des Schlüssels

**Gewünscht am 22.10.2026:** Beim Anlegen einer Verbindung neben dem Feld ein Link, der die
richtige Stelle der App (etwa die API-Schlüssel von n8n) als Fenster öffnet; landet man dort nach
der Anmeldung woanders, führt ein kleiner Knopf neben dem Fenstertitel zurück.

✅ **Erledigt** (22.10.2026): Feld `open = {path, label}` an der Verbindungsart (geprüft in
`register_connection_kind`), Link im `ConnectionDialog`, der Dialog bleibt neben dem Fenster
bedienbar (ohne Abdunklung, rechts), schmale Bildschirme und ohne Desktop ein Tab.
`WindowProps.setAction` für einen Knopf neben dem Titel; `desktop.link` zeigt „Zu … springen“ und
hebt ihn hervor, sobald die Seite im Fenster neu geladen hat. Stellen für n8n, NocoDB, Nextcloud,
ERPNext, Frappe und WordPress. Tests: `test_connections.py`, `connections.test.ts`; im Browser
geprüft mit einer Test-App (Fenster, Feld füllen, Seitenwechsel, Sprung, Speichern; 390 px: Tab).
Anleitung: [Verbindungen](../../backend/verbindungen.md#zur-stelle-in-der-app).

**Behoben** (22.10.2026, gemeldet: „Die Buttons funktionieren noch nicht“): „Speichern“ war
gesperrt, solange der Name leer war — der graue Platzhalter sah aber aus wie ein Eintrag; der Link
„In … anlegen“ war ohne Adresse gesperrt, ohne zu sagen, warum. Jetzt sind beide immer klickbar: ohne
Namen heißt die Verbindung wie ihre Art, und was fehlt (Adresse, Schlüssel beim Anlegen), steht rot
am Feld, der Cursor springt hinein (`ConnectionDialog.svelte`).

## Verbindungen je Konto

Gewünscht am 20.10.2026 für [Nextcloud Talk am Ticket](../../module/tickets/roadmap/v0-3/talk.md):
Jede Person schreibt in Talk unter ihrem eigenen Konto. Die Verbindungen des Core gelten bisher
nur fürs Team (Einstellungen → Verbindungen, nur Admins).

- **Eine Verbindung kann einem Konto gehören** (`Connection.owner`): nur dieses Konto sieht und
  nutzt sie, das Geheimnis bleibt verschlüsselt wie bei den anderen.
- `connections.for_user(user, kind)` im Backend; ein Modul fragt damit nach der Verbindung der
  Person, die gerade schreibt.
- **Einstellungen → Verbindungen** zeigt „Meine Verbindungen“ für jedes Konto, mit Trennen.
- Anlegen darf das Modul (etwa über Login Flow v2 von Nextcloud), nicht nur der Dialog.
- Fällt ein Konto weg, gehen seine Verbindungen mit.

Später brauchen das auch Kalender und Mail ([Anbieter](anbieter.md#offen)).

## Beiträge zu Seiten anderer Module

Für [Ticket 0.1](../../module/tickets/roadmap/v0-1/index.md): die Tickets einer Organisation
gehören auf deren Seite im CRM — aber das CRM darf die Tickets nicht kennen (die Tickets
hängen vom CRM ab, nicht umgekehrt). Der Core bietet dafür benannte Plätze auf Modulseiten an.

- `contributions: Record<string, loader>` im Registry-Eintrag, `modules.contributions(name)`.
- `Contributions.svelte`: zeichnet die Beiträge eines Platzes mit den Props der Seite, jeden
  mit eigener Fehlergrenze.

✅ **Erledigt** (19.10.2026): [Module im Frontend](../../frontend/module.md), Abschnitt „Beiträge zu
Seiten anderer Module“. Erster Platz: `crm.organization`, erster Beitrag: die Tickets.

## Portal-Konten

Für das [Kunden-Portal 0.1](../../module/kunden-portal/roadmap/v0-1/index.md). Vorgezogen aus
[1.2, Rollen für Kunden-Zugänge](../v1-2/index.md#rollen-für-kunden-zugänge), aber auf einem
anderen Weg: statt jede gemeinsame Tabelle je Organisation zu filtern (eine vergessene Tabelle
wäre ein Leck), ist für ein Portal-Konto **alles zu**, ausser dem, was ein Modul ausdrücklich
fürs Portal freigibt.

- Modell `core.PortalAccount`: Konto, Modul, Bindung (`subject`, für den Core nur Text — beim
  Kunden-Portal die Organisation), angelegt von. Ein Portal-Konto ist nie Admin.
- `register_router(…, portal=True)`: nur solche Router erreicht ein Portal-Konto, dazu
  Anmelden, Abmelden, „wer bin ich“ und das eigene Passwort. Alles andere unter `/api` und
  `/admin`, `/docs`, `/mcp`, `/oauth` endet mit 403 (`platform/portal_gate.py`); Schlüssel gelten
  für Portal-Konten nicht.
- `/api/auth/me` nennt `portal: {module}`; die Hülle zeigt dann nur den Rahmen des Portals
  (Logo, Helligkeit, Passwort, Abmelden) und leitet auf die Seite des Moduls.
- Portal-Konten stehen nicht in `team_members` und nicht in den Gruppen.

**Fertig, wenn** Tests für jede Art Adresse zeigen, dass ein Portal-Konto nur Freigegebenes
erreicht.

✅ **Erledigt** (19.10.2026): [Portal-Konten](../../backend/portal-konten.md), Migration
`core.0008`, Berechtigung `portal` in `module.json`, `kind: 'portal'` im Frontend. Tests in
`platform/test_portal.py` für jede Art Adresse. Erster Nutzer ist das Kunden-Portal.

## Passwort vergessen

Für [Kunden-Portal 0.2](../../module/kunden-portal/roadmap/v0-2/index.md): Kunden können ihr
Passwort nicht von einem Admin im Libre Workspace zurücksetzen lassen. Gilt für jedes **lokale**
Konto mit E-Mail-Adresse; Konten aus OIDC haben kein Passwort hier.

- `POST /api/auth/password-reset` mit Benutzername oder E-Mail: schickt einen Link (Djangos
  `default_token_generator`, 3 Tage gültig, mit dem neuen Passwort verbraucht). Die Antwort ist
  immer dieselbe — man erfährt nicht, ob es das Konto gibt. Höchstens ein Link je Konto in
  zwei Minuten.
- `POST /api/auth/password-reset/confirm`: neues Passwort mit den Regeln aus
  `AUTH_PASSWORD_VALIDATORS`.
- Seite `/passwort` und der Link „Passwort vergessen?“ auf der Anmeldeseite — nur, wenn ein
  SMTP-Server eingestellt ist (`/api/auth/config` → `password_reset`).
- Für Module: `send_password_link(user, invitation=True)` — dieselbe Mail als Einladung.

✅ **Erledigt** (19.10.2026): `core/backend/accounts/password_reset.py`, Seite `/passwort`
(`core/frontend/auth/PasswordResetPage.svelte`), Link auf der Anmeldeseite nur mit
SMTP-Server. Tests: `accounts/test_password_reset.py`. Der Modulname `passwort` ist reserviert.

## Zeitpläne für Module

Für [Kampagnen 0.2 und 0.3](../../module/kampagnen/roadmap/index.md) (Kennzahlen täglich holen) und
[Webseiten 0.1 und 0.2](../../module/webseiten/roadmap/index.md) (Status alle 15 Minuten, Besucher aus Umami täglich).

**Heute:** Das CRM hat einen eigenen Zeitplan ohne Dienst. Die Seiten des CRM fragen
`/api/crm/tick`, und ist ein Abgleich fällig, startet er im Hintergrund. Ohne Besuch läuft
also nichts.

**Umsetzung:**

- `register_schedule(name, every=…, job=…, module=…)` im Core.
- Ein Dienst `manage.py run_schedules` (systemd-Timer bzw. Schleife im Container) startet
  fällige Aufgaben, je Aufgabe mit Sperre und letztem Stand.
- Einstellungen → Module zeigt je Modul die Aufgaben mit letztem Lauf und Fehler.
- Der Abgleich des CRM zieht hierher um.

**Fertig, wenn** eine Aufgabe eines Moduls täglich läuft, auch wenn niemand die App öffnet.

✅ **Erledigt:** `register_schedule()` in der Registry, `core/backend/platform/schedules.py`
(fällig, Sperre per `flock`, letzter Lauf in `DATA_DIR/schedules/`), Dienst
`run_schedules [--loop | --only NAME]`, gestartet von `dev.sh` und `prod.sh`. Einstellungen →
Module zeigt die Aufgaben je Modul mit Punkt und „Jetzt ausführen“. Der Abgleich des CRM ist
die erste Aufgabe (`crm.nocodb_sync`); `/api/crm/tick` und `crm_nocodb_import --if-due` sind
weg. Statt systemd-Timer vorerst die Schleife; den Dienst auf dem Server bringt
[1.1](../v1-1/index.md). Tests: `platform/test_schedules.py`. Doku: [Zeitpläne](../../backend/zeitplaene.md).

## Webhooks für Module

Für [Kampagnen 0.1](../../module/kampagnen/roadmap/v0-1/index.md): OpnForm schickt jede
Einsendung per Webhook. Öffentliche Router prüfen an der Tür (`module_gate.py`) bei jedem
Schreiben das CSRF-Zeichen — ein anderer Server hat aber keinen Keks und kein Zeichen.

✅ **Erledigt:** `register_router(prefix, router, public=True, webhook=True)`. Die Tür lässt
schreibende Anfragen an einen Webhook ohne CSRF durch; ein abgeschaltetes Modul bleibt zu. Ein
Webhook ist immer öffentlich (sonst `RegistryError`) und braucht die Berechtigung `public`. Der
Endpunkt weist den Aufrufer selbst aus — Schlüssel in der Adresse, Signatur — und verlässt
sich nie auf eine Sitzung. Tests: `platform/test_public_routes.py`. Doku:
[Registry](../../backend/registry.md#webhooks).

## Spalten und Filter für Listen anderer Module

Für [Kampagnen](../../module/kampagnen/index.md): Quelle und Kampagne sollen in der Lead-Liste des
CRM stehen und filterbar sein — ohne dass das CRM die Kampagnen kennt.

✅ **Erledigt:** `listFields` im Registry-Eintrag (`core/frontend/shell/registry.ts`,
`modules.listFields(name)`, `listFieldValue()`); die Werte stehen in einer JSON-Spalte der Liste,
die per `json_filter` filterbar ist. Erste Nutzer: CRM (`Lead.attributes`, Liste und Anrufrunde)
und Kampagnen (Kampagne, Medium). Doku: [Module anmelden](../../frontend/module.md).

## Erweiterungen im Modul

✅ **Erledigt:** 21.10.2026.

Gewünscht am 21. Oktober 2026 als Grundsatz für die Entwicklung: Jedes Modul wird an den Kunden
angepasst und soll trotzdem viel können. Funktionen kommen deshalb als Erweiterungen, die man in
den Einstellungen des Moduls abschaltet. Ausführlich: [Funktionen als Erweiterungen](../../konzept/erweiterungen.md).

- **Schalten im Modul:** `ModuleExtensions.svelte` zeigt die Erweiterungen eines Moduls mit
  Schalter, auf dessen Einstellungsseite (CRM, Tickets, Automationen). Ein Modul nennt die Seite
  mit `settingsHref`; Einstellungen → Module zeigt dann „2 von 3 Erweiterungen an“ mit Verweis.
- **Store nur mit Modulen und Apps:** siehe [Store 0.1](../../module/store/roadmap/v0-1/index.md#nur-module-und-apps).
- **Im Paket des Moduls:** `pack-module` packt `extensions/` mit ein; ein Update ersetzt die
  mitgebrachten und lässt von Hand hochgeladene stehen.
- **Aus heißt aus**, an drei Stellen nachgezogen:
  - Abonnements eingespielter n8n-Automationen gehören `automationen.n8n` (Migration 0004).
  - „Jetzt ausführen“ und `run_schedules --only` laufen nicht für Abgeschaltetes.
  - Aufgaben einer abgeschalteten Erweiterung stehen nicht in der Liste.
- **Behoben:** Nannte `modules.json` nur einen Teil der Module, ließen sich die übrigen des
  Produkts nicht schalten („nicht installiert“), und ein Eintrag in `disabled` fiel beim Lesen
  weg (`current_state()` nimmt jetzt `effective_modules`).

## Sicherheits-Review vom 21.10.2026

Eine Prüfung der ganzen App (Code-Review in vier Bereichen, Black-Box-Prüfung der Beta von aussen,
`npm audit`, `pip-audit`). Was das [Konzept „Sicherheit“](../../konzept/sicherheit.md) seit 0.7 noch
nicht kannte: Portal-Konten für Kunden, OIDC, MCP mit OAuth, API-Schlüssel, öffentliche Webhooks,
Verbindungen nach aussen, Libre Workspace als root, Automationen.

| Punkt | Status |
|---|---|
| Hochgeladene Dateien laufen nie als Seite der WebSuite: Caddy übernimmt die Köpfe von Django (`copy_response_headers`), `Content-Security-Policy: sandbox`, Anhänge ohne gefährliche Endung auf der Platte | ✅ |
| Konto-Sicherung nur mit Modulen, die das Konto sehen darf; Spalten ohne Leserecht fehlen; beim Einspielen kein fremder Autor, Dateityp aus dem Inhalt | ✅ |
| Einrichtung von Libre Workspace: kein `'` im Admin-Passwort (die Env-Datei sourct root) | ✅ (Tests laufen nur in der Entwicklungs-VM) |
| Update nur aus einer root-eigenen Kopie (`/usr/local/sbin/modulstack-update`) | ✅ |
| Django 6.1.2, certifi 2026.10.19 | ✅ |
| Links aus Daten nur `http(s)`, `mailto`, `tel` (`safeHref`); Fenster und Kacheln nur Webadressen | ✅ |
| Sicherheits-Header in Caddy (nosniff, Referrer-Policy, CSP `object-src`/`base-uri`, HSTS mit HTTPS) | ✅ |
| Bremse gegen Passwort-Raten (Login, `/admin`, Freigabe für claude.ai, erneute Anmeldung, Passwortwechsel) | ✅ |
| Frische Anmeldung vor Schlüsseln, Modulen, Store, Verbindungen, Webhooks, Libre Workspace; Dialog dafür auf jeder Seite | ✅ |
| Webhooks nur mit Sitzung; Schlüssel von n8n beim Wechsel widerrufen; Passwort zurücksetzen widerruft Schlüssel | ✅ |
| Regeln nur für aktive Administratoren; Empfänger aus Platzhaltern höchstens eine Adresse | ✅ |
| Prüfung auf interne Adressen gegen DNS-Rebinding (Verbindung zur geprüften IP) | ✅ |
| Kleinere: versteckte Spalten beim Ändern, Projekt-Portal, OIDC ohne `exp`, Store nur `https`, Libre Workspace `http` nur lokal, Helpdesk-Downloads, Datenbankfehler ohne Details | ✅ |
| `/admin` aus dem Internet: abschalten oder auf das eigene Netz beschränken? | ✅ entschieden 22.10.2026: im Echtbetrieb aus (404), `MODULSTACK_ADMIN=1` schaltet es ein (`test_admin_switch.py`) |
| Volle CSP mit `script-src` (Hash für das Skript in `app.html`) | → [1.3.2](../v1-3-2/index.md#offenes-aus-dem-sicherheits-review) |
| OIDC: Administrator nur aus einer Gruppe, nicht aus einem freien `admin`-Claim? | ✅ entschieden 22.10.2026: bleibt wie es ist — Administrator über die Gruppe **oder** den `admin`-Claim |
| Kampagnen: Übersicht und Weg je Lead nur für Administratoren oder mit einem Recht? | ✅ entschieden 22.10.2026: mit dem Recht `kampagnen.analytics`, Vorgabe nur Administratoren — [Kampagnen 0.4.1](../../module/kampagnen/roadmap/v0-4-1/index.md) |
| Geheimnisse der Verbindungen verschlüsselt speichern; Store-Katalog signieren | Katalog ✅ ([Einzel-Updates](../v1-3-2/einzel-updates.md)); Geheimnisse → [1.3.2](../v1-3-2/index.md#offenes-aus-dem-sicherheits-review) |
| n8n-Vorlagen prüfen die Unterschrift der Webhooks | → [1.3.2](../v1-3-2/index.md#offenes-aus-dem-sicherheits-review) |
| Zweites Review (w3): Root öffnete Logs im Baum des Dienstes (Installation/Update laufen dort jetzt als Dienst-Benutzer); Login-CSRF (Djangos `csrf_protect`); frische Anmeldung nur mit Nachweis (OIDC `auth_time`/`max_age`, OAuth-Freigabe, Automationen); Schreibrechte auch beim Einspielen; Zertifikatsprüfung zur geprüften IP; Meldungen aus Modellregeln (`DataRuleError`) | ✅ |
| Dauerhaft prüfen: Sicherheitsvertrag (`test_security_contract.py`), verbotene Muster (`check-security.mjs` in `npm run check`), `npm run security` (npm audit, pip-audit, `check --deploy`, gitleaks), Review nach fester Checkliste; Regeln im [Konzept](../../konzept/sicherheit.md) | ✅ |
| OIDC-Erneuerung gegen das echte Libre Workspace prüfen (liefert es `auth_time` bei `max_age=0`?) | ○ |

✅ **Erledigt** (21.10.2026): je ein Commit „Sicherheit: …“, mit Tests. Die Auslieferung durch Caddy
(Anhang, Header) ist mit Caddy 2.11 nachgestellt, die frische Anmeldung im Browser geprüft, die
Verbindung zur geprüften IP gegen eine echte HTTPS-Seite. Einzelheiten zu den Funden stehen im
Bericht des Reviews, nicht im Repository.


## Dienste gehärtet, Neustart ohne sudo

**Sicherheits-Review vom 22.10.2026 (Betrieb: Updater als root, systemd).** Der Updater selbst hielt
stand (root-eigene Kopie, root schreibt nie in den Baum des Dienstes, Eingaben aus der App
geprüft, Versionen streng nach `channels.py`, Node mit fester Prüfsumme). Die Dienste liefen aber
ohne jede systemd-Härtung, und die App startete sich per `sudo` neu — damit ging auch
`NoNewPrivileges` nicht.

✅ **Erledigt** (22.10.2026): Neustart über `data/restart-request` und die root-Einheit
`modulstack-restart.path` (`MODULSTACK_RESTART_FILE`), die sudo-Regel entfällt; beide Dienste mit
Drop-in `haertung.conf` (`NoNewPrivileges`, `ProtectSystem=strict`, Schreiben nur in `/opt/modulstack`
und `/var/lib/modulstack` …). Geschrieben von `modulstack-update --setup-units`, das `install.sh`
aufruft; bestehende Server übernehmen es mit zwei Befehlen ([Betrieb](../../backend/betrieb.md#härtung-der-dienste)).
Geprüft in einem Debian-Container mit systemd. Tests: `platform/test_deploy_haertung.py`,
`installer/test_restart.py`.

✅ **Releases signieren** (7.11.2026): SSH-Signatur mit dem Zweck `websuite-release`, Prüfung im Update-Dienst gegen eine root-eigene Kopie der vertrauten Schlüssel – [Betrieb](../../backend/betrieb.md#releases-signieren).
