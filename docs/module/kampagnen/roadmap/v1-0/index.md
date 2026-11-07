# Kampagnen 1.0 — was eine Kampagne kostet und bringt

**Status:** ○ geplant. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md). Davor kommt [0.2](../v0-2/index.md)
(Werbe-Kennzahlen) — sie wartet auf die Zugänge der Plattformen und entscheidet, wann 1.0
möglich ist. Newsletter ([0.5](../v0-5/index.md)) gehört ins Modul [Newsletter](../../../newsletter/index.md).

**Heute (0.4.1):** UTM und Klick-Kennungen an Organisation und Lead, Formulare (OpnForm) legen
Leads an, Übersicht je Kampagne (Besucher, Leads, Termine, Kunden, Raten), Einsendungen, Weg des
Leads aus Umami; 34 Tests. Eine Kampagne ist heute nur ein UTM-Wert — ohne Kosten keine Aussage,
ob sie sich lohnt.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Kosten** ([0.2](../v0-2/index.md)): Ausgaben aus Meta, Google Ads, LinkedIn; Kosten je Lead und je Kunde | in 0.2 | ○ |
| **Kosten von Hand:** für Kanäle ohne Anbindung (Messe, Print) Betrag je Kampagne und Monat | ½ Tag | ○ |
| **Kampagne als Eintrag:** Name, Zeitraum, Budget, Ziel; UTM-Werte zugeordnet; Ampel gegen Ziel | 1½ Tage | ○ |
| **Umsatz statt nur Kunden:** Umsatz aus [Leistungen](../../../leistungen/index.md) bzw. Buchhaltung je Kampagne (ROAS) | 1 Tag | ○ |
| **Export** der Übersicht (CSV) und Übernahme in [Berichte](../../../berichte/index.md) | ½ Tag | ○ |
| **Link-Baukasten:** UTM-Link erzeugen und kopieren, mit Liste der benutzten Werte | ½ Tag | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **Einstellungsseite des Moduls** (`settingsHref` mit `<ModuleExtensions module="kampagnen" />`): heute lässt sich die Erweiterung Umami nicht im Modul schalten (gefunden 30.10.2026 beim Schreiben der Nutzer-Hilfe). **Erledigt:** 30.10.2026 — Kampagnen → Einstellungen (Administratoren), Platz `kampagnen.settings` für Einstellungen von Erweiterungen, [So geht’s](../../hilfe.md#einstellungen) | ½ Tag | ✅ |
| **`kampagnen.meta`**, **`kampagnen.google`**, **`kampagnen.linkedin`**: je Plattform eine Erweiterung (aus 0.2), nicht jeder wirbt überall | in 0.2 | ○ |
| **`kampagnen.rueckmeldung`**: Verkäufe an Meta und Google zurückmelden (0.6) | 2 Tage | ○ |
| **`kampagnen.mehrkontakt`**: Zuordnung über mehrere Kontaktpunkte statt nur dem ersten | 2 Tage | ○ |
| Bestehende (`umami`) bleibt | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **`stage` in `module.json`** ehrlich gesetzt: `"stage": "beta"`, die Doku sagt (Beta). Erledigt: 30.10.2026 | ¼ Tag | ✅ |
| **Suche über alle Module:** Kampagnen nach `utm_campaign` (mit Zahl der Einsendungen, öffnet die gefilterten Einsendungen; nur mit „Kampagnen: auswerten“, je Unternehmen) und Formulare nach Name (nur Administratoren, öffnet das Formular) — `backend/search.py`, Tests `test_search.py`. **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Leistung:** 50 000 Einsendungen auf 200 Kampagnen — Übersicht, Einsendungen, Formulare im [Leistungstest](../../../../backend/leistung.md#ergebnis-vom-30102026-kampagnen-und-leistungen): Übersicht 90 Tage 516 ms (vorher 993), ein Jahr 1 149 ms (vorher 1 862), Listen unter 150 ms. **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Übersicht über ein Jahr schneller:** den Rest (rund 900 ms) braucht `organization_outcomes` des CRM bei 50 000 Organisationen — braucht eine gebündelte Abfrage im CRM. **Erledigt:** 30.10.2026 — die Kennungen gehen als Unterabfrage ans CRM statt als Liste mit 50 000 Parametern, Stand je Unternehmen in derselben Abfrage; ein Jahr 683 ms (vorher 1 236), 90 Tage 463 ms (vorher 555), gleiche Werte ([Leistungstest](../../../../backend/leistung.md#ergebnis-vom-30102026-übersicht-der-kampagnen)) | ½ Tag | ✅ |
| **Tests:** Kosten je Lead mit Zeiträumen und Währung, Formular-Webhook mit fehlerhaften Daten | 1 Tag | ○ |
| **Sicherheit:** Zugänge der Werbeplattformen nur in den Verbindungen, Webhooks mit Geheimnis; Review | ½ Tag | ○ |
| **Datenschutz:** Klick-Kennungen und Besucherwege nur mit Einwilligung, Frist zum Löschen (Core 1.3.8) | ½ Tag | ○ |
| **Handy:** Übersicht bei 390 px | ¼ Tag | ○ |
| **Doku für Nutzer:** UTM richtig setzen, Formular anbinden, Kosten lesen | ½ Tag | ○ |

**Aufwand bis 1.0:** etwa 3½ Wochen einschließlich 0.2 — Beginn hängt an den Zugängen der
Plattformen.

**Fertig, wenn** zu jeder Kampagne Kosten, Leads, Kunden und Umsatz nebeneinander stehen und die
[Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
