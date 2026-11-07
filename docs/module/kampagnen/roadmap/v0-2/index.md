# Kampagnen 0.2 — Werbe-Kennzahlen

**Status:** ○ geplant (19.10.2026). Braucht Core 1.3 ([Zeitpläne für Module](../../../../roadmap/v1-3/index.md#zeitpläne-für-module),
[Verbindungen](../../../../backend/verbindungen.md)).

| Punkt | Status |
|---|---|
| Verbindungsarten `meta_ads`, `google_ads`, `linkedin_ads` mit Prüfung (Werbekonten der Verbindung) | ○ |
| Konten, Kampagnen, Anzeigengruppen, Anzeigen als Spiegel (Name, Status, Ziel, Budget) | ○ |
| Kennzahlen je Anzeige und Tag, täglich geholt, die letzten 7 Tage jedes Mal neu (Plattformen korrigieren nach) | ○ |
| Zuordnung zum CRM über `utm_campaign` = Kampagnen-ID (Meta `{{campaign.id}}`, Google `{campaignid}`), sonst über den Namen | ○ |
| App „Kampagnen“: Übersicht (Zeitraum, Plattform), Tabelle je Ebene mit Spaltenwahl, Verlauf als Diagramm | ○ |
| Widgets fürs Dashboard: Ausgaben, Kosten je Lead, Kosten je Kunde, beste Kampagnen | ○ |

## Welche Kennzahlen

Fest geholt, für alle Plattformen gleich benannt:

| Gruppe | Kennzahlen |
|---|---|
| Reichweite | Impressionen, Reichweite, Frequenz |
| Klicks | Klicks, Link-Klicks, CTR |
| Kosten | Ausgaben, CPC, CPM |
| Ergebnis laut Plattform | Conversions, Kosten je Conversion, Leads (Lead-Formulare) |
| Video | Aufrufe, 25/50/75/100 % gesehen |
| Interaktion | Interaktionen, Interaktionsrate |

Aus dem CRM dazu: Leads, Termine, Kunden je Kampagne; Kosten je Lead, je Termin, je Kunde;
mit Auftragswert Umsatz und ROAS. Die ganze Antwort der Plattform wird mitgespeichert; weitere
Kennzahlen werden Spalten, ohne neu zu holen.

## Zugänge

- **Meta:** System-User-Token des eigenen Business Managers; für das eigene Werbekonto ohne
  App-Prüfung.
- **Google Ads:** Developer Token (Antrag bei Google, Tage bis Wochen), OAuth-Client, Kunden-ID.
- **LinkedIn:** Antrag auf die Marketing API, OAuth.

**Fertig, wenn** die Ausgaben je Kampagne der drei Plattformen täglich im CRM stehen und je
Kampagne Kosten je Lead und je Kunde zu sehen sind.

## Funktionen als Erweiterungen

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Was nicht jeder Kunde braucht, wird eine Erweiterung, die man in den Einstellungen des Moduls abschaltet. Geprüft am selben Tag; die Core-Voraussetzungen (eigene Seiten, `depends_on` für Erweiterungen) stehen seit [Core 1.3](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul).

| Punkt | Status |
|---|---|
| Je Werbeplattform eine Erweiterung: `kampagnen.meta_ads`, `kampagnen.google_ads`, `kampagnen.linkedin_ads` | ○ |
| **`kampagnen.umami`**: Besucher je Kampagne und Weg des Leads (`LeadJourney` ist ein Zwischenspeicher, kein Datenverlust). `depends_on: ["webseiten"]` in der Erweiterung - dann braucht das Modul Webseiten nicht mehr | ✅ 21.10.2026 — Tabelle `kampagnen_leadjourney` umgezogen ohne Datenbewegung (geprüft gegen PostgreSQL und SQLite), Adresse jetzt `/api/kampagnen/journey/{lead}` |
| OpnForm bleibt im Modul, bis es eine zweite Quelle für Leads gibt (etwa Terminbuchung aus CRM 0.7) | — |
