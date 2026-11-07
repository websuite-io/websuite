# Datenzugriff der Module

**Status:** ○ geplant - Konzept vom 25.10.2026, wartet auf Dustins Okay.

**Gewünscht von Dustin:** Unter Einstellungen → Module öffnet man ein Modul und stellt ein, auf die
Daten welcher anderen Module es zugreifen darf (CRM auf Projekte? auf Tickets? …). Ein Modul soll
nicht einfach alle Daten lesen - vor allem kein selbst gebautes oder fremdes Modul.

## Ehrlich vorweg: was sich erzwingen lässt und was nicht

| Weg zu fremden Daten | heute | erzwingbar? |
|---|---|---|
| **Unsere Module** importieren aus anderen nur deren `public/` und nur mit `depends_on` | geprüft beim Bauen (`check-layers.mjs`, `test_layers.py`) | ja - beim Bauen |
| Ein **installiertes Paket** (Store oder hochgeladen) bringt Python-Code mit | läuft im selben Prozess wie alles andere | **nicht zur Laufzeit**: Code im selben Prozess kann jede Tabelle lesen (ORM, rohes SQL), jedes Geheimnis aus der Datenbank. Eine Sperre im Code hält nur ehrliche Module auf. |
| Die **Oberfläche** eines Moduls (Svelte) | läuft in derselben Seite mit derselben Sitzung | **nicht im Browser**: sie kann jede `/api`-Adresse mit den Rechten des Kontos aufrufen; der Server sieht nicht, welches Modul fragt |
| Wege über die Registry: Tabellen (`/api/db`), MCP-Werkzeuge, Ereignisse, Beiträge | prüfen Rechte des **Kontos**, nicht des Moduls | ja - wo der Core vermittelt |

Darum drei Schichten - die ersten zwei schützen vor Versehen und machen sichtbar, die dritte
schützt vor böser Absicht.

## Schicht 1: erklären und freigeben

- **Im Manifest** nennt ein Modul, worauf es zugreift: `data_access: {"crm": "read", "projekte": "write"}`
  - zusätzlich zu `depends_on` (was es braucht, damit es überhaupt läuft).
- **Einstellungen → Module → Modul öffnen → „Datenzugriff“:** je anderes Modul ein Schalter
  (kein / lesen / schreiben), vorbelegt mit dem, was das Manifest nennt; der Admin kann einschränken.
  Beim Installieren steht die Liste vor dem Okay (wie heute die Berechtigungen `db`, `network` …).
- **Gespeichert** in `DATA_DIR/modules.json` neben An/Aus, im Ereignisspeicher protokolliert.

## Schicht 2: alle Wege des Core prüfen die Freigabe

- **`public/`-Funktionen** bekommen eine Prüfung im Core: `@public_api("crm", "read")` am Eingang;
  wer ruft, ergibt sich aus dem Modul der aufrufenden Datei. Ohne Freigabe `AccessError`.
- **Beiträge und Plätze** (`contributions`, `listFields`, `sideGroups`): ein Modul trägt nur zu
  Plätzen von Modulen bei, auf die es Zugriff hat.
- **MCP-Werkzeuge, Automationen, Webhooks:** Ereignisse eines Moduls bekommt ein anderes nur mit
  Freigabe („jeder Weg prüft gleich“).
- Test im Sicherheitsvertrag: ein Modul ohne Freigabe erreicht über keinen dieser Wege etwas.

## Schicht 3: fremden Code nicht ins Haus lassen

- **Beim Installieren** liest der Core den Python-Code des Pakets (wie `check-layers` beim Bauen):
  - erlaubt sind Importe aus dem Core, aus sich selbst und aus `public/` freigegebener Module;
  - abgelehnt werden `django.db.connection`, rohes SQL, `apps.get_model` fremder Apps, `os.system`,
    `subprocess`, `eval`/`exec`, `importlib` mit fremden Namen.
  Das hält kein entschlossenes Paket auf (Python ist zu beweglich), macht Absicht aber sichtbar.
- **Signiert:** ohne Einstellung nur Pakete aus dem signierten Katalog des Stores; eigene Pakete
  nur mit dem Schalter „Ungeprüfte Module erlauben“ und Warnung.
- **Später, für fremde Module wirklich getrennt:** das Backend des Moduls in einem eigenen Prozess
  (eigener Container) mit eigenem Datenbank-Benutzer, der nur seine Tabellen sieht, und Zugriff auf
  andere nur über die API mit einem Schlüssel je Modul; die Oberfläche in einem abgeschotteten
  iFrame, die mit der App nur über Nachrichten spricht. Erst das schützt gegen Absicht - großer Umbau,
  eigene Version.

## Reihenfolge und Aufwand

| Stufe | Was | Aufwand | Status |
|---|---|---|---|
| 1 | `data_access` im Manifest, Seite „Datenzugriff“ am Modul, beim Installieren anzeigen | 2 Tage | ○ |
| 2 | Prüfung an `public/`, Beiträgen, Ereignissen, MCP; Sicherheitsvertrag | 2–3 Tage | ○ |
| 3 | Code-Prüfung beim Installieren, nur signierte Pakete als Vorgabe | 1½ Tage | ○ |
| 4 | Getrennte Prozesse und abgeschottete Oberfläche für fremde Module | 2–3 Wochen | ○ eigene Version |
