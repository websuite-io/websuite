# WebSuite zusammenführen

**Stand:** Plan vom 17. Oktober 2026, noch kein Code. Gehört zu [Core 1.3](index.md).

## Worum es geht

WebSuite.io ist das erste Produkt auf modulstack.app. Heute gibt es dafür aber **drei** Teile:
modulstack.app, Libre Workspace und dazwischen das Repository `websuite-io/WebSuite` — ein **Fork**
von Libre Workspace mit eigener Server-Schicht, eigenem Frontend und rund elf Änderungen an
Dateien von Libre Workspace. Beide Frontends benutzen denselben Stack (Svelte 5, shadcn
„nova“) und planen dasselbe doppelt: Dashboard mit Widgets, Store, Desktop.

Künftig sind es **zwei**:

> **WebSuite = modulstack.app + Libre Workspace.**
> Offen heisst die Ausgabe **Modulstack Workspace**; **WebSuite** ist die Marke auf den
> offiziellen Builds ([Open Source und Marke](repositories.md#open-source-und-marke)).
> Alles, was man im Browser sieht, ist modulstack.app. Libre Workspace bleibt unverändert
> darunter — wir erweitern es, wir ändern es nicht.

![WebSuite = modulstack.app + Libre Workspace](diagrams/1-zwei-teile.drawio.svg)

## Entschieden

| Frage | Entscheidung |
|---|---|
| Wie viele Teile? | **Zwei:** modulstack.app und Libre Workspace. „WebSuite“ ist ein Produktname, keine Schicht. |
| Was wird aus Libre Workspace? | Bleibt die **Server-Basis**, kommt **unverändert** von Upstream (apt). Kein Fork — neue Versionen kommen ohne Zusammenführen. |
| Was wird aus dem WebSuite-Frontend? | **Alles** wandert nach modulstack.app, als Module und Erweiterungen. |
| Was wird aus unserer Server-Schicht (`portal/websuite`)? | Eine **reine Erweiterung** von Libre Workspace: liegt im Modul `libreworkspace` (`server/`), eigenes Paket, **eigener Dienst** neben dem Portal von Libre Workspace. Keine Datei von Libre Workspace wird geändert. |
| Desktop und Dashboard? | **Eine** Startseite: das Dashboard. Der Desktop legt Fenster und Taskleiste darüber. |
| Anmeldung? | **OIDC über Libre Workspace** — ein Konto, 2FA und Gruppen aus Libre Workspace. |

## Zielbild

```
Browser ─► websuite.$DOMAIN ─► modulstack.app
                                 Core + dashboard, desktop, store, kopfzeile, libreworkspace
                                   │  Server zu Server, API-Schlüssel, nur localhost
                                   ▼
                               LW-Erweiterung (aus modules/libreworkspace/server/)
                                 eigener Dienst, /api/v2
                                 nutzt die Bibliotheken von Libre Workspace
                                 schreibt Aufgaben in dessen Warteschlange
                                   ▼
                               Libre Workspace — unverändert
                                 Portal (portal.$DOMAIN bleibt), Root-Dienst,
                                 Samba AD, OIDC-Anbieter, Apps, Backups
```

Der Browser spricht nur mit modulstack.app. Die Erweiterung ist von aussen nicht erreichbar.

## Was wohin wandert

![Was aus dem WebSuite-Repository wird](diagrams/2-was-wohin.drawio.svg)

### Frontend — vollständig nach modulstack.app

| WebSuite-Frontend heute | Wohin |
|---|---|
| Fenster-Manager, `Window`, `WindowLayer`, Taskleiste, Statusleiste, Fusszeilen-Links | Modul [desktop](../../module/desktop/index.md); Fensterarten melden Module an |
| Kachel-Desktop (`TileGrid`, Kachel-Dialoge, Sichtbarkeit je Gruppe) | [dashboard](../../module/dashboard/index.md): App- und Link-Kacheln gibt es; die Apps von Libre Workspace kommen als Varianten dazu („App: Nextcloud“), öffnen im Fenster oder Tab |
| App-Center, installierte Apps, eigene Apps aus Compose oder Git | Modul [libreworkspace](../../module/libreworkspace/index.md) (App „Server“); der Katalog zusätzlich als Quelle im [store](../../module/store/index.md) |
| App-Fenster: Übersicht und Aktionen, `.env`, Dateien mit Monaco, Docker, Plugin-Seiten | libreworkspace; die Bereiche als **Erweiterungen** `env`, `files`, `docker`, `plugin-bridge` |
| Aufgaben-Center, App-Zustand, CPU/RAM/Platte | libreworkspace: Fenster „Aufgaben“, Widgets „Aufgaben“, „App-Zustand“, „Server“ |
| Einrichtungs-Assistent (Setup-Code, Apps, DNS, Fortschritt; DE/EN) | libreworkspace: öffentliche Seite, solange der Server unkonfiguriert ist |
| Admin-Portal (Benutzer, Gruppen, Backups, Dateien …) | libreworkspace: Unterseiten |
| Branding (Farben, Logo, erzwungenes Theme) | Darstellung im Core, Werte aus Libre Workspace; Markenfarbe `#0077ED` als Vorgabe des Produkts |
| Login mit TOTP | ersetzt durch OIDC |
| `DataList`, Wizard-Muster, `theme.ts`, Dateibaum, Editorfarben | Bausteine im Core bzw. in `libreworkspace/public` |
| 13 Testdateien (u. a. 28 Tests für den Fenster-Manager) | wandern mit ihrem Code |

### Server — als Erweiterung, additiv

| Heute im Fork | Künftig |
|---|---|
| `portal/websuite/api` (`/api/v2`: Apps, Aktionen, Aufgaben, Zustand, Dateien, `.env`, Docker, Plugin-Seiten, Einrichtung, Status) | `modules/libreworkspace/server/`: eigener Dienst (gunicorn, eigener Port) mit den Einstellungen von Libre Workspace, gleiche Datenbank und Warteschlange; Zugang für modulstack.app per API-Schlüssel; Benutzer, Gruppen, Backups kommen dazu |
| `setup_install.sh`, `enable_websuite.sh` | Paket `libre-workspace-modulstack`: richtet die Erweiterung, modulstack.app und den Caddy-Block ein |
| Kachel-API (`dashboard/cards`) | entfällt — die Kacheln stehen im Dashboard |

**Heute** stellt WebSuite das Portal von Libre Workspace auf eigene Einstellungen um
(`DJANGO_SETTINGS_MODULE` in `portal.conf`). Das entfällt: die Erweiterung läuft als
**eigener Prozess** und lässt das Portal, wie es ist.

### Die Änderungen an Dateien von Libre Workspace

| Änderung im Fork | Weg |
|---|---|
| `add_task`: keine Geheimnisse in Aufgabendateien, Modus 0600 | Die Erweiterung schreibt ihre Aufgaben selbst so; als Vorschlag an Upstream |
| `install_addon` scheitert bei einem apt-Fehler nicht; Add-on-`postinst`; `install.sh` meldet „STEP FAILED“ nicht; Log im Assistenten ungebremst; Unit-Name beim ersten Start | **Fehler** — als Vorschläge an Upstream; bis dahin erkennt die Erweiterung die Fälle selbst |
| `requirements.txt` (`dnspython`) | in der eigenen Umgebung der Erweiterung |
| `deb/`, `build_deb.sh`, Workflow, apt-Pin | entfällt — eigenes Paket statt umgebautem Paket von Libre Workspace |

## Updates von Libre Workspace

![Ein Update von Libre Workspace](diagrams/3-updates.drawio.svg)

`apt upgrade` holt die neue Version von Libre Workspace; unser Paket bleibt daneben. Beim
Start prüft die Erweiterung, ob die Version von Libre Workspace in ihrem Bereich liegt — wie
`requires_core` bei einem Modul — und meldet es laut, wenn nicht. Die Bibliotheken, die sie
nutzt (`unix`, `idm`), sind keine zugesagte Schnittstelle; deshalb diese Prüfung und Tests
gegen jede neue Version.

## Phasen

![Der Weg in fünf Phasen](diagrams/4-phasen.drawio.svg)

1. **Vorbereitung.** WebSuite 0.7 (Server-Teil) zu Ende bauen, nichts abbrechen; danach den
   Fork einfrieren. Die Fehler aus der Tabelle oben als Vorschläge an Upstream. Core:
   [Versionen angleichen](index.md#versionen-angleichen). Entwicklung: modulstack.app lokal gegen
   die Libre-Workspace-VM (Tunnel wie heute auf `:8273`).

   🚧 **Stand** (17. Oktober 2026): Versionen angeglichen ✅. WebSuite 0.7 schliesst mit den vier
   fertigen Punkten (Hardware-Prüfung, Aufgaben abbrechen, Zustand je App, Cache über alle
   Worker); die übrigen stehen jetzt in [libreworkspace 0.1](../../module/libreworkspace/roadmap/v0-1/index.md#aus-websuite-07),
   [0.3](../../module/libreworkspace/roadmap/v0-3/index.md),
   [0.4](../../module/libreworkspace/roadmap/v0-4/index.md) und
   [store 0.1](../../module/store/roadmap/v0-1/index.md). Der Fork ist eingefroren (Tag
   `websuite-v0.7.0-beta`), dort gibt es bis zum Umstieg nur noch Fehlerbehebungen. Offen:
   Vorschläge an Upstream.

   Gegen die VM entwickeln: die Dev-VM `libreworkspace-dev` (OrbStack) sieht den Fork über den
   Symlink `/usr/lib/libre-workspace` → `/mnt/mac/…/04 Software/WebSuite/LibreWorkspace/src/usr/lib/libre-workspace` (bis 18.10.2026 `libre-workspace-fork/`);
   Django dort mit `scripts/websuite-dev.sh`, auf dem Mac
   `ssh -f -N -L 8273:127.0.0.1:8000 libreworkspace-dev@orb`. modulstack.app spricht ab Phase 3 über
   seinen HTTP-Client mit der Erweiterung, nicht der Browser.
2. **Ohne Server-Bezug.** [Fensterarten](index.md#fensterarten) im Core, Modul desktop 0.1,
   Kacheln öffnen im Fenster.

   ✅ **Erledigt** (17. Oktober 2026): [Core 1.0.2](../v1-0-2/index.md),
   [Desktop 0.1](../../module/desktop/roadmap/v0-1/index.md), Dashboard 0.1.1. Die Taskleiste
   steht in der Kopfzeile statt unten.
3. **Brücke.** Die Erweiterung aus `portal/websuite` als eigenen Dienst herauslösen;
   [OIDC](index.md#anmeldung-per-oidc); libreworkspace 0.1; store 0.1 mit beiden Quellen.

   🚧 **Stand** (17. Oktober 2026): OIDC ✅, die Erweiterung als eigener Dienst ✅ (Tests in der VM grün,
   Einrichten von Hand), libreworkspace 0.1 zum Lesen ✅. Offen sind die Aktionen, store 0.1
   und der Test gegen den laufenden Dienst in der VM.
4. **Umstieg.** Paket `libre-workspace-modulstack` auf einem unveränderten Libre Workspace;
   Einrichtungs-Assistent; `websuite.$DOMAIN` zeigt modulstack.app; Fork `websuite-io/WebSuite`
   stillgelegt und archiviert — der Name `websuite` geht danach an den privaten Marken-Build.
5. **Rest übernehmen.** App-Fenster-Erweiterungen, Benutzer/Gruppen/Backups,
   [Rollen](index.md#rollen-und-gruppen), Vorlagen je Gruppe, Branding,
   [zwei Sprachen](index.md#zwei-sprachen).

Die Roadmap des WebSuite-Repositorys verschiebt sich entsprechend: dort geplante Punkte für
0.8 (Dashboard mit Widgets) und 0.9 (App-Widgets) entstehen hier, in modulstack.app.

## Module

| Modul | Was dazukommt |
|---|---|
| [desktop](../../module/desktop/roadmap/index.md) | 0.1: Fenster-Manager, Taskleiste, Statusleiste aus WebSuite |
| [libreworkspace](../../module/libreworkspace/roadmap/index.md) (neu) | 0.1 Brücke · 0.2 App-Fenster · 0.3 Einrichtung und Paket · 0.4 Verwaltung |
| [store](../../module/store/roadmap/index.md) | 0.1: Katalog mit Quellen — modulstack.app-Pakete und Apps des Servers |
| [dashboard](../../module/dashboard/roadmap/index.md) | 0.2: Vorlagen je Gruppe, Übernahme der Kacheln aus Libre Workspace |
| [kopfzeile](../../module/kopfzeile/roadmap/index.md) | Logo und Branding aus der WebSuite-Kopfzeile |

## Offen

- **Node auf dem Server** oder vorgebaute Pakete — der Installer aus
  [Core 1.0](../v1-0/index.md#installieren) baut die Oberfläche beim Installieren neu.
- **Welche Versionen von Libre Workspace** die Erweiterung trägt und wie eng sie geprüft wird.
- **Lizenz:** modulstack.app laut Lizenzmemo unter AGPL; die Lizenz von Libre Workspace prüfen.
- **Ein Paket oder zwei** (Erweiterung und modulstack.app getrennt, oder zusammen).
