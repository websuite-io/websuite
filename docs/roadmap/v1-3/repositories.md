# Module aus eigenen Repositories

**Stand:** Plan vom 17. Oktober 2026. Gehört zu [Core 1.3](index.md); vorgezogen aus
[1.2](../v1-2/index.md#eigene-repositories).

!!! note "Verworfen am 30.10.2026 – siehe [1.3.9 — Ein Repository](../v1-3-9/index.md)"
    Module bekommen **kein** eigenes Repository mehr: alle Module der WebSuite liegen im Repository
    `websuite-io/websuite` und kommen mit dem Update der WebSuite. Die Modul-Repositories
    (`modulstack-<name>-modul`), der Katalog `modulstack-katalog` und `npm run module:release` werden
    überflüssig; an ihre Stelle treten **Community-Quellen** im Store für fremde und kundeneigene
    Module ([Store 0.2](../../module/store/roadmap/v0-2/index.md)). Weiter gilt: ein
    Entwicklungsordner, GitHub als Schaufenster, Lizenzdateien, der signierte Katalog als Format.
    Der Plan bleibt als Verlauf.

Jedes Modul bekommt sein eigenes Repository auf Forgejo und seine eigenen Versionen. Ein
Produkt — WebSuite, später andere — nennt, welche Version es von jedem Modul nutzt. Gibt es
eine neuere, sieht man das: beim Entwickeln mit einem Befehl, in der laufenden App unter
Einstellungen → Module.

![Module aus eigenen Repositories](diagrams/5-repositories.drawio.svg)

## Entschieden

| Frage | Entscheidung |
|---|---|
| Repositories | (verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md)) **Eines je Modul** unter `websuite-io/` auf `forgejo.bit-tag.com`; Namen: Core `modulstack` (bis 23.10.2026 geplant als `modulstack-core`, entfallen), Module `modulstack-<name>-modul`, das fertige Produkt `websuite` (geändert am 20.10.2026, vorher Core `modulstack` und App `modulstack-workspace-app`) |
| Open Source und Marke | **Geändert am 20.10.2026:** WebSuite wird **offen unter ihrem Namen** veröffentlicht (`websuite-io/websuite`), der Core als **modulstack.app** (`websuite-io/modulstack`). Den Namen schützen Marke und `ADDITIONAL-TERMS.md`, nicht ein privates Repository — wie bei Firefox; Forks müssen umbenennen. Die neutrale Ausgabe „Modulstack Workspace“ entfällt — siehe [Veröffentlichen](#veröffentlichen) |
| Versionen | Jede Version ist ein **Git-Tag** (`v0.8.1`), gleich der Version in `module.json`; das fertige Paket (`npm run pack`) hängt am Release |
| Einbinden | Das Produkt nennt je Modul eine Version; ein Befehl holt genau diese Tags (**Versionsliste + Werkzeug**, keine Git-Submodule) |
| Entwickeln | **Ein** Ordner `WebSuite/` und ein Editor-Fenster; darin liegen die Repositories nebeneinander, jedes pusht an seinen Ort |
| Doku | **Eine** Website „WebSuite“ (bis 23.10.2026 „modulstack.app“), mit dem Core als Teil für Entwickler; die Doku eines Moduls liegt in dessen Repository und wird beim Bauen eingesammelt — [Namen](../../namen.md) |

## Repositories

| Forgejo-Projekt | Inhalt | Ordner beim Entwickeln |
|---|---|---|
| `websuite-io/modulstack` | Core: `core/`, `src/`, Werkzeuge, Doku | `modulstack-dev/`, die Beta als worktree in `modulstack-productive/` |
| `websuite-io/modulstack-scripts-modul` | Modul Skript | `module/scripts/` |
| `websuite-io/modulstack-crm-modul` | Modul CRM | `module/crm/` |
| `websuite-io/modulstack-dashboard-modul` | Modul Dashboard | `module/dashboard/` |
| `websuite-io/modulstack-workspace-app` | **Open-Source-Ausgabe „Modulstack Workspace“**: `product.json` mit Versionen, `modulstack.lock`, Doku der App — neutral, ohne Marke | `apps/workspace/` |
| `websuite-io/WebSuite` | **bleibt vorerst der Libre-Workspace-Fork** — dort geht die Arbeit an 0.7 weiter, bis die Server-Teile herausgelöst sind | `libre-workspace-fork/` |
| `websuite-io/websuite` | **Marken-Build WebSuite**, privat: Logo, Wortmarke, Markenfarbe, Texte, Store- und Update-Kanal, Partnerfunktionen, Pipeline der offiziellen Images — baut auf `modulstack-workspace-app` auf. **Erst später**, mit [Marke aus dem Produkt](index.md#marke-aus-dem-produkt): bis dahin ist der Fork stillgelegt und archiviert, und der Name ist frei. | `marke/` |

Weitere Module (`modulstack-desktop-modul`, `-store-modul`, `-libreworkspace-modul`) bekommen ihr Repository
mit dem ersten Code. Das alte private Repository wird nach dem Umzug archiviert; der Verlauf lebt im
Core-Repository weiter, die Module bekommen ihren Verlauf mit `git subtree split`.

Bis zum Trennen tragen die Module ihre Versionen im gemeinsamen Repository als Tags mit
Präfix: `scripts-v0.8.1`, `crm-v0.1.1`, `dashboard-v0.1.0`; der Core `v1.0.1`.

## Veröffentlichen

**Entschieden am 20.10.2026.** Was heute in einem Repository liegt, wird in dieser Reihenfolge
öffentlich:

| Schritt | Wer | Was |
|---|---|---|
| 1 | Betreiber | Den Libre-Workspace-Fork `websuite-io/WebSuite` umbenennen in `libreworkspace-fork` und archivieren — Forgejo unterscheidet Gross- und Kleinschreibung nicht, der Name `websuite` wäre sonst belegt |
| 2 | Betreiber | `websuite-io/modulstack` in ein privates Archiv umbenennen — dort bleibt der Verlauf mit allen alten Ständen |
| 3 | Betreiber | Neu, öffentlich und leer anlegen: `websuite-io/websuite`, `websuite-io/modulstack-core`, `websuite-io/websuite-frappe` |
| 4 | Entwicklung | Den bereinigten Stand als ersten Commit nach `websuite` pushen — Core, Module und Produkt zusammen, wie heute; das Frappe-Image nach `modulstack-frappe` |
| 5 | Entwicklung | Verweise umstellen: Remotes, Doku, Image-Adresse, `README.md` |
| 6 | später | Der Core zieht mit seinem Verlauf nach `modulstack` ([Core und WebSuite trennen](../v1-3-2/core-und-websuite.md)), wenn die Module eigene Repositories bekommen; bis dahin steht dort nur ein Verweis auf `websuite` |

## Ein Entwicklungsordner

Entwickelt wird an WebSuite — also liegt alles in **einem** Ordner, der lokal so heisst. Der
Name des Ordners wird nie veröffentlicht; was offen ist und was zur Marke gehört, entscheidet
das Repository, in dem eine Datei liegt. Der Ordner selbst ist **kein** Git-Repository: die
Repositories liegen darin nebeneinander, und VS Code zeigt sie in einem Fenster.

```
WebSuite/                               ein Ordner, ein Editor-Fenster
  modulstack-dev/             websuite-io/modulstack — Core (bis Schritt 3 mit den Modulen), Zweig main
  modulstack-productive/      derselbe, als worktree auf dem Zweig beta — die Beta (prod.sh)
  module/scripts/ crm/ dashboard/   je ein Repository (modulstack-<name>-modul) — mit Schritt 3
  katalog/                    websuite-io/modulstack-katalog: katalog.json für den Store
  apps/workspace/             websuite-io/modulstack-workspace-app (Open Source)
    product.json              { "core": "1.0.1", "modules": { "crm": "0.1.1", … } }
    modulstack.lock           genaue Commits je Tag
    modulstack.local.json     (nicht im Git) „crm → ../../module/crm“ zum Entwickeln
    app/                      erzeugt — Core + modules/<name>; hier läuft npm start
  marke/                      websuite-io/websuite (privat): Marken-Schicht — später
  LibreWorkspace/             websuite-io/WebSuite (Fork von Libre Workspace), bis zur Stilllegung
  github-profil/              github.com/websuite-io/.github — das Schaufenster
```

Woran du gerade arbeitest, steht in `modulstack.local.json` und kommt aus dem lokalen
Ordner; alles andere in seiner festen Version von Forgejo.

## Open Source und Marke

> **Überholt** (20. und 23.10.2026): Die neutrale Ausgabe „Modulstack Workspace“ entfällt;
> WebSuite ist offen unter ihrem Namen. Es gilt die Regel auf [Namen](../../namen.md): **der Core
> heißt modulstack.app, alles, was darauf aufbaut, ist WebSuite.** Der Abschnitt bleibt als Verlauf.

Nach dem eigenen Lizenzmodell — das
**Drei-Namen-Modell**, Vorbild Chromium und Chrome:

| Name | Was | Lizenz |
|---|---|---|
| **Libre Workspace** | Basis von Anindus — wird genutzt, nicht umbenannt | deren (GPL 3.0 laut Pitch; vor dem Release prüfen) |
| **Modulstack Workspace** | unser Open-Source-Teil: neutraler Name im Repository, in den Images aus dem Repository, in der Doku; jeder darf forken, hosten, umbenennen | AGPL 3.0 mit Zusätzen nach Abschnitt 7 (keine Markenrechte, Urhebervermerke bleiben, veränderte Versionen gekennzeichnet) |
| **WebSuite** | die Marke: nur offizielle Builds aus der eigenen Registry, websuite.io, lizenzierte Partner — Logo, Store, Update-Kanal, Partnerprogramm | Markenrecht, Markenrichtlinie, AGB und Partnervertrag |

Der offene Code steht also **nicht unter „WebSuite“**: eine Open-Source-Lizenz kann das
Umbenennen nicht verbieten, das regelt nur die Marke — und die steht deshalb nicht im
offenen Repository.

**Technisch getrennt:**

- `modulstack-workspace-app` baut die **neutrale Ausgabe**: Name „Modulstack Workspace“,
  neutrales Logo, Akzent aus den Tokens, Updates aus den offenen Repositories, kein Account.
- `websuite` legt eine **Marken-Schicht** darüber, ohne Code zu ändern: Name und Logo,
  Markenfarbe `#0077ED`, Store und Update-Kanal am Account, Partner- und Mandantenfunktionen
  als (gegebenenfalls dual lizenzierte) Module. Dafür braucht der Core
  [Marke aus dem Produkt](index.md#marke-aus-dem-produkt).

✅ **Lizenzdateien erledigt** (17. Oktober 2026): `LICENSE` (AGPL v3, unveränderter Text
von gnu.org), `COPYRIGHT.md` (Dustin Ludwig, `AGPL-3.0-or-later`, MIT-Hinweis für die
Komponenten aus shadcn-svelte), `ADDITIONAL-TERMS.md` (Abschnitt 7: Vermerke, Kennzeichnung,
keine Markenrechte), `license` in `package.json`, Hinweis in
Einstellungen → Über. Beim Trennen bekommt jedes Repository dieselben drei Dateien.

**Vor dem Veröffentlichen zu klären:**

- LICENSE von Libre Workspace lesen. Die LW-Erweiterung (`modules/libreworkspace/server/`)
  importiert dessen Bibliotheken — ist sie ein abgeleitetes Werk? AGPL 3.0 und GPL 3.0 lassen
  sich verbinden (GPL 3.0 Abschnitt 13), die Pflichten müssen trotzdem stimmen.
- CLA oder DCO, bevor externe Beiträge angenommen werden — sonst ist Dual Licensing später
  nicht möglich.
- Wortmarke WebSuite anmelden (DPMA, EUIPO), Markenrichtlinie, AGB und Partnervertrag.
- Anwalt mit Open-Source-Schwerpunkt (ifrOSS, OSB Alliance) vor der ersten Rechnung.

## GitHub

GitHub ist ein **Schaufenster**, kein zweiter Ort zum Entwickeln. Code, Issues und Beiträge
bleiben auf Forgejo.

- **Jetzt:** Organisation **`websuite-io`** mit dem Repository `.github`; dessen
  `profile/README.md` ist die Startseite der Organisation und listet Core, Module und App mit
  Version und Link nach Forgejo. Die Datei liegt beim Entwickeln in
  einem eigenen Git-Repository `github-profil/`.
- **Später**, wenn die Repositories öffentlich sind: auf Forgejo je Repository ein
  **Push-Spiegel** nach `github.com/websuite-io/<name>` — schreibgeschützt, Issues aus, im
  README der Hinweis „Entwicklung auf Forgejo“.

**Warum `websuite-io`:** `github.com/modulstack` gehört Modulstack S.r.l. (Italien,
transportable Logistikmodule, modulstack.com), `websuite` ist ebenfalls
vergeben. Die Organisation trägt den Namen des Herstellers (wie `nextcloud`), die
Repositories darin die neutralen Namen. Der Namensgleichstand mit Modulstack S.r.l. ist ein
Punkt für die Markenrecherche.

## Werkzeug

Im Core, `core/tools/modules.mjs`:

| Befehl | Was |
|---|---|
| `npm run module:sync` | Core und Module genau in den Versionen aus `product.json` holen, `modulstack.lock` schreiben, lokale Ordner verlinken |
| `npm run module:outdated` | je Modul: genutzt, neueste passende (`requires_core`), neueste überhaupt |
| `npm run module:update <name> [version]` | Version im Produkt hochsetzen und holen |
| `npm run module:release <name>` | Version in `module.json` prüfen, Tag setzen, pushen |

Bei jedem Tag baut eine Forgejo-Action Prüfungen, Tests und das Paket und hängt es an das
Release (braucht einen Actions-Runner).

## Updates in der App

Einstellungen → Module fragt die Releases-API von Forgejo (Lese-Token
`MODULSTACK_FORGEJO_TOKEN`; die Repositories sind privat) und zeigt „Update verfügbar 0.5.1“.
**Aktualisieren** ist ein neuer Auftrag im [Installer](../../backend/module-verwalten.md):
Paket holen, prüfen, Ordner ersetzen, **Daten behalten**, migrieren, Probestart, Neustart —
mit Rückweg wie beim Installieren.

## Schritte und Aufwand

| # | Schritt | Aufwand | Status |
|---|---|---|---|
| 1 | Stand sichern: Commits, Tags, Push in das alte private Repository | 1–2 Stunden | ✅ |
| 2 | Repositories trennen, mit Verlauf und Tags | ½–1 Tag | ✅ |
| 3 | Produkt-Repository und Werkzeug `module:*` | 2–3 Tage | ✗ verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md) |
| 3a | Eine Doku: Modul-Doku in die Modul-Repositories, Hook sammelt ein, WebSuite-Doku aufteilen | ½–1 Tag | ✗ verworfen am 30.10.2026 – die Doku liegt mit dem Code in einem Repository |
| 3b | Ein Ordner: Struktur aufbauen, `.venv` und `node_modules` neu | ½ Tag | ✅ (Module mit Schritt 3) |
| 4 | Release-Pipeline mit Forgejo Actions | ~1 Tag | ✗ für Module verworfen am 30.10.2026 (`module:release` entfällt); eine Action für das Release der WebSuite bleibt offen |
| 5 | Update-Erkennung und Aktualisieren in der App | 3–4 Tage | ✅ mit [Einzel-Updates](../v1-3-2/einzel-updates.md) — seit 30.10.2026 nur für Community-Module |
| | **Zusammen** | **≈ 1½–2 Wochen** | |

Schritt 1 ✅ **Erledigt** (17. Oktober 2026): drei Commits, Tags `v1.0.1`,
`scripts-v0.8.1`, `crm-v0.1.1`, `dashboard-v0.1.0`, alles im alten privaten Repository.

Schritt 2 ✅ **Erledigt** (17. Oktober 2026):

- `websuite-io/modulstack-scripts-modul`, `-crm-modul`, `-dashboard-modul`: herausgelöst mit
  `git subtree split` (Verlauf ab dem Umzug nach `modules/`), Tags `v0.8.1`, `v0.1.1`,
  `v0.1.0`, je mit `LICENSE`, `COPYRIGHT.md`, `ADDITIONAL-TERMS.md`.
- `websuite-io/modulstack`: der Core mit ganzem Verlauf und allen Tags; ist jetzt `origin`,
  das alte private Repository bleibt als `alt` erreichbar, bis es archiviert wird. Die Module liegen
  **vorerst noch im Core** — sie kommen heraus, wenn `module:sync` steht (Schritt 3); bis
  dahin werden Änderungen an einem Modul im Core gemacht und beim Release erneut
  herausgelöst.
- `websuite-io/modulstack-workspace-app`: `product.json` mit den Versionen (Core 1.0.1,
  Dashboard 0.1.0, Skript 0.8.1, CRM 0.1.1), README, Lizenz, Tag `v0.1.0`.

Schritt 3b ✅ **Erledigt** (17. Oktober 2026): ein Ordner `WebSuite/` mit
`modulstack/`, `apps/workspace/`, `libre-workspace-fork/` und `github-profil/`. Die Ordner `module/<name>/` entstehen mit Schritt 3, wenn die Module den Core
verlassen.

**Umbenannt** (11. November 2026): `modulstack-dev/` → `websuite-dev/`, `modulstack-productive/` → `websuite-produktiv/`,
`modulstack-frappe/` → `websuite-frappe/`; daneben `modulstack/`, ein Klon der veröffentlichten Kopie des Core
(`websuite-io/modulstack`), nur zum Ansehen.

**Umbenannt** (18. Oktober 2026): `modulstack/` → `modulstack-dev/`, daneben die Beta
`modulstack-productive/` (Beta auf dem Mac);
`libre-workspace-fork/` → `LibreWorkspace/`.

Schritt 4 🚧 — **Werkzeug** ✅ **Erledigt** (17. Oktober 2026): `npm run module:release`
([Module veröffentlichen](../../backend/module-verwalten.md#module-veröffentlichen)) setzt die
Tags, löst das Modul heraus, pusht nur vorwärts, packt, legt mit Token das Release an und trägt
die Version in `katalog.json` ein. Bisher lief das von Hand.

**Katalog** ✅ **Erledigt** (17. Oktober 2026): `websuite-io/modulstack-katalog` (beim Entwickeln
`katalog/`) mit allen sechs Modulen; je ein Release mit Paket in den Modul-Repositories (CRM
0.1.2, Skript 0.8.2, Dashboard 0.1.2, Desktop 0.1.1, Store 0.1.1, libreworkspace 0.1.1). Der
Store liest ihn über
`https://forgejo.bit-tag.com/websuite-io/modulstack-katalog/raw/branch/main/katalog.json` mit
Lese-Token und prüft jedes Paket gegen die SHA-256. Pakete sind seitdem reproduzierbar
(`npm run pack` ohne Ordnereinträge).

Offen:

- ein Actions-Runner für Forgejo; dann ruft eine Action bei jedem Tag Prüfungen, Tests und
  dasselbe Werkzeug auf. Bis dahin läuft es lokal.

Zum Vergleich: [WebSuite ganz zusammenführen](websuite.md) braucht darauf aufbauend etwa
sechs bis neun Wochen.
