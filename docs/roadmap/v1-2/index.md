# Version 1.2 — Module ordnen, abschalten, trennen

**Status:** ○ geplant. Setzt [1.0](../v1-0/index.md) (Pakete, Ein- und Ausschalten) und
[1.1](../v1-1/index.md) (Server) voraus.

modulstack.app soll weiter zerfallen: nicht nur Fachanwendungen sind Module, sondern auch Teile
der Hülle – die Kopfzeile, das Dashboard, später der Desktop. Dafür muss der Core zwei Arten
von Modulen kennen, Module und Erweiterungen abschaltbar machen und die Teile in eigene
Repositories trennen können. Die Module selbst stehen unter [Module](../../module/index.md),
jedes mit eigener Roadmap.

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Zwei Arten von Modulen](#zwei-arten-von-modulen) | — | alle | ✅ in 1.0.1 |
| [Steckplätze in der Hülle](#steckplätze-in-der-hülle) | `home` ✅ in 1.0.1; `header` ein bis drei Tage | Kopfzeile, Desktop | ○ (`home` ✅) |
| [Module und Erweiterungen abschalten](#module-und-erweiterungen-abschalten) | Module ✅ in 1.0; Erweiterungen ✅ in 1.3 | alle | ✅ vorgezogen |
| [Eigene Repositories](#eigene-repositories) | — | alle | vorgezogen in [1.3](../v1-3/repositories.md) |
| [Rollen für Kunden-Zugänge](#rollen-für-kunden-zugänge) | ein bis drei Tage | Kunden-Portal | ○ |

## Zwei Arten von Modulen

**Heute** ist jedes Modul eine App: es erscheint im App-Menü, auf der Übersicht und – wenn es
einen hat – mit einem Reiter in den Einstellungen (`modules.register()` in `frontend/module.ts`).

✅ **Erledigt in [1.0.1](../v1-0-1/index.md#zwei-arten-von-modulen)** — so, wie hier geplant.

**Zwei Arten**, im Manifest (`module.json`) als `kind`:

| Art | Zeigt sich | Beispiele |
|---|---|---|
| **App** (`kind: "app"`) | im App-Menü, auf dem Dashboard, mit eigenem Bereich in den Einstellungen | [Skript](../../module/skript/index.md), [CRM](../../module/crm/index.md), [Ticket](../../module/tickets/index.md), [Projekt](../../module/projekte/index.md), [Kunden-Portal](../../module/kunden-portal/index.md), [Store](../../module/store/index.md) |
| **System** (`kind: "system"`) | nicht als App, sondern als Teil der Hülle | [Kopfzeile](../../module/kopfzeile/index.md), [Dashboard](../../module/dashboard/index.md), [Desktop](../../module/desktop/index.md) |

Die Registry (`core/frontend/shell/registry.ts`) führt beide; App-Menü und Dashboard lesen nur
die Apps. Ein System-Modul darf Einstellungen anmelden, erscheint aber nicht im App-Menü.

**Fertig, wenn** ein Modul mit `kind: "system"` geladen wird, ohne als App zu erscheinen, und
`manifest.py` die Art prüft.

## Steckplätze in der Hülle

Damit Kopfzeile und Dashboard Module werden können, braucht die Hülle (`core/frontend/shell/`)
**Steckplätze** statt fester Teile: `header` (die ganze Kopfzeile), `home` (die Startseite),
später `desktop`. Ein System-Modul meldet eine Komponente für einen Steckplatz an; ist keiner
belegt, zeichnet der Core einen schlichten Ersatz – eine App ohne Kopfzeilen-Modul muss
trotzdem bedienbar bleiben (Abmelden, App wechseln).

Heute liegen beide im Core: die Kopfzeile in `Shell.svelte` (samt
[App-Menü aus 0.8](../v0-8/index.md#app-menü-statt-seitenleiste)), die Übersicht in
`DashboardPage.svelte`. Sie wandern in die Module
[Kopfzeile](../../module/kopfzeile/index.md) und [Dashboard](../../module/dashboard/index.md).

**Fertig, wenn** Kopfzeile und Übersicht aus Modulen kommen und die App ohne sie noch startet.

**Stand:** `home` ✅ in [1.0.1](../v1-0-1/index.md#steckplatz-home) — die Übersicht kommt aus
dem [Dashboard-Modul](../../module/dashboard/index.md), ohne es zeigt der Core die Apps als
Karten. Seit [1.0.2](../v1-0-2/index.md#steckplätze-header-start-header-end-overlay) gibt es
`header-start`, `header-end` und `overlay` als Teile der Kopfzeile bzw. als Fensterebene. Offen
ist `header` als ganze Kopfzeile.

## Module und Erweiterungen abschalten

**Module: ✅ vorgezogen in [1.0](../v1-0/index.md#module-ein--und-ausschalten).** Einstellungen
→ Module zeigt jedes Modul mit Schalter, Version und Abhängigkeiten; Schalten wirkt sofort und
ohne Neustart, die Daten bleiben. Die offenen Fragen sind dort beantwortet: für die ganze
Instanz, nur Administratoren, ohne Neustart.

**Erweiterungen: ✅ vorgezogen in [1.3](../v1-3/index.md#erweiterungen-im-modul).** Geladen seit
[Store: Erweiterungen](../v1-3/index.md#store-erweiterungen-katalog), geschaltet in den
Einstellungen ihres Moduls, Zustand in `DATA_DIR/modules.json`, Tür in `module_gate.py`.

## Eigene Repositories

Heute liegt alles in einem Repository (`dustin/Modulstack`). Geplant ist die Trennung auf
Forgejo unter `websuite-io/`:

| Repository | Inhalt |
|---|---|
| `websuite-io/modulstack` (Core) | `core/` – die Plattform |
| `websuite-io/modulstack-crm-modul` | `modules/crm/` |
| `websuite-io/modulstack-scripts-modul` | `modules/scripts/` |
| `websuite-io/modulstack-dashboard-modul` | `modules/dashboard/` |
| `websuite-io/modulstack-workspace-app` | die offene Ausgabe: `product.json`, das Core und Module zusammensteckt |

Weitere Module bekommen ihr Repository, sobald sie Code haben. Voraussetzung ist das
Paketformat aus [1.0](../v1-0/index.md): ein Modul wird dann als versioniertes Paket
eingebunden statt als Ordner. Bis dahin bleibt es beim einen Repository – die Schichtprüfung
(`check-layers.mjs`, `test_layers.py`) sorgt schon heute dafür, dass sich die Ordner sauber
herauslösen lassen.

**Vorgezogen in [1.3](../v1-3/repositories.md)** und dort beantwortet: das Produkt nennt je
Modul eine Version, ein Werkzeug holt die Tags von Forgejo und prüft `requires_core`; die
App zeigt neuere Versionen an. Die Namen der Repositories stehen dort (`modulstack-<name>`).

## Rollen für Kunden-Zugänge

**Heute** gibt es nur eine Art Konto, und gemeinsame Tabellen (`scope="shared"`, das CRM)
zeigen jedem angemeldeten Konto alles. Das [Kunden-Portal](../../module/kunden-portal/index.md)
braucht Konten, die nur die Zeilen **ihrer** Organisation sehen.

**Umsetzung:** eine Rolle am Konto (Mitarbeiter, Kunde) und für Kunden die Bindung an eine
Organisation; `base_queryset` in `core/backend/database/db_api.py` filtert gemeinsame Tabellen
für Kunden auf diese Organisation, und Module sagen in `tables.py`, über welche Spalte. Der
Schlüssel- und MCP-Zugang aus [0.8](../v0-8/index.md#schnittstellen-api-schlüssel-und-mcp)
erbt die Rolle des Kontos.

**Fertig, wenn** ein Kunden-Konto über `/api/db`, MCP und jede Seite nur Zeilen seiner
Organisation erreicht – geprüft je Tabelle, wie heute das Eigentum.

**Vorgezogen in [1.3, Portal-Konten](../v1-3/index.md#portal-konten)** — auf einem anderen Weg:
Portal-Konten erreichen nur, was ein Modul fürs Portal freigibt, statt gefilterter Tabellen.
