# Word-Import, Export & Versionen für Skripte

> Umsetzungsauftrag. Alles hier ist Spezifikation – zuerst lesen,
> dann die genannten Dateien ansehen, dann umsetzen. Bestehende Funktionen
> wiederverwenden, nichts parallel neu bauen.

## 1. Ziel

1. **Import aus Word (`.docx`)** im bestehenden Import-Dialog
   (`modules/scripts/frontend/pages/ImportPage.svelte`). Die Word-Struktur wird automatisch
   in Abschnitte, Antwort-Verzweigungen, Regieanweisungen und Platzhalter übersetzt.
   Vorschau und Speichern laufen über den vorhandenen Weg.
2. **Export** eines Skripts als
   - **Word (`.docx`)** in derselben Optik wie meine Vorlagen und
   - **Text (`.md`)** in der Import-Syntax.
   Export → Import muss denselben Baum ergeben (Roundtrip).
3. **Versionen**: Die Original-Word-Datei wird im Skript gespeichert. Jeder weitere
   Import derselben Vorlage legt eine **neue Version im selben Skript** an
   (`1.0-beta`, `1.0`, `1.7.5-alpha` …). Alle Versionen bleiben mit ihrer
   Word-Datei abrufbar.

## 2. Was es schon gibt (wiederverwenden)

| Was | Wo |
|---|---|
| Text-Parser für Gliederungen (`1. Überschrift`, `- Antwort:` mit Einrückung) | `parseRawScript`, `parseImport`, `splitBullet`, `looksLikeHeading` in `modules/scripts/frontend/lib/scriptImport.ts` |
| Typen des Imports | `ImportedSection`, `ImportedBranch`, `ImportedScript` (ebenda) |
| Regieanweisung `# …` und Platzhalter `{…}` im Text | `parseMarkup`, `textToType`, `notesOf` in `modules/scripts/frontend/lib/scriptMarkup.ts` |
| Darstellung | `ScriptText.svelte`, `ScriptTextPreview.svelte` |
| Baum aus Abschnitten + Kanten | `buildTree`, `branchesFrom` in `modules/scripts/frontend/lib/scriptTree.ts` |
| Positionen im Baum-Canvas | `layoutTree` in `modules/scripts/frontend/lib/treeLayout.ts` |
| Speichern des Imports | `handleImport` in `modules/scripts/frontend/pages/ImportPage.svelte` |
| Datenmodell | `Script`, `ScriptSection`, `ScriptBranch` in `modules/scripts/frontend/types.ts`; Django: `modules/scripts/backend/models.py` |
| Datei-Ablage (Blobs) | `db.storage.from(bucket).upload/createSignedUrl` – über `core/frontend/api/restClient.ts` an `/api/media` |
| Backup | `/api/account/export` und `/api/account/import` (`core/backend/platform/account.py`) |

**Datenmodell kurz:** Eine Antwort des Gegenübers ist **keine eigene Node**,
sondern eine Kante `ScriptBranch { from_section_id, to_section_id, label, position }`.
Regieanweisungen und Platzhalter stehen **inline** im `section_text`.

## 3. Aufbau meiner Word-Skripte (Vorlage)

Referenz: ein Beispiel-Skript als Test-Fixture in
`modules/scripts/frontend/test/fixtures/entscheider.docx`.

| Word-Merkmal | Beispiel aus der Vorlage | Wird zu |
|---|---|---|
| Absatzstil „Heading 3“, erster Absatz | `Beispiel-Skript - V1.2 (beta)` | `Script.title` + erkannte Version `1.2-beta` |
| grau (`#808080`), kursiv, **vor** der ersten nummerierten Überschrift | `Ruhig reden - Lächeln - Laut & deutlich …`, `ATTITUDE: Präsenz – …` | `Script.description` (Zeilen mit `\n` verbunden) |
| kurze Zeile `N. Name` (fett, unterstrichen, braun `#994907`) | `0. Vorbereitung`, `1. Script` | neuer Abschnitt mit `title` |
| grau kursiv **innerhalb** eines Abschnitts | `Ziel ist es, die E-Mail-Adresse des Entscheiders zu bekommen …` | `ScriptSection.goal`. Hat der Abschnitt außer diesem Text nichts (wie `0. Vorbereitung`), wird **kein** Abschnitt angelegt; der Text wird an `Script.description` angehängt. |
| Text ab `#` (braun) | `# Kurze Gedankenpause`, `… bis gleich! # Auflegen` | bleibt **unverändert** im Text → Regieanweisung |
| `{…}` (rot) | `{Herr/Frau Nachname}`, `{z.b: @info}` | bleibt **unverändert** → Platzhalter |
| Listenabsatz (`w:numPr`, Stil „List Paragraph“), Ebene `w:ilvl = k` | `Entscheider gibt E-Mail-Adresse:` | **Antwort**: `ScriptBranch.label` (ohne Doppelpunkt) |
| normale Absätze **nach** einem Listenpunkt, bis zum nächsten Listenpunkt/Überschrift | `Super, ich schicke Ihnen dann jetzt sofort …` | Text des Abschnitts, zu dem die Antwort führt |
| Listenpunkt mit höherer Ebene (`ilvl` 1, 2 …) | – | Unter-Antwort des vorherigen Listenpunkts niedrigerer Ebene |
| leere Absätze | – | Zeilenumbruch; mehrere hintereinander zu einem zusammenfassen |
| Fett/Unterstrichen im Sprechtext | `zurückrufen`, `bedanken` | nur Text übernehmen (Formatierung ignorieren) |
| Word-Kommentare (`word/comments.xml`) | in der Vorlage keine | falls vorhanden: als `# Kommentartext #` hinter den kommentierten Absatz |

Weitere Regeln:

- `# Auflegen` am Ende eines Zweigs = **Endpunkt**. Keine weitere Kante, die
  Regieanweisung bleibt im Text sichtbar.
- Die Reihenfolge der Listenpunkte ergibt `ScriptBranch.position` (= Reihenfolge der
  Antwort-Buttons beim Üben).
- Identische Antwort-Texte in verschiedenen Zweigen bleiben **getrennte** Abschnitte.
- **Einrückung ist die einzige Quelle für Verschachtelung.** In der Vorlage stehen
  „gibt richtige Mail“ und „will weiter die Mail nicht herausgeben“ auf Ebene 0,
  obwohl sie inhaltlich auf „will Sammel-Mail herausgeben“ folgen. Der Import
  übernimmt, was Word sagt. Die Hilfe-Box im Dialog soll erklären: „Unter-Antworten
  in Word mit Tab einrücken.“ Umhängen im Baum-Editor bleibt möglich.

### Beispiel: Word → Zwischenformat (Import-Syntax)

Word (vereinfacht, `•` = Listenpunkt Ebene 0):

```
Beispiel-Skript - V1.2 (beta)                               ← Heading 3
Ruhig reden - Lächeln - …                            ← grau kursiv
0. Vorbereitung
Ziel ist es, die E-Mail-Adresse …                      ← grau kursiv
1. Script
Hallo {Herr/Frau Nachname}, hier ist Max Mustermann …
# Kurze Antwort/Begrüßung abwarten (wahrscheinlich ein "Hallo")
…
Wie lautet denn Ihre E-Mail-Adresse?
• Entscheider gibt E-Mail-Adresse:
Super, ich schicke Ihnen dann jetzt sofort eine E-Mail zu, …
{Herr/Frau Nachname}, bis gleich! # Auflegen
• Entscheider will Sammel-Mail herausgeben:
Geben Sie mir doch bitte Ihre direkte E-Mail-Adresse. …
```

Daraus erzeugt `docxToOutline` (Metadaten getrennt, siehe 4.1):

```
1. Script
Hallo {Herr/Frau Nachname}, hier ist Max Mustermann …
# Kurze Antwort/Begrüßung abwarten (wahrscheinlich ein "Hallo")
…
Wie lautet denn Ihre E-Mail-Adresse?

  - Entscheider gibt E-Mail-Adresse:
      Super, ich schicke Ihnen dann jetzt sofort eine E-Mail zu, …
      {Herr/Frau Nachname}, bis gleich! # Auflegen
  - Entscheider will Sammel-Mail herausgeben:
      Geben Sie mir doch bitte Ihre direkte E-Mail-Adresse. …
```

`parseImport` macht daraus unverändert Abschnitte und Kanten. **Wichtig:** Die Absätze
nach einem Listenpunkt müssen eingerückt werden. `parseRawScript` hängt sonst eine
Zeile mit Einrückung 0 wieder an den Überschrift-Abschnitt (Stack wird gepoppt).

## 4. Umsetzung

### 4.1 `modules/scripts/frontend/lib/docxImport.ts` (neu)

```ts
export interface DocxImport {
  outline: string;              // Text in Import-Syntax → parseImport()
  title?: string;               // aus Heading-Absatz
  version?: string;             // aus Titel erkannt, siehe 4.4
  description?: string;         // grauer Kursivtext vor/ohne Abschnitt
  goals: Record<string, string>; // Abschnittstitel ("1. Script") → goal
}
export async function docxToOutline(buf: ArrayBuffer): Promise<DocxImport>;
```

- Entpacken mit **`jszip`** (neue Dependency). **Nicht** `mammoth`, denn es verliert
  Listen-Ebenen und Farben.
- `word/document.xml` mit `DOMParser` lesen (im Test: `@xmldom/xmldom` oder
  `happy-dom`, weil vitest mit `environment: 'node'` läuft). Namespace `w:` beachten.
- Pro `w:p`:
  - Text aus `w:t`; `w:tab` → `\t`; `w:br` → `\n`. Alle Runs aneinanderhängen,
    typografische Anführungszeichen behalten.
  - Stil aus `w:pPr/w:pStyle/@w:val`. Die IDs sind numerisch; den Namen über
    `word/styles.xml` auflösen („heading 3“, „List Paragraph“).
  - Liste: `w:pPr/w:numPr` vorhanden → Listenpunkt, Ebene `w:ilvl/@w:val`
    (Standard 0). Ob `bullet` oder `decimal` in `numbering.xml`, ist egal: beides
    ist eine Antwort.
  - „grau kursiv“: **alle** Runs mit Text haben `w:i` und `w:color` `808080` (auch
    mit Toleranz ähnlicher Grautöne).
- Ausgabe:
  - Überschrift `N. Name` → eigene Zeile, Einrückung 0; setzt Listenebene zurück.
  - Listenpunkt Ebene k → `' '.repeat(2 + 4*k) + '- ' + text`.
  - Normaler Absatz nach Listenpunkt Ebene k → Einrückung `2 + 4*k + 4`.
  - Normaler Absatz ohne vorangehenden Listenpunkt → Einrückung 0.
  - Liste ohne vorherige Überschrift → implizit `1. Skript` davorsetzen.
- Tabellen: Zellen zeilenweise als Text. Bilder ignorieren.
- Eine alte `.doc` wird mit einer klaren Meldung abgelehnt: „Bitte in Word als .docx
  speichern.“

### 4.2 Import-Dialog `modules/scripts/frontend/pages/ImportPage.svelte`

- `accept` um `.docx` erweitern; Label „Datei wählen (.docx, .txt, .md, .json)“.
- In `readFile`: bei `.docx` → `file.arrayBuffer()` → `docxToOutline` → `raw = outline`.
  Titel, Beschreibung und Version vorbelegen (alle editierbar). Die Original-`File`
  merken, um sie beim Speichern abzulegen.
- Neues Feld **Version** (Text, vorbelegt aus Erkennung, Standard `1.0`).
- `handleImport`:
  - schreibt zusätzlich `description` am Script und `goal` pro Abschnitt
    (über `goals[title]`);
  - legt die erste Version an (4.4).
- Hilfe-Box „Wie gelesen wird“ um einen Absatz zu Word ergänzen: Überschriften
  `N. Name`, Aufzählung = Antwort, mit Tab einrücken = Unter-Antwort, `#` und `{}`
  wie gehabt.

### 4.3 Export `modules/scripts/frontend/lib/scriptExport.ts` (neu)

```ts
export function scriptToOutline(script: Script, sections: ScriptSection[], branches: ScriptBranch[]): string;
export async function scriptToDocx(script: Script, sections: ScriptSection[], branches: ScriptBranch[]): Promise<Blob>;
```

- **Outline:** Umkehrung von `parseRawScript` über `buildTree` / `branchesFrom`.
  - Start bei `root_section_id`, sonst bei der kleinsten `section_order`.
  - Abschnitte mit `title` im Format `N. Name` → Überschrift.
  - Kanten → `- Label:` mit dem Zieltext eingerückt darunter, rekursiv. Sortiert
    nach `position`.
  - Abschnitte, die mehrfach erreichbar sind (Zusammenführungen oder Zyklen), werden
    nur beim ersten Mal ausgeschrieben. Danach steht `# weiter bei „Name“ #`.
  - Nicht erreichbare Abschnitte (`unreachableSections`) kommen ans Ende als eigene
    Überschriften.
- **Word:** mit `jszip` ein minimales Paket bauen (`[Content_Types].xml`, `_rels`,
  `word/document.xml`, `styles.xml`, `numbering.xml`). Formatierung wie die Vorlage:
  - Titel als Heading 3, fett unterstrichen, mit Version: `Titel - V1.2 (beta)`.
  - Beschreibung grau kursiv.
  - Abschnittsüberschrift fett, unterstrichen, braun `#994907`; `goal` grau kursiv
    darunter.
  - Sprechtext fett; `#`-Teile fett braun; `{…}` fett rot `#FF0000` (Segmente über
    `parseMarkup`).
  - Antworten als Aufzählung (Ebene = Tiefe), fett unterstrichen braun, mit
    Doppelpunkt.
- **UI:** im Skript-Kopf (`modules/scripts/frontend/pages/ScriptLayout.svelte`) ein Dropdown
  „Exportieren“ → „Word (.docx)“ / „Text (.md)“.
- **Dateiname:** `<Titel>_v<Version>.docx`, zum Beispiel
  `Entscheider-Script_v1.2-beta.docx`.

### 4.4 Versionen & Originaldatei

**Neue Tabelle `script_versions`:**

```ts
export interface ScriptVersion {
  id: string;
  script_id: string;
  user_id: string;
  version: string;          // "1.0-beta", "1.0", "1.7.5-alpha"
  note?: string | null;     // "Einwand Sammel-Mail ergänzt"
  created_at: string;
  file_path?: string | null; // Ablage der Original-.docx (storage)
  file_name?: string | null;
  snapshot: { sections: ImportedSection[]; branches: ImportedBranch[]; description?: string };
}
```

- Lokal:
  - `'script_versions'` in `modules/scripts/backend/tables.py` eintragen und
    `DB_VERSION` auf 2 setzen. `onupgradeneeded` legt fehlende Stores schon an.
  - Backup (`backup.ts`) prüfen: Der neue Store muss mitgesichert werden.
- Backend:
  - Model und Migration in `modules/scripts/backend/models.py`, Tabelle in `tables.py` / der
    API registrieren wie `ScriptBranch`.
  - Die Datei über denselben Storage-Weg wie Aufnahmen ablegen.
- `Script.current_version?: string | null` ergänzen (TS + Django).
- **Datei-Ablage:** `db.storage.from('script-files').upload(`${scriptId}/${versionId}.docx`, file)`.
  Download über `createSignedUrl`.

**`modules/scripts/frontend/lib/version.ts` (neu):**

- `detectVersion(title)`:
  - `Beispiel-Skript - V1.2 (beta)` → `1.2-beta`
  - `v1.7.5-alpha` → `1.7.5-alpha`
  - `Version 2` → `2`
  - nichts gefunden → `undefined`
  - Muster: `/\bV(?:ersion)?\s*(\d+(?:\.\d+)*)\s*(?:[-(\s]\s*(alpha|beta|rc)\s*\)?)?/i`
- `compareVersions(a, b)`: numerisch pro Stelle; Vorabversion kleiner als die fertige
  Version; `alpha < beta < rc`.
- `stripVersion(title)`: entfernt ` - V1.2 (beta)` aus dem Titel.

**Abläufe:**

1. **Erstimport:** legt Skript + Abschnitte + Kanten + erste `script_versions`-Zeile
   an (mit Datei und Snapshot) und setzt `current_version`.
2. **„Neue Version aus Word importieren“** (im Skript-Kopf):
   1. Datei wählen → `docxToOutline` → `parseImport`.
   2. Versionsnummer (vorbelegt, muss sich von bestehenden unterscheiden) und
      optionale Notiz eingeben.
   3. **Diff-Vorschau** gegen den aktuellen Stand: Abschnitte *neu / geändert /
      unverändert / entfällt*, Antworten *neu / entfällt*. Zuordnung alt ↔ neu
      zuerst über den Abschnittstitel, für Antwort-Abschnitte über den Pfad der
      Antwort-Labels ab der Wurzel, z. B. `1. Script › Entscheider gibt E-Mail-Adresse`.
   4. Bestätigen → Abschnitte und Kanten werden ersetzt, neue Versionszeile,
      `current_version` gesetzt.
3. **Lernfortschritt (entschieden: Variante A):**
   - **Unveränderter** Abschnitt (gleicher Text nach Normalisierung von Leerraum)
     **behält seine `id`**. Damit bleiben `learning_progress`, `practice_attempts`,
     Aufnahmen usw. erhalten. Titel, `goal` und Position dürfen aktualisiert werden.
   - **Geänderter** oder **neuer** Abschnitt bekommt eine neue `id` und startet bei
     null. Der alte geänderte Abschnitt wird gelöscht.
   - **Entfallene** Abschnitte werden gelöscht. Nachvollziehbar bleiben sie über den
     Snapshot der alten Version.
   - Kanten werden komplett neu geschrieben (IDs zeigen auf die übernommenen bzw.
     neuen Abschnitte). `root_section_id` wird neu gesetzt.
   - Positionen neuer Abschnitte über `layoutTree`; übernommene behalten `pos_x/pos_y`.
4. **Versionsliste** (Tab oder Karte in der Skript-Übersicht
   `modules/scripts/frontend/pages/ScriptPage.svelte`), sortiert mit `compareVersions` absteigend:
   - Spalten: Version, Datum, Notiz, Markierung „aktuell“.
   - Aktionen:
     - **Word herunterladen**: Original-Datei.
     - **Ansehen**: read-only Vorschau aus dem Snapshot mit `ScriptTreeEditor readonly`
       und `ScriptTextPreview`.
     - **Wiederherstellen**: wie „neue Version importieren“, nur aus dem Snapshot; es
       gilt dieselbe Fortschrittsregel. Dabei entsteht **keine** neue Versionsnummer,
       sondern `current_version` wird auf die wiederhergestellte gesetzt.
5. **Export** (4.3) nimmt `current_version` in Titel und Dateinamen.

## 5. Randfälle

- Leere Listenpunkte → ignorieren.
- Label über 60 Zeichen → bestehende Kürzung in `splitBullet`.
- Überschrift, die `looksLikeHeading` nicht besteht (z. B. endet mit `.`), bleibt
  Text. Das ist gewollt; die Vorschau zeigt es.
- Zeilenumbrüche innerhalb eines Absatzes (`w:br`) bleiben Zeilenumbrüche im Text.
  `#` und `{}` gelten nur bis zum Zeilenende (`scriptMarkup.ts`).
- Mehr als ~5 MB oder beschädigtes ZIP → verständliche Fehlermeldung im Dialog, kein
  Absturz.
- Gleiche Versionsnummer zweimal → Speichern blockieren mit Hinweis.

## 6. Tests (vitest, `modules/scripts/frontend/**/*.test.ts`)

- `docxImport.test.ts` mit Fixture `entscheider.docx`:
  - Titel `Beispiel-Skript - V1.2 (beta)`, Version `1.2-beta`, Beschreibung enthält
    „Ruhig reden“ und „ATTITUDE“.
  - Kein Abschnitt „0. Vorbereitung“; das Ziel landet in der Beschreibung.
  - Abschnitt `1. Script` mit **5** ausgehenden Antworten in Word-Reihenfolge,
    Labels ohne Doppelpunkt (`Entscheider gibt E-Mail-Adresse`, …).
  - `{Herr/Frau Nachname}` und `# Auflegen` sind im Zieltext enthalten.
  - Der Text „Super, ich schicke Ihnen …“ steht **nicht** im Abschnitt `1. Script`.
- Synthetisches docx mit `ilvl` 1 → Unter-Kante am richtigen Elternteil.
- `scriptExport.test.ts`:
  - `parseImport(scriptToOutline(x))` ergibt dieselben Titel, Texte und Labels.
  - `docxToOutline(scriptToDocx(x))` → `parseImport` ergibt dasselbe.
- `version.test.ts`:
  - Erkennung für die Beispiele aus 4.4.
  - Sortierung `1.0-alpha < 1.0-beta < 1.0-rc < 1.0 < 1.7.5-alpha < 1.7.5 < 2`.
- Versions-Import mit `fake-indexeddb`:
  - Ein unveränderter Abschnitt behält `id` und Fortschritt.
  - Ein geänderter Abschnitt hat eine neue `id` ohne Fortschritt.
  - Beide Original-Dateien sind abrufbar.

## 7. Abnahme

1. `Entscheider-Script.docx` im Dialog wählen → Vorschau:
   - Baum mit `1. Script` und 5 Antwort-Zweigen.
   - Regieanweisungen als Chips, Platzhalter markiert.
   - Titel, Beschreibung und Version `1.2-beta` sind vorbelegt.
2. Importieren → Üben (`/scripts/[id]/practice`) zeigt nach „Wie lautet denn Ihre
   E-Mail-Adresse?“ die 5 Antwort-Buttons in Word-Reihenfolge.
3. Export Word → öffnet in Word mit gleicher Struktur und Farben. Erneut importiert
   ergibt die Datei denselben Baum.
4. In Word einen Satz in einem Zweig ändern, Titel auf `V1.3` setzen → „Neue Version
   importieren“:
   - Die Diff-Vorschau zeigt genau diesen Abschnitt als geändert.
   - Nach dem Import zeigt die Versionsliste `1.3` (aktuell) und `1.2-beta`.
   - Beide Word-Dateien sind herunterladbar.
   - Der Fortschritt aller anderen Abschnitte ist unverändert.
5. `npm test` ist grün.
