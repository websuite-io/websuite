# Doku 1.0 — Hilfe dort, wo man sie braucht

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Hilfe-Verweise in `register()`). Enthält, was
für 0.2 vorgesehen war ([Roadmap](../index.md)).

**Heute (0.1.0):** die gebaute Doku im iFrame, nur für Angemeldete, Seite direkt über `?seite=`.
Die Doku ist heute vor allem für Entwickler geschrieben; jedes Modul braucht für
seine 1.0 eine Hilfe für Nutzer — diese App ist der Ort dafür.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Hilfe für Nutzer getrennt von der Entwickler-Doku:** eigener Bereich je Modul („So geht's“), die App zeigt nur ihn, Entwickler-Seiten nur für Administratoren | 2 Tage | ○ |
| **Hilfe am Ort:** „?“ in der Kopfzeile öffnet die Seite des aktuellen Moduls (Verweis aus `register()`) | 1 Tag | ○ |
| **Suche** in der App (Suchindex von MkDocs) | ½ Tag | ○ |
| **Englisch:** Nutzer-Hilfe auf Englisch (i18n-Plugin von MkDocs), Sprache folgt dem Konto | 2 Tage + Texte | ○ |
| **„Was ist neu“** verlinkt auf die Versionsseiten | ¼ Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`doku.eigene`**: eigene Seiten des Kunden (Abläufe, Ansprechpartner) neben der Hilfe — oder Verweis auf [Software-Dokumentation](../../../software-doku/index.md) | 1½ Tage | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Tests:** nur Angemeldete (`core/backend/platform/test_docs_view.py`), `?seite=` nur auf eigene Seiten (kein offener Weiterleiter: `docsStart`, `tabHref` mit Vitest). Erledigt: 30.10.2026 | ½ Tag | ✅ |
| **Handy:** iFrame bei 390 px ohne doppelte Leisten | ¼ Tag | ○ |

**Aufwand bis 1.0:** etwa 1½ Wochen, ohne die Texte der Module.

**Fertig, wenn** jedes Modul mit „?“ zu seiner Nutzer-Hilfe führt, auf Deutsch und Englisch, und
die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
