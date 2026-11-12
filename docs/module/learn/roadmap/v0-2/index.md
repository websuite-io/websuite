# Learn 0.2 — Wissen

**Status:** ○ geplant. Braucht [Learn 0.1](../v0-1/index.md) und [Core 1.3.11](../../../../roadmap/v1-3-11/index.md)
(Blockeditor, Volltext als Baustein). Konzept: [Wissen in Learn](../../wissen.md).

| Punkt | Status |
|---|---|
| Artikel (`learn_article`): im Blockeditor schreiben, Kategorie, Entwurf/veröffentlicht, Freigabe an Gruppen, Revision mit Konflikt | ○ |
| Seite **Wissen**: Suche mit Filter nach Quelle, Art und Datum; Treffer mit Quelle, Adresse, Stand und Stelle | ○ |
| Volltext über Artikel und Einträge (PostgreSQL `tsvector`, `pg_trgm`); `register_search` – Treffer in ⌘K | ○ |
| Quellen (`learn_source`, `learn_entry`, `learn_chunk`), Abgleich als Zeitplan mit Cursor und Fehlerstand je Quelle | ○ |
| Erweiterung **`learn.bookstack`**: Verbindungsart, Bücher wählen, Seiten einlesen, Rollen beachten, „In BookStack öffnen“ | ○ |
| Werkzeuge `wissen_suchen`, `wissen_lesen`, `artikel_entwurf` (Entwurf, ändernd) – im MCP-Server und im KI-Chat | ○ |
| Einrichten unter Learn → Einstellungen → Quellen; Onboarding: Quelle verbinden, Artikel schreiben | ○ |
| Tests: niemand sieht mehr als freigegeben (auch nicht über MCP, ⌘K, Auszüge), Quelle aus heißt aus, Entzug entfernt Einträge, BookStack gegen einen Probe-Server | ○ |

**Fertig, wenn** eine berechtigte Person BookStack anbindet, Seiten findet und öffnet; wer keine Freigabe hat, weder
Titel noch Auszug sieht; ein Programm über MCP Wissen sucht und Adressen der Quellen bekommt.
