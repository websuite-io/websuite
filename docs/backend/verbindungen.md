# Verbindungen

Zugänge zu anderen Diensten — NocoDB, später Nextcloud, Libre Workspace … — speichert **der
Core**, gemeinsam fürs Team. Gepflegt werden sie unter **Einstellungen → Verbindungen** (nur
Admins); eine App, die eine Art unterstützt, **wählt** in ihren eigenen Einstellungen eine aus
und speichert nur deren `id`.

## Teile

| Wo | Was |
|---|---|
| `core/backend/platform/models.py` | `Connection`: Art, Name, Adresse, Geheimnis, `options`, letzte Prüfung |
| `core/backend/registry/__init__.py` | `ConnectionKind`, `register_connection_kind()` — die Arten melden Module an |
| `core/backend/platform/connections.py` | `get(id, kind)` für Module, `available_kinds()`, `check_url()` |
| `core/backend/platform/connections_api.py` | `/api/connections` |
| `core/frontend/platform/connections/` | Reiter `ConnectionsSettings`, `ConnectionDialog`, `ConnectionPicker`, `ConnectionStatus` |

## Eine Art anmelden

Im `ready()` des Moduls:

```python
register_connection_kind(
    ConnectionKind(
        kind="nocodb",
        label="crm.connection.nocodb",                 # Schlüssel für t()
        fields=(
            {"name": "url", "label": "crm.connection.url", "type": "url"},
            {"name": "secret", "label": "crm.connection.token", "type": "secret"},
        ),
        test=test_connection,                          # (connection) -> {ok, detail, extra}
        in_use=connection_in_use,                      # (connection) -> [t()-Schlüssel]
    ),
    module="crm",
)
```

`url` und `secret` sind Spalten der Verbindung, jedes andere Feld landet in `options`. Eine Art
erscheint nur, solange ihr Modul eingeschaltet ist. `extra` aus der Prüfung geht an den Browser
(beim CRM: die Basen von NocoDB) — darin steht nie das Geheimnis.

In den Einstellungen oder Formularen der App wählt man mit
`<ConnectionPicker kind="nocodb" bind:value={id} />`. Stehen zwei auf einer Seite, sagt
`label` (schon übersetzt), wofür jede ist — etwa WordPress und Umami bei den
[Webseiten](../module/webseiten/index.md).

## Zur Stelle in der App

Ein Feld kann sagen, wo es in der App hinter der Adresse entsteht — meist der API-Schlüssel:

```python
{"name": "secret", "label": "automationen.n8n.connection.apiKey", "type": "secret",
 "open": {"path": "/settings/api", "label": "automationen.n8n.connection.apiKey.open"}},
```

Der Dialog zeigt dann neben dem Feld einen Link („In n8n anlegen“), sobald eine Adresse dasteht.
`path` hängt an die Adresse samt deren Pfad (`https://server/n8n` + `/settings/api`) und muss
mit `/` beginnen, nicht `//` — sonst lehnt `register_connection_kind` ab. Ist das Desktop-Modul an
und der Bildschirm breit genug, geht die Stelle als Fenster links auf, und der Dialog bleibt
rechts daneben bedienbar (ohne Abdunklung): links kopieren, rechts einfügen. Sonst ein neuer Tab.

Im Fenster steht neben dem Titel „Zu API-Schlüssel springen“ (der Name des Feldes). Die Adresse
einer fremden Seite im Rahmen kann die App nicht lesen, nur dass sie neu geladen hat — landet man
nach der Anmeldung auf der Startseite, wird der Knopf hervorgehoben und führt zurück zur Stelle.
Apps, die das Einbetten verbieten (`X-Frame-Options`), bleiben im Fenster leer; ein Klick auf den
Fenstertitel öffnet die Seite dann in einem Tab.

| Art | Feld | Stelle |
|---|---|---|
| n8n | API-Schlüssel | `/settings/api` |
| NocoDB | API-Token | `/#/account/tokens` |
| Nextcloud | App-Passwort | `/settings/user/security` |
| ERPNext, Frappe (Helpdesk, Frappe CRM) | API-Schlüssel | `/app/user` (im Benutzer: API-Zugang) |
| WordPress | Anwendungspasswort | `/wp-admin/profile.php#application-passwords-section` |

Umami hat keine feste Stelle (Schlüssel oder Passwort) und bekommt keinen Link.

## Eine Art für mehrere Module

Dieselbe Art dürfen mehrere Module anmelden, wenn ihre Felder gleich sind (Name und Typ) – etwa
`frappe` vom Helpdesk der Tickets und von Frappe CRM, wenn beide auf einer Frappe-Instanz laufen.
Dann gibt es **eine** Verbindung für beide:

- Die erste Anmeldung ist die Art (`CONNECTION_KINDS[art]`), jede weitere hängt in `also`.
- Die Art erscheint, solange eines der Module an ist – mit den Texten und der Prüfung des ersten
  davon (`kind.shown(is_enabled)`); jedes Modul bringt seine Texte unter seiner eigenen Kennung mit.
- „Benutzt von“ fragt alle Module (`kind.users(connection)`).
- Andere Felder oder dasselbe Modul zweimal: `RegistryError` beim Start.

## Regeln

- **Das Geheimnis steht verschlüsselt in der Datenbank** (seit 8.11.2026, `SealedTextField` in `platform/sealed.py`,
  AES-GCM mit einem Schlüssel aus `SECRET_KEY`): ein Abzug der Datenbank allein verrät kein Token. Im Code ist
  `connection.secret` der Klartext. Wer `SECRET_KEY` wechselt, nimmt den alten in `SECRET_KEY_FALLBACKS` mit –
  sonst sind die Geheimnisse leer und müssen neu eingetragen werden.
- **Das Geheimnis verlässt den Server nie.** Die API sagt nur `has_secret`; ein leeres Feld
  beim Ändern behält das alte. Module holen es mit `connections.get(id, kind)`.
- **Nicht in `/api/db`, nicht in der Sicherung** — eine Sicherung ist eine Datei, die
  herumliegt.
- **Nur `https://`**; `http://localhost` geht zum Entwickeln.
- Lesen darf jedes angemeldete Konto (eine App zeigt, was sie nutzt); anlegen, ändern,
  prüfen und löschen nur Admins (403).
- Löschen fragt nach und nennt, wer die Verbindung nutzt (`in_use`).

## API

| Aufruf | Was |
|---|---|
| `GET /api/connections` | `{kinds, connections}` |
| `POST /api/connections` | anlegen: `{kind, label, url, secret, options}` |
| `PUT /api/connections/{id}` | ändern; leeres `secret` behält das alte |
| `DELETE /api/connections/{id}` | löschen |
| `POST /api/connections/{id}/test` | prüfen: `{ok, detail, extra}`; das Ergebnis steht danach an der Verbindung |

Tests: `core/backend/platform/test_connections.py`.

## Verbindungen sind keine Apps

Eine Verbindung ist eine Integration: ERPNext, Umami, NocoDB oder Nextcloud stehen hinter den
Modulen, die sie nutzen (Buchhaltung, Webseiten, CRM, Tickets), und erscheinen nicht im
App-Menü oder als Kachel (entschieden am 19.10.2026, siehe
[Anbieter](../roadmap/v1-3/anbieter.md)). Wer eine App selbst öffnen will, trägt sie unter
Einstellungen → Module und Apps ein oder bekommt sie über Libre Workspace
([Apps](../roadmap/v1-3/apps.md#erledigt-apps-des-systems-im-core)).

**Art `frappe` (seit 26.10.2026):** meldet zuerst das Modul [Frappe](../module/frappe/index.md) an; Frappe CRM und Helpdesk melden sie mit gleichen Feldern weiter an und hängen mit `depends_on: frappe` davon ab.

**MCP-Server (seit Core 1.3.6):** Art `mcp` vom Core selbst, mit eigener Seite und Werkzeugen – [MCP-Verbindungen](mcp-verbindungen.md). Verbindungsarten können seitdem Felder `select` und `toggle`, Bedingungen (`when`), Tooltips (`hint`) und eine Prüfung (`clean`) haben.

## Dateien über WebDAV

**Seit Core 1.3.8.** Wer Dateien in einer Ablage mit WebDAV liest oder ablegt (Nextcloud über die
Art `nextcloud`), nimmt den Client des Core, `core/backend/outbound/webdav.py` – keine eigene Kopie.
Er läuft über den [Weg nach außen](../../core/backend/outbound/__init__.py) und bringt dessen Regeln
mit: Zeitlimits, Protokoll (`OutboundCall`, ohne Inhalt und Kopfzeilen), keine Weiterleitungen, auf
einer Demo nichts nach außen.

```python
from core.backend.outbound.webdav import WebDav, join

dav = WebDav.nextcloud(connection.url, username, connection.secret, purpose="crm.nextcloud",
                       error=NextcloudError)
for entry in dav.list(join("/Kunden/Acme", "Freigegeben")) or []:
    ...
```

| Methode | WebDAV | Was |
|---|---|---|
| `kind(path)`, `stat(path)` | `PROPFIND`, Tiefe 0 | Ordner, Datei oder fehlt; Größe, Änderung, `oc:fileid` |
| `list(path)` | `PROPFIND`, Tiefe 1 | was direkt im Ordner liegt (`Entry`), `None` wenn er fehlt |
| `open(path, range, max_bytes=…)` | `GET` | gestreamt, mit `Range`, Grenze der Größe und Gesamtfrist |
| `put_new(folder, name, content, size=…)` | `PUT` mit `If-None-Match: *` | gestreamt; gibt es den Namen, `name (2).pdf` – überschrieben wird nie, nie wiederholt |
| `make_folders(path)` | `MKCOL` je Stufe | 201 angelegt, 405 gab es schon |
| `delete(path)`, `move(a, b)` | `DELETE`, `MOVE` mit `Overwrite: F` | |
| `link(folder, file_id)` | – | wo es in Nextcloud aufgeht (`/index.php/f/123`) |

- **Pfade** sind absolut in der Ablage und werden vor jedem Aufruf geprüft (kein `.`/`..`, kein `\`,
  keine Steuerzeichen). Zusammengesetzt wird mit `join(base, *stufen)` – das Ergebnis liegt immer unter
  `base`. Was Benutzer eingeben, säubern `clean_path` (ein Ordner), `clean_folder` (ein Unterordner)
  und `clean_name` (ein Dateiname); `list` nennt nur Einträge genau eine Stufe unter dem Ordner.
- **XML** der `PROPFIND`-Antwort: höchstens 4 MB gelesen, nur UTF-8, kein `<!DOCTYPE`/`<!ENTITY`, dann
  `xml.etree` – keine Regex über das XML.
- **Fehler** sind `WebDavError` (Meldung, `status`, Anfang der Antwort für Prüfprogramme); mit `error=`
  nimmt ein Modul seine eigene Unterklasse.

Es nutzen ihn `crm.nextcloud` (Ordner am Kunden), `crm.gespraeche` (Aufnahmen im Kundenordner),
`tickets.nextcloud_deck` (Anhänge in den Ordner des Kunden) und `kundenportal.dokumente` (Dokumente aus
dem Kundenordner im Portal). Tests: `core/backend/outbound/test_webdav.py`.

**Große Uploads:** Django schreibt hochgeladene Dateien ab 2,5 MB in `FILE_UPLOAD_TEMP_DIR` =
`DATA_DIR/tmp/uploads` (nicht `/tmp`, im Container oft klein); was ein abgebrochener Prozess dort
liegen lässt, räumt die Aufgabe `core.uploads.cleanup` nach einem Tag weg. Die Grenze je Endpunkt
prüft `upload_limit` vor dem Lesen (`core/backend/platform/uploads.py`).
