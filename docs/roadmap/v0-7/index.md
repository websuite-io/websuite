# Version 0.7 — die Ordnerstruktur

**Status:** ✅ fertig.

Der Code liegt so, wie das White Paper ihn zeichnet, und was am Tag des Servers scharf würde,
ist bis auf zwei Posten behoben. Geplant war hier auch der Server selbst — Domain, HTTPS,
PostgreSQL. Er ist bewusst zurückgestellt und steht jetzt als eigene Version unter
[1.1](../v1-1/index.md).

Was das Skript-Modul in derselben Zeit bekam — die Fassung am Übungsversuch und den
Durchgangszähler —, steht in seiner Roadmap unter [Skript 0.7](../../module/skript/roadmap/v0-7/index.md).

| Punkt | Aufwand | Status |
|---|---|---|
| [Ordnerstruktur nach dem White Paper](#ordnerstruktur-nach-dem-white-paper) | — | ✅ |
| [Erweiterungen in den Modulordner](#erweiterungen-in-den-modulordner) | — | ✅ |
| [Konto und Sicherung in den Core](#konto-und-sicherung-in-den-core) | — | ✅ |
| [Sicherheit vor dem Tag X](#sicherheit-vor-dem-tag-x) | Stunden bis Tage, je Posten | ✅ 7 von 9, Rest in [1.1](../v1-1/index.md) |
| [Betrieb: Server, Caddy, PostgreSQL](#betrieb-server-caddy-postgresql) | — | → [1.1](../v1-1/index.md) |

Das entspricht im Wesentlichen Etappe 1 der
[CRM-Funktionsliste](../../module/crm/roadmap/funktionsliste.md#vorgeschlagene-reihenfolge) (Punkte 8, 25, 5, 7, 24).

## Ordnerstruktur nach dem White Paper

✅ **Erledigt:** Der Code liegt in `core/`, `modules/scripts/` und `products/`,
so wie das [White Paper](../../index.md#ordnerstruktur) es zeichnet; der Baum und die Regeln
stehen unter [Ordnerstruktur](../../ordnerstruktur.md). Im Einzelnen:

- Backend nach `core/backend/{config,database,accounts,registry,installer,platform}` und
  `modules/scripts/backend/`, Frontend nach `core/frontend/{design,shell,auth,api,platform}`
  und `modules/scripts/frontend/`. Die Django-Labels blieben `core` und `scripts` — keine
  Datenmigration.
- Welche Module laufen, sagt `products/websuite/product.json`; jedes Modul beschreibt
  sich in `module.json`. Backend und Frontend lesen beides, das Backend prüft `requires_core`
  und `depends_on` vor dem Start.
- Konto, Passwort und Sicherung zogen aus dem Modul in den Core
  (siehe [unten](#konto-und-sicherung-in-den-core)).
- Der Core kennt das Modul nicht mehr: die Einstellungsseite baut ihre Modul-Reiter aus
  Anmeldungen, die Sicherung ihre Tabellennamen, das Test-Doppel seine Tabellen.
- Die Schichtregeln prüfen `core/tools/check-layers.mjs` (in `npm run check`) und
  `core/backend/registry/test_layers.py`, ohne Ausnahmeliste.
- Datenbank und Medien liegen in `core/data/`, die Python-Umgebung in `.venv` an der Wurzel.
- Danach zusammengelegt: im Hauptordner nur noch Core, Module, Produkte, Doku
  und die SvelteKit-Hülle; `tools/` unter `core/`; im Frontend-Core 8 statt 23 Ordner.
- Die Erweiterungen zogen danach in den Modulordner, siehe
  [unten](#erweiterungen-in-den-modulordner).

## Erweiterungen in den Modulordner

✅ **Erledigt:** Erweiterungen liegen nicht mehr in `extensions/<modul>/<erweiterung>/` auf
oberster Ebene, sondern im Modul: `modules/<modul>/extensions/<erweiterung>/`. Ein Modul hat
damit alles in einem Ordner; ein Update ersetzt alles darin **ausser** `extensions/`.

- Verschoben wurde kein Code — es gab noch keine Erweiterung. Der Ordner `extensions/` ist
  weg, `modules/scripts/extensions/` steht mit einer README.
- Die Schichtprüfungen (`core/tools/check-layers.mjs`, `test_layers.py`) erkennen eine
  Erweiterung an `modules/<m>/extensions/<e>/`; der Modulcode darf nicht daraus importieren,
  die Erweiterung nur aus dem Core, sich selbst und `public/`. Neue Regelfälle im Test.
- `extensions` ist aus `vite.config.ts`, `vitest.config.ts`, `tsconfig.json` und `pytest.ini`
  gestrichen.
- White Paper (Text und Skizzen 2, 3, 7, 8), [Ordnerstruktur](../../ordnerstruktur.md#erweiterungen)
  und die Projektregeln nachgezogen.

## Konto und Sicherung in den Core

✅ **Erledigt** mit der [Ordnerstruktur](#ordnerstruktur-nach-dem-white-paper) — vorher als Punkt in 0.9 geplant:
der Passwortwechsel steht in `core/backend/accounts/`, Export und Import in
`core/backend/platform/account.py`, ebenso `manage.py import_backup`. Die Grössenschätzung
fragt jedes Modul über `file_stats` in seinem Sicherungsbeitrag. Vorher:

**Damals.** Konto, Passwort und Sicherung hingen im Modul `scripts` (`apps.py` meldete
`/auth`, `/account`, `/media` an).

**Umsetzung.** `/auth` und `/account` in die Plattform ziehen. `/media` bleibt beim Modul:
es liefert dessen Aufnahmen und Word-Vorlagen aus und kennt deren Modelle.

**Dateien.** `modules/scripts/backend/apps.py`, `core/backend/platform/account.py`, `core/backend/`.

**Fertig, wenn** eine Installation mit CRM ohne Skripte eine Sicherung und einen
Passwortwechsel hat.

## Sicherheit vor dem Tag X

✅ **Erledigt:** die Posten 1 (bis auf die Netzstimme), 2, 3, 5, 6, 7 und 8. Posten 4, 9 und
die Netzstimme aus Posten 1 gehen mit dem Server nach [1.1](../v1-1/index.md).

Eigene Seite: [Sicherheit](sicherheit.md) — neun Posten, sortiert nach Wirkung heute.

Zwei davon sind **Voraussetzung dafür, dass der Server kommen darf**: der Sicherungsimport,
der nicht nach dem Eigentümer fragte ([Posten 2](sicherheit.md#2--der-sicherungsimport-fragt-nicht-wem-die-zeile-gehört), ✅ erledigt),
und der fehlende Betriebsstand ([Posten 4](sicherheit.md#4--es-gibt-keinen-betriebsstand)).
Einer passierte bei jeder Benutzung: die Spracherkennung sagte nicht, wohin sie spricht
([Posten 1](sicherheit.md#1--die-spracherkennung-sagt-nicht-wohin-sie-spricht), ✅ erledigt bis
auf die Netzstimme).

**Stand:** Erledigt sind die Posten 1, 2, 3, 5, 6, 7 und 8. Offen sind Posten 4, der
Betriebsstand — er gehört zum Betrieb und damit nach [1.1](../v1-1/index.md) —, und Posten 9, das freie Gestaltungs-CSS,
das laut Plan eine Entscheidung ist und nicht heute fällt. Die Posten 1 und 3 lagen im Code
des Skript-Moduls; sie stehen deshalb auch unter [Skript 0.7](../../module/skript/roadmap/v0-7/index.md).

Die Übersicht auf Konzepthöhe steht unter [Sicherheit](../../konzept/sicherheit.md).

## Betrieb: Server, Caddy, PostgreSQL

Verschoben nach [1.1](../v1-1/index.md). Der Plan dazu steht unverändert unter
[Inbetriebnahme](../v1-1/betrieb.md).
