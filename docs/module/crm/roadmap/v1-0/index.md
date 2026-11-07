# CRM 1.0 — saubere Daten, nichts vergessen

**Status:** 🚧 in Arbeit — Dubletten, Import, Wiedervorlagen, Massenänderung, gespeicherte Ansichten
(ohne ODER), Suche und „ohne Skript“ sind mit [0.8](../v0-8/index.md) da (28.10.2026). Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht
Core [1.3.8](../../../../roadmap/v1-3-8/index.md) (Import, Verlauf und Papierkorb, Suche über alle
Module) + [Mail](../../../mail/index.md) 0.1 für den Mail-Verlauf. Davor schließt
[0.6](../v0-6/index.md) (Frappe CRM) ab; [0.7](../v0-7/index.md) (Termine, Telefonie) gehört
als Erweiterungen nicht zwingend dazu.

**Heute (0.6):** Organisationen und Kontakte mit Nummern, Status-Pipeline, Chronik, Liste mit
Suche, Filter und Mehrfachauswahl (Status, Zuteilung), Anruf-Runde mit Skript, Handy-Liste,
NocoDB, Frappe CRM, Nextcloud-Ordner, KI-Entwurf; 206 Tests im Backend. Das breiteste Modul.
Es fehlen die Dinge, an denen ein CRM im zweiten Monat scheitert: Dubletten, Übernahme aus
Excel, Wiedervorlagen, Mails.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Dubletten finden und zusammenführen:** Hinweis beim Anlegen (Name, Domain, Telefon, E-Mail), Liste möglicher Dubletten, Zusammenführen mit Wahl je Feld — Chronik, Kontakte, Tickets, Projekte ziehen mit um (über `public/` der anderen Module) | 3 Tage | ✅ |
| **Import aus CSV/Excel und vCard** über den Baustein des Core, Dubletten nach Domain bzw. E-Mail | 1 Tag | ✅ |
| **Wiedervorlagen und Aufgaben:** „am … wieder anrufen“ an Organisation und Kontakt, Liste „Heute fällig“, Meldung am Morgen; erledigt landet in der Chronik | 2½ Tage | ✅ |
| **Mail-Verlauf:** gesendete und empfangene Mails des Kunden in der Chronik (über das Modul [Mail](../../../mail/index.md)), senden mit Vorlage aus der Organisation | 2 Tage + Mail 0.1 | 🚧 Verlauf ✅ (Erweiterung `crm.mail`, [Mail 0.1](../../../mail/roadmap/v0-1/index.md)): Karte „Mails“ an der Organisation, Zuordnung nach Kontakt, Adresse und Domain - automatisch nur bei vom Mailserver bestätigtem Absender, von Hand nur mit Schreibrecht, `/api/crm/mail` nur mit Sitzung (Review 28.10.2026); offen: in der Chronik, senden mit Vorlage |
| **Gespeicherte Ansichten:** Filter speichern und teilen („Meine heißen Leads“), ODER in Filtern (offene Entscheidung aus der [Funktionsliste](../funktionsliste.md)) | 1½ Tage | 🚧 (ohne ODER) |
| **Massenänderung erweitern:** Felder, Zusatzfelder, Tags, Löschen für die Auswahl (heute Status und Zuteilung) | 1 Tag | ✅ |
| **Verlauf je Feld und Papierkorb** über den Core | ½ Tag | ✅ |
| **Je Unternehmen** ([Core 1.3.5, Stufe 6](../../../../roadmap/v1-3-5/index.md#stufe-6-nummern-einstellungen-kennzahlen-je-unternehmen)): Ordner der Kunden in Nextcloud (`crm.nextcloud`) und Anrufarten je Unternehmen über `CompanySettings`; Kontakte (`M`) und Chronik (`KH`) zählen bei gemeinsamer Kartei weiter je Organisation — mit Kurzzeichen eigener Zähler je Unternehmen | 1½ Tage | ○ |
| **Sichtbarkeit:** auf Wunsch „nur eigene und zugeteilte Organisationen“ je Gruppe (heute sehen alle alles) | 2 Tage | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`crm.termine`** und **`crm.telefonie`** aus [0.7](../v0-7/index.md) | in 0.7 | ○ |
| **`crm.anreichern`**: Firmendaten aus öffentlichen Quellen (Handelsregister, Website) nachschlagen | 2 Tage | ○ |
| **`crm.visitenkarte`**: Kontakt aus Foto einer Visitenkarte am Handy (über die [KI](../../../ki/index.md)) | 1 Tag | ○ |
| Bestehende (`anrufe`, `frappe_crm`, `handy`, `ki`, `nextcloud`, `nocodb`) bleiben | — | — |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **`depends_on: scripts` auflösen:** Anruf mit Skript als Erweiterung `anrufe`, das CRM läuft ohne Skript (Punkt aus 0.7) | 1 Tag | ✅ |
| **Tests:** Zusammenführen (nichts geht verloren), Import mit fehlerhaften Zeilen, Wiedervorlagen über Zeitzonen | 1½ Tage | ✅ |
| **Sicherheit:** Sichtbarkeit je Gruppe über alle Wege (Liste, Suche, MCP, Export, Karten anderer Module); Review | 1½ Tage | ○ |
| **Leistung:** 50 000 Organisationen, 200 000 Chronik-Einträge — Liste, Filter, Suche unter einer Sekunde | 1 Tag | ✅ gemessen 29.10.2026 ([Leistungstest](../../../../backend/leistung.md)): alle Zeiten unter einer Sekunde; Kontakte-Liste 9 statt 510 Abfragen seit [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#verknüpfte-spalten-in-apidb-in-einer-abfrage) |
| **Handy:** Organisation, Kontakt und Wiedervorlagen bei 390 px | ½ Tag | ✅ |
| **Barrierefreiheit:** Pipeline-Status nicht nur als Farbe | ¼ Tag | ○ |
| **Doku für Nutzer:** „Von Excel ins CRM“, Dubletten, Wiedervorlagen | ½ Tag | ✅ |
| **Sicherung der Erweiterungen:** Anrufarten (`crm.anrufe`) und NocoDB-Spiegel (`crm.nocodb`: Tabellen, Datensätze, Zuordnungen) in der Sicherung, mit Rundlauf-Test | ¼ Tag | ✅ |
| **Aus heißt aus** auch für `crm.frappe_crm` (Router, Zeitplan, Signal, geforderte Frappe-App, Verbindungsart) und `crm.handy` (Seitenleiste, Seite gesperrt) mit Test | ¼ Tag | ✅ |

Erledigt (0.8, 28.10.2026): Dubletten mit Punktzahl und Zusammenführen samt allen Fremdschlüsseln
anderer Module, Import aus CSV/Excel/vCard über den Core mit Probe-Lauf, Export der Liste,
Wiedervorlagen mit Meldung am Morgen und Eintrag in der Chronik, Massenänderung für Felder,
Zusatzfelder und Löschen, CRM ohne Skript-Modul, Nutzer-Hilfe — [0.8](../v0-8/index.md). Gespeicherte
Ansichten kommen aus dem Core (1.3.4); ODER in Filtern ist offen. „Meldung am Morgen“ meldet heute
Fälliges; Tags gibt es nicht als eigenes Feld — Zusatzfelder (Auswahl, Ja/Nein) übernehmen das.

Erledigt (29.10.2026, Core [1.3.8](../../../../roadmap/v1-3-8/index.md#verlauf-und-papierkorb-je-datensatz)):
Organisationen und Kontakte mit Verlauf je Feld (Knopf „Änderungen“ an Organisation und Kontakt)
und Papierkorb - eine Organisation geht mit ihren Kontakten, Leads und Chronik sind solange aus der
Sicht, Nummern bleiben vergeben, NocoDB holt Gelöschtes nicht neu herein, Zusammenführen löscht die
Quelle endgültig.

Erledigt (30.10.2026, Reife-Prüfung): alle 13 Tabellen in der Sicherung - die Anrufarten
(`crm/extensions/anrufe/backend/backup_io.py`; eine Art, deren Kennung oder Name es gibt, bleibt, der
Status je Ergebnis wird wie in den Einstellungen geprüft) und der NocoDB-Spiegel
(`crm/extensions/nocodb/backend/backup_io.py`; nur Fehlendes, Zuordnungen nur zu vorhandenen
Datensätzen und Organisationen, ein Kontakt nur seiner Organisation, keine Zugangsdaten); beide nur
lesbar, also nur von einem Administrator eingespielt, und abgeschaltet nicht in der Sicherung. Alle
acht Erweiterungen mit Test „aus heißt aus“: `frappe_crm` (`test_frappe_crm.py`, auch mit einem
Empfänger, der selbst nicht prüft) und `handy` (`handy/frontend/aus.test.ts`).

**Aufwand bis 1.0:** etwa 2–3 Wochen (ohne 0.7), dazu Mail 0.1.

**Fertig, wenn** ein Kunde seine Excel-Liste übernimmt, Dubletten zusammenführt, keine
Wiedervorlage vergisst, die Mails des Kunden an der Organisation sieht und die
[Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
