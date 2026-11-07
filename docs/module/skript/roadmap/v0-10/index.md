# Skript 0.10 — Historie

**Status:** ○ geplant. Braucht Core 0.7. Kommt, nachdem sich die Daten dafür seit
[Skript 0.7](../v0-7/index.md#script_version-an-den-übungsversuchen) angesammelt haben.

| Punkt | Status |
|---|---|
| [Historie, Schritte 2–8](#historie-schritte-28) | ○ |

## Historie, Schritte 2–8

Eigene Seite: [Historie](historie.md). Schritt 1 ist nach
[0.7](../v0-7/index.md#script_version-an-den-übungsversuchen) vorgezogen; die übrigen sieben
bauen darauf auf — Sitzungen als reine Funktion, eine Seite `/history`, Filter,
Zuverlässigkeit über die Zeit, Fassungen gegeneinander, Speicherübersicht, Aufräumregeln.

Die Schritte 6 und 8 hängen an zwei offenen Fragen, siehe
[Entscheidungen](../index.md#entscheidungen-die-noch-fallen-müssen).

## Funktionen als Erweiterungen

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Was nicht jeder Kunde braucht, wird eine Erweiterung, die man in den Einstellungen des Moduls abschaltet. Geprüft am selben Tag; die Core-Voraussetzungen (eigene Seiten, `depends_on` für Erweiterungen) stehen seit [Core 1.3](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul).

| Punkt | Status |
|---|---|
| **`scripts.whisper`**: Spracherkennung im Browser mit Whisper (großer Download, `@huggingface/transformers`); ohne sie gilt die Erkennung des Browsers. Braucht einen Platz für Erkenner in den Übungsseiten | ✅ |
| **`scripts.word`**: Word-Import und -Export (`jszip`, `@xmldom/xmldom`) | ✅ |

Erledigt: mit [0.12](../v0-12/index.md) vorgezogen (28.10.2026) — beide Erweiterungen mit Plätzen im Modul, siehe [Skript 1.0](../v1-0/index.md#stand-am-28102026).
