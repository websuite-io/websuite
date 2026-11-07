# Learn

**Status:** ○ geplant · noch kein Code · **Art:** App (`/learn`) · **Repository:** das der WebSuite
([ein Repository](../../roadmap/v1-3-9/index.md))

Ein Lernsystem: Lerninhalte gegliedert anlegen, veröffentlichen und durcharbeiten. Die
Gliederung folgt der LearningSuite, der Editor arbeitet wie Notion mit `/` und hat eine
Blockpalette wie Elementor. Was geplant ist: [Roadmap](roadmap/index.md). **Entschieden am 6.11.2026:** Learn ist ein eigenes Modul, [Frappe Learning](roadmap/frappe-learning.md) die Vorlage für den Funktionsumfang (kein Code übernommen). Aus häufigen Fragen im Team entstehen Lektionen ([Fragen im Team und Wissen daraus](../tickets/roadmap/v1-0/wissen.md)).

**Quelle:** das Konzept „LEARN – Konzept & technische Spezifikation" mit der „Verbindlichen
Aktualisierung ModulStack Core + Learn" vom 18. Oktober 2026 (PDF, 9 Seiten). Es liegt nur
lokal, nicht im Repository. Die Aktualisierung geht dem übrigen Konzept vor, vor allem bei Tiptap und dem
Editor. Die Wireframes darin sind Richtung, keine pixelgenaue Vorlage.

## Ziele

- Lerninhalte gegliedert anlegen, ordnen, veröffentlichen und durcharbeiten.
- Autoren brauchen kein Markdown. Markdown lässt sich trotzdem importieren und exportieren.
- Verwalten, Schreiben und Lernen sind getrennte Ansichten: **Manager**, **Editor** und
  **Player**.
- Der Editor gehört **nicht** zu Learn, sondern zum Core, damit ihn jedes Modul nutzen kann
  ([Blockeditor](../../roadmap/v1-3-2/blockeditor.md)).

## Gliederung

Vier Stufen, vorläufig. Die endgültige Gliederung reicht der Auftraggeber noch nach:

| Stufe | Was |
|---|---|
| App | oberster Behälter eines Lernbereichs, etwa „Websuite" |
| Modul | ein Kursbereich darin, etwa „Grundlagen" |
| Sektion | ein geordnetes Kapitel eines Moduls, etwa „Einführung" |
| Lektion | die kleinste Lerneinheit: Text, Video, Medien, Checklisten, später Quiz |

Das ist ein Datenmodell **in** Learn, nicht der Aufbau von modulstack.app (so auch im
[White Paper](../../index.md#module)). Die Wörter **App** und **Modul** bedeuten in
modulstack.app aber schon etwas anderes. Vor den Tabellen muss deshalb entschieden werden, wie die
Stufen heißen ([Offen](#offen)).

## Manager

- **Baum** mit Auf- und Zuklappen, Suche und Brotkrumen. Jede Stufe zeigt, wie viele Einträge
  darunter liegen, eine Lektion zeigt ihren Stand („Veröffentlicht").
- **Reihenfolge** per Ziehen. Gespeichert wird sie am Server.
- **Anlegen, umbenennen, duplizieren, archivieren, löschen**, Löschen nur nach Rückfrage.
- **Stand** Entwurf oder veröffentlicht, später auch zu einem festen Zeitpunkt.
- **Rollen:** Admin, Autor, Lernender. Geprüft wird am Server.

## Editor

Ein Editor mit Blockpalette, Schreibfläche und bei Bedarf Einstellungen rechts. Am Handy
klappen die Seitenleisten ein. Der Editor selbst kommt aus dem Core
([Blockeditor](../../roadmap/v1-3-2/blockeditor.md)). Learn meldet dort nur eigene Blöcke an,
etwa später das Quiz.

- **`/`** öffnet ein Suchmenü der Blöcke. Mit `/todo` bleibt nur die Checkliste übrig.
  Pfeiltasten wählen, Enter fügt ein, Escape schließt.
- Blöcke kommen über **`/`**, den **Plus-Knopf** oder durch **Ziehen aus der Palette**. Alle
  drei Wege erzeugen denselben Block.
- Jeder Block hat einen **Griff** zum Verschieben und Aktionen zum Duplizieren, Löschen und
  Verschieben, auch ohne Maus.
- **Automatisch speichern** mit Verzögerung und Meldung. Bearbeiten zwei gleichzeitig, wird
  das erkannt, statt dass einer still überschreibt.
- **Blöcke im ersten Wurf:**
  - Text: Absatz, Überschrift H1–H3, Aufzählung, nummerierte Liste, Checkliste,
    Zitat/Hinweis, Trennlinie;
  - Verweise: Link/Knopf;
  - Medien: Bild, Datei/Anhang, Video, Audio, Einbettung.

  Später kommen Quiz, Code, Tabelle und Zertifikat.
- **Bedienung ohne Maus:** Fokusreihenfolge, Tastatur, ARIA-Rollen, Rückgängig und
  Wiederholen, Kopieren und Einfügen. Am Handy gibt es eine Alternative zum Ziehen.

## Lektion lernen

**Verbindliches Wireframe** aus der Aktualisierung vom 18.10.2026 (ersetzt die Anordnung mit
dem Kursbaum links aus dem ersten Konzept):

```
┌──────────────────────────────────────┐  ┌────────────────────────┐
│ H1: Titel der Lektion                │  │ Titel der Sektion      │
│                                      │  │ ┌────┐ Lektion         │
│ Blöcke der Lektion                   │  │ │Bild│ Kurztext        │
│ (Text, Video, Hinweis, Checkliste …) │  │ └────┘                 │
│                                      │  │ ┌────┐ Lektion  ◀ hier │
│                                      │  │ │Bild│ Kurztext        │
│                                      │  │ └────┘ …               │
│                                      │  │ ‹ vorherige  nächste › │
└──────────────────────────────────────┘  └────────────────────────┘
```

- **Links, breit:** der Titel der Lektion und ihre Blöcke.
- **Rechts, schmaler:**
  - der Titel der Sektion;
  - eine Karte je Lektion der Sektion mit Vorschaubild, Titel und Kurztext; die aktuelle ist
    hervorgehoben;
  - darunter „vorherige Sektion" und „nächste Sektion".

  Bei langen Lektionen darf die rechte Spalte mitlaufen (sticky).
- **Am Handy** steht die Navigation unter dem Inhalt oder klappt ein.
- Aus dem ersten Konzept bleibt:
  - „als abgeschlossen markieren", vorherige/nächste Lektion und eine Fortschrittsanzeige;
  - Downloads einer Lektion;
  - optional ein Inhaltsverzeichnis der Lektion.

  Der Fortschritt gehört dem Lernenden und liegt getrennt von den Inhalten.

## Daten

Ein Vorschlag aus dem Konzept, angepasst an modulstack.app: Tabellenpräfix `learn_`,
django-ninja statt Django REST Framework, Routen unter `/api/learn/`.

| Tabelle | Felder (Auswahl) |
|---|---|
| `learn_app` | Titel, Slug |
| `learn_module` | App, Position |
| `learn_section` | Modul, Position |
| `learn_lesson` | Sektion, Position, Stand, Inhalt als JSON (Format des Blockeditors), Revision |
| `learn_progress` | Konto, Lektion, abgeschlossen am |

Medien laufen über die Ablage des Core ([Medien im Core](../../roadmap/v1-3-2/index.md#medien-im-core)),
nicht über eine eigene Tabelle `LearnMedia`. Die Positionen innerhalb einer Stufe sind
eindeutig, das sichert der Server.

| Endpunkt | Was |
|---|---|
| `GET /api/learn/apps/<id>/tree` | die Gliederung, nur was das Konto sehen darf |
| `POST`/`PATCH`/`DELETE` je Stufe | anlegen, ändern, löschen |
| `PATCH /api/learn/lessons/<id>/content` | Inhalt mit Revision, bei Konflikt 409 |
| `PUT /api/learn/lessons/<id>/progress` | Fortschritt des angemeldeten Kontos |

## Sicherheit

- Rechte an **jedem** Endpunkt, nicht nur in der Oberfläche. Lernende sehen nur
  Veröffentlichtes und was für sie freigegeben ist.
- Uploads mit Prüfung von Typ und Größe, Kennungen, die man nicht erraten kann. Private
  Medien werden nie öffentlich ausgeliefert.
- Importiertes HTML und Markdown wird bereinigt. Kein XSS über Texte, Adressen oder
  Einbettungen. Eingebettet wird nur von zugelassenen Anbietern.
- Videos: HTML5. Für große Dateien später Umwandlung (HLS) und Vorschaubilder im Hintergrund.

## Wie es zu modulstack.app passt

Abgeglichen mit dem Stand vom 18. Oktober 2026:

| Konzept | In modulstack.app |
|---|---|
| Django REST Framework | **django-ninja**, Router mit `register_router()` |
| Rollen Admin, Autor, Lernender | Gruppen aus [Rollen und Gruppen](../../roadmap/v1-3/index.md#rollen-und-gruppen) (lokal oder aus Libre Workspace); Admin ist `is_staff` |
| Medien mit Django Storage, S3 | heute hat nur Skript eine eigene Ablage (`modules/scripts/backend/media.py`, mit `X-Accel-Redirect`); gemeinsam wird sie mit [Core 1.3.2](../../roadmap/v1-3-2/index.md#medien-im-core) |
| PostgreSQL bevorzugt | kommt mit dem Server ([Core 1.1](../../roadmap/v1-1/index.md)); bis dahin SQLite |
| Tiptap als Kandidat | **gestrichen** durch die Aktualisierung: eigener Blockeditor im Core |
| shadcn-svelte, Bits UI | vorhanden in `core/frontend/design/ui/`; es gelten die [Designrichtlinie](../../frontend/designrichtlinie.md) (`AppSidebarLayout` für Manager, keine Karte in einer Karte) und [Sprachen](../../frontend/sprachen.md) |
| „Lektion" als Lernen | das Modul [Skript](../skript/index.md) lernt Verkaufsskripte auswendig. Das ist etwas anderes, aber beide könnten später den Fortschritt teilen |

## Offen

Vor Tabellen und Verträgen zu entscheiden (das Konzept verlangt es ausdrücklich):

- **Die endgültige Gliederung** reicht der Auftraggeber nach. Bleibt es bei vier Stufen?
- **Namen der Stufen:** „App" und „Modul" sind in modulstack.app belegt. Im Code und in der
  Oberfläche wären etwa **Bereich → Kurs → Kapitel → Lektion** eindeutiger. Die Tabellen
  hießen dann `learn_area`, `learn_course`, `learn_chapter` und `learn_lesson`.
- **Wer sieht was:** reichen Gruppen je App bzw. Bereich, oder braucht es Freigaben je Kurs
  („optionale Kursfreigaben" aus Phase 3)?
- **Medien:** Ablage im Core zuerst (Core 1.3.2), oder in Learn beginnen und später umziehen?
- **Einbettungen:** welche Anbieter (YouTube, Vimeo, Nextcloud)?
- **Verhältnis zur [Software-Dokumentation](../software-doku/index.md):** Die plant AFFiNE und
  LearningSuite einzubinden. Ersetzt Learn dort die LearningSuite, oder bleiben beide?
