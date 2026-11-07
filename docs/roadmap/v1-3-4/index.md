# Version 1.3.4 — Anpassen, ohne den Code zu ändern

**Status:** 🚧 in Arbeit (Zusatzfelder seit 26.10.2026). Gewünscht am 26.10.2026: Wie in Frappe und ERPNext soll man die Software auf
drei Ebenen anpassen können — ohne Code, mit kleinen Skripten, mit einer eigenen App. Der Kunde
oder wir für ihn passen so viel an, wie er will, **ohne am Code der WebSuite etwas zu ändern** — und
jedes Update bleibt möglich. Setzt [1.3.2](../v1-3-2/index.md) voraus (Rechte, Einzel-Updates,
[Datenzugriff](../v1-3-2/datenzugriff.md)).

## Der Grundsatz

**Anpassungen sind Daten oder ein eigenes Paket — nie eine Änderung an Dateien der WebSuite.**
Sie greifen nur an Stellen an, die Core und Module ausdrücklich anbieten (Tabellen, Plätze,
Ereignisse, `public/`). Ein Update ersetzt den Code der WebSuite; die Anpassungen bleiben, weil sie
in der Datenbank oder in ihrem eigenen Paket stehen. Ändert ein Update eine angebotene Stelle, sagt
das die Prüfung beim Update („Anpassung X nutzt Feld Y, das es nicht mehr gibt“), statt still zu
brechen.

| Ebene | Wie in Frappe | Wer | Wo es steht |
|---|---|---|---|
| **1 · Ohne Code** | Customize Form, Custom Field, Custom DocType, Workspace, Print Format, Notification | Admin, mit Recht auch andere | Datenbank (in Sicherung und Export) |
| **2 · Kleine Skripte** | Server Script (Python), Client Script (JavaScript) | nur Admins, frisch angemeldet | Datenbank, versioniert und protokolliert |
| **3 · Eigene App** | eigene Frappe-App | Entwickler (wir oder der Kunde) | eigenes Paket: Modul oder Erweiterung |

Alle drei lassen sich als **Anpassungspaket (YAML)** exportieren und in einer anderen Instanz
einspielen — vom Test- auf den echten Server, oder als Vorlage für den nächsten Kunden. Dasselbe
Format wie das Dashboard ([Dashboard 0.3](../../module/dashboard/roadmap/v0-3/index.md)).

## Ebene 1 · Ohne Code

| Baustein | Was | Aufwand |
|---|---|---|
| **Zusatzfelder** | An Tabellen, die ein Modul freigibt (`customizable` in seiner Tabellenbeschreibung), eigene Felder anlegen: Text, Zahl, Datum, Auswahl, Ja/Nein, Verweis auf einen Datensatz. Sie erscheinen im Formular, als Spalte und Filter in der Liste, in API, MCP, Sicherung und Export. Gespeichert in einer eigenen Tabelle je Feld-Art (kein `ALTER TABLE` zur Laufzeit) | 1½–2 Wochen |
| **Eigene Tabellen** | Wie eine kleine App ohne Code: Felder, Liste, Formular, Rechte, Nummernkreis, Verweise auf CRM, Projekte …; mit API, MCP, Sicherung. Eigener Eintrag in der Seitenleiste oder als App-Kachel | 2–3 Wochen |
| **Formulare und Listen** | Felder umbenennen, ausblenden, Reihenfolge, Pflicht; gespeicherte Ansichten (Filter, Spalten) für alle | 1 Woche |
| **Regeln ohne Code** | Pflicht wenn …, sichtbar wenn …, berechneter Wert (Ausdruck mit festen Funktionen, kein freier Code), Prüfung beim Speichern | 1 Woche |
| **Abläufe** | Status-Übergänge mit Rechten (wer darf von „Angebot“ nach „Gewonnen“), Benachrichtigung bei Ereignis | 1 Woche |
| **Dashboards, Druckvorlagen, Texte** | Dashboards gibt es; Druckvorlagen (Rechnung, Angebot) aus Vorlagen; Begriffe der Oberfläche überschreiben („Anliegen“ → „Tickets“) je Instanz | je ½–1 Woche |
| **Automationen** | gibt es als Modul (n8n, Activepieces) | ✅ |

### Zusatzfelder — gebaut am 26.10.2026

- **Werte in einer Tabelle des Core** (`CustomFieldValue`: Feld, Zeile, je Art eine Spalte für Text,
  Zahl, Datum, Ja/Nein) statt eines JSON-Felds an jeder Tabelle: kein `ALTER TABLE`, keine Migration
  je Modul, Zahl und Datum filtert und sortiert die Datenbank richtig. Anpassbar sind Tabellen mit
  UUID-Schlüssel, die ein Modul mit `Table(customizable=True)` meldet — Organisationen, Kontakte,
  Tickets, Projekte, Leistungen, Produkte. Mit `row_href` erscheint ein Verweis als Link.
- **Felder:** Name `x_…` (unveränderlich), Bezeichnung, Art (Text, Langtext, Zahl, Datum, Auswahl,
  Ja/Nein, Verweis auf eine Zeile einer anderen anpassbaren Tabelle), Pflicht, Reihenfolge, „in der
  Liste zeigen“. Verwaltet unter Einstellungen → Zusatzfelder (nur Admins), als YAML übertragbar.
- **Überall gleich:** `/api/db` liefert und schreibt `x_…` mit (Filter, Suche, Sortierung), MCP
  (`custom_fields_*`), Sicherung; dieselbe Prüfung auf jedem Weg; es gelten die Rechte der
  Zieltabelle; ein Verweis nur auf Zeilen, die das Konto sieht.
- **Pflicht gilt auf den Wegen des Teams** (Oberfläche, `/api/db`, MCP mit `custom`, eigene Endpunkte
  der Module), **nicht auf Wegen von außen** (Kunden-Portal, Formulare der Webseite, Abgleiche,
  Übernahmen, Support-Projekt, Sicherung) — die kennen die Felder nicht; die Zeile entsteht ohne Wert,
  das Team trägt nach. Art und Grenzen werden überall geprüft.
- **Ruhende Felder:** hängt ein Feld an einer Tabelle, die nicht mehr anpassbar ist (Modul aus oder
  entfernt), zeigt Einstellungen → Zusatzfelder es mit Zahl der Werte; die Werte bleiben, bis ein
  Admin löscht.
- **Rückverweise** (26.10.2026): Karte „Verweise hierher“ auf Organisation, Kontakt, Ticket, Projekt,
  Leistung und Datensätzen eigener Tabellen — nur Zeilen, die das Konto lesen darf, je Feld höchstens 20.
- **Offen:** Hinweis auf ruhende Felder auch außerhalb der Einstellungen.

### Regeln und Ansichten — gebaut am 26.10.2026

- **Je Zusatzfeld:** „Sichtbar wenn“, „Pflicht wenn“ (Bedingungen als Daten: Feld · Vergleich · Wert,
  alle oder eine) und **berechnet** — ein Ausdruck aus `+ − × ÷`, Klammern und festen Funktionen
  (`round`, `abs`, `min`, `max`, `add_days`, `days_between`, `concat`) über Felder, gelesen von einem
  eigenen Parser (nie `eval`), begrenzt in Länge und Tiefe; der Server rechnet bei jedem Speichern neu.
  Je Tabelle **Prüfungen beim Speichern** mit eigener Meldung (de/en). In Bedingungen auch eingebaute
  Spalten, die ein Modul freigibt (`Table.rule_columns`: Status, Priorität, Zahlstatus).
- **Wo es gilt:** wie die Pflicht auf den Wegen des Teams; Python und Browser werten aus gemeinsamen
  Testfällen gleich aus (`customRules.cases.json`).
- **Gespeicherte Ansichten:** in jeder Liste „Ansichten“ — Filter, Sortierung, Spalten; persönlich oder
  (Admins) für alle. Was sie zeigen, entscheidet beim Öffnen `/api/db` mit den Rechten der Leserin.
- **YAML:** Regeln, Prüfungen und Ansichten für alle im Paket der Zusatzfelder.
- **Begriffe überschreiben** (26.10.2026): Einstellungen → Begriffe — jeden Text der Oberfläche je
  Instanz ersetzen, „Ersetzen in allen Texten“ mit Vorschau zum Abhaken (ganze Wörter), auch Anmeldeseite
  und Portal (`GET /api/i18n/overrides` ohne Anmeldung, nur Wörter); Platzhalter müssen gleich bleiben,
  kein HTML; YAML und Sicherung. Server-Meldungen und Mails (`tr()`) folgen.
- **Offen:** Pflicht und Ausblenden für eingebaute Felder;
  Prüfungen und Ansichten auch in der Sicherung; eigene Endpunkte der Module, die ohne den Baustein
  speichern (reiner Statuswechsel), prüfen die Regeln nicht; ein Feld löschen, das in Regeln vorkommt.

### Eigene Tabellen — gebaut am 26.10.2026

- **Eine kleine App ohne Code:** Admins legen unter Einstellungen → Eigene Tabellen eine Tabelle an —
  Name (`t_<name>`), Einzahl/Mehrzahl, Symbol, Nummernkreis (`FZ1`, `FZ2` …), benennendes Feld, wer
  liest und wer schreibt (Gruppen), im App-Menü ja/nein. Die **Felder sind Zusatzfelder** — Regeln,
  Prüfungen, Ansichten gelten damit ohne zweite Logik.
- **Seiten:** Kachel „Daten“ im App-Menü, je Tabelle Liste `/daten/<name>` und Detailseite.
- **Überall gleich:** `/api/db/t_<name>`, MCP (`custom_tables_describe`, `custom_records_*`),
  Sicherung, Verweise in beide Richtungen (eigene Tabelle ↔ CRM …), YAML-Paket ohne Datensätze. Ohne
  Leserecht 404, ohne Schreibrecht 403, auf jedem Weg. Die Tabellen werden zur Laufzeit angemeldet und
  von allen Prozessen ohne Neustart übernommen (Stempel je Anfrage).
- **Offen:** Reihenfolge im Menü, „Alles ersetzen“ beim Einspielen
  löscht keine Datensätze eigener Tabellen.

## Einstellungen übersichtlich

Gewünscht am 26.10.2026: zu viele Reiter auf einer Ebene. Künftig wenige Hauptpunkte; ein Klick
öffnet eine Übersicht mit Kacheln, von dort geht es eine Ebene tiefer („← Zurück“ führt hoch). Die
Suche findet auch tiefere Einstellungen, alte Adressen (`?tab=…`) leiten weiter.

| Hauptpunkt | Darunter |
|---|---|
| Mein Konto | Profil und Profilbild, Passwort, Sprache, Darstellung |
| Organisation (Admins) | Unternehmen · Gruppen und Rechte · Konten |
| Anpassen (Admins) | Felder und Tabellen (Zusatzfelder und eigene Tabellen zusammen) · Begriffe |
| Daten | Sicherung · Export · Import |
| Verbindungen | Dienste · Webhooks · API und MCP |
| Module und Apps | je Modul seine Einstellungen |
| Über | Version, Updates, Lizenz |

| Punkt | Aufwand | Status |
|---|---|---|
| Hauptpunkte mit Übersicht und zweiter Ebene (`/settings?tab=<haupt>&bereich=<unter>`), Weiterleitung alter Adressen, Suche über alle Ebenen; „Logo und Hintergrund“ unter Anpassen, Webhooks mit eigenem Platz `core.settings.webhooks` | 1–2 Tage | ✅ (26.10.2026) |

## Ebene 2 · Kleine Skripte

Hier liegt das Risiko: Code von außen läuft in der WebSuite. Die Regeln des Projekts verbieten
`eval` aus gutem Grund — darum nur so:

- **Server-Skripte** im **WASM-Sandkasten** des Core ([Rust im Core](../v1-3-10/rust.md#rust-für-module),
  entschieden am 6.11.2026 statt RestrictedPython wie in Frappe): kein Zugriff auf Dateien, Netz oder
  Umgebung außer über eine freigegebene Funktion, nur eine kleine Schnittstelle (`doc`, `ws.get`,
  `ws.save`, `ws.throw`, `ws.log`), mit Grenzen für Rechenzeit, Speicher und Laufzeit, die das
  Laufzeitsystem erzwingt. Auslöser: vor/nach dem Speichern einer Tabelle, als eigener API-Endpunkt
  (mit Rechten), als Zeitplan. Braucht [Core 1.3.10](../v1-3-10/index.md), Stufe 4.
- **Oberflächen-Skripte (JavaScript)** nicht frei in der Seite (das wäre gewolltes Cross-Site-
  Scripting), sondern: Regeln aus Ebene 1 decken das Meiste ab; freies JavaScript nur in einem
  abgeschotteten Bereich (iFrame mit `sandbox`, spricht über Nachrichten mit der Seite) — etwa ein
  eigenes Widget oder ein Knopf an einem Formular.
- **Wer:** nur Admins, frisch angemeldet, nie mit API-Schlüssel; jede Änderung versioniert, mit wer
  und wann; abschaltbar mit einem Schalter (Notbremse), bei Fehlern automatisch aus.

Aufwand: 2–3 Wochen. Vorher ein eigenes Sicherheits-Review des Sandkastens.

## Ebene 3 · Eigene App

Gibt es im Kern schon: ein **eigenes Modul** oder eine **Erweiterung** eines Moduls als Paket, mit
`module.json`, eigenen Tabellen, Seiten, Rechten — installiert über den Store oder als Datei,
geprüft beim Installieren ([Datenzugriff, Schicht 3](../v1-3-2/datenzugriff.md)). Für Kunden heißt
das: eine **Kunden-App** (z.B. `kunde_mueller`) in eigenem Repository, die nur an angebotenen Stellen
eingreift — wie eine eigene Frappe-App neben ERPNext.

| Punkt | Aufwand |
|---|---|
| Vorlage „Neues Modul“ / „Neue Erweiterung“: `npm run neu -- modul <name>` bzw. `erweiterung <modul>.<name>` ✅, [Anleitung](../../konzept/eigene-app.md) | 2–3 Tage |
| Kunden-App aus einem Git-Repository installieren und mit Updates versorgen | mit [Einzel-Updates](../v1-3-2/einzel-updates.md) |
| Prüfung beim Update: nutzt die App nur Stellen, die es noch gibt (`public/`, Plätze, Tabellen) | 2 Tage |

## Wo ERPNext ins Spiel kommt

Läuft eine Aufgabe über ERPNext (Buchhaltung, Lager), passt man **dort** mit den Werkzeugen von Frappe
an ([ERPNext anpassen](../../module/erpnext/roadmap/v0-2/anpassen.md)); die WebSuite zeigt die
Zusatzfelder aus ERPNext an, statt sie nachzubauen.

## Reihenfolge (Vorschlag)

| Stufe | Was | Aufwand | Status |
|---|---|---|---|
| 1 | Anpassungspaket als YAML (Export/Import), Prüfung beim Update — der Rahmen für alles Weitere | 1 Woche | 🚧 Zusatzfelder als YAML und ruhende Felder ✅; weitere Anpassungen folgen |
| 2 | Zusatzfelder an freigegebenen Tabellen (zuerst CRM: Organisation, Kontakt; Tickets; Projekte; Leistungen) | 1½–2 Wochen | ✅ (26.10.2026) |
| 3 | Formulare und Listen, Regeln ohne Code | 2 Wochen | 🚧 Regeln, gespeicherte Ansichten, Begriffe überschreiben ✅ (26.10.2026); Pflicht/Ausblenden eingebauter Felder offen |
| 4 | Eigene Tabellen | 2–3 Wochen | ✅ erste Lieferung (26.10.2026) |
| 5 | Vorlage für eigene Module und Kunden-Apps | ½ Woche | ✅ `npm run neu` (26.10.2026) — [Anleitung](../../konzept/eigene-app.md) |
| 6 | Server-Skripte im WASM-Sandkasten (braucht [1.3.10](../v1-3-10/index.md)), abgeschottete Oberflächen-Skripte — nach eigenem Review | 2–3 Wochen | ○ |
