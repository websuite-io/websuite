# Wartungslinien: Sicherheitsupdates für ältere Versionen

**Status:** Stufe 1 ✅ (12.11.2026, mit [1.3.2.1](../v1-3-2-1/index.md)), Stufen 2–6 ○ Plan, Fassung 1, noch nicht mit dem
Elephant-Goldfish Model geprüft · **Gehört zu:**
[Core 1.3.13](index.md) · **Entschieden am 12.11.2026:** Sicherheitsupdates bekommen eine vierte Stelle
(1.3.2.1), jede Version bekommt sie 12 Monate lang; der Lizenzserver bleibt privat und wird das erste eigene
Projekt auf dem veröffentlichten Core.

**Gewünscht:** Wer ein eigenes Projekt auf modulstack.app gebaut hat, etwa auf 1.3.2, soll Sicherheitsupdates
bekommen, ohne auf 1.3.5 umsteigen zu müssen. Eine neue Version des Core sollte nichts brechen, kann es aber;
deshalb darf ein Projekt bei seiner Version bleiben und bekommt trotzdem jede Lücke geschlossen.

## Was gilt

| Frage | Antwort |
|---|---|
| Nummer eines Sicherheitsupdates | vierte Stelle: `1.3.2` → `1.3.2.1` → `1.3.2.2`. Funktionen zählen weiter an der dritten (`1.3.3`) |
| Was in ein Sicherheitsupdate darf | nur die Behebung, ihr Test und was zwingend dazugehört (etwa ein Paket mit Lücke auf eine sichere Fassung). Keine neue Funktion, keine Migration, die ein Zurück verhindert, keine geänderte Schnittstelle |
| Wie lange | **12 Monate ab dem Release** der Version (`vX.Y.Z` ohne Stufe). Das Datum steht im Release; danach gibt es für die Linie nichts mehr |
| Welche Versionen | jede Release-Version des Core, die jünger als 12 Monate ist, also auch mehrere zugleich |
| Was ein Server bekommt | bleibt er auf seiner Linie, nur deren Sicherheitsupdates; die nächste Funktionsversion nur, wenn er sie wählt |
| Fixes in der neuesten Version | wie bisher: dieselbe Lücke wird in `main` behoben und kommt mit der nächsten Version, zusätzlich als Update jeder gepflegten Linie |

Beispiel: am 1.3.2027 ist 1.3.5 aktuell; 1.3.2 (Release 11.11.2026), 1.3.3, 1.3.4 und 1.3.5 sind jünger als
12 Monate. Eine Lücke wird in `main` behoben (kommt mit 1.3.6), dazu erscheinen `1.3.5.1`, `1.3.4.1`, `1.3.3.1`
und `1.3.2.1`. Ab dem 12.11.2027 bekommt 1.3.2 nichts mehr.

## Teile

### 1. Die vierte Stelle überall verstehen

Heute kennt jede Stelle, die Versionen liest, genau drei Zahlen. Alle bekommen dieselbe Regel: `X.Y.Z` oder
`X.Y.Z.P`, dazu wie bisher `-alpha.N`/`-beta.N` (eine Beta gibt es nur für Funktionsversionen, nicht für
Sicherheitsupdates). `X.Y.Z` heißt dasselbe wie `X.Y.Z.0`.

| Stelle | Heute | Neu |
|---|---|---|
| [`channels.py`](../../../core/backend/platform/channels.py) `TAG` | `^v(\d+)\.(\d+)\.(\d+)(-(alpha\|beta)\.\d+)?$` | mit `(?:\.(\d+))?` nach der dritten Zahl; `parse` liefert `(x, y, z, p, stufe, n)` |
| [`channels.rs`](../../../core/native/modulstack_safe/src/channels.rs) | dieselbe Regel in Rust | gleich mit; Python-Fassung bleibt eine Version lang daneben (`MODULSTACK_NATIVE=0`), Tests für beide |
| [`activation.py`](../../../core/backend/registry/activation.py) `parse_version`, `satisfies` | drei Stellen | vier; `requires_core=">=1.3,<1.4"` gilt auch für `1.3.2.1` |
| [`release.mjs`](../../../core/tools/release.mjs), `package-module.mjs`, `reife.mjs` | drei Stellen | vier |
| `core/core.json` | `1.3.2` | `1.3.2.1` im Sicherheitsupdate |
| `package.json` `version` | dieselbe wie `core.json` | npm erlaubt nur drei Stellen: bleibt `1.3.2`, der Test, der beide vergleicht, prüft nur die ersten drei |

Ein Test mit allen Formen (`1.3.2`, `1.3.2.1`, `1.3.2.1` gegen `1.3.3-beta.1`, ungültig `1.3.2.1.1`, `1.3.2.x`)
läuft gegen Python, Rust und JavaScript mit denselben Fällen.

### 2. Linie halten auf dem Server

Der Update-Dienst wählt heute die neueste Version im Kanal (`channels.latest`). Neu gibt es eine **Linie**:

- Einstellung „Bei Version X.Y.Z bleiben“ unter Einstellungen → Updates (Standard: aus, also wie heute).
- Ist sie an, nimmt `latest` nur Tags derselben `X.Y.Z` mit höherer vierter Stelle.
- Läuft die Linie aus (12 Monate), zeigt die App das an (Meldung an Administratoren, mit Datum vorher) und
  bietet die nächste Funktionsversion an. Sie wird nie von selbst installiert.
- Das Ende einer Linie steht im Release (`Gepflegt bis: 2027-11-11`); der Update-Dienst liest es von dort,
  nicht aus einer eigenen Liste.
- Business, Testserver und Lizenzserver: Die Prüfung beim Lizenzserver (`/v1/channel/business/latest`) bekommt die
  Linie als Angabe dazu. Der Lizenzserver selbst ist privat; die Änderung dort ist ein Punkt in seinem Repository.

### 3. Sicherheitsupdate freigeben

- In `websuite-dev` bekommt jede gepflegte Version einen Zweig `wartung/X.Y.Z`, angelegt vom Tag `vX.Y.Z`.
- Der Fix entsteht wie immer in `main` (mit Test, Commit „Sicherheit: …“) und wird per `git cherry-pick` in jeden
  `wartung/`-Zweig übernommen. Passt er dort nicht, bekommt der Zweig eine eigene Fassung, mit demselben Test.
- `npm run release -- security-fix` (neu) auf einem `wartung/`-Zweig: prüft, dass der Zweig auf dem Server liegt
  und nur Commits „Sicherheit: …“ seit dem Tag hat, erhöht die vierte Stelle, prüft und baut wie `beta`, signiert,
  setzt den Tag `vX.Y.Z.P` und das Release mit `Sicherheitsupdate` und `Gepflegt bis`. Business und Community
  bekommen es **am selben Tag**; die 14 Tage gelten nicht für Sicherheitsupdates.
- Die Kopie des Core (`websuite-io/modulstack`) bekommt für jede Linie einen Zweig `X.Y.Z`; `vX.Y.Z.P` liegt dort
  als Commit auf `vX.Y.Z.(P-1)`, nicht auf dem neuesten Stand von `main`.
- Die Zweige `wartung/` sind geschützt wie `main` (nur PR mit grüner Prüfung „sicherheit“).

### 4. Eigene Projekte auf einer festen Core-Version – der Lizenzserver zuerst

Heute baut der Lizenzserver in einem Worktree der WebSuite (`lizenzserver-dev`), mit dem Modul als eigenem
Repository darin. Das ist der Weg, den jedes eigene Projekt gehen würde, aber er hängt an `websuite-dev`.
Neu, und beschrieben in der Doku des Core als „Ein eigenes Projekt“:

1. Projekt = Klon von `websuite-io/modulstack` am Tag `v1.3.2` (bzw. Zweig `1.3.2`), darin eigene `modules/<name>/`
   und `products/<name>/`.
2. Sicherheitsupdate holen: `git fetch` und `git merge v1.3.2.1`. Weil im Sicherheitsupdate nur der Core geändert
   wird und ein Projekt nur `modules/` und `products/` hat, gibt es keine Konflikte.
3. Funktionsversion holen: `git merge v1.3.5`, dann `npm run check` und `pytest` des Projekts.

Der Lizenzserver zieht als Erster um: aus dem Worktree der WebSuite auf einen Klon von `websuite-io/modulstack`
v1.3.2, sein Repository bleibt privat. Was dabei hakt (fehlende Dateien in der Kopie, Pfade auf
die WebSuite), wird im Core behoben. Erst wenn der Lizenzserver so läuft und ein Sicherheitsupdate geholt hat,
gilt der Weg als fertig.

### 5. Zusage nach außen

Erst wenn 1 bis 4 gebaut sind, ändern sich `SECURITY.md` (WebSuite und `core/legal/SECURITY.md`, Abschnitt
„Unterstützte Fassungen“: 12 Monate je Version) und die Doku zu den Kanälen
([Update-Kanäle](../v1-3/kanaele.md)). Vorher würde die Seite etwas zusagen, das der Update-Weg nicht kann.

## Erledigt

Erledigt (12.11.2026), Stufe 1, vorgezogen und ohne EGM-Prüfung (entschieden am 12.11.2026, damit 1.3.2 als
1.3.2.1 öffentlich werden konnte): `channels.py` und `channels.rs` (`parse` mit `p`), `update.sh` und `update.rs`,
`activation.py` (`parse_version` mit vier Stellen), `release.mjs` (`newestVersion`), `mkdocs_hooks.py`
(„Aktuelle Version“). Tests: gleiche Fälle in Python und Rust, der Zufallsvergleich in `test_update_tool.py` mit
vierter Stelle, `requires_core` und das Release-Werkzeug. `package.json` bleibt `1.3.2`.

Abweichungen vom Plan: Das Sicherheitsupdate lief über den normalen Weg aus `main` (Beta, Business, Community),
nicht über einen Zweig `wartung/1.3.2` – den gibt es erst mit Stufe 2. Server mit v1.3.2 erkennen v1.3.2.1 nicht
von selbst; einmal von Hand aktualisieren.

## Reihenfolge

| Stufe | Was | Abhängig von |
|---|---|---|
| 1 | Die vierte Stelle in Python, Rust, JavaScript, mit gemeinsamen Testfällen | – |
| 2 | `release -- security-fix`, Zweige `wartung/`, Zweige in der Kopie des Core | 1 |
| 3 | Linie halten im Update-Dienst, Ende einer Linie aus dem Release | 1 |
| 4 | Lizenzserver auf `websuite-io/modulstack` v1.3.2, Doku „Ein eigenes Projekt“ | Release v1.3.2 der Kopie |
| 5 | Probe: ein Sicherheitsupdate `1.3.2.1` (etwa ein Paket mit Lücke) auf den Lizenzserver holen | 2, 3, 4 |
| 6 | `SECURITY.md` und Kanäle sagen 12 Monate zu | 5 |

## Offene Fragen

- **Wer pflegt wie viel?** Bei einer Version im Monat sind bis zu zwölf Linien gleichzeitig offen; jeder Fix
  muss in jede passen. Bleibt es dabei, oder wird aus „12 Monate“ später „12 Monate, höchstens die letzten N“?
- **Pakete mit Lücke:** Eine sichere Fassung eines npm- oder pip-Pakets kann eine neue Hauptversion brauchen, die
  für die alte Linie zu groß ist. Dann: Fassung pinnen und den Fehler abfangen, oder die Linie vorzeitig beenden
  (mit Hinweis in der App)?
- **Module der WebSuite:** Server der WebSuite aktualisieren Core und Module zusammen. Gilt „Linie halten“ für
  die ganze WebSuite (Module derselben Version mit Fixes) oder nur für eigene Projekte auf dem Core?
- **Datenbank:** Darf ein Sicherheitsupdate eine Migration haben, wenn die Lücke es braucht? Vorschlag: ja, wenn
  sie nur hinzufügt (neue Spalte, neuer Index) und beim Zurück auf `X.Y.Z` nichts bricht.

## Risiken

| Risiko | Was dagegen hilft |
|---|---|
| Ein Fix landet in `main`, aber nicht in einer gepflegten Linie | `release -- security-fix` listet Commits „Sicherheit: …“ aus `main` seit dem Tag der Linie, die im Zweig fehlen, und bricht ab |
| Eine alte Linie wird von selbst auf eine neue Funktionsversion gehoben | „Linie halten“ ist eine Regel im Update-Dienst mit Test, nicht nur in der Oberfläche |
| Vier Stellen werden irgendwo nicht erkannt und als „keine Version“ verworfen | gemeinsame Testfälle für alle drei Sprachen; `npm run check` sucht neue Muster `\d+\.\d+\.\d+` ohne die gemeinsame Regel |
| Ein Sicherheitsupdate enthält mehr als den Fix | die Freigabe nimmt nur Commits „Sicherheit: …“ an |
