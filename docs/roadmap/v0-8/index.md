# Version 0.8 — was die nächsten Module vom Core brauchen

**Status:** ✅ fertig (17. Oktober 2026). Setzt [0.7](../v0-7/index.md) voraus. Gebaut und
geprüft am Mac, das Handy in der Handy-Ansicht des Browsers mit Touch-Eingabe. **Am echten
iPhone** geprüft wird mit dem Server aus [1.1](../v1-1/index.md) — ohne HTTPS gibt dort kein
Browser Kamera oder Mikrofon frei.

Vorher stand hier „Video und Handy“. Video und Teleprompter gehören dem Skript-Modul und stehen
jetzt unter [Skript 0.9](../../module/skript/roadmap/v0-9/index.md), die Lead-Liste dem CRM
unter [CRM 0.1](../../module/crm/roadmap/v0-1/index.md). Hier bleibt, was dafür **im Core**
gebaut werden muss. Bis auf den Handy-Rahmen standen diese Punkte vorher nur in der
[CRM-Funktionsliste](../../module/crm/roadmap/funktionsliste.md), obwohl sie in `core/` landen.

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Gemeinsame Tabellen](#gemeinsame-tabellen) | — | CRM 0.1 | ✅ |
| [Der Rahmen fürs Handy](#der-rahmen-fürs-handy) | ein bis drei Tage | Skript 0.9, CRM 0.1 | ✅ (iPhone mit 1.1) |
| [Installierbar machen (PWA)](#installierbar-machen-pwa) | ein bis drei Tage | CRM 0.1 | ✅ |
| [Filter und Blättern in `/api/db`](#filter-und-blättern-in-apidb) | ein bis drei Tage | CRM 0.1 | ✅ |
| [UI-Bausteine: `table`, `marker`, Dialog](#ui-bausteine-table-marker-dialog) | — | CRM 0.1 | ✅ |
| [`crm` in `RESERVED_IDS`](#crm-in-reserved_ids) | Minuten | CRM 0.1 | ✅ |
| [App-Menü statt Seitenleiste](#app-menü-statt-seitenleiste) | Stunden | alle Module | ✅ |
| [Schnittstellen: API-Schlüssel und MCP](#schnittstellen-api-schlüssel-und-mcp) | ein bis zwei Tage | Skript, CRM | ✅ |
| [Seitenliste wie in den Apple-Einstellungen](#seitenliste-wie-in-den-apple-einstellungen) | ein Tag | Einstellungen, Skript | ✅ |
| [Ausgehender HTTP-Client](#ausgehender-http-client) | Stunden | CRM 0.2 | ✅ |
| [Info in den Einstellungen](#info-in-den-einstellungen) | Stunden | alle | ✅ |
| [Modul-Einstellungen im Modul](#modul-einstellungen-im-modul) | Stunden | Skript, alle Module | ✅ |

Die Aufwände sind die Stufen der Funktionsliste.

## Info in den Einstellungen

✅ **Erledigt** (17. Oktober 2026): Bereich **Einstellungen → Info**. Er zeigt Core-Version,
Produkt, jedes Modul mit Version, verlangter Core-Version und Abhängigkeiten, die Erweiterungen
im Ordner jedes Moduls (gelesen aus `extension.json`, auch solange der Lader aus 1.0 fehlt)
und die Server-Umgebung. Die Zahlen kommen vom Server (`/api/info`,
`core/backend/platform/info.py`) aus dem, was beim Start wirklich geladen und geprüft wurde.
Die technischen Angaben (Svelte, SvelteKit, Vite – beim Bauen von Vite eingesetzt –, Django,
Python, Datenbank) stehen zugeklappt unter „Technische Details“. Geprüft mit `test_info.py`.

## Modul-Einstellungen im Modul

✅ **Erledigt** (17. Oktober 2026): Die Einstellungen eines Moduls stehen nicht mehr als
Bereich in den Einstellungen der Plattform („Üben“), sondern im Modul selbst – bei Skript
unter `/scripts/einstellungen`, als Unterpunkt „Einstellungen“ in der Kopfzeile. Der Core
liefert die Seite dafür (`ModuleSettingsPage.svelte`: laden, Entwurf, „geändert“, Nachfrage
beim Verlassen, speichern nur dieses Moduls); `ModuleSettingsContribution` hat keinen `tab`
mehr. Geprüft im Browser: Liste der Plattform ohne „Üben“, Wert ändern, speichern, neu laden,
Nachfrage beim Verlassen.

## Seitenliste wie in den Apple-Einstellungen

✅ **Erledigt** (17. Oktober 2026), wie in der Skizze freigegeben. `SideList.svelte` (Typen in
`sideList.ts`) trägt die Einstellungen und `ScriptModeNav.svelte` die Modi eines Skripts;
`ScriptModeSwitcher.svelte` ist entfernt. Ein Modul meldet Symbol, Farbe und Suchbegriffe
seines Einstellungsbereichs mit an (`tab.icon`, `tab.keywords`). Geprüft im
Browser: Liste, Suche („mcp“ → Schnittstellen), Punkt „geändert“, Hell und Dunkel, Handy mit
Liste → Bereich → zurück, Kette gesperrt, Videoskript ohne Kette und Gespräch.

**Nachgeschärft:** Die Symbole sind einfarbig – bunte Kacheln je Eintrag lenkten ab –, der
gewählte Eintrag ist neutral hinterlegt. Ab 1280 px hat die Einstellungsseite drei Spalten
(Liste, Inhalt bis 56rem, ein gleich breiter leerer Ausgleich): der Inhalt steht genau in der
Seitenmitte und ist in jedem Bereich gleich breit. `scrollbar-gutter: stable` hält den Platz
der Bildlaufleiste immer frei – vorher sprang die Seite beim Wechsel zwischen kurzen und
langen Bereichen; `color-scheme` lässt die Bildlaufleiste dem Modus folgen.

Der Plan, so wie er vorher stand: Die Einstellungen und die Modi eines Skripts standen
als Leiste oben. Vorgesehen war eine Liste links mit farbigen Symbolkacheln, der gewählte
Eintrag hervorgehoben, rechts der Inhalt; am Handy erst die Liste, dann die Seite mit
Zurück-Knopf. Ein gemeinsamer Baustein `core/frontend/shell/SideList.svelte` trägt beide.
Die Unterseiten der Apps (Reiter in der Kopfzeile) bleiben, wie sie sind.

![Seitenliste: Einstellungen und Skript, Schreibtisch und Handy](diagrams/5-seitenliste.drawio.svg)

- **Einstellungen** ab 768 px mit Suchfeld über der Liste; der Punkt „geändert“ sitzt an der
  Zeile, Speichern klebt im Kopf des Inhalts. Am Handy `/settings` = Liste,
  `?tab=…` = Bereich mit „‹ Einstellungen“.
- **Skript** ab 1024 px – erst dort steht die Bedienleiste der Sprechübung im Fluss und kann
  die Liste nicht verdecken. Darunter steht die Liste auf der Übersicht, jeder Modus hat
  „‹ Übersicht“. Kette bleibt gesperrt, bis der erste Abschnitt sitzt; Videoskripte ohne
  Kette und Gespräch.

## Schnittstellen: API-Schlüssel und MCP

✅ **Erledigt** (16. Oktober 2026): Neuer Reiter **Einstellungen → Schnittstellen**. Die API
nimmt neben der Sitzung Schlüssel an (`Authorization: Bearer ms_…`, „nur lesen“ oder
„lesen und schreiben“), ein MCP-Server unter `/mcp` gibt Claude 17 fachliche Werkzeuge für
Skripte und CRM, und claude.ai verbindet sich per OAuth 2.1 (Selbstregistrierung, PKCE,
Freigabeseite). Die Werkzeuge meldet jedes Modul selbst an (`register_mcp_tools`).
Beschrieben unter [Schnittstellen – API und MCP](../../backend/schnittstellen.md).

Geprüft mit 23 Tests (Schlüssel, Grenzen, MCP-Protokoll, OAuth-Ablauf, Werkzeuge beider
Module) und mit dem offiziellen MCP-Python-SDK als Client: Anmeldung wie claude.ai,
`initialize`, alle Werkzeuge, Lesen und Schreiben. **Für claude.ai fehlt noch eine
öffentliche HTTPS-Adresse** – bis [1.1](../v1-1/index.md) über einen Tunnel und
`MODULSTACK_PUBLIC_URL`.

## App-Menü statt Seitenleiste

✅ **Erledigt** (16. Oktober 2026): Die Seitenleiste ist weg. Navigiert wird wie bei
Microsoft 365 und Nextcloud über einen **App-Knopf oben links**
([`AppLauncher.svelte`](../../../core/frontend/shell/AppLauncher.svelte)): Er öffnet eine
Kachelfläche mit Übersicht und jedem Modul als App, darunter die Einstellungen. Daneben
stehen in der Kopfzeile Marke und die App, in der man ist, und ab `md` die Unterseiten des
Moduls (`children`) als Reiter; am Handy stehen sie im App-Menü. Welcher Reiter aktiv ist,
rechnet `activeChild` in `registry.ts` (längster passender Präfix, mit Tests).

Die Module mussten dafür nichts ändern: Das Menü liest dieselben Felder der Registry wie
vorher die Leiste. Mit der Leiste fiel die CSS-Variable `--inhalt-links` weg, mit der sich
die feste Bedienleiste der Sprechübung neben der Leiste einordnete. Die Komponente
`ui/sidebar` bleibt im Baukasten, wird aber nicht mehr benutzt.

Geprüft im Browser: Desktop, offenes Menü, Wechsel ins CRM (Menü schliesst sich, Reiter
markiert), Handybreite ohne waagrechtes Scrollen.

## Gemeinsame Tabellen

✅ **Erledigt** mit [CRM 0.1](../../module/crm/roadmap/v0-1/index.md): Eine Tabelle kann
`scope="shared"` sein — jedes angemeldete Konto sieht und bearbeitet alle Zeilen. Dazu
`read_only` (Schreiben ergibt 405), die Core-Tabelle `team_members` (Konten, nur Namen),
die Prüfung von Fremdschlüsseln auf fremde Zeilen und `current_actor()` für Signale. Die
Sicherung exportiert gemeinsame Tabellen ganz. Beschrieben unter
[Datenmodell](../../backend/datenmodell.md); Tests in
`core/backend/database/test_db_api_shared.py`. Vorher gab es genau eine Regel, Eigentum.

## Der Rahmen fürs Handy

✅ **Erledigt** bis auf die Prüfung am echten iPhone, die mit dem Server
([1.1](../v1-1/index.md)) kommt. `viewport-fit=cover`, die Utilities `safe-area-x` und
`safe-area-bottom`; dazu jetzt in `app.css`: `touch-action: manipulation` (kein Warten aufs
Doppeltippen), kein Tipp-Schleier, und auf Touch-Geräten (`pointer: coarse`) eine
unsichtbare Trefferfläche von 6 px rund um jeden Knopf – aus 32 px werden 44 px, ohne dass
er anders aussieht. `page-shell` und die Kopfzeile weichen quer gehalten der Notch aus,
die Bedienleiste der Sprechübung dem Balken unten. Geprüft in der iPhone-Ansicht des
Browsers mit Touch-Eingabe.

**Heute.** Die App ist für den Desktop gebaut und hat keine einzige Breiten-Media-Query unter
96rem. Die Übungsseite ist teilweise handytauglich (Steuerleiste), sonst nichts.

**Umsetzung.** `viewport-fit`, Safe-Area-Abstände, `touch-action` und Touch-Knopfgrössen im
Rahmen — `src/app.html`, `core/frontend/shell/`. Aus
[Punkt 22](../../module/crm/roadmap/funktionsliste.md#22-handy-besonderheiten) der
Funktionsliste der Teil, der jedem Modul gilt; `facingMode`, Wake Lock und Vollbild gehören zum
Teleprompter in [Skript 0.9](../../module/skript/roadmap/v0-9/index.md).

**Fertig, wenn** eine Modul-Seite am iPhone ohne abgeschnittene Ränder und mit treffbaren
Knöpfen läuft.

## Installierbar machen (PWA)

✅ **Erledigt** – installierbar, **ohne** Offline-Betrieb (entschieden): `static/manifest.webmanifest`
(Name, `standalone`, Start auf `/dashboard`), Symbole `icon-192.png` und `icon-512.png`,
`theme-color` für Hell und Dunkel, die Apple-Angaben für den Startbildschirm in
`src/app.html`. Kein Service Worker – die Shell meldet vorhandene weiter ab, so zeigt der
Startbildschirm nie eine veraltete Fassung. **Offen:** das Logo liegt nur in 256 px vor; das
512er ist hochgerechnet und etwas weich. Mit einer Vektor- oder 1024-px-Datei neu erzeugen.

Vorher: [Punkt 23](../../module/crm/roadmap/funktionsliste.md#23-installierbar-machen-pwa): Manifest,
Symbole, `theme-color`, Startbildschirm. Das Bildzeichen für den Startbildschirm liegt seit dem
Logo in `static/apple-touch-icon.png`. Heute **deregistriert** die Shell vorhandene Service
Worker aktiv — richtig, solange es nichts zu cachen gab.

## Filter und Blättern in `/api/db`

✅ **Erledigt:** `neq`, `gt`, `gte`, `lt`, `lte`, `ilike`, Suche mit `q=` über die
`search`-Spalten einer Tabelle, `offset` und `count=exact` (Kopf `X-Total-Count`); im
Client `range()`, `search()`, `gt()`, `lt()`, `ilike()`. `contains` bleibt beim Server
abgelehnt: auf SQLite gibt es kein Enthalten für JSON. Tests in
`core/backend/database/test_db_api_filters.py` und `core/frontend/api/restClient.test.ts`.
Vorher:

[Punkt 10](../../module/crm/roadmap/funktionsliste.md#10-filteroperatoren-und-blättern-in-der-api):
Die API kennt nur `eq` und `in`, der Browser-Client bietet schon `neq`, `gte`, `lte` und
`contains` an. Dazu fehlen Textsuche und Blättern; `select` wird ignoriert. Seit 0.7 liefert
`/api/db` höchstens 10 000 Zeilen und antwortet darüber mit 400 — bei zweitausend Leads trägt
das noch, aber nicht „alles laden“.

**Dateien.** `core/backend/database/db_api.py`, `core/frontend/api/restClient.ts`.

## UI-Bausteine: `table`, `marker`, Dialog

✅ **Erledigt:** `table`, `marker`, `checkbox` und `popover` liegen in
`core/frontend/design/ui/`. Die Data Table ist **ohne** TanStack gebaut: im CRM wird am
Server gefiltert, sortiert und geblättert, im Browser liegt nur eine Seite — TanStack
hätte nur Spaltenwahl und Auswahl verwaltet. Formulare laufen über `ui/sheet`; `ui/dialog`
bleibt beim `ConfirmDialog` (ein `add dialog` überschriebe dessen `index.ts`). Vorher:

Aus [„Was dem CRM-Plan noch fehlt“](../../module/crm/roadmap/v0-1/index.md#was-dem-crm-plan-noch-fehlt):
`marker` und `table` fehlen in `core/frontend/design/ui/` (beide in der shadcn-Registry, ohne
Abhängigkeiten). Die Data Table ist dort ein Muster über `table`, also Handarbeit plus
TanStack. `ui/dialog` exportiert nur `ConfirmDialog`; für Formulare ist das vorhandene
`ui/sheet` das bessere Muster.

## `crm` in `RESERVED_IDS`

✅ **Erledigt.** Die Beispiel-Kennung der Installer-Tests heisst jetzt `tickets`.

Eine Zeile in `core/backend/installer/manifest.py`. Ohne sie käme ein fremdes Paket mit der
Kennung `crm` durch, und der Server käme beim Neustart danach nicht mehr hoch.

## Ausgehender HTTP-Client

✅ **Erledigt:** `core/backend/outbound/` mit `request(method, url, purpose=…)` auf httpx
(entschieden; in `requirements.txt` gepinnt). Zeitlimits (5 s fürs Verbinden, 10 s je Lese- oder Schreibschritt),
Wiederholung bei Netzfehlern und 502/503/504 – bei POST nur mit `retry=True`, damit nichts
doppelt angelegt wird –, eine Fehlerart `OutboundError` und das Protokoll `OutboundCall`
(Migration `0003`, im Admin nur lesbar): Ziel, Status, Versuche, Dauer, Fehler, nie Inhalt,
Header oder Abfrage. Geprüft mit sieben Tests ohne Netz (`httpx.MockTransport`).

Vorher: [Punkt 6](../../module/crm/roadmap/funktionsliste.md#6-ausgehender-http-client-im-backend):
Das Backend kann heute nicht nach aussen sprechen — weder `requests` noch `httpx`. Gebraucht
wird ein Client mit Zeitlimits, Wiederholung bei Netzfehlern und einer Stelle, an der Fehler
landen. Der Client gehört in den Core, der Abgleich mit NocoDB ins CRM
([CRM 0.3](../../module/crm/roadmap/v0-3/index.md)).
