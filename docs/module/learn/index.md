# Learn

**Aktuelle Version:** v0.1.0 (Beta)

**Status:** 🚧 0.1 gebaut ([Bauplan 0.1](roadmap/v0-1/bauplan.md), [So geht’s](hilfe.md)) · **Art:** App (`/learn`) · **Repository:** das der WebSuite
([ein Repository](../../roadmap/v1-3-9/index.md))

Ein Lernsystem: Lerninhalte gegliedert anlegen, veröffentlichen und durcharbeiten. Die
Gliederung folgt der LearningSuite, der Editor arbeitet wie Notion mit `/` und hat eine
Blockpalette wie Elementor. Was geplant ist: [Roadmap](roadmap/index.md). **Entschieden am 6.11.2026:** Learn ist ein eigenes Modul, [Frappe Learning](roadmap/frappe-learning.md) die Vorlage für den Funktionsumfang (kein Code übernommen). Aus häufigen Fragen im Team entstehen Lektionen ([Fragen im Team und Wissen daraus](../tickets/roadmap/v1-0/wissen.md)). **Entschieden am 8.11.2026:** Learn ist auch die **Wissensdatenbank** der WebSuite – eigene Artikel und Wissen aus BookStack, Nextcloud, ERPNext, Helpdesk und Forgejo, für Menschen, den KI-Chat und Programme über MCP ([Wissen in Learn](wissen.md)).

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

Vier Stufen, **entschieden am 11.11.2026**:

| Stufe | Was | Tabelle |
|---|---|---|
| Akademie | oberster Behälter eines Lernbereichs, etwa „WebSuite-Akademie" | `learn_academy` |
| Kurs | ein Kurs darin, etwa „Grundlagen"; hier wird freigegeben, wer ihn sieht | `learn_course` |
| Modul | ein geordnetes Kapitel eines Kurses, etwa „Einführung" | `learn_module` |
| Lektion | die kleinste Lerneinheit: Text, Video, Medien, Checklisten, später Quiz | `learn_lesson` |

Das ist ein Datenmodell **in** Learn, nicht der Aufbau von modulstack.app (so auch im
[White Paper](../../index.md#module)). „Modul“ heißt hier immer **Modul eines Kurses**; im Code steht es nur als
`learn_module`/`LearnModule`, nie allein als `Module`, damit es nicht mit den Modulen der WebSuite verwechselt wird.

**Wer sieht was** (entschieden am 11.11.2026): **Freigabe je Kurs** über das Teilen mit Gruppen des Core – „lesen“
heißt lernen, „bearbeiten“ heißt mitschreiben. Akademien und Kurse legt an, wer das Recht `learn.author` hat. Lernende
sehen nur veröffentlichte Lektionen freigegebener Kurse; die Akademie zeigt nur die Kurse, die das Konto sehen darf.
Einzelheiten: [Bauplan 0.1](roadmap/v0-1/bauplan.md#rechte-im-einzelnen).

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
│ H1: Titel der Lektion                │  │ Titel des Moduls       │
│                                      │  │ ┌────┐ Lektion         │
│ Blöcke der Lektion                   │  │ │Bild│ Kurztext        │
│ (Text, Video, Hinweis, Checkliste …) │  │ └────┘                 │
│                                      │  │ ┌────┐ Lektion  ◀ hier │
│                                      │  │ │Bild│ Kurztext        │
│                                      │  │ └────┘ …               │
│                                      │  │ ‹ voriges   nächstes › │
└──────────────────────────────────────┘  └────────────────────────┘
```

- **Links, breit:** der Titel der Lektion und ihre Blöcke.
- **Rechts, schmaler:**
  - der Titel des Moduls;
  - eine Karte je Lektion des Moduls mit Vorschaubild, Titel und Kurztext; die aktuelle ist
    hervorgehoben;
  - darunter „voriges Modul" und „nächstes Modul".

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
| `learn_academy` | Titel, Slug, Position |
| `learn_course` | Akademie, Titel, Position, freigegebene Gruppen |
| `learn_module` | Kurs, Titel, Position |
| `learn_lesson` | Modul, Position, Stand, Inhalt als JSON (Format des Blockeditors), Revision |
| `learn_progress` | Konto, Lektion, abgeschlossen am |

Medien laufen über die Ablage des Core ([Medien im Core](../../roadmap/v1-3-11/medien.md), entschieden am 11.11.2026),
nicht über eine eigene Tabelle `LearnMedia`. Die Reihenfolge innerhalb einer Stufe hält der Server.

Felder, Endpunkte und Rechte im Einzelnen: [Bauplan 0.1](roadmap/v0-1/bauplan.md).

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
| Medien mit Django Storage, S3 | heute hat nur Skript eine eigene Ablage (`modules/scripts/backend/media.py`, mit `X-Accel-Redirect`); gemeinsam wird sie mit [Medien im Core](../../roadmap/v1-3-11/medien.md) (Core 1.3.11), S3 später |
| PostgreSQL bevorzugt | kommt mit dem Server ([Core 1.1](../../roadmap/v1-1/index.md)); bis dahin SQLite |
| Tiptap als Kandidat | **gestrichen** durch die Aktualisierung: eigener Blockeditor im Core |
| shadcn-svelte, Bits UI | vorhanden in `core/frontend/design/ui/`; es gelten die [Designrichtlinie](../../frontend/designrichtlinie.md) (`AppSidebarLayout` für Manager, keine Karte in einer Karte) und [Sprachen](../../frontend/sprachen.md) |
| „Lektion" als Lernen | das Modul [Skript](../skript/index.md) lernt Verkaufsskripte auswendig. Das ist etwas anderes, aber beide könnten später den Fortschritt teilen |

## Offen

Vor Tabellen und Verträgen zu entscheiden (das Konzept verlangt es ausdrücklich):

- ~~Gliederung und Namen der Stufen~~ – entschieden am 11.11.2026: **Akademie → Kurs → Modul → Lektion**
  ([Gliederung](#gliederung)).
- ~~Wer sieht was~~ – entschieden am 11.11.2026: **Freigabe je Kurs** an Gruppen.
- ~~Medien~~ – entschieden am 11.11.2026: zuerst die **Ablage im Core** ([Medien im Core](../../roadmap/v1-3-11/medien.md)).
- **Einbettungen:** welche Anbieter (YouTube, Vimeo, Nextcloud)?
- **Verhältnis zur [Software-Dokumentation](../software-doku/index.md):** Die plant AFFiNE und
  LearningSuite einzubinden. Ersetzt Learn dort die LearningSuite, oder bleiben beide? Mit [Wissen in Learn](wissen.md) kann AFFiNE auch eine Quelle werden.
