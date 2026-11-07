# Kampagnen 0.4.1 — Auswerten mit Recht

**Status:** ✅ fertig (22.10.2026). Braucht [Core 1.3](../../../../roadmap/v1-3/index.md) (Rechte der
Module).

## Neu in dieser Version

- **Sicherheit:** **Auswertung nur mit Recht:** Übersicht, Herkunft je Lead und Weg des Leads sieht nur, wer das Recht „Kampagnen: auswerten“ hat – Administratoren immer, andere Konten, wenn ein Administrator es unter Einstellungen → Gruppen vergibt.
- **Geändert:** **Hinweis ohne Recht:** ohne dieses Recht zeigen die Seiten der Kampagnen einen Hinweis, und am Lead im CRM fehlen Herkunft und Weg.

Aus dem [Sicherheits-Review vom 21.10.2026](../../../../roadmap/v1-3/index.md#sicherheits-review-vom-21102026),
entschieden am 22.10.2026: bisher sah jedes Konto mit Zugang zum Modul, über welche Seiten, Kampagnen
und Klick-Kennungen eine Person kam — personenbezogene Daten, die nicht jeder im Team braucht.

| Punkt | Status |
|---|---|
| Recht `kampagnen.analytics` angemeldet (`apps.py`), Vorgabe nur Administratoren | ✅ |
| `GET /api/kampagnen/overview` und `GET /api/kampagnen/journey/{lead}` (Erweiterung Umami) prüfen es | ✅ |
| Tabelle `kampagnen_attributions` mit `read_right` — gilt für `/api/db`, MCP und die Kontosicherung | ✅ |
| Oberfläche: Hinweis statt Übersicht und Liste, am Lead nichts — ohne Anfragen, die scheitern | ✅ |
| Spalten Kampagne und Medium in der Lead-Liste des CRM (erster Kontakt) bleiben für alle sichtbar | — so gewollt: sie gehören zum Lead |

Tests: `test_auswerten_nur_mit_recht`, `test_weg_nur_mit_recht`; im Browser mit einem Konto ohne Recht
geprüft (Hinweis, keine 403 in der Konsole).
