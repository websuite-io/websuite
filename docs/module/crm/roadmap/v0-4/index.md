# CRM 0.4 — Anruftypen und Anrufablauf

**Status:** ✅ fertig (19. Oktober 2026). Braucht [Skript 0.11](../../../skript/roadmap/v0-11/index.md) (Status aus
den Antworten) und Core 1.3 (Einstellungen in `register()`).

## Neu in dieser Version

- **Neu:** **Anrufen als Runde:** „Anrufe starten“ in der Lead-Liste telefoniert genau die gefilterte Liste ab – Anruftyp, erreicht?, Skript, Abschluss, nächster Lead.
- **Neu:** **Nicht erreicht mit Grund:** Mailbox, besetzt, falsche Nummer, später anrufen.
- **Neu:** **Status aus dem Skript:** Der Status ergibt sich aus den Antworten im Skript – je Anruftyp einstellbar.
- **Neu:** **Anruftypen:** In den CRM-Einstellungen (Kaltakquise, Setter Call, Closing Call und eigene), dein Skript je Typ.
- **Geändert:** **Lead anlegen:** „Lead anlegen“ fragt nach der Person: Vorname, Nachname, Firma, Telefon.

Gewünscht am 18. Oktober 2026: Heute fragt die Anrufansicht das Ergebnis (erreicht, Termin,
Status) **nach** dem Skript von Hand ab. Künftig wählt man **vor** dem Anruf, was für ein Anruf
es ist, gibt an, ob man jemanden erreicht hat, und nur dann kommt das Skript. Termin und Status
ergeben sich aus den Antworten im Skript.

| Punkt | Status |
|---|---|
| [Anruftypen in den Einstellungen](#anruftypen-in-den-einstellungen) | ✅ |
| [Ablauf: Typ, erreicht, Skript](#ablauf-typ-erreicht-skript) | ✅ |
| [Nächster Lead](#nächster-lead) | ✅ |
| [Status und Termin aus dem Skript](#status-und-termin-aus-dem-skript) | ✅ |
| [Formulare nach den echten Daten](#formulare-nach-den-echten-daten) | ✅ |

## Anruftypen in den Einstellungen

- Vorgegeben: **Kaltakquise**, **Setter Call**, **Closing Call**.
- Unter Einstellungen → CRM legt man weitere an, benennt sie um oder entfernt sie (über
  `settings` in `register()`, wie beim Skript-Modul).
- Jeder Typ ist mit **einem Telefonskript** verbunden; die Auswahl kommt über
  `listPhoneScripts()` aus `modules/scripts/public`.
- Neue Tabelle `crm_call_types` (Name, Skript, Reihenfolge), gemeinsam für alle Konten.
  Offen: Skripte gehören heute einem Konto — verbindet ein Typ ein Skript, das andere nicht
  sehen? Entweder Skripte teilen können oder die Verbindung je Konto.
- Die Chronik hält den Typ am Anruf fest.

✅ **Erledigt** (19.10.2026), entschieden: **Typen fürs Team** (Admins, `crm_call_types`,
`/api/crm/call-types`), **Skript je Konto** (CRM-Einstellungen „Anrufe“, `call_scripts` in den
eigenen Einstellungen) — Skripte bleiben, wem sie gehören. Je Typ eine Zuordnung
Ergebnis → Status (Tabelle in den CRM-Einstellungen; Vorgaben in `calls.DEFAULT_TYPES`).

## Ablauf: Typ, erreicht, Skript

1. **Typ wählen** (Kaltakquise …). Vorauswahl: der zuletzt gewählte.
2. Anrufen (`tel:`), dann **Erreicht? Ja / Nein**.
3. *Nein* → Versuch in der Chronik, `last_contacted_at` gesetzt, **weiter zum nächsten Lead**.
4. *Ja* → **das Skript des Typs**. Am Ende ein Chronik-Eintrag mit Dauer, Notiz und dem, was
   das Skript ergeben hat.

Die Abfrage „erreicht, Termin, Status“ am Ende der heutigen Anrufansicht entfällt; eine Notiz
bleibt möglich.

✅ **Erledigt** (19.10.2026): `/crm/anrufen` (`CallQueuePage.svelte`), gespeichert am Server in
einem Zug (`/api/crm/calls`). Nicht erreicht hat **Gründe** zum Antippen: Mailbox, besetzt,
falsche Nummer, später anrufen — gespeichert als `not_reached_reason`, der Status bleibt. Die
alte Adresse `/crm/lead/<id>/anruf` leitet auf die Runde mit diesem einen Lead um.

## Nächster Lead

Die Anrufansicht arbeitet eine Liste ab statt eines einzelnen Leads. Offen: woher die
Reihenfolge kommt — aus dem Filter der Lead-Liste („diese Liste abtelefonieren“) oder „am
längsten nicht angerufen zuerst“ wie unter `/crm/handy`.

✅ **Erledigt** (19.10.2026): beides — „Anrufe starten“ in der Lead-Liste nimmt genau deren
Filter und Suche mit; ohne eigene Sortierung zuerst die am längsten nicht angerufenen. Bis zu
500 Leads je Runde; „Überspringen“ geht weiter ohne Eintrag. Am Ende eine Zusammenfassung.

## Status und Termin aus dem Skript

Die Antworten im Skript tragen, was sie bedeuten („Termin vereinbart“, „kein Interesse“ …);
das baut [Skript 0.11](../../../skript/roadmap/v0-11/index.md). Das CRM liest am Ende des
Gesprächs den gegangenen Weg und setzt daraus Status und Termin des Leads. Ergibt der Weg
nichts, bleibt der Status.

✅ **Erledigt** (19.10.2026): Die Anrufansicht sammelt die Ergebnisse (`Continuation.outcome`,
`ScriptSection.outcome` aus [Skript 0.11](../../../skript/roadmap/v0-11/index.md)); der Server
nimmt das **letzte**, das der Typ zuordnet (`calls.status_for`), „Termin“ setzt
`appointment`. Beim Abschluss steht der vorgeschlagene Status da und lässt sich ändern.

## Formulare nach den echten Daten

Heute ist ein Lead eine Verkaufschance einer Organisation mit „Titel“; Vor- und Nachname gibt
es nur beim Kontakt. Gedacht ist der Lead als die Person, die man anruft. Datenmodell und
Formulare werden nach der NocoDB-Datenbank neu geschnitten, sobald es einen Zugang zum Lesen
gibt (`NOCODB_URL`, `NOCODB_TOKEN` in der `.env`). Hängt mit dem Abgleich in
[0.3](../v0-3/index.md) zusammen; was zuerst kommt, entscheidet sich nach dem Blick in NocoDB.

✅ **Erledigt** (19.10.2026): „Lead anlegen“ (Liste und Organisation) fragt Vorname, Nachname,
Firma, Rolle, Telefon, E-Mail, LinkedIn, Status, Quelle, Zuteilung, Notiz ab
(`PersonLeadSheet.svelte`, `/api/crm/leads`); eine vorhandene Firma wird am Namen gefunden, die
Nummer darf man schreiben, wie man sie spricht. Der Titel eines Leads ist in der Liste
ausgeblendet (Spaltenwahl).
