# Leistungen 1.0 — keine Frist verpassen, alles abgerechnet

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Import, Verlauf) + Buchhaltung 0.3 (Rechnungen
erstellen). Davor kommen [0.2](../v0-2/index.md) (Fristen, Erinnerungen) und
[0.3](../v0-3/index.md) (Abrechnung über ERPNext) — ohne sie ist das Modul eine Liste.

**Heute (0.1):** Produktkatalog und Leistungen je Organisation (einmalig, wiederkehrend, Raten;
Laufzeit, Kündigungsfrist, Status), Detailseite, Karte an der Organisation, Leistungen im
Kunden-Portal; 29 Tests. Bleibt Beta, bis Fristen erinnern und Rechnungen entstehen.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Fristen und Erinnerungen** ([0.2](../v0-2/index.md)): Kündigungsfrist, Verlängerung, Ende — Meldung und Ereignis für Automationen | in 0.2 | ○ |
| **Abrechnung** ([0.3](../v0-3/index.md)): Abo und Raten werden Rechnungen in ERPNext, nicht hier gerechnet | in 0.3 | ○ |
| **Preisänderung:** neuer Preis ab Datum für eine Auswahl (Massenänderung), Verlauf der Preise | 1½ Tage | ○ |
| **Kontingente:** Wartungsstunden je Monat, Verbrauch aus Tickets/Zeiterfassung (Teil von 0.3) | in 0.3 | ○ |
| **Vertragsdokument:** PDF bzw. Datei an der Leistung, im Portal sichtbar | 1 Tag | ○ |
| **Übersicht:** wiederkehrender Umsatz im Monat (MRR), auslaufende Leistungen, als Widget | 1 Tag | ○ |
| **Import aus CSV/Excel** über den Baustein des Core | ½ Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| Verknüpfungen aus [0.4](../v0-4/index.md) (Projekt, Webseite, Branchen-Felder) | in 0.4 | ○ |
| **`leistungen.server`**: Server mit `S{n}` (aus 0.2), wenn der Kunde Hardware verkauft | in 0.2 | ○ |
| Bestehende (`nocodb`) bleibt | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **MCP-Werkzeuge** (Leistungen eines Kunden lesen, Frist abfragen) wie bei den anderen Modulen | ½ Tag | ○ |
| **Suche über alle Module:** Leistungen nach Bezeichnung, Organisation und Produkt, Produkte nach Name und Nummer — wie `/api/db` je Unternehmen (`backend/search.py`, Tests `test_search.py`). **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Leistung:** 40 000 Leistungen und 300 Produkte — Liste, Filter, Suche, Karte an der Organisation, Katalog im [Leistungstest](../../../../backend/leistung.md#ergebnis-vom-30102026-kampagnen-und-leistungen): alles unter 200 ms. **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Tests:** Raten- und Abo-Rechnung über Monatsgrenzen und Schaltjahr, Fristen, Abgleich mit ERPNext | 1½ Tage | ○ |
| **Sicherheit:** Preise und Status im Portal nur lesend, nur eigene Organisation; Review | ½ Tag | ○ |
| **Handy:** Liste und Leistung bei 390 px | ¼ Tag | ○ |
| **Doku für Nutzer:** Katalog anlegen, Leistung verkaufen, abrechnen | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 4–5 Wochen einschließlich 0.2 und 0.3.

**Fertig, wenn** keine Kündigungsfrist unbemerkt verstreicht, jede wiederkehrende Leistung als
Rechnung in ERPNext ankommt und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
