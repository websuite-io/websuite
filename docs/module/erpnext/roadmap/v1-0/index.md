# Buchhaltung 1.0 — Rechnungen schreiben, nicht nur lesen

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) + Frappe 1.0. Gerechnet und gebucht wird
weiter in ERPNext — die WebSuite baut keine Buchhaltung nach, sie ist der Arbeitsplatz davor.

**Heute (0.1.1):** Verbindung über `frappe`, Organisation ↔ Customer, Rechnungen an der
Organisation lesen (Stand, PDF), offene Posten, Company je Unternehmen, Rechnungen im Portal;
21 Tests. Nur lesend. Bleibt bewusst länger Beta, bis Rechnungen aus der WebSuite entstehen.

## Was 1.0 aus den geplanten Versionen braucht

| Version | Für 1.0 | Warum |
|---|---|---|
| [0.2](../v0-2/index.md) ERPNext installieren und anpassen | ja | ohne ERPNext kein Modul |
| [0.3](../v0-3/index.md) Rechnungen erstellen | ja | der Kern des Alltags |
| [0.8](../v0-8/index.md) Mahnungen, E-Rechnung | ja (E-Rechnung) | E-Rechnung ist ab 2027/2028 für B2B Pflicht |
| [0.4](../v0-4/index.md) Personal, 0.5 Zeiten, [0.6](../v0-6/index.md) DATEV, 0.7 Werkstatt | nein | je Kunde — als Erweiterungen nach 1.0 |

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Rechnung aus der WebSuite** (0.3): frei, aus einem Projekt, aus [Leistungen](../../../leistungen/index.md); Entwurf hier, gebucht in ERPNext | in 0.3 | ○ |
| **E-Rechnung** (0.8): XRechnung/ZUGFeRD aus ERPNext, Empfang einer E-Rechnung als Eingangsbeleg | in 0.8 | ○ |
| **Zahlungen sehen:** Zahlungseingang an der Rechnung, „bezahlt am“, Mahnstufe | 1 Tag | ○ |
| **Gutschrift und Storno** aus der Rechnung | 1 Tag | ○ |
| **Suche und Filter** in offenen Posten (Kunde, fällig, überfällig, Betrag) | ½ Tag | ○ |
| **Werkzeuge für KI und MCP:** Rechnungen einer Organisation und offene Posten lesen, mit dem Recht „Rechnungen sehen“ | Stunden | ✅ (8.11.2026) |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`erpnext.personal`** ([0.4](../v0-4/index.md)), **`erpnext.zeiten`** (0.5), **`erpnext.datev`** ([0.6](../v0-6/index.md)), **`erpnext.werkstatt`** (0.7) — nicht jeder Kunde braucht sie | je Version | ○ |
| **`erpnext.mahnwesen`**: Mahnungen versenden (Teil von 0.8) | in 0.8 | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **`stage` in `module.json`** ehrlich gesetzt: `"stage": "beta"`, die Doku sagt (Beta). Erledigt: 30.10.2026 | ¼ Tag | ✅ |
| **Tests gegen ein echtes ERPNext** (Docker, Daten der Demo): anlegen, buchen, stornieren; Frontend-Tests der Formulare | 2 Tage | ○ |
| **Sicherheit:** Rechnungen nur mit Recht und nur des eigenen Unternehmens; Beträge nie aus dem Browser übernommen, sondern aus ERPNext | 1 Tag | ○ |
| **Fehler von ERPNext** in Worten des Nutzers, ohne Pfade und Tracebacks | ½ Tag | ○ |
| **Handy:** offene Posten und Rechnung bei 390 px | ¼ Tag | ○ |
| **Doku für Nutzer:** „Erste Rechnung“, was in ERPNext bleibt | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 5–6 Wochen einschließlich 0.2, 0.3 und E-Rechnung aus 0.8.

**Fertig, wenn** eine Rechnung aus einem Projekt in der WebSuite entsteht, in ERPNext gebucht und
als E-Rechnung verschickt wird und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10)
erfüllt sind.
