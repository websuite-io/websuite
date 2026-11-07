# Diese Doku

Die Doku liegt im Repository unter `docs/` und wird mit dem Code versioniert: eine
Änderung am Verhalten kommt im selben Commit wie die Seite, die es beschreibt.
MkDocs Material baut daraus die Website.

## Bauen und ansehen

```bash
.venv/bin/pip install -r docs/requirements.txt   # einmalig, in dieselbe venv wie das Backend
npm run docs                                      # Vorschau auf 127.0.0.1:8001; 8000 gehört Django
npm run docs:build                                # nach build/docs, muss ohne Warnung durchlaufen
.venv/bin/mkdocs build --strict -f core/mkdocs.yml # nur modulstack.app, nach build/docs-core
```

`--strict` bricht bei kaputten Links und Ankern ab und ist damit der Test für die Doku.
Kürzer: `npm run docs` und `npm run docs:build`. Alle übrigen Befehle stehen unter
[Befehle](befehle.md).

## Aufbau

| Tab | Ordner | Inhalt |
|---|---|---|
| **Home** | `index.md`, `konzept/`, `architektur.md`, `ordnerstruktur.md` | White Paper, Konzept, Architektur auf einen Blick, Ordnerstruktur |
| **Frontend** | `frontend/` | Core, SvelteKit: Start, Module anmelden, Design, Einstellungen |
| **Backend** | `backend/` | Core, Django: Registry, Datenmodell, Einstellungen, Sicherung, Erweiterungen des Core |
| **WebSuite** | `websuite/` | Das Produkt: Installation neben Libre Workspace, Anmeldung über Libre Workspace, Marke, Beta auf dem Mac |
| **Module** | `module/<name>/` | Je Modul: Funktionen (`index.md` und Unterseiten) und eine eigene Roadmap (`roadmap/`) |
| **Roadmap** | `roadmap/` | Nur der Core: eine Seite pro Version, grosse Pläne als Unterseiten |

- **Ordner = Tab.** Wer einen Ordner öffnet, weiss, in welchem Tab die Seite erscheint.
- **Ordner = Besitzer** (seit 25.10.2026, wie beim Code): `websuite/` und `module/` gehören
  WebSuite, alles andere modulstack.app. Eine Seite des Core beschreibt den Core und nennt WebSuite
  höchstens als Beispiel; was nur WebSuite betrifft, steht unter `websuite/`. Gemischtes wird
  geteilt (etwa [Anmeldung über OIDC](backend/anmeldung.md) und
  [Anmeldung über Libre Workspace](websuite/anmeldung-libre-workspace.md)).
- **Zwei Doku-Seiten:** `core/mkdocs.yml` baut nur modulstack.app (Thema, Erweiterungen, Navigation des
  Core); `products/websuite/mkdocs.yml` erbt davon und baut alles (App „Doku“, websuite.io) – dieselbe
  Navigation plus „WebSuite“ und „Module“ (geprüft von `core/tools/test_mkdocs_core.py`). Eine neue
  Seite des Core kommt in beide.
- **`index.md` je Ordner** ist die Einstiegsseite des Bereichs.
- **Die Navigation** steht ausdrücklich in `products/websuite/mkdocs.yml` unter `nav:`. Eine neue Seite
  muss dort eingetragen werden, sonst wird sie gebaut, aber nicht verlinkt.
- **Links in den Code** bleiben relativ (`core/frontend/api/db.ts`), damit sie im
  Editor klickbar sind. Beim Bauen schreibt `core/tools/mkdocs_hooks.py` sie auf Forgejo um.

## Pläne gehören in die Roadmap

Neue Vorhaben kommen nicht in lose Notizen, sondern in eine Roadmap — und zwar in die
richtige:

- **Arbeit in `core/`** → die [Roadmap von modulstack.app](roadmap/index.md) (`roadmap/vX-Y/`).
- **Arbeit in einem Modul** → die Roadmap des Moduls (`module/<name>/roadmap/vX-Y/`), mit
  dessen eigenen Versionen. Jede Modul-Version nennt die Core-Version, die sie braucht.
- **Ein Modul braucht etwas vom Core** → ein Punkt in der Core-Roadmap, mit Verweis auf das
  Modul. Gebaut wird es, wo der Code landet.

Für beide Roadmaps gilt:

- **Kleiner Plan:** ein neuer `##`-Abschnitt auf der Versionsseite, dazu eine Zeile in
  ihrer Punkte-Tabelle. Schema: **Heute** → **Umsetzung** → **Dateien** → **Fertig, wenn**.
- **Grosser Plan:** eine eigene Unterseite der Version (`roadmap/v0-8/<thema>.md`,
  `module/skript/roadmap/v0-10/historie.md`),
  verlinkt auf der Versionsseite und in der `nav` eingetragen.
- **Erledigt:** der Punkt bekommt ✅ und eine Zeile „Erledigt:", was gemacht wurde.
- **Aktuelle Version** steht oben auf jeder Modulseite, jeder Roadmap-Übersicht und in der
  Übersicht der Module, immer gleich: `**Aktuelle Version:** v0.4.0 (Release)` — `(Beta)`,
  solange die Version nicht abgeschlossen ist. Die Nummer muss zu `module.json` bzw.
  `core/core.json` passen; sonst schlägt `mkdocs build --strict` fehl (`core/tools/mkdocs_hooks.py`).
- **Versionen absteigend:** in den Tabellen der Roadmap-Übersichten und in der Navigation
  (`products/websuite/mkdocs.yml`) steht die neueste, also am weitesten geplante Version oben, die älteste unten.
- **Version fertig:** in `roadmap/index.md` (beim Modul `module/<name>/roadmap/index.md`)
  die „Aktuelle Version" anpassen, und oben auf die Versionsseite die Übersicht
  **„## Neu in dieser Version“** — ein paar Zeilen in Worten des Nutzers:

  ```markdown
  ## Neu in dieser Version

  - **Neu:** **Anrufen als Runde:** die nächste Organisation kommt von selbst …
  - **Geändert:** **Lead anlegen:** fragt nach der Person …
  - **Behoben:** **…:** …

  ### Backend

  - **Neu:** **Tabelle crm_pipeline:** …
  ```

  Jede Zeile beginnt nach der Art mit einer **kurzen Überschrift** in ein paar Worten, fett und
  mit Doppelpunkt; danach ein Satz Erklärung. Was nur Entwickler oder den Betrieb angeht (API,
  Tabellen, Befehle, Migrationen, Sicherheitsvertrag, Tests), steht darunter unter
  **„### Backend“**. Das Fenster „Neu in …“ zeigt je Version zuerst nur die Zahl der Neuerungen
  und die Überschriften; ein Klick klappt die Erklärungen auf, „Backend“ bleibt darin noch einmal
  zugeklappt. Wer das Fenster nicht nach jedem Update sehen will, schaltet es mit „Nicht mehr
  anzeigen“ oder unter Einstellungen → Mein Konto → Darstellung ab.

  Der Doku-Bau sammelt diese Zeilen nach `build/docs/neu.json` (`core/tools/mkdocs_hooks.py`),
  und die App zeigt sie nach einem Update im Fenster „Neu in …“ — die Module der WebSuite reisen
  mit ihrem Release ([1.3.9](roadmap/v1-3-9/index.md)), ihre Zeilen also auch. Ein Katalog mit
  Community-Modulen kann je Version `news` mitbringen; der Store zeigt sie **vor** dem Update. Die
  Übersicht also schreiben, bevor freigegeben wird.
  (`**Sicherheit:**` gibt es auch.) Offene
  Punkte wandern in die nächste Version, mit einem Hinweis auf der alten Seite.
- **Bekannte Fehler** stehen unter [Bekannte Fehler](roadmap/bekannte-fehler.md), mit
  Steckbrief, Fehlerbild, Ursache und nächsten Schritten.

## Die Skizzen pflegen

Die Skizzen liegen in einem Ordner `diagrams/` neben der Seite, die sie zeigt. Es gibt
zwei Arten:

| Art | Wo | Bearbeiten |
|---|---|---|
| `.drawio.svg`, erzeugt | `konzept/diagrams/`, `backend/diagrams/`, `module/skript/diagrams/`, `diagrams/1-ueberblick` | Beschreibung in `diagrams/quelle/*.py` ändern, dann den Generator laufen lassen |
| `.drawio.png`, exportiert | `diagrams/whitepaper-*.drawio.png` | `diagrams/whitepaper.drawio` in draw.io ändern, dann neu exportieren |

### Erzeugte Skizzen

Eine `.drawio.svg` ist ein Bild, das Markdown und Browser direkt zeigen, und darin —
im `content`-Attribut des `<svg>` — das draw.io-Modell. Öffnen und ändern lassen sie
sich mit der VS-Code-Erweiterung **Draw.io Integration** oder auf app.diagrams.net;
gespeichert wird in dieselbe Datei, und das Bild bleibt ein Bild.

Neben jedem `diagrams/` liegt `quelle/`: dieselben Skizzen als Beschreibung, aus der
der Generator [`core/tools/zeichnen.py`](../core/tools/zeichnen.py) beide Ausgaben erzeugt — Bild
und Modell, damit sie nicht auseinanderlaufen können. Der Generator liegt in `core/tools/`,
weil alle Bereiche ihn benutzen; zwei Kopien wären zwei Paletten.

```bash
python3 docs/module/skript/diagrams/quelle/4-uebungsdurchgang.py   # schreibt die .drawio.svg neu
core/tools/vorschau.sh docs/module/skript/diagrams/4-uebungsdurchgang.drawio.svg   # ansehen ohne draw.io
```

!!! warning "Eines von beiden, nicht beides"

    Wer in draw.io ändert, darf den Generator danach nicht mehr laufen lassen — er
    überschreibt die Datei. Wer den Generator benutzt, ändert die Beschreibung und
    nicht das Bild.

### Die Skizzen des White Papers

`diagrams/whitepaper.drawio` hat acht Seiten. Jede ist als PNG mit eingebettetem
Diagramm exportiert — auch das PNG lässt sich direkt in draw.io öffnen:

```bash
"/Applications/draw.io.app/Contents/MacOS/draw.io" --export --format png \
  --embed-diagram --border 10 --page-index 1 \
  -o docs/diagrams/whitepaper-1-schichtenarchitektur.drawio.png docs/diagrams/whitepaper.drawio
```

`--page-index` zählt ab 1.

## Fallstricke

- **Anker** werden aus Überschriften erzeugt, klein geschrieben, Umlaute bleiben
  erhalten (`#was-bewusst-so-ist`). Satzzeichen fallen weg.
- **Listen** brauchen eine Leerzeile davor. GitHub und Forgejo erkennen eine Liste
  auch direkt nach einem Absatz, MkDocs nicht.
- **Unterlisten** dürfen mit zwei Leerzeichen eingerückt sein; eine dritte Ebene direkt
  nach einer umbrochenen Zeile erkennt MkDocs nicht.
- **Hinweise und Warnungen** stehen in Admonitions (`!!! note`, `!!! warning "Titel"`),
  nicht als fetter Fliesstext.
