# CRM 0.3 — NocoDB

**Status:** ✅ fertig (19. Oktober 2026). Braucht [CRM 0.1](../v0-1/index.md) und den ausgehenden HTTP-Client
aus [Core 0.8](../../../../roadmap/v0-8/index.md#ausgehender-http-client).

## Neu in dieser Version

- **Neu:** **Alles aus NocoDB:** Alle Einträge aus NocoDB im CRM – Personen als Leads, Kontakte und Organisationen, alle Felder unter „Aus NocoDB“.
- **Neu:** **Weitere NocoDB-Tabellen:** Jede weitere NocoDB-Tabelle (Sales, Projekte, Tickets …) als eigene Seite mit Filtern.
- **Neu:** **NocoDB-Einstellungen:** Verbindung, Tabellen, Zuordnung der Felder, „Jetzt abgleichen“.
- **Neu:** **Abgleich nach Zeitplan:** Status zurück nach NocoDB, Webhook.
- **Geändert:** **Einheitliche Listen:** Leads, Organisationen und Tabellen sehen gleich aus und haben Filter.

Der Abgleich des CRM mit NocoDB — vorher stand er in Core 1.0, dann als CRM 0.2. Am
18. Oktober 2026 hinter [0.2 (Englisch)](../v0-2/index.md) gerückt: dafür fehlen noch Zugang
zu einem NocoDB zum Testen und die [offenen Entscheidungen](../funktionsliste.md#offene-entscheidungen)
zu Tabellen, Feldern und Richtung.

| Punkt | Status |
|---|---|
| [Import von NocoDB](#import-von-nocodb) | ✅ |
| [NocoDB über die Einstellungen](nocodb-einstellungen.md): gleiche Listen mit Filtern, Verbindung aus dem Core, Tabellen, Abgleich, Feldzuordnung | ✅ |
| [Zeitplan](#zeitplan) | ✅ |
| [Zurückschreiben](#zurückschreiben) | ✅ |
| [Webhook](#webhook) | ✅ |

## Import von NocoDB

Gewünscht am 18. Oktober 2026: alle Einträge der NocoDB im CRM haben. Die Tabelle
„Organisationen“ ist eine Zeile je Person bei einer Firma (3415 Zeilen); „Unterkontakte“ ist
leer, „Kontakthistorie“ hat eine Zeile. Deshalb fest für diesen Aufbau, ohne die
Zuordnungsoberfläche aus Punkt 15.

✅ **Erledigt** (18.10.2026): `crm_nocodb_import` (`modules/crm/backend/nocodb.py`), Zuordnung
und Regeln unter [Import aus NocoDB](../../index.md#import-aus-nocodb). Neu im Modell:
`Organization.industry`, `Contact.linkedin_url`, die Status Mehrwert-Call und Mehrwert-Call
FollowUP (Migration `0002`). Erster Lauf: 3302 Organisationen, 3385 Kontakte, 3414 Leads.

Am selben Tag nachgezogen: die ganze NocoDB-Zeile am Lead (`external_data`, Migration `0003`)
und die übrigen Tabellen der Base als Spiegel, an die Leads gehängt (`ExternalRecord`,
`ExternalLink`); angezeigt unter „Aus NocoDB“ bei Lead und Organisation. Erster Lauf: 6
Projekte, 12 von 76 Sales und 25 von 83 Tickets mit einem Lead verknüpft; die Abos tragen in
NocoDB keine Verknüpfung.

Dazu jede dieser Tabellen als eigene Seite der App (`/crm/nocodb/<tabelle>`, Gruppe „NocoDB“ in
der Seitenleiste), auch die leeren (Server, Ausgaben, Unterkontakte) — `ExternalTable`,
Migration `0004`.

## NocoDB

Aus dem [CRM-Plan](../funktionsliste.md) die Punkte
[6](../funktionsliste.md#6-ausgehender-http-client-im-backend),
[14](../funktionsliste.md#14-nocodb-verbindung-und-tabellenkonfiguration-einrichten),
[15](../funktionsliste.md#15-feld--und-beziehungszuordnung-nocodb--crm),
[16](../funktionsliste.md#16-erstimport-von-organisationen-kontakten-leads-und-aktivitäten),
[17](../funktionsliste.md#17-hintergrundlauf-und-synchronisationsprotokoll),
[18](../funktionsliste.md#18-webhook-endpunkt-für-nocodb),
[20](../funktionsliste.md#20-ergebnisse-und-aktivitäten-zurück-nach-nocodb) und
[27](../funktionsliste.md#27-zwei-wege-abgleich-mit-nocodb). Erst holen, dann planmäßig abgleichen,
dann zurückschreiben; Punkt 27 kommt zuletzt, weil er alles davor voraussetzt.

Die offenen Fragen zu Tabellen, Feldern und Führung stehen unter
[Offene Entscheidungen](../funktionsliste.md#offene-entscheidungen) im CRM-Plan.

## Zeitplan

✅ **Erledigt** (19.10.2026): „Automatisch abgleichen“ in den NocoDB-Einstellungen (alle 15, 30,
60 Minuten, alle 4 Stunden, einmal am Tag). Ohne eigenen Dienst: wer das CRM öffnet, stösst
`/api/crm/tick` an, und ist ein Lauf fällig, startet er im Hintergrund. Auf einem Server dazu ein
Timer mit `crm_nocodb_import --if-due` (gleiche Frist). Einen systemd-Timer bringt erst der
Betrieb aus Core 1.1 mit. Das Protokoll ist der Stand in `DATA_DIR/crm_sync.json` mit Bericht.

**Seit Core 1.3 ([Zeitpläne für Module](../../../../roadmap/v1-3/index.md#zeitpläne-für-module)):**
Der Abgleich ist die Aufgabe `crm.nocodb_sync` des Core und läuft im Dienst `run_schedules`,
auch ohne Besuch. `/api/crm/tick` und `--if-due` gibt es nicht mehr.

## Zurückschreiben

✅ **Erledigt** (19.10.2026): Schalter „Status nach NocoDB zurückschreiben“. Ändert sich der
Status eines Leads — nach einem Anruf, in der Liste, auf der Lead-Seite —, schreibt
`nocodb.push_status` ihn nach dem Speichern in die Spalte der Zuordnung, als die Option, die
diesem Status zugeordnet ist. Danach gilt der Lead als abgeglichen (kein Konflikt beim nächsten
Import). Nicht während des Imports. Fehler stehen im Stand des Abgleichs. Nur der Status —
Notizen und Anrufe gehen nicht zurück (Punkt 27, voller Zwei-Wege-Abgleich, bleibt offen).

## Webhook

✅ **Erledigt** (19.10.2026): `POST /api/crm/nocodb/webhook` startet den Abgleich, wenn keiner
läuft. Angemeldet wird mit einem API-Schlüssel eines Admins (Einstellungen → Schnittstellen,
`Authorization: Bearer …`) — kein offener Endpunkt. Die Adresse steht in den
NocoDB-Einstellungen zum Kopieren.

