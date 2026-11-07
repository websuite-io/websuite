# Eine eigene App für einen Kunden

Wie man einen Kunden anpasst, ohne am Code von modulstack.app oder der WebSuite etwas zu ändern —
und so, dass jedes Update möglich bleibt. Ebene 3 aus
[Anpassen, ohne den Code zu ändern](../roadmap/v1-3-4/index.md).

## Erst fragen: braucht es Code?

Im Zweifel die kleinste Stufe, die reicht.

| Stufe | Wann | Wie |
|---|---|---|
| **Zusatzfelder** | Angaben fehlen an vorhandenen Daten (z.B. „Kundennummer bei Lexware“ an der Organisation) | Einstellungen → Zusatzfelder — filterbar, in Sicherung und Export, übersteht jedes Update |
| **Eigene Tabellen** | eine kleine eigenständige Liste fehlt (Fahrzeuge, Schlüssel …) | Einstellungen → Eigene Tabellen — Felder, Nummernkreis, Rechte je Gruppe, Seite unter `/daten/<name>`, API, MCP, Sicherung |
| **Erweiterung** | ein vorhandenes Modul soll etwas mehr können (Knopf an der Organisation, Abgleich mit einem fremden System, Einstellung) | Ordner im Modul, hängt sich nur an dessen Plätze, Signale und `public/`, geschaltet in den Einstellungen des Moduls |
| **Eigenes Modul** | eine eigene Aufgabe mit eigenen Seiten, Tabellen, Abläufen oder Rechten | eigene App im App-Menü |

## Anlegen

```bash
npm run neu -- modul kunde_mueller --label "Müller" --produkt websuite
.venv/bin/python core/backend/manage.py makemigrations kunde_mueller
.venv/bin/python core/backend/manage.py migrate kunde_mueller
npm run check && npx vitest run && .venv/bin/pytest -q modules/kunde_mueller
```

Eine Erweiterung: `npm run neu -- erweiterung crm.mueller_export --platz crm.organization.actions`.
Ohne `--platz` nennt der Befehl die Plätze, die das Modul anbietet.

Das Gerüst bringt mit: `module.json` (Version 0.1.0, Beta, `requires_core`), Beispieltabelle
(UUID, anpassbar, mit Sicherung), Router, Seite mit `PageShell`, Einstellungsseite mit
`ModuleExtensions`, Texte deutsch und englisch, Tests — bei Erweiterungen auch „aus heißt aus“.
Der Befehl fragt nichts und überschreibt nichts; ungültige oder vergebene Namen lehnt er ab.

## Eigenes Repository, Installation als Paket

Die WebSuite selbst ist **ein** Repository mit Core, allen Modulen und Doku
([1.3.9](../roadmap/v1-3-9/index.md)). Eine Kunden-App gehört nicht hinein:

- Sie liegt in einem **eigenen Git-Repository**, nur mit dem Ordner des Moduls (`module.json` an der
  Wurzel). Ihr Name darf keiner der WebSuite sein — ein solches Paket lehnt der Installer ab.
- Auf den Server kommt sie über den Store als **Community-Modul**, auf einem von drei Wegen
  (Store → Einstellungen, [Community-Quellen](../module/store/index.md#community-quellen)):
  - das **Repository als Quelle** — jeder Tag `v1.2.3` ist eine Version, das Archiv des Tags das
    Paket; mit „Signatur verlangen“ und `npm run module:package -- <ordner> --sign` auch nachts
    automatisch;
  - ein **Katalog** (`katalog.json`), in den `npm run module:package -- <ordner> --katalog …` die
    Version einträgt;
  - als **ZIP** (`npm run module:package -- <ordner>`), hochgeladen im Store.
- Beim Installieren prüft der Core Beschreibung, Abhängigkeiten, npm-Pakete und Rechte — auf jedem
  Weg gleich.
- Ein Update der App ist ein neuer Tag oder eine neue Version im Katalog; ein Update der WebSuite
  ersetzt nur deren Code — App und Daten bleiben (auch im Container: das Paket liegt im Volume).
- **Erweiterungen:** Soll eine kundeneigene Erweiterung im Kundenrepository bleiben, wird sie ein
  kleines Modul mit `depends_on`. Erweiterungen im Ordner eines fremden Moduls kommen nur mit dessen
  Paket — bei Modulen der WebSuite also mit der WebSuite; ein Erweiterungspaket für ein Modul der
  WebSuite nimmt der Installer nicht an.

## Update-sicher nur an angebotenen Stellen

- Aus einem anderen Modul nur dessen `public/` importieren, und nur mit `depends_on`.
- Im Browser über Plätze beitragen (`contributions`, `<Contributions name="…">`), nie Seiten anderer
  Module ändern.
- Auf Ereignisse über Signale aus `public/` reagieren — mit `connect_receiver(…, module="<kennung>")`.
- Beim Core nur über die Registry anmelden (`register_tables`, `register_router`, `register_backup`,
  `register_right` …).
- Nie Dateien der WebSuite oder des Core ändern, nie aus `backend/` eines fremden Moduls importieren,
  nie an der API vorbei in fremde Tabellen schreiben. Fehlt eine Stelle, wird sie beim Modul gewünscht
  — als Punkt in dessen Roadmap.
- Alles der App trägt ihre Kennung; dann sperrt der Core sie ganz, wenn sie aus ist.
