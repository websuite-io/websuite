# Frappe Learning als Vorlage

**Status:** Entscheidung vom 6.11.2026: **Learn bleibt ein eigenes Modul** der WebSuite. Von Frappe
Learning (früher Frappe LMS) übernehmen wir das **Konzept und das Datenmodell als Orientierung**,
**keinen Code**. Bis Learn steht, bleibt die Kachel [`frappe.lms`](../../frappe/roadmap/v0-2/index.md)
ein Weg für Kunden, die Frappe schon betreiben.

**Quelle:** das Repository [frappe/lms](https://github.com/frappe/lms) (Zweig `develop`), gelesen am
6.11.2026: README und die JSON-Beschreibungen von LMS Course, Course Chapter, Course Lesson, LMS Quiz,
LMS Enrollment und LMS Course Progress. Die vollständige Liste aller Doctypes wurde nicht gelesen;
Angaben dazu sind unvollständig.

## Warum keinen Code übernehmen

| Frage | Antwort |
|---|---|
| Lizenz | Frappe Learning steht unter AGPL-3.0, wie die WebSuite – der Code dürfte rechtlich übernommen werden |
| Technik | Backend ist das Frappe Framework (Python, eigener ORM mit „Doctypes“), Frontend Frappe UI (Vue). Die WebSuite nutzt Django/django-ninja und Svelte – nichts davon lässt sich einfügen, jede Zeile wäre eine Übersetzung |
| Pflege | Eine Übersetzung wäre ein eigener Zweig, der den Änderungen von Frappe hinterherliefe |
| Gestaltung | Die Oberfläche muss zur [Designrichtlinie](../../../frontend/designrichtlinie.md) passen (`AppSidebarLayout`, Blockeditor des Core) |
| Zusammenspiel | Learn soll mit Tickets (Fragen → Lektion), Rollen und Gruppen, Skript und Medien im Core zusammenarbeiten – das gibt es in Frappe nicht |

Darum: **Begriffe, Aufbau und Funktionsumfang als Vorlage**, eigene Tabellen und eigene Oberfläche.

## Was wir übernehmen

| Frappe Learning | Was es kann | In Learn | Version |
|---|---|---|---|
| **Kurs → Kapitel → Lektion** (drei Ebenen) | Gliederung; Kapitel als Gruppe von Lektionen | ja – mit **Bereich** als Stufe darüber (bei Frappe die Kategorie): Bereich → Kurs → Kapitel → Lektion | [0.1](v0-1/index.md) |
| **Kurs-Felder:** Kurzbeschreibung, Bild, Tags, Kategorie, verwandte Kurse, Lehrende | Karte im Katalog | ja | 0.1 |
| **Stand des Kurses:** in Arbeit, in Prüfung, freigegeben; `veröffentlicht`, `veröffentlicht am` | Freigabeweg | ja – Entwurf, Prüfung, veröffentlicht, auch zu einem Zeitpunkt | 0.1 / [0.3](index.md) |
| **Pflichtreihenfolge** (`enforce_lesson_completion`) und **Selbstlernen aus** (`disable_self_learning`) | Lektionen nur der Reihe nach; Kurse nur auf Zuweisung | ja – als Schalter am Kurs | 0.2 |
| **Lektion:** Text, YouTube-Video, `Vorschau erlaubt` (ohne Anmeldung), Notizen für Lehrende | Inhalt und Hilfe für Autoren | ja – Inhalt im Blockeditor des Core, Vorschau und Notiz für Autoren | 0.1 |
| **Fortschritt** je Lektion und Konto (vollständig, teilweise, offen) und **Einschreibung** mit Prozent und aktueller Lektion | wer ist wo | ja – `learn_progress`; Einschreibung wird „Zuweisung“ | 0.1 / 0.2 |
| **Zuweisung** an Gruppen | Pflichtschulung für ein Team | ja – über [Rollen und Gruppen](../../../roadmap/v1-3/index.md#rollen-und-gruppen) statt einzeln einschreiben; ersetzt Frappes „Batches“ zum Teil | 0.2 |
| **Quiz:** Einzel-, Mehrfachauswahl, offene Frage; Bestehensgrenze, Versuche, Dauer, Mischen, Anzeige der Lösung, Verlauf der Abgaben | Wissenstest | ja – als Block im Editor | 0.2 |
| Quiz: **Minuspunkte, zeitliche Planung** (Start/Ende) | strengere Prüfung | später | 0.3 |
| **Aufgaben** (Abgabe als Datei) mit **Bewertung durch Prüfer** | praktische Prüfung | ja | 0.3 |
| **Zertifikat:** eingebaute oder eigene Vorlage, nach bestandener Prüfung | Nachweis | ja – als Block und Vorlage | 0.3 |
| **Lernstatistik** je Kurs und Lektion | Wo hängen Leute? | ja | 0.2 |

## Was wir nicht übernehmen

| Frappe Learning | Warum nicht |
|---|---|
| **Live-Klassen und Batches** (Zoom aus der App) | gedacht für Kursanbieter; wir lösen Gruppen über Rollen und Gruppen, Termine später über Nextcloud Talk |
| **Bezahlung** (Kurspreise, bezahltes Zertifikat, `payments`) | Learn ist für eigene Mitarbeiter und Kunden, kein Verkauf |
| **Proctoring** (Verstöße beim Quiz zählen) | greift in die Privatsphäre ein; erst auf Wunsch eines Kunden und mit Betriebsrat |
| **SCORM-Pakete** | Standard für fremde Kursinhalte; erst, wenn ein Kunde sie verlangt |
| **Frappe-eigene Rollen, Doctypes, Benutzer** | stattdessen Konten, Gruppen und Rechte des Core |

## Was Learn besser machen soll als Frappe

- **Aus einer Frage wird eine Lektion:** der Weg [Fragen im Team und Wissen daraus](../../tickets/roadmap/v1-0/wissen.md)
  füllt eine Lektion mit den Antworten zu einem Thema vor. Das hat Frappe nicht.
- **Ein Blockeditor** (Notion-Art mit `/`) statt Markdown und Textfeld; Autoren brauchen kein Markdown.
- **Skript üben** kann den Lernstand mit Learn teilen: auswendig Gelerntes zählt als Fortschritt
  einer Lektion (später, siehe [Skript](../../skript/index.md)).

## So gehen wir vor

1. **Funktionsvergleich** (diese Seite) ist die Grundlage für [0.1](v0-1/index.md) bis 0.3; die
   Stufen aus dem Konzept von Learn bleiben, nur die Funktionen werden um die Zeilen oben ergänzt.
2. **Probe vor Code:** Frappe Learning einmal mit der Kachel einrichten und mit dem
   Beispielkurs durchspielen (Kurs, Kapitel, Lektion, Quiz, Zertifikat), um zu sehen, was
   Autoren und Lernende in der Praxis brauchen. Notizen dazu kommen auf diese Seite.
3. **Nichts kopieren, was wir nicht schreiben:** Texte, Bilder und Namen aus Frappe werden nicht
   übernommen; Feldnamen sind unsere eigenen.

## Offen

- **Namen der Stufen:** mit dem Bereich als vierter Stufe passt **Bereich → Kurs → Kapitel →
  Lektion** am besten zu Frappe (Kategorie → Kurs → Kapitel → Lektion) und zu den Wörtern der WebSuite
  (kein „App“, kein „Modul“). Das Konzept spricht von App → Modul → Sektion → Lektion; die Namen
  klären sich vor den Tabellen, siehe [Offen](../index.md#offen).
- **Vollständige Doctype-Liste von Frappe:** noch nicht gelesen (`lms/lms/doctype` im Repository).
  Vor 0.2 nachholen, damit nichts Wichtiges fehlt (Lehrende, Bewertung, Kommentare, Notizen).
