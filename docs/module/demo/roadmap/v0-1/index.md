# Demo 0.1 — Demo-Daten und Zurücksetzen

## Neu in dieser Version

- **Neu:** **Neues Modul Demo:** Eine zweite Installation zum Vorführen – mit einem Klick Beispieldaten in allen Modulen erzeugen und alles wieder zurücksetzen.
- **Neu:** **Nachts zurücksetzen:** Die Demo setzt sich einmal je Nacht zur gewählten Stunde zurück.
- **Neu:** **Demo-Zugänge:** Administrator, Team-Konto und Kunden-Portal-Zugänge mit Passwort; auf Wunsch auf der Anmeldeseite sichtbar.
- **Neu:** **Hinweis in der Kopfzeile:** „Demo – Daten werden nachts zurückgesetzt“ auf jeder Seite einer Demo.
- **Geändert:** **Demo-Konten dürfen nur in den Daten arbeiten:** Einstellungen, Module, Schlüssel und Passwörter bleiben auf einer Demo gesperrt; die Anmeldeseite zeigt keinen Administrator mehr. Eingerichtet wird die Demo mit einem eigenen Konto (`createsuperuser`).
- **Geändert:** **Ergebnisse in Ihrer Sprache:** Was die Demo je Modul angelegt hat („30 Organisationen, davon 9 Kunden“), steht in der englischen Oberfläche auf Englisch.
- **Behoben:** **Kunden-Portal-Anmeldung der Demo:** Die Zugänge auf der Anmeldeseite (etwa `kunde-demo`) lassen sich eintragen; die Anmeldeseite zeigt sie je Zeile untereinander.
- **Behoben:** **CRM:** Bei Organisationen eines anderen Unternehmens zeigt die Liste den Ansprechpartner auch ohne eigenen Stand.
- **Geändert:** **Zurücksetzen räumt gründlicher auf:** auch Schlüssel, Sitzungen, Links, Webhooks, Zusatzfelder, Einstellungen der Unternehmen, hochgeladene Dateien und der Stand der Module.

### Backend

- Anbieter je Modul (`backend/demo.py`, angemeldet mit `register_demo_data`): CRM, Leistungen, Projekte, Tickets, Kampagnen, KPI, Dashboard, Automationen, Skripte, Kunden-Portal.
- Ergebnistexte der Anbieter über `tr_later` (Satz mit Platzhaltern gespeichert, beim Lesen übersetzt: `platform/demo.translated`); Englisch in `messages.py` des Moduls.
- Skripte: vier Stück — ein Telefonskript mit Verzweigung und ein Videoskript (zwei Arten) je Demo-Konto (Administrator, Team).
- Erzeugen und Zurücksetzen nur mit `MODULSTACK_DEMO=1`; sonst 403, Zeitplan `demo.nightly` tut nichts.
- Aktionen nur Administratoren, nur mit Sitzung, frische Anmeldung; Passwörter zufällig.

**Status:** 🚧 Beta. Gewünscht am 27.10.2026. Braucht [Core 1.3.7](../../../../roadmap/v1-3-7/index.md).

| Punkt | Status |
|---|---|
| Anbieter in allen Modulen: erfundene deutsche Daten, fester Zufall, E-Mails nur auf `example.org` | ✅ |
| Zwei Demo-Unternehmen, Konten (Administrator, Team), Zugänge des Kunden-Portals | ✅ |
| Übersicht: Zustand, Erzeugen, Zurücksetzen, Zugänge; Einstellungen: nachts, Anmeldeseite | ✅ |
| Hinweis in der Kopfzeile (`header-start`), Zugänge auf der Anmeldeseite (`login`) | ✅ |
| Schutz: nur mit `MODULSTACK_DEMO=1`, nur Admin, session_only, frische Anmeldung | ✅ |
| Zweite Installation im Container: `WEBSUITE_DEMO=1`, [README](https://forgejo.bit-tag.com/websuite-io/websuite/src/branch/main/products/websuite/docker/README.md) | ✅ |
| Sicherheits-Review 27.10.2026: Demo-Konten gesperrt (Core 1.3.7), kein Admin auf der Anmeldeseite, Zurücksetzen räumt Plattform und Dateien auf | ✅ |
| Prüfen, welche Teile Erweiterungen werden sollten (etwa Anbieter für Frappe-Daten) | ○ |

Erledigt: Modul `modules/demo/` (Tabelle `demo_demostate`, Zeitplan `demo.nightly`), Tests
`modules/demo/backend/test_demo.py` (ohne Variable nichts, Rechte, derselbe Bestand nach dem
Zurücksetzen, aus heißt aus).

Erledigt: Sicherheits-Review vom 27.10.2026 — Demo-Konten werden markiert und sind auf einer Demo
gesperrt (Core 1.3.7), die Anmeldeseite zeigt nur Team und Portal, das Zurücksetzen räumt Schlüssel,
Sitzungen, Plattform-Einstellungen, Dateien und den Stand der Module auf (Tests in `test_demo.py`).
