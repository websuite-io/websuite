# Version 1.3.12 — Design-Pakete

**Status:** 🚧 in Arbeit, Stufe 1 gebaut. Das Design wird eine Erweiterung des Core: das Produkt wählt es, ein neues Design
ersetzt nur, was anders aussehen soll, und der Core-Hauptteil bleibt unverändert.

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Design-Pakete](design-pakete.md) Stufe 1 – `#design/…`, `core/designs/standard/`, Kette mit Rückfall, Vertragstest, Lizenzteile im Core | 1–2 Tage | jede eigene App auf modulstack.app | ✅ (11.11.2026) |
| [Design-Pakete](design-pakete.md#stufe-2-und-3) Stufe 2 – Kopfzeile und Seitenleiste als Gestaltung, Lizenzrahmen fest im Core | 3–5 Tage | eigene Apps | ○ |
| [Design-Pakete](design-pakete.md#stufe-2-und-3) Stufe 3 – Bausteine statt fester Klassen in den Modulen | 3–4 Tage | alle Module | ○ |
| [Kopie des Core öffentlich](#kopie-des-core-öffentlich) – für sich allein lauffähig geprüft, Hashes auch für die Entwickler-Pakete, eigene `SECURITY.md`, README und Mitmachen auch auf Englisch | ½ Tag | `websuite-io/modulstack` | ✅ (12.11.2026) |

## Kopie des Core öffentlich

✅ **Erledigt:** 12.11.2026. Damit `websuite-io/modulstack` öffentlich werden kann, ist die Kopie des Core
(`coreEntries` in [`release.mjs`](../../../core/tools/release.mjs)) aus dem Stand von `main` gebaut und wie von
einem Fremden geprüft worden: `npm ci`, `npm run check` (mit Rust), Vitest, pytest und die Doku mit
`--strict` laufen ohne Module durch, gitleaks findet nichts, die `PRIVATE_MARKERS` kommen nicht vor.

- **Behoben:** Der Einzeiler zum Einrichten (`pip install -r requirements.txt -r requirements-dev.txt` in README,
  `dev.sh` und [Entwicklung](../../backend/entwicklung.md)) brach seit den Hashes vom 8.11.2026 ab – pip verlangt sie
  dann für alle Pakete. `requirements-dev.txt` hat jetzt auch Hashes (`npm run pip:lock`), mit denselben Fassungen.
- **Neu:** Die Kopie bekommt eine eigene `SECURITY.md` (`core/legal/SECURITY.md`): Geltungsbereich Core, Starter und
  `core/deploy/`, nicht die Module der WebSuite.
- **Neu:** README und Mitmachen des Core haben einen Abschnitt auf Englisch.
