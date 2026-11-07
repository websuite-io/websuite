# NocoDB über die Einstellungen

**Stand:** Plan und Umsetzung vom 18. Oktober 2026 — alle Punkte ✅. Gehört zu [CRM 0.3](index.md); braucht aus
[Core 1.3](../../../../roadmap/v1-3/index.md) die [Datentabelle](../../../../roadmap/v1-3/index.md#datentabelle)
und die [Verbindungen](../../../../roadmap/v1-3/index.md#verbindungen).

Der Import läuft (3414 Leads, alle weiteren Tabellen als Spiegel unter `/crm/nocodb/<tabelle>`),
aber fest verdrahtet: Zugang in der `.env`, Zuordnung in `nocodb.parse()`. Und die drei Listen
— Leads, Organisationen, NocoDB-Tabellen — sehen verschieden aus; nur die Leads haben Filter.

Ziel: Die Listen sehen gleich aus und haben Filter. NocoDB richtet man ganz in den
Einstellungen ein — Verbindung, Tabellen, Zuordnung, Abgleich —, ohne Code.

## Entschieden (18. Oktober 2026)

| Frage | Entscheidung |
|---|---|
| Wer richtet ein? | **Nur Admins**, gilt fürs Team. Die anderen sehen die Tabellen. |
| Wo liegt die Verbindung? | **Im Core** (Einstellungen → Verbindungen). Eine App, die die Art unterstützt, aktiviert sie in ihren Einstellungen — das CRM wählt dort eine NocoDB-Verbindung. Dieselbe Verbindung an beiden Orten. |
| Wie weit ohne Code? | **Alles**: Tabellen an/aus, Namen, Seitenleiste, welche Tabelle die Personen sind, Feldzuordnung, Status-Zuordnung. |
| Richtung | **Erst nur NocoDB → CRM**, per Knopf. Zurückschreiben und Zeitplan später. |

## Punkte

| Punkt | Wo | Status |
|---|---|---|
| [Einheitliche Listen mit Filtern](#einheitliche-listen-mit-filtern) | Core: [Datentabelle](../../../../roadmap/v1-3/index.md#datentabelle); CRM: Leads, Organisationen, NocoDB-Tabellen | ✅ |
| [Verbindung aktivieren](#verbindung-aktivieren) | Core: [Verbindungen](../../../../roadmap/v1-3/index.md#verbindungen); CRM: Art `nocodb` | ✅ |
| [Tabellen verwalten](#tabellen-verwalten) | CRM | ✅ |
| [Abgleich im Hintergrund](#abgleich-im-hintergrund) | CRM | ✅ |
| [Feldzuordnung](#feldzuordnung) | CRM | ✅ |

## Einheitliche Listen mit Filtern

Alle drei Listen nutzen die Datentabelle des Core: gleiche Toolbar (Suche, „Filter (n)“,
Spaltenwahl), gleiche Tabelle, Blättern, Zustand in der Adresse.

- **Leads:** Filter wie heute (Status, zugeteilt, kontaktiert vor/nach, nie angerufen),
  Massenaktionen bleiben.
- **Organisationen:** neu Branche, Ort, Herkunft, mit/ohne Telefon; Blättern statt der
  Kappung bei 500.
- **NocoDB-Tabellen:** Filter aus dem Spaltentyp — Auswahl (SingleSelect/MultiSelect mit
  ihren Optionen), Zahl von/bis, Datum von/bis, ja/nein, sonst Text. Gefiltert wird am Server
  (JSON-Filter der Datentabelle).

✅ **Erledigt** (18.10.2026). Die Organisationen filtern nach Branche und Ort (Text) und nach
Telefon, E-Mail, Webseite (gefüllt/leer); Herkunft steht am Lead. Die Lead-Filter heißen in
der Adresse jetzt `status`, `an`, `kontakt`, `angerufen`, `quelle`. Die Spalten speichert der
Import mit Typ und Optionen (`ExternalTable.columns`).

## Verbindung aktivieren

Das CRM meldet die Verbindungsart **`nocodb`** an (Felder Adresse und Token; die Prüfung
liefert die Basen). In den CRM-Einstellungen wählt ein Admin eine NocoDB-Verbindung oder legt
dort eine neue an — sie liegt dann im Core und erscheint auch unter Einstellungen →
Verbindungen. Danach wählt er die **Base**.

Das CRM speichert nur, was es selbst betrifft — Kennung der Verbindung, Base, Tabellen,
Zuordnung, letzter Lauf — in `DATA_DIR/crm_nocodb.json`; Adresse und Token holt es zur
Laufzeit aus dem Core. Die `.env` (`MODULSTACK_NOCODB_*`) bleibt Rückfall, solange nichts
gewählt ist.

✅ **Erledigt** (18.10.2026): Art `nocodb` in `apps.py` (Prüfung liefert die Basen),
`nocodb_config.py`, `/api/crm/nocodb` (`api.py`), Abschnitt „NocoDB“ unter Einstellungen im CRM
(`NocoDBSettings.svelte`, nur Admins). Die NocoDB von BIT-TAG ist so eingerichtet; die `.env`
braucht es dafür nicht mehr.

## Tabellen verwalten

Knopf **„Tabellen aktualisieren“** liest alle Tabellen der Base mit Spalten und Typen. Je
Tabelle: übernehmen an/aus · Anzeigename · in der Seitenleiste ja/nein · Rolle „Personen
(Leads)“ (genau eine) oder „weitere Tabelle“ · Zeilen · neu/verschwunden. Neue Tabellen
kommen bei jedem Aktualisieren von selbst dazu, voreingestellt „übernehmen“.

`ExternalTable` bekommt dafür Anzeigename, Seitenleiste, an/aus und Spalten mit Typ und
Optionen. Die Einstellung „Webseite anzeigen“ bleibt je Konto.

✅ **Erledigt** (18.10.2026): `POST /api/crm/nocodb/discover`; Name und Seitenleiste wirken
sofort, an/aus und die Personentabelle beim nächsten Abgleich. Eine ausgeschaltete Tabelle
verschwindet beim Abgleich samt ihren Zeilen aus dem CRM. Migration `0005` (`label`,
`in_sidebar` an `ExternalTable`).

## Abgleich im Hintergrund

Knopf **„Jetzt abgleichen“** startet `crm_nocodb_import` als eigenen Prozess (Muster der
Modul-Installation), der Stand liegt in `DATA_DIR/crm_sync.json`. Die Seite zeigt Fortschritt
und danach den Bericht je Tabelle: neu, aktualisiert, unverändert, Konflikte, Fehler.

✅ **Erledigt** (18.10.2026): `crm_nocodb_import --job`; ein zweiter Start, während einer läuft,
gibt 409; ein Lauf, dessen Prozess weg ist, gilt als gescheitert. Tests:
`modules/crm/backend/test_nocodb_settings.py`.

## Feldzuordnung

Für die Personentabelle wählt man je CRM-Feld eine Spalte — vorbelegt mit der heutigen
Zuordnung ([Import aus NocoDB](../../index.md#import-aus-nocodb)):

- Organisation: Name, Branche, Ort, Webseite, E-Mail, Straße, PLZ
- Kontakt: Name (geteilt in Vor- und Nachname) **oder** Vorname und Nachname getrennt, Rolle,
  E-Mail, Telefon, LinkedIn
- Lead: Status, Quelle, Notizen

„Nicht übernehmen“ ist immer wählbar; Typfehler meldet das Speichern. Dazu die
**Status-Zuordnung**: je Option der Status-Spalte ein Status des CRM; Unbekanntes wird „Lead“
und steht im Bericht. Alle übrigen Spalten bleiben unter „Aus NocoDB“.

✅ **Erledigt** (18.10.2026): `nocodb.DEFAULT_FIELDS`, `effective_mapping()`, `parse(row, mapping)`;
gespeichert wird nur, was von der Vorgabe abweicht. Der Server prüft Feld, Spalte und Status
(400 mit dem, was nicht stimmt). Abschnitt „Zuordnung“ in den CRM-Einstellungen; Vor- und
Nachname getrennt gehen vor dem ganzen Namen.

## Später

- Abgleich nach Zeitplan (systemd-Timer; braucht den Betrieb aus [Core 1.1](../../../../roadmap/v1-1/index.md)).
- Zurückschreiben nach NocoDB ([Punkte 20 und 27](../funktionsliste.md#20-ergebnisse-und-aktivitäten-zurück-nach-nocodb)).
