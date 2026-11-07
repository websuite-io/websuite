# Webseiten 1.0 — Seiten pflegen, nicht nur ansehen

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md). Davor kommen [0.3](../v0-3/index.md) (Updates,
Verlauf, Mail) und [0.4](../v0-4/index.md) (Vorlagen, Plugins).

**Heute (0.2):** alle WordPress-Seiten mit Erreichbarkeit, Antwortzeit, Zertifikat, Fassung und
Updates, Meldung bei Ausfall, Umami-Kennzahlen, Widget, Plugin „WebSuite für WordPress“;
35 Tests. Es fehlt das Handeln: Updates, Meldungen per Mail, Sicherung.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Updates anstoßen** mit Verlauf (aus [0.3](../v0-3/index.md)) | in 0.3 | ○ |
| **Meldungen per Mail** bei Ausfall und ablaufendem Zertifikat, Empfänger je Seite (aus 0.3) | in 0.3 | ○ |
| **Verfügbarkeit im Monat** je Seite (Prozent, Ausfälle) — auch für [Berichte](../../../berichte/index.md) | 1 Tag | ○ |
| **Seite am Kunden:** Webseite an der Organisation im CRM, im Kunden-Portal sichtbar (über Leistungen) | 1 Tag | ○ |
| **Suche und Filter** in der Übersicht (Status, Kunde, Updates offen) | ½ Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`webseiten.sicherung`**: Sicherung der Seite über das Plugin (UpdraftPlus o. ä.), Stand in der Übersicht | 2 Tage | ○ |
| **`webseiten.sicherheit`**: Prüfung auf bekannte Lücken der Plugins (WPScan-Datenbank) | 1½ Tage | ○ |
| **`webseiten.vorlagen`**: Vorlagen für neue Seiten aus [0.4](../v0-4/index.md) | in 0.4 | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Plugin:** eigene Tests in WordPress (PHPUnit), Freigabe im Plugin-Verzeichnis vorbereitet | 2 Tage | ○ |
| **Sicherheit:** Schlüssel des Plugins rotierbar, Abrufe nur über `outbound`, Review | 1 Tag | ○ |
| **Leistung:** 200 Seiten prüfen, ohne dass der Zeitplan überläuft | ½ Tag | ○ |
| **Handy:** Übersicht und Detail bei 390 px | ¼ Tag | ○ |
| **Doku für Nutzer:** Plugin installieren, Umami verbinden | ½ Tag | ○ |
| **Sicherung** aller drei Tabellen (Seiten, Verlauf, Besucher je Tag) ohne Zugangsdaten, mit Rundlauf-Test | ¼ Tag | ✅ |
| **Demo-Daten, Suche über alle Module, Messpunkte** für den [Leistungstest](../../../../backend/leistung.md) | ½ Tag | ✅ |

Erledigt (30.10.2026, Reife-Prüfung): **Sicherung** auch von `webseiten_checks` und `webseiten_days`
(`backend/backup_io.py`) - nur zu Seiten, die es gibt, mit der Zeit der Prüfung aus der Datei, die Tage
nur mit dem Recht „Besucherzahlen sehen“; beide nur lesbar, also nur von einem Administrator
eingespielt. Zugangsdaten stehen wie im Core nur in den Verbindungen und nie in der Sicherung; die Seite
nennt nur deren `id` (Test: kein Anwendungspasswort, kein API-Schlüssel in der Datei). **Demo-Daten**
(`backend/demo.py`): sechs Seiten unter `.example` in jedem Zustand mit Verlauf und Besuchern, mit Faktor
1 000 Seiten mehr; auf einer Demo ohne Weg nach außen lässt die Prüfung nach Zeitplan den Stand stehen,
statt jede Seite „nicht erreichbar“ zu setzen. **Suche** in der Kopfzeile (`backend/search.py`): Name und
Adresse über `base_queryset`, nur mit Freigabe des Moduls. **Messpunkte** (`backend/loadchecks.py`):
Liste, Filter, Suche, alle Seiten fürs Widget, Verlauf einer Seite — gemessen mit 1 006 Seiten
([Leistungstest](../../../../backend/leistung.md#ergebnis-vom-30102026-webseiten)).

**Aufwand bis 1.0:** etwa 3 Wochen einschließlich 0.3.

**Fertig, wenn** ein Ausfall per Mail gemeldet und ein Update aus der WebSuite eingespielt wird
und die [Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
