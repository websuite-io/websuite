# Apps: verbinden oder installieren

**Status:** 🚧 begonnen. Gewünscht am 19.10.2026.

**Module** sind Teile von modulstack.app (CRM, Tickets, Projekte …). **Apps** sind eigene Programme
daneben: Nextcloud, ERPNext, Bitwarden (Vaultwarden), Umami, OpnForm, n8n, Matrix, Collabora …
Module arbeiten mit Apps — die Tickets mit Nextcloud Deck, die Webseiten mit Umami, bald
[ERPNext](../../module/erpnext/index.md) für Rechnungen und Personal. Dieser Plan macht Apps zu
einem Begriff des Core: **jede App lässt sich verbinden oder installieren, und jede erscheint
als Kachel wie die Module.**

Apps sind keine Module: Nextcloud oder ERPNext sind **Anbieter** für Module wie Kalender,
Dateien oder Personal. Wie das zusammengeht, steht im Plan
[Module für Aufgaben, Apps als Anbieter](anbieter.md). Hier geht es darum, Apps zu verbinden,
zu installieren und zu öffnen.

## Drei Wege zu einer App

| Weg | Wann | Was passiert |
|---|---|---|
| **Verbinden** | Die App läuft schon (eigener Server, Anbieter) | Adresse plus Benutzer und Passwort — oder App-Passwort bzw. API-Schlüssel, wo die App das anbietet. Das ist die [Verbindung](../../backend/verbindungen.md) des Core, die es schon gibt (`nextcloud`, `wordpress`, `umami`; neu `erpnext`). |
| **Installieren über Libre Workspace** | Auf einem Server mit Libre Workspace, für dessen Apps (Nextcloud, Matrix, Collabora, OnlyOffice …) | Wie heute: Store → Rubrik „Server-Apps“ → Libre Workspace installiert ([Store 0.1](../../module/store/roadmap/v0-1/index.md)). Danach legt die WebSuite die Verbindung selbst an. |
| **Installieren mit Docker** | Für Apps, die Libre Workspace nicht hat (ERPNext, Vaultwarden, Umami, OpnForm, n8n) — oder auf einem Server ohne Libre Workspace. **Auf einem Server mit Libre Workspace** geht das schon: als App-Vorlage eines Moduls, installiert als eigene App von Libre Workspace ([unten](#erledigt-app-vorlagen-über-libre-workspace)) | Der Katalog bringt eine Compose-Vorlage mit. Ein Knopf **„Installieren“** im Store: `docker compose` unter `/var/lib/modulstack/apps/<app>/`, ein Caddy-Block für `<app>.$DOMAIN`, warten, bis die App antwortet, dann den Admin-Zugang erzeugen und die Verbindung anlegen. |

Im Store hat jede App zwei Knöpfe: **„Installieren“** (wenn ein Weg da ist) und **„Vorhandene
verbinden“**. Docker ist der richtige Weg für Apps, die nicht aus Paketen kommen: eine Datei
beschreibt die App samt Datenbank, sie läuft getrennt vom Rest, und Update heisst neues Image.

## Apps als Kacheln, wie die Module

**Verbinden heisst nicht App:** Eine Verbindung (ERPNext, Umami, NocoDB) ist eine Integration und
steht hinter dem Modul, das sie nutzt — der Buchhaltung, den Webseiten, dem CRM. Als Kachel und
im App-Menü erscheinen nur Apps, die man selbst öffnet: eingetragene (Bitwarden) und die von
Libre Workspace (entschieden am 19.10.2026, siehe [Anbieter](anbieter.md)).

- Jede App, die man öffnet — eingetragen oder installiert —, steht im **Dashboard als Kachel im selben Design** wie
  die Module (`AppTile`: Logo groß in der Mitte, Name, kurze Beschreibung), im App-Menü und als
  Fenster auf dem Desktop. Die Kacheln „Apps des Servers“ aus Libre Workspace gehen darin auf.
- **Die Logos kommen aus dem Katalog** (`katalog.json` im Repository `websuite-io/modulstack-katalog`):
  je App ein Eintrag mit Name, Logo (SVG, im Katalog-Repository), Farbe, Kategorie,
  Beschreibung, Verbindungsart und — wenn es eine gibt — Docker-Vorlage. Ohne Katalog (offline)
  bleibt ein Symbol aus dem Core.
- **Name und Symbol sind änderbar** — unter **Einstellungen → Module und Apps** je App und je Modul: ein
  eigener Name („Cloud“ statt „Nextcloud“) und ein eigenes Logo (hochladen oder aus den Symbolen
  wählen). Das gilt überall: Kachel, App-Menü, Fenster, Store. Zurücksetzen holt den Stand aus
  dem Katalog.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Apps im Core: Liste der Apps des Systems (Katalogeintrag, Herkunft eingetragen / Libre Workspace / Docker, Adresse, Zustand), API, Kacheln aus derselben Quelle | 2–3 Tage | 🚧 Liste, API, Kacheln, App-Menü, Zustand aus Libre Workspace ✅; Katalog offen |
| Katalog: Rubrik „Apps“ mit Logos, Beschreibungen, Verbindungsart, Docker-Vorlagen (zuerst ERPNext, Vaultwarden, Umami, OpnForm, n8n; n8n für das Modul [Automationen](../../module/automationen/index.md)). Die Vorlage für ERPNext samt Nacharbeit plant [ERPNext 0.2](../../module/erpnext/roadmap/v0-2/index.md); sie dient dem Weg über Libre Workspace und dem Docker-Installer gleich | 1–2 Tage | ○ |
| Store: Knöpfe „Installieren“ und „Vorhandene verbinden“ je App | 1 Tag | ○ |
| App-Vorlagen der Module (`register_app_template`) und Installer (`register_app_installer`), installiert über Libre Workspace; zuerst n8n und Activepieces | 1 Tag | ✅ |
| Docker-Installer ohne Libre Workspace: Compose-Vorlage, Caddy-Block, Gesundheitsprüfung, Admin-Zugang, Verbindung anlegen; Update und Entfernen — als zweiter `AppInstaller` | 3–5 Tage | ○ |
| Einstellungen → Module und Apps: Name und Logo je App und je Modul ändern, zurücksetzen | 1 Tag | ✅ |
| Dashboard: die Kacheln „Apps des Servers“ in den Apps des Core aufgehen lassen | Stunden | ✅ |

## Erledigt: App-Vorlagen über Libre Workspace

✅ **Erledigt** (24.10.2026, gewünscht am selben Tag: n8n und Activepieces „alles über Libre
Workspace“ installieren). Der Core bringt zwei Seiten zusammen, ohne eine zu kennen:

| Teil | Wer | Was |
|---|---|---|
| `AppTemplate`, `register_app_template` | ein Modul (Automationen: n8n, Activepieces) | Compose-Datei, Name, Subdomain, Port, Bedarf an RAM und Platte. `__SECRET_<NAME>__` in der Datei setzt der Core beim Installieren neu ein (gleicher Name, gleicher Wert); `${DOMAIN}` setzt der Server |
| `AppInstaller`, `register_app_installer` | ein anderes Modul (Libre Workspace) | `install(spec)` und `state(id)` — `missing`, `installing`, `installed` |
| `platform/app_templates.py`, `/api/apps/templates/<id>` | Core | Zustand lesen (Administratoren), `…/install` (Administratoren, frische Anmeldung — läuft auf dem Server als root). Eine Vorlage gibt es nur, solange ihr Modul an ist |
| `platform/apps/AppTemplateInstall.svelte`, `AppAccountDialog.svelte` | Core, Oberfläche | Knopf „… installieren“ mit Fortschritt und Rückfrage bei knapper Hardware; Dialog für das erste Konto der App |

Nach der Installation meldet die App-Quelle die App mit `app_id` = Kennung der Vorlage; das Modul
findet sie und richtet sie ein (bei n8n und Activepieces: erstes Konto, Verbindung). Wie Libre
Workspace installiert: [Libre Workspace 0.2](../../module/libreworkspace/roadmap/v0-2/index.md#erledigt-vorlagen-der-module-installieren).
Tests: `platform/test_app_templates.py`.

## Erledigt: Kacheln aus Libre Workspace im Dashboard

Erledigt: 19.10.2026. Die Widgets „Server-App“ (`libreworkspace.app`) und „Apps des Servers“
(`libreworkspace.apps`) gibt es nicht mehr. Ihre Kacheln kommen aus `/api/apps`, wie jede
andere App:

- **„App“** (`dashboard.app`) zeigt eine App — ein Modul oder eine App des Systems.
- **„Apps“** (`dashboard.apps`, neu) zeigt alle Apps des Systems als Raster. Läuft eine nicht,
  steht ein Punkt dran.
- **Zustand:** Eine App des Systems kann `state` tragen (`running`, `degraded`, `stopped`,
  `failed`), wenn ihre Quelle ihn kennt. Libre Workspace liefert ihn aus `apps/health/`;
  antwortet das nicht, gibt es die Apps trotzdem, nur ohne Zustand.
- **Gespeicherte Dashboards** verlieren nichts. Libre Workspace meldet `widgetMoves`, und das
  Dashboard zieht die alten Kacheln beim Laden um (`parseState` in
  `modules/dashboard/frontend/lib/layout.ts`), aus „Server-App: Nextcloud“ wird
  „App: Nextcloud“. Den Umzug darf nur das Modul melden, dem der alte Typ gehörte
  (`collectWidgetMoves` in `core/frontend/shell/widgets.ts`).

## Erledigt: Apps des Systems im Core

Erledigt: 19.10.2026. `/api/apps` (`core/backend/platform/apps_api.py`) setzt die Apps aus zwei
Quellen zusammen. Zuerst waren auch die Verbindungen (ERPNext, Umami, NocoDB, Nextcloud) Apps;
das ist am selben Tag wieder weg: **eine Verbindung ist eine Integration, keine App** — sie steht
hinter einem Modul, das nach seiner Aufgabe heisst ([Anbieter](anbieter.md)).

| Herkunft | Woher | Kennung |
|---|---|---|
| **eingetragen** | nur Name und Adresse, unter Einstellungen → Module und Apps → „App eintragen“ (Modell `LinkedApp`), etwa für Bitwarden | `link.<id>` |
| **aus einem Modul** | `register_app_source(name, list=…, module=…)` — Libre Workspace meldet so die Kacheln seines Portals | `<quelle>.<id>` |

Im Frontend: `systemApps` (`core/frontend/shell/systemApps.svelte.ts`) lädt die Liste einmal
und legt die eigenen Namen und Symbole darüber. Die Apps stehen im **App-Menü** nach den Modulen
und im **Dashboard** in derselben Kachel „App“ wie die Module. Sie öffnen sich im Fenster, wenn sie
das Einbetten erlauben und ein Modul Fenster zeichnet; sonst im neuen Tab. 

## Erledigt: Name und Logo je App

Erledigt: 19.10.2026. **Einstellungen → Module und Apps** (nur Admins) listet jede eingeschaltete App:

- **Name** — ins Feld schreiben, beim Verlassen gespeichert; leer heisst der mitgelieferte.
- **Symbol** — Klick auf das Symbol öffnet die Auswahl aus dem Symbolsatz des Core.
- **Logo** — hochladen (PNG, JPEG oder WebP, am Inhalt erkannt, kein SVG); geht vor dem Symbol.
- **Zurücksetzen** — Name, Symbol und Logo wieder wie mitgeliefert.

Es gilt sofort und für alle Konten: Kachel im Dashboard, App-Menü, Fenster. Gespeichert unter
`DATA_DIR/looks/` (`looks.json` und die Bilder), Schnittstelle `/api/looks`
(`core/backend/platform/looks_api.py`); die Oberfläche legt es in der Registry über die Einträge
(`applyLook` in `core/frontend/shell/registry.ts`). Die Apps des Systems (Nextcloud, Bitwarden …)
kommen in dieselbe Liste, sobald es sie im Core gibt.

## Offen

- **Rechte für Docker.** `docker` braucht root. Auf einem Server mit Libre Workspace über dessen
  Warteschlange (wie die Server-Apps heute), sonst über einen kleinen Hilfsdienst mit genau
  dieser einen sudo-Regel — wie beim Neustart nach dem Installieren eines Moduls.
- **Was ein Server tragen kann.** ERPNext braucht mit MariaDB, Redis und Workern 4 GB RAM und
  mehr; der Store prüft RAM und Platte vor dem Installieren (die Prüfung aus WebSuite 0.7 gibt es
  schon für die Server-Apps).
- **Sicherung** der Docker-Apps: Volumes in die Sicherung des Servers, nicht in die der App.
- **Updates**: Image-Version im Katalog festhalten, Update als Aufgabe mit Rückweg.
