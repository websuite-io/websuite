# Desktop 0.3 — Links und Support als Erweiterung

**Status:** ✅ fertig (21.10.2026). Braucht Core 1.3 ([Erweiterungen im Modul](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul)).

## Neu in dieser Version

- **Geändert:** **Links und Support abschaltbar:** Links und Support in der Kopfzeile sind eine Erweiterung. Wer sie nicht braucht, schaltet sie unter Einstellungen → Module ab; „Fehler melden“ bleibt im Kontomenü.

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Nicht jede Installation zeigt Links und Support in der
Kopfzeile. Sie werden eine Erweiterung, die man abschaltet.

| Punkt | Aufwand | Status |
|---|---|---|
| **`desktop.support`**: Knopf „Support“, Dialog, `/api/desktop/footer`; Tabelle `desktop_footer` zieht mit `SeparateDatabaseAndState` um (das `db_table` steht schon fest) | ½ Tag | ✅ |
| Platz in `HeaderEnd` für Beiträge von Erweiterungen | Stunden | ✅ |

**Erledigt:** `Footer` gehört der App `desktop_support` (`desktop.0002`, `desktop_support.0001`,
nur Zustand von Django), die Tabelle `desktop_footer` bleibt - geprüft gegen PostgreSQL 17 und
SQLite mit einer bestehenden Zeile. Die Adresse `/api/desktop/footer` ist unverändert; der
Footer-Import im Server-Modul spricht nur über sie.

Bleibt im Modul: Fenster, Taskleiste, Andocken, Fensterarten.
