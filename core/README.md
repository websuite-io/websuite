# modulstack.app

Der Core für modulare Business-Apps: SvelteKit vorne, Django hinten, jede Funktion ein Modul.
Er bringt mit, was jede App braucht und was sie schützt — Anmeldung, Konten, Gruppen und Rechte,
frische Anmeldung, Einstellungen, Sprachen, Design, Sicherung, Verbindungen, API und MCP,
Zeitpläne, Updates und den Installer für Module.

Dieses Repository ist die **veröffentlichte Kopie des Core** — wie die WebSuite in zwei Editionen:
`websuite-io/modulstack` (Community, öffentlich) und ein privates Repository für Business (jede Version
14 Tage früher). Darin bei jeder Version der Stand von `core/` und allem, was er zum Laufen braucht, mit dem Produkt
`products/starter/` (eine App ohne Module). Entwickelt wird der Core zusammen mit der WebSuite;
Änderungen kommen mit der nächsten Version hierher. Die WebSuite selbst — derselbe Core mit ihren
Modulen — liegt in [`websuite-io/websuite`](https://forgejo.bit-tag.com/websuite-io/websuite).

Sicherheitslücken bitte nicht als Issue, sondern wie in [`SECURITY.md`](SECURITY.md) beschrieben melden.

## Eine eigene App

```bash
npm install
python3 -m venv .venv && .venv/bin/pip install -r core/backend/requirements.txt -r core/backend/requirements-dev.txt
./dev.sh         # Django auf 8000, Vite auf 5173 - mit dem Produkt products/starter/
```

Name, Farben und Module der App stehen in `products/starter/product.json` (oder in einem eigenen
Ordner unter `products/`). Ein neues Modul legt `npm run neu` an, nach `modules/<name>/`.

```bash
npm run check    # Typen, Svelte, Schichtregeln, Sicherheit, Sprachen
npm test         # Vitest
.venv/bin/pytest # Backend, mit dem Sicherheitsvertrag
npm run docs     # Doku-Vorschau auf 127.0.0.1:8001
```

Aufbau und Regeln: [`docs/index.md`](docs/index.md) (White Paper),
[`docs/ordnerstruktur.md`](docs/ordnerstruktur.md), alle Befehle in [`docs/befehle.md`](docs/befehle.md).

## Lizenz

modulstack.app — Copyright (C) 2026 Dustin Ludwig — steht unter der **GNU Affero General Public
License, Version 3 oder später** (`AGPL-3.0-or-later`). Vollständiger Text: [`LICENSE`](LICENSE);
Urheber und fremder Code: [`COPYRIGHT.md`](COPYRIGHT.md); zusätzliche Bedingungen nach Abschnitt 7:
[`licenses/ADDITIONAL-TERMS.md`](licenses/ADDITIONAL-TERMS.md).

---

## English

modulstack.app is the core for modular business apps: SvelteKit in front, Django behind, every
feature a module. It brings what every app needs and what keeps it safe — sign-in, accounts,
groups and permissions, re-authentication for sensitive actions, settings, languages, design,
backups, connections, API and MCP, schedules, updates and the module installer.

This repository is the **published copy of the core**. The core is developed together with
WebSuite; each version arrives here as one commit with its tag. It contains `core/` and what it
needs to run, plus the product `products/starter/` (an app without modules).

Getting started: the commands above (`npm install`, the virtualenv, `./dev.sh`). The docs are in
German for now; `docs/index.md` (white paper) and `docs/befehle.md` (all commands) are the
starting points. Every UI text is available in German and English.

Please report vulnerabilities as described in [`SECURITY.md`](SECURITY.md), not as an issue.
Contributions: [`CONTRIBUTING.md`](CONTRIBUTING.md).

License: **AGPL-3.0-or-later**, Copyright (C) 2026 Dustin Ludwig — see [`LICENSE`](LICENSE),
[`COPYRIGHT.md`](COPYRIGHT.md) and the additional terms under section 7 in
[`licenses/ADDITIONAL-TERMS.md`](licenses/ADDITIONAL-TERMS.md).
