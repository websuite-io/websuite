# Version 1.3.1 — Namen und „Über“

**Status:** ✅ Release v1.3.1 (7.11.2026) – das erste öffentliche Release der Community-Edition. Es bringt
auch, was in [1.3.5](../v1-3-5/index.md), [1.3.6](../v1-3-6/index.md), [1.3.7](../v1-3-7/index.md),
[1.3.9](../v1-3-9/index.md) und Teilen von [1.3.4](../v1-3-4/index.md) und [1.3.10](../v1-3-10/index.md)
gebaut wurde. Für Module: `requires_core: >=1.3` gilt weiter. Neue Funktionen und Plätze kommen mit [1.3.2](../v1-3-2/index.md).

**Versionen** (entschieden am 23.10.2026, geändert am 24.10.2026): Jede neue Version zählt hinten
weiter — `1.3.1`, `1.3.2`, `1.3.3` …, auch mit neuen Funktionen oder Plätzen; keine großen Sprünge
mehr. Nur etwas, das bestehende Module bricht, zählt vorn (`2.0.0`). Die früher geplanten 1.4 und
1.5 heißen deshalb [1.3.2](../v1-3-2/index.md) und [1.3.3](../v1-3-3/index.md).

## Neu in dieser Version

- **Geändert:** **Über neu geordnet:** Einstellungen → Über in drei Blöcken: die App mit Version, Updates und Modulen, darunter aufklappbar die technischen Details; Fehlerberichte; Rechtliches.
- **Geändert:** **Neue Namen:** überall „Core“ statt „Kern“; das Projekt heißt modulstack.app, die App WebSuite.
- **Neu:** **Eigene Version:** WebSuite hat ihre eigene Version – 0.8.0, noch Beta; die Version des Core steht unter Über in den technischen Details.
- **Neu:** **Eigene Links:** Links für alle: jedes Konto legt eigene Links an, Administratoren auch Links für alle – über „Hinzufügen“ im App-Menü, im Dashboard oder unter Einstellungen → Module und Apps.
- **Neu:** **Prüfung beim Hinzufügen:** Beim Hinzufügen prüft die WebSuite, ob die Seite in einem Fenster laufen darf, und holt ihr Favicon als Logo.
- **Geändert:** **Links im neuen Tab:** Ein Klick auf eine App oder einen Link öffnet die Seite immer in einem neuen Tab; nur das Fenster-Symbol öffnet ein Fenster.
- **Geändert:** **Suche im App-Menü:** „Suchen“ im App-Menü und unter ⌘K findet Module, Apps und Links – auch über die Adresse.
- **Neu:** **MCP abschaltbar:** MCP für KI-Assistenten lässt sich unter Einstellungen → Module und Apps → „Erweiterungen des Core“ ausschalten – dann erreicht kein Assistent mehr die WebSuite.
- **Neu:** **Mehrere Unternehmen:** Unter Einstellungen → Unternehmen legen Sie Ihre Unternehmen an; wer zu mehreren gehört, wechselt im Menü am Profilbild, und Listen zeigen nur dessen Daten.
- **Neu:** **Kunden-Portal je Unternehmen:** Jedes Unternehmen hat sein Portal mit eigener Adresse, Logo, Farbe und Absender; Kunden melden sich mit Passwort oder einem Code per Mail an.
- **Neu:** **MCP-Server verbinden:** Unter Einstellungen → Verbindungen binden Sie fremde MCP-Server an und geben ihre Werkzeuge einzeln frei – mit Protokoll der Aufrufe.
- **Neu:** **Community-Module:** Unter Store → Einstellungen hinterlegen Sie einen Katalog oder ein Git-Repository; fremde Module sind als „Community“ markiert.
- **Neu:** **Zusatzfelder:** Eigene Felder an Tabellen, ohne den Code zu ändern.
- **Neu:** **Edition:** Unter Einstellungen → Über steht, ob Community oder Business läuft; ein Business-Schlüssel lässt sich dort oder bei der Installation eintragen.
- **Geändert:** **Updates:** Die Kanäle heißen Alpha, Business und Community; Community bekommt jeden Stand 14 Tage nach Business.

### Backend

- **Geändert:** **Name im Code:** das Produkt heißt im Code `websuite` (früher `modulstack_app`) – bestehende Server laufen ohne Änderung weiter.
- **Geändert:** **Link-Kacheln:** Link-Kacheln im Dashboard werden einmal zu Links in der Datenbank.
- **Neu:** **Rust im Core:** CSV, Excel, vCard und Word liest der Core in Rust (xlsx rund 7-mal schneller), Signaturen ohne `ssh-keygen`, der Update-Dienst liest Auftrag und Kanal mit einem Rust-Programm – jeweils mit Rückfall auf Python (`MODULSTACK_NATIVE=0`).
- **Neu:** **Sicherheit beim Veröffentlichen:** Haken vor dem Commit, gitleaks über die ganze Historie und Trivy in `npm run security` und auf Forgejo; Images werden vor dem Hochladen geprüft.
- **Neu:** **Libre Workspace:** WebSuite als Add-on (ZIP) für das Add-on-Center von Libre Workspace.
- **Geändert:** **Repositories:** Entwicklung in einem privaten Repository, öffentlich nur Community in `websuite` – ein Commit je Release.

| Punkt | Status |
|---|---|
| [Namen](../../namen.md): der Core ist modulstack.app, alles darauf ist WebSuite; Über zeigt die App, der Core steht in den technischen Details | ✅ |
| `products/websuite` mit `aliases: ["modulstack_app"]`; der Core nennt keinen Produktnamen mehr (`resolve_product`, `findProduct`, `productFolder`) | ✅ |
| Einstellungen → Über: neun Abschnitte zu drei Blöcken | ✅ |
| Webseiten an den Versionen: `homepage` in `core/core.json` (modulstack.app) und in `product.json` (websuite.io), nur `https://`, unter Über als Link | ✅ |
| Eigene Version des Produkts: `version`, `stage` in `product.json` (WebSuite 0.8.0, Beta), geprüft beim Start, in `/api/info` und unter Über | ✅ |
| „Core“ statt „Kern“ in Doku, Texten, Meldungen, Kommentaren und Tests; „modulstack.app“ statt „modulstack.app Core“ | ✅ (Skizzen beim nächsten Erzeugen) |
| Plan [Core und WebSuite trennen](../v1-3-2/core-und-websuite.md) | ✅ Plan |
| [Links und Apps](links.md): hinzufügen wie im Dashboard, in der Datenbank, Favicon, Prüfung aufs Fenster, Klick öffnet die Seite, Suche über alles | ✅ |
| Erweiterungen des Core laden und schalten (`core/extensions/`, `core.<name>`), Platz `register_urls`; MCP als erste: `core.mcp` — Stufe 1 aus [Core und WebSuite trennen](../v1-3-2/core-und-websuite.md#stufe-1-erster-teil-erweiterungen-des-core-24102026) | ✅ |
