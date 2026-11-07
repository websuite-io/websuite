# Architektur auf einen Blick

**Stand:** 11. Oktober 2026, nach dem Umbau zur Ordnerstruktur des White Papers. Hier steht, **wie die App heute
gebaut ist** — nicht, wie sie gemeint ist; das steht im [Konzept](konzept/index.md).
Die Einzelheiten stehen im [Frontend](frontend/index.md) und im
[Backend](backend/index.md), was fehlt in der [Roadmap](roadmap/index.md).

modulstack.app ist eine **Plattform mit genau einem Modul.** Das Modul heisst „Skript
üben" und kann das Fachliche: Verkaufsskripte auswendig lernen, Abschnitt für
Abschnitt, nach Terminen. Die Plattform darunter — Anmeldung, Navigation,
Datenschicht, Einstellungen, Sicherung, Design — weiss davon nichts. **Diese
Trennung ist der Entwurf; alles andere folgt daraus.**

## Auf einen Blick

| | |
|---|---|
| **Vorne** | SvelteKit 2 / Svelte 5 als Einzelseitenanwendung (`ssr = false`, `adapter-static`), Tailwind 4, shadcn-svelte |
| **Hinten** | Django 6.1 + django-ninja, Anmeldung über Session und CSRF |
| **Datenbank** | Eine, heute SQLite — die Module teilen sie sich, getrennt über Djangos App-Label |
| **Leitung** | `/api`, same-origin; die Tabellen über einen Ausschnitt des PostgREST-Dialekts |
| **Dateien** | `core/data/media/`, nie öffentlich: erst Besitzprüfung, dann `X-Accel-Redirect` |
| **Module** | Core plus „Skript üben", eingeschaltet über `products/websuite/product.json`. Plugins von Dritten sind vorbereitet, aber nicht gebaut |
| **Geprüft mit** | `npm run check` (mit Schichtprüfung) · `npm test` (23 Dateien) · `pytest` (11 Dateien) |

## Die zwei Hälften

![Überblick: Browser und Server](diagrams/1-ueberblick.drawio.svg)

| Hälfte | Seite |
|---|---|
| Vorne: eine Einzelseitenanwendung, die Leitung, die Modulanmeldung | [Frontend](frontend/index.md) |
| Hinten: eine API-Instanz, gefüllt aus einer Registry | [Backend](backend/index.md) |

## Wo was liegt

Der ganze Baum und die Regeln dazu stehen unter [Ordnerstruktur](ordnerstruktur.md).

| Ort | Was |
|---|---|
| [`core/backend/`](../core/backend/) | Der Core hinten: `config`, `database` (`Owned`, `/api/db`), `accounts` (Anmeldung, Passwort), `registry` (Registry, Aktivierung), `installer` (Paketprüfung), `platform` (Einstellungen, Sicherung, Konto). |
| [`core/frontend/`](../core/frontend/) | Der Core vorne: `design` (shadcn, Tokens, `app.css`), `shell` (Rahmen, App-Menü, Modul-Registry), `auth`, `api` (Datenschicht), `platform` (Einstellungsseite, Sicherung, Geräte). |
| [`modules/scripts/`](../modules/scripts/) | „Skript üben": `module.json`, `backend/` (Modelle, Tabellen, Medien, Sicherungsbeitrag), `frontend/` (Seiten, Komponenten, Lernlogik in `lib/`, Einstellungsseite). |
| [`products/websuite/`](../products/websuite/) | Welche Module laufen. |
| [`src/`](../src/) | Die SvelteKit-Hülle: `app.html`, dünne Routen, `modules.ts`. |
| `core/data/` | Datenbank und Dateien des Betriebs, nicht im Git. |

## Rechnen gegen Halten

Ein Muster, das sich durch das ganze Frontend zieht und einen handfesten Grund hat:
ein Modul mit `$state` lässt sich unter `environment: 'node'` nicht übersetzen — was
dort stünde, wäre ungeprüft. Also wird getrennt.

| rechnet (prüfbar, ohne DOM und Zustand) | hält (Runes, Nebenwirkungen) |
|---|---|
| [`core/frontend/design/designTokens.ts`](../core/frontend/design/designTokens.ts) | [`core/frontend/design/designTheme.svelte.ts`](../core/frontend/design/designTheme.svelte.ts) |
| [`core/frontend/platform/settingsDraft.ts`](../core/frontend/platform/settingsDraft.ts) | [`core/frontend/platform/settingsDraft.svelte.ts`](../core/frontend/platform/settingsDraft.svelte.ts) |
| [`core/frontend/shell/registry.ts`](../core/frontend/shell/registry.ts) | [`core/frontend/shell/registry.svelte.ts`](../core/frontend/shell/registry.svelte.ts) |

Hinten dasselbe: [`core/backend/installer/manifest.py`](../core/backend/installer/manifest.py) kommt ohne Django
aus und ist deshalb ohne Datenbank prüfbar.

## Was (noch) nicht da ist

Damit die Skizzen nicht mehr behaupten, als stimmt:

- **Kein Plugin-Lader.** Es gibt keine Route `/m/[plugin]`, kein `@modulstack/sdk`,
  keine Import-Map, keine Installationsoberfläche und keinen Ordner `plugins/`.
  Geprüft wird ein Paket schon, installiert noch nicht.
- **Kein Betrieb.** Kein Server, kein Caddy, kein HTTPS, kein PostgreSQL. Das ist der
  Riegel vor einigem anderen: ohne HTTPS gibt kein Browser Kamera oder Mikrofon frei.
- **Video hat keine eigene Route.** Der Recorder kann es, das Modell kennt
  `kind = video`, Upload und Auslieferung stehen — heute ist Video die dritte Stufe
  eines Reglers auf der Seite „Audio-Üben".
- **Kein zweiter Betriebsmodus.** `core/frontend/api/testing/` spricht denselben Dialekt
  über IndexedDB, ist aber ausschliesslich für Tests da. Die App läuft nur gegen den
  Server.

Wann was davon kommt, steht in der [Roadmap](roadmap/index.md).
