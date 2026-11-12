# Roadmap

**Aktuelle Version:** v1.3.2.1 (Release) · letztes Release: v1.3.2.1 (12.11.2026, Sicherheitsupdate zu 1.3.2, erste Version mit vierter Stelle) · 1.1 und 1.2 sind geplant, 1.3 kam vorher dran

Die Versionsnummer steht an einer Stelle, in `core/core.json`; `package.json` und die API
tragen dieselbe. Sie wird beim Abschluss einer Version hier als „Aktuelle Version" eingetragen.

Was in welcher Version **des Core** kommt, in der Reihenfolge, in der es dran ist. Jede
Version hat eine eigene Seite mit einer Punkte-Tabelle; grosse Vorhaben stehen als Unterseite
ihrer Version, dort belegt mit Dateien und Zeilennummern.

Hier steht nur, was in `core/` gebaut wird. Jedes Modul hat seine eigene Roadmap mit eigenen
Versionen — [Skript](../module/skript/roadmap/index.md), [CRM](../module/crm/roadmap/index.md),
die übrigen unter [Module](../module/index.md). Braucht ein Modul etwas vom Core, steht es hier
als Punkt, mit einem Verweis auf das Modul.

| Version | Ziel | Status |
|---|---|---|
| [1.3.13](v1-3-13/index.md) | Wartungslinien: Sicherheitsupdates 12 Monate je Version mit vierter Stelle (1.3.2.1), Linie halten, Lizenzserver als erstes eigenes Projekt auf dem Core — [Plan](v1-3-13/wartung.md) | ○ geplant |
| [1.3.12](v1-3-12/index.md) | Design-Pakete: das Design als Erweiterung des Core, vom Produkt gewählt, austauschbar ohne den Core zu ändern — [Plan](v1-3-12/design-pakete.md) | 🚧 in Arbeit |
| [1.3.11](v1-3-11/index.md) | Blockeditor und Medien (für Learn), dazu die großen Vorhaben aus 1.3 – am 8.11.2026 aus 1.3.2 verschoben | ○ geplant |
| [1.3.10](v1-3-10/index.md) | Rust im Core: sichere und schnelle Teile (Import, Paketprüfung, Update-Dienst), Rust für Module über WebAssembly — [Plan](v1-3-10/rust.md) | 🚧 Gerüst gebaut |
| [1.3.9](v1-3-9/index.md) | Ein Repository: alle Module im Repository der WebSuite, Updates nur mit ihr; Community-Quellen im Store (Katalog, Git, ZIP) — [Store 0.2](../module/store/roadmap/v0-2/index.md) | ✅ fertig (30.10.2026) |
| [1.3.8](v1-3-8/index.md) | Was die Module für 1.0 brauchen ([Weg zu 1.0](../module/weg-zu-1-0.md)): Reife-Prüfung, Sprachen und Barrierefreiheit prüfen, große Daten, Import aus CSV/Excel, Verlauf und Papierkorb, Suche über alle Module, Teilen mit Gruppen, zweiter Faktor im Portal, Dienstkonten, Fristen, Hilfe je Modul | ○ geplant |
| [1.3.7](v1-3-7/index.md) | Demo-Daten: jedes Modul legt seine Demo an, nur auf einer ausdrücklichen Demo-Instanz, nichts geht nach außen | ✅ fertig |
| [1.3.6](v1-3-6/index.md) | MCP-Verbindungen: mehrere fremde MCP-Server, Rechte je Werkzeug, die WebSuite als ein Zugang zu allen | ✅ fertig (27.10.2026) |
| [1.3.5](v1-3-5/index.md) | Mehrere Unternehmen: Umschalter in der Kopfzeile, alles je Unternehmen getrennt, Kundenkartei gemeinsam oder getrennt, Portal je Unternehmen, ERPNext je Company | ✅ fertig (28.10.2026) |
| [1.3.4](v1-3-4/index.md) | Anpassen, ohne den Code zu ändern: ohne Code (Zusatzfelder, eigene Tabellen, Regeln), kleine Skripte im Sandkasten, eigene App — update-sicher, als YAML übertragbar | 🚧 Zusatzfelder ✅ |
| [1.3.3](v1-3-3/index.md) | Backend und Frontend getrennt nutzbar: eine App nur mit SvelteKit, das Backend ohne unsere Oberfläche | ○ geplant |
| [1.3.2.1](v1-3-2-1/index.md) | Sicherheitsupdate zu 1.3.2: Sicherheitsupdates im Image, vierte Stelle für Sicherheitsupdates ([Wartungslinien](v1-3-13/wartung.md) Stufe 1) | ✅ Release (12.11.2026) |
| [1.3.2](v1-3-2/index.md) | Editionen und vier Stränge, Testserver, Onboarding, signierte Releases, Core allein (modulstack) und Doku als Webseite | ✅ Release (11.11.2026) |
| [1.3.1](v1-3-1/index.md) | Namen (modulstack.app und WebSuite), Einstellungen → Über in drei Blöcken, „Core“ statt „Kern“ | ✅ Release (7.11.2026) |
| [1.3](v1-3/index.md) | WebSuite auf modulstack.app: OIDC, Fensterarten, Gruppen, Betrieb neben Libre Workspace — [Plan](v1-3/websuite.md) | ✅ fertig (22.10.2026) |
| [1.2](v1-2/index.md) | Module ordnen, abschalten, trennen: App- und System-Module, Steckplätze, eigene Repositories | ○ geplant |
| [1.1](v1-1/index.md) | Der Server: Domain, HTTPS, PostgreSQL | ○ geplant |
| [1.0.2](v1-0-2/index.md) | Was der Desktop braucht: Fensterarten, Fenster-Zustand, Steckplätze in der Kopfzeile | ✅ fertig |
| [1.0.1](v1-0-1/index.md) | Was das Dashboard braucht: Modul-Arten, Steckplatz `home`, Widgets | ✅ fertig |
| [1.0](v1-0/index.md) | Module installieren, deinstallieren, ein- und ausschalten; Meldungen im Core | ✅ fertig |
| [0.8](v0-8/index.md) | Was die nächsten Module vom Core brauchen: Handy-Rahmen, PWA, Filter und Blättern, UI-Bausteine, HTTP-Client, App-Menü, Seitenliste, API und MCP | ✅ fertig |
| [0.7](v0-7/index.md) | Die Ordnerstruktur nach dem White Paper; das, was am Tag des Servers scharf würde | ✅ fertig |
| [0.6](v0-6/index.md) | Die Plattform-Naht ziehen, Einstellungen neu bauen, Ballast entfernen | ✅ fertig |

✅ fertig · 🚧 in Arbeit · ○ geplant

## Warum diese Reihenfolge

**Der Server kommt zuletzt — bewusst.** Er stand in 0.7 und ist nach 1.1 gerückt. Bis
dahin läuft alles lokal; über `localhost` gibt der Browser Kamera und Mikrofon frei, gebaut
und geprüft wird also am Mac. **Am echten Handy prüfen** lassen sich Handy-Rahmen, Video und
die Lead-Liste mit Anruf-Knopf erst mit dem Server — ohne HTTPS gibt dort kein Browser Kamera
oder Mikrofon frei.

**0.8 kommt vor den Modulen, die es brauchen.** Skript 0.9 und CRM 0.1 setzen den
Handy-Rahmen und die Bausteine aus 0.8 voraus; ohne sie baute jedes Modul seinen eigenen.

**Installieren kam vor dem Server.** 1.0 baut ein Paket mit dem Core zusammen und startet
neu, statt einen Lader zur Laufzeit zu bauen ([Mittelweg](v1-0/plugins.md#teil-b--der-durchstich)).
Das ging lokal; für den Server heisst es, dass Node dort laufen und
`MODULSTACK_RESTART_CMD` gesetzt sein muss ([Module verwalten](../backend/module-verwalten.md)).

## Entscheidungen, die noch fallen müssen

Die Fragen der Module stehen in deren Roadmaps:
[Skript](../module/skript/roadmap/index.md#entscheidungen-die-noch-fallen-müssen) ·
[CRM](../module/crm/roadmap/index.md#entscheidungen-die-noch-fallen-müssen).

**Aus dem Betriebsplan, vor dem ersten Bauen (1.1):**

- **Gibt es ein `psycopg[binary]`-Rad für Python 3.14?** Prüfbefehl steht im Plan. Rückfall:
  `python:3.13-slim`, nichts im Code braucht 3.14.
- **Caddys `handle_response`-Syntax** ist nicht gegen ein laufendes Caddy geprüft. Rückfall:
  `MODULSTACK_USE_X_ACCEL=0` — dann streamt Django, aber **Abspielen auf dem iPhone und Spulen
  funktionieren nicht**, weil Django keine Byte-Ranges kann.
- **Die ACME-Mail** für Let's Encrypt steht als Platzhalter. Sie geht an einen Dritten, also
  trägt sie der Betreiber selbst ein.

Weitere offene Fragen stehen im Plan selbst: [Plugins](v1-0/plugins.md#offene-fragen).
