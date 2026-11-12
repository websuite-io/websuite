# Editionen: Community und Business

**Stand:** Plan vom 6. November 2026. Gehört zu [Core 1.3](index.md), baut auf den
[Update-Kanälen](kanaele.md) auf. ◐ zum größten Teil gebaut (7.11.2026), offen siehe Punkte-Tabelle.

Die WebSuite gibt es in zwei Editionen. **Community** ist kostenlos. **Business** braucht einen
**Lizenzschlüssel**, den es in **zwei Lizenzen** gibt: **Business Updates** (Updates zuerst) und
**Business Support** (dazu Support-Tickets). Beide zeigen die Software als „Business“. Wer keinen Schlüssel einträgt, bekommt eine **Warnung**, dass alle Updates – auch
Sicherheitsupdates – erst **14 Tage nach Business** ankommen.

## Was die Editionen unterscheidet

| | Community | Business Updates | Business Support |
|---|---|---|---|
| Preis | kostenlos | mit Lizenzschlüssel | mit Lizenzschlüssel (teurer) |
| Kanal | Community | Business | Business |
| Updates (Funktionen **und** Sicherheit) | **14 Tage nach Business** | sobald ein Stand freigegeben ist | sobald ein Stand freigegeben ist |
| Support-Tickets an den Hersteller | nein | nein | **ja**, mit Antwortzeit aus der Lizenz |
| Fehler melden, Dokumentation | ja | ja | ja |
| Testserver (dev) | nein | ja | ja |
| Anzeige in der Software | „Community“ | „Business“ | „Business“ (Karte: „Business · Support“) |
| Code | derselbe, AGPL | derselbe, AGPL | derselbe, AGPL |

Der Code ist in allen drei Fällen derselbe und frei. Bezahlt wird für **Tempo und Betreuung**, nicht
für Funktionen. Darum steht der Unterschied beim Update-Zugang und beim Support, nicht in
gesperrten Seiten.

## Anzeige in der Software

Die Edition steht an drei Stellen, jeweils ruhig und ohne Erklärabsatz:

- **Kopfzeile:** ein kleines Abzeichen neben dem Logo (wie früher „Beta“): *Community* (Rand, grau),
  *Business* (Akzentfarbe), *Test* (Business-Schlüssel, Rolle Test) und *Alpha* auf Entwicklungsständen. Am Handy nur der Anfangsbuchstabe.
  Der Tooltip nennt Edition, Version und – bei Community – die Frist („Updates 14 Tage nach
  Business“).
- **Einstellungen → Über → Edition:** eine Karte mit Edition, Version, Kanal und dem Schlüssel
  (nur die letzten vier Zeichen), bei Business Kunde und Laufzeit; Knöpfe **Schlüssel eintragen**
  und **Schlüssel entfernen**.
- **Fußzeile und Anmeldeseite:** die Zeile „WebSuite · Community Edition · freie Software unter der
  GNU Affero General Public License …“ nennt die Edition, damit auch auf Bildschirmfotos und in
  Support-Anfragen sichtbar ist, welche Edition läuft.

Texte über `t()`, Deutsch und Englisch; Farben nur über Tokens.

## Produktionsserver und Testserver

- In der Karte „Edition“ gibt es mit Schlüssel eine Auswahl **Rolle: Produktion | Test**. Die
  Rolle des Servers steht in `DATA_DIR/edition.json` und geht an den Lizenzserver.
- **Test** läuft im Kanal **Beta**: jede Beta, bevor sie die fertige Version für Business wird. Den Kanal
  Beta gibt es **nur mit Business-Schlüssel**; ohne Schlüssel steht er nicht in der Auswahl. **Alpha** ist rein
  intern (entschieden 7.11.2026, [vier Stränge](kanaele.md#vier-stränge-entschieden-7112026)).
- **Produktion** läuft im Kanal **Business** (oder Community ohne Schlüssel). Will ein Kunde Betas schon
  produktiv nutzen, stellt er auch den Produktivserver auf **Beta** – nach einer Bestätigung (entschieden
  7.11.2026).
- Ein Server mit Rolle Test zeigt das Abzeichen *Test* und in der Kopfzeile den Tooltip „Testserver
  – bekommt die Beta, nicht für den Betrieb“. Daten des Testservers sind nicht für Produktion bestimmt;
  das Wechseln der Rolle eines laufenden Servers verlangt eine Bestätigung.

## Vom Testserver in die Produktion (entschieden 7.11.2026)

- **Übernehmen:** Der Lizenzserver sagt dem Produktivserver bei jeder Prüfung, welche Version auf dem
  Testserver läuft (`test_server` in der Antwort von `/v1/check`). Ist sie neuer, zeigt Einstellungen → Updates
  „Testserver: v1.3.2-beta.3“ mit **Übernehmen**; der Produktivserver spielt dann genau diese Version ein
  (`/api/updates/adopt`, Administrator mit frischer Anmeldung, `target` in `update.json`), mit Sicherung wie
  jedes Update. Alpha nie, älter nie. Danach wartet der Server im Kanal Business, bis Business gleichzieht.
- **Direkt oder über den Testserver – getrennt für Sicherheits- und Funktionsupdates:** auf dem
  Business-Produktivserver je ein Schalter **Direkt | Über den Testserver** (`policy` in `update.json`). Direkt:
  nachts die neueste Version, sobald es sie gibt. Über den Testserver: nachts nur, was der Testserver schon
  hatte – ist der Testserver weiter, die Version des Kanals; sonst seine Version, wenn sie in den Kanal passt;
  sonst wartet der Server („wartet auf den Testserver“). Ob ein Update ein Sicherheitsupdate ist, sagt der
  Lizenzserver (`security`). „Jetzt aktualisieren“ und „Übernehmen“ gelten immer – das entscheidet der Mensch.
- **Je Server, nicht je Modul:** die Module der WebSuite kommen mit dem Core in einem Paket
  ([1.3.9](../v1-3-9/index.md)); eine Version gilt für den ganzen Server. Für „einzelne Funktionen schon
  vorab“ gibt es [Vorab-Funktionen](#vorab-funktionen-entschieden-und-gebaut-7112026).

### Vorab-Funktionen (entschieden und gebaut 7.11.2026)

Neue Funktionen eines Moduls kommen als Erweiterung mit **`"preview": true`** in `extension.json` schon in der
fertigen Business-Version mit, sind aber aus. Der Administrator schaltet sie im Modul unter Erweiterungen
bewusst ein (Abzeichen **Vorab**); gemerkt wird das in `modules.json` unter `enabled`. Ohne Business-Edition
gibt es sie nicht – nicht in der Liste, nicht zu schalten, auch nicht über `modules.json`
(`state.preview_off`). Community bekommt die Funktion, wenn die Markierung weg ist. So nutzt ein Kunde eine
neue CRM-Funktion produktiv, ohne den ganzen Server auf Beta zu stellen.

Die Stufe (`"stage": "beta"`) bleibt davon getrennt: die 22 Erweiterungen auf Stufe Beta sind für alle da
wie bisher – „Vorab“ ist ein eigenes Merkmal (entschieden 7.11.2026).

## Schlüssel eintragen

### Bei der Installation

- **`install.sh --license-key <schlüssel>`** (oder `WEBSUITE_LICENSE_KEY` in der Umgebung, bei Docker
  in `.env`; Vorlage `.env.example`). Ohne Angabe läuft die Installation als Community.
- **In der Einrichtung** (`/einrichtung`, nach Sprache und [Lizenz](../../backend/anmeldung.md#einrichtung-und-lizenz))
  ein eigener Schritt **Edition** mit einem Feld „Lizenzschlüssel (optional)“ und den Knöpfen
  **Weiter** (primär) und **Ohne Schlüssel fortfahren**. Beim Weiter wird der Schlüssel geprüft,
  bevor der Schritt endet; ein Fehler steht am Feld („Schlüssel nicht gültig“, „keine Verbindung
  zum Lizenzserver“), der Rest der Einrichtung bleibt erreichbar.
- Die bestehende „Lizenz“ der Einrichtung (Zustimmung zur AGPL, `DATA_DIR/license.json`) bleibt etwas
  anderes als der **Lizenzschlüssel** der Business-Edition. In der Oberfläche heißt der Schlüssel
  „Business-Schlüssel“, damit beides nicht verwechselt wird.

### Später

Einstellungen → Über → Edition: eintragen, ändern, entfernen. Das ist **heikel** (ein Schlüssel ist
ein Geheimnis und schaltet einen Update-Zugang frei): nur Administratoren, **frische Anmeldung**
(`require_recent_login`), nicht mit API-Schlüssel erreichbar (`session_only`), jede Änderung im
Protokoll.

## Was der Schlüssel freischaltet

1. **Business-Kanal** (beide Lizenzen): der Update-Dienst darf die Business-Pakete laden und den
   Testserver auf dev betreiben. Ohne gültigen Schlüssel sieht der Server nur Community-Stände.
2. **Support-Tickets** (nur **Business Support**): in der Support-Karte der Kopfzeile erscheint
   **Support-Ticket erstellen** mit Antwortzeit und Kontakt aus der Lizenz. Der Dialog hat ein Feld
   „Was ist das Problem?“, einen Haken „Diagnose mitschicken“ (Version, Kanal, Edition, Rolle – nie
   Daten) und den Knopf **Ticket senden**. Danach steht „Meine Support-Tickets“ mit Stand (Punkt
   mit Tooltip) und Antworten in der Karte; neue Antworten kommen als Meldung in die Glocke. Bei
   **Business Updates** steht dort nur „Fehler melden“, mit einem ruhigen Hinweis „Support-Tickets
   gibt es mit Business Support“ (Tooltip, kein Banner, kein Toast).
3. **Kennzeichnung:** Abzeichen, Karte „Edition“ (mit Lizenz: *Updates* oder *Support*) und Fußzeile
   zeigen Business.

## Warnung ohne Schlüssel

Wer als Community läuft, soll wissen, was das bedeutet – für Administratoren, nie für normale
Benutzer:

- **Dauerhaft:** in Einstellungen → Über → Updates steht ein Statuspunkt mit Tooltip („Updates 14 Tage
  nach Business“) und eine Zeile je anstehendem Update: „Version 1.3.4 ist für Business seit 9 Tagen
  da, für dich in 5 Tagen“. Gibt es einen Sicherheitsfix, steht er mit Warnsymbol dabei.
- **Toast** für Administratoren, höchstens einmal je Woche und nur, wenn es einen neueren Stand für
  Business gibt: „Business hat Version 1.3.4 (Sicherheit). Für dich kommt sie in 5 Tagen.“ Mit einem
  Knopf **Schlüssel eintragen**. Kein Kasten in der Seite, keine Sperre, nichts, was Arbeit stört.
- **Nie** eine Einschränkung von Funktionen oder eine Sperre. Die Warnung informiert, sie erpresst
  nicht.

## Prüfung des Schlüssels

Vorschlag, noch offen im Einzelnen:

- Der Schlüssel ist ein **signiertes Token** (Ed25519): Kunde, Edition, Gültigkeit, Support-Angaben.
  Die Signatur prüft der Server **ohne Netz**; der öffentliche Schlüssel liegt im Code, der private
  nur beim Hersteller.
- Zusätzlich fragt der Update-Dienst beim Laden der Business-Pakete den **Lizenzserver** des Herstellers ([Schnittstelle](#schnittstelle-zum-lizenzserver); HTTPS,
  Zertifikate geprüft, `verify=False` gibt es nicht). Er kann einen Schlüssel sperren (gekündigt,
  missbraucht). Die Antwort wird gemerkt, ein Ausfall des Servers führt nicht zum Rückfall:
  **30 Tage Kulanz**, dann Rückfall auf Community mit Hinweis.
- **Gespeichert** wird der Schlüssel in `DATA_DIR/edition.json` (Modus 0600, Eigentümer Dienst-Benutzer),
  nicht in der Datenbank, nicht in der Sicherung im Klartext, nie im Protokoll und nie in
  Fehlermeldungen. Die Oberfläche zeigt nur die letzten vier Zeichen.
- **Ungültig oder abgelaufen:** der Server fällt auf Community zurück (Kanal, Abzeichen, Warnung), ein
  Toast für Administratoren sagt, warum. Kein Datenverlust, keine Sperre.
- Eine Lizenz **vor** der Einrichtung (Schlüssel in der Installation, Einrichtung noch nicht
  abgeschlossen) wirkt erst nach der Einrichtung.

## Schnittstelle zum Lizenzserver

**Entschieden am 6.11.2026:** den Lizenzserver stellt der Auftraggeber (eigener Dienst beim
Hersteller). Die WebSuite baut nur die **Seite des Kunden-Servers** und hält sich an diese
Schnittstelle. Vorschlag, JSON über HTTPS, Adresse einstellbar (`WEBSUITE_LICENSE_URL`, Vorgabe
die Adresse des Herstellers):

| Aufruf | Zweck | Antwort |
|---|---|---|
| `POST /v1/check` mit `key`, `server_id`, `role` (`production` oder `test`), `version`, `channel` | Schlüssel prüfen, nachts und beim Eintragen | `valid`, `edition` (`business`), `plan` (`updates` oder `support`), `customer`, `expires`, `support` (Kontakt, Antwortzeit), `grace_days`, `revoked`, `servers_max` (2) |
| `GET /v1/channel/business/latest` mit `Authorization: Bearer <key>` | neueste Business-Version | `version`, `released` (Zeitpunkt), `security` (ja/nein) |
| `GET /v1/channel/beta/latest?server_id=…` mit `Authorization: Bearer <key>` | neueste Beta, nur für den gemeldeten Testserver (sonst `403`, `not_test_server`) | wie Business |
| `GET /v1/channel/business/public` (ohne Schlüssel) | neueste Business-Version für den Hinweis bei Community | `version`, `released`, `security` – kein Paket, kein Code |
| `POST /v1/release` mit `key`, `server_id` | diesen Server abmelden (Umzug) – auch mit gesperrtem Schlüssel | `released` (ja/nein) |
| `POST /v1/download` mit `key`, `version`, `kind` (`package` oder `source`) | Paket oder Code holen – `source` ist ein Git-Bundle mit einem Commit je Version (`refs/snapshots/<tag>`) | `url` (kurzlebig, signiert), `sha256`, `expires_in` |

Nur für die Lizenz **Support** (`plan: support`), sonst `403` mit `reason: plan`:

| Aufruf | Zweck | Antwort |
|---|---|---|
| `POST /v1/support/tickets` mit `key`, `server_id`, `title`, `body`, `diagnostics` (optional) | Ticket anlegen | `id`, `status`, `reply_within` |
| `GET /v1/support/tickets` und `GET /v1/support/tickets/<id>` | eigene Tickets und Antworten lesen | Liste, Verlauf |
| `POST /v1/support/tickets/<id>/replies` | auf eine Antwort antworten | `ok` |

Der Kunden-Server reicht diese Aufrufe nur **durch**: Die Seite spricht mit dem eigenen Server
(`/api/edition/support/…`, `session_only`, frische Anmeldung nicht nötig, nur angemeldete Konten),
der Server spricht mit dem Lizenzserver. Der Schlüssel verlässt den Kunden-Server nie in Richtung
Browser. Anhänge (Bildschirmfoto) gehen mit; Größe und Typ prüft der Kunden-Server vorher. Ob der
Hersteller die Tickets in seinem eigenen Ticket-System (Modul Tickets) führt, ist seine Sache.

- **Fehler:** `401` Schlüssel unbekannt, `403` gesperrt oder abgelaufen (mit `reason`), `429` zu viele
  Anfragen. Der Kunden-Server fällt nur bei `401`/`403` auf Community zurück, nicht bei Netzfehlern
  und nicht bei `5xx` (Kulanz).
- **Was gesendet wird:** nur der Schlüssel, eine zufällige `server_id` (einmal erzeugt, in
  `DATA_DIR/edition.json`), Version und Kanal. **Keine** Benutzer, Adressen oder Inhalte. Das
  steht so in der Datenschutz-Doku; es gibt keinen Weg, die Abfrage ohne Schlüssel zu schicken.
- **Prüfsumme:** jedes Paket wird vor dem Einspielen gegen `sha256` und die Signatur geprüft, wie
  beim Community-Weg.
- **Ein Schlüssel, zwei Server** (entschieden 6.11.2026): ein Business-Schlüssel gilt für einen
  **Produktionsserver** und einen **Testserver**. Der Testserver läuft im Kanal **Beta**
  (seit 7.11.2026; vorher Alpha), damit der Kunde Neues prüft, bevor es zu ihm in Produktion
  kommt. Der Lizenzserver zählt die `server_id`s je Schlüssel und **je Rolle**: höchstens einen
  Produktionsserver und einen Testserver; ein dritter Server wird mit `403`
  (`reason: servers_max`) abgelehnt, der Server fällt auf Community zurück und sagt es. Wer den
  Server wechselt (Umzug), entfernt den alten in der Karte „Edition“ (Knopf **Server abmelden**).
- **Ohne Erreichbarkeit** (Netz, Lizenzserver aus): das Token wird offline geprüft, der letzte
  Stand gilt für die Kulanz, dann Rückfall.
- Der Server ist nicht Teil dieses Repositories; die Vorgabe hier ist der Vertrag, gegen den die
  Kunden-Seite getestet wird (Test mit einem Ersatz-Server).

### Docker-Images für Business (entschieden 7.11.2026)

Die Business-Images verteilt die **Business-Lizenz**. Sie liegen in einer **privaten Organisation**
auf Forgejo (der privaten Registry; dort liegt auch das Image des Lizenzservers), mit den Tags `<version>`
und `beta`; dort ist ohne Anmeldung nichts ladbar (geprüft am 7.11.2026: `401`). Community-Images liegen öffentlich
in `websuite-io` – Pakete sind bei Forgejo so sichtbar wie ihre Organisation, darum zwei
Organisationen.

Kunden bekommen **keinen Zugang zu Forgejo**. Der Lizenzserver ist die Tür zur Registry:

```bash
echo "$WEBSUITE_LICENSE_KEY" | docker login lizenz.websuite.io -u lizenz --password-stdin
docker pull lizenz.websuite.io/websuite:<version>
```

| Aufruf (Registry, OCI) | Was der Lizenzserver tut |
|---|---|
| `GET /v2/` und `GET /v2/token` mit Basic-Anmeldung `lizenz:<key>` | Schlüssel prüfen wie `/v1/check` (gültig, nicht gesperrt, Plan, Server-Zahl); gibt ein kurzlebiges Token nur zum **Lesen** von `websuite` aus |
| `GET /v2/websuite/manifests/<tag>`, `GET /v2/websuite/blobs/<digest>` | reicht an die private Registry weiter, mit einem eigenen Token nur zum Lesen, nie an den Kunden |
| alles andere (Push, Löschen, Kataloge) | `403` |

- **Gesperrt heißt sofort gesperrt:** ein gesperrter oder abgelaufener Schlüssel bekommt kein Token
  mehr; laufende Server laufen weiter, ziehen aber kein neues Image.
- **Compose:** `WEBSUITE_IMAGE=lizenz.websuite.io/websuite:<version>` in der `.env` des Kunden; ohne
  Schlüssel bleibt die Vorgabe das Community-Image (`forgejo.bit-tag.com/websuite-io/websuite:latest`).
- **Freigeben:** `npm run release beta --push` baut das Image aus dem Stand der Beta, prüft es mit
  Trivy und lädt es in die private Registry (`<version>` und `beta`).
- **Protokoll am Lizenzserver:** welcher Schlüssel welche Version zog – ohne Adressen der Kunden darüber
  hinaus.

## So kommt der Vorsprung zustande

- Jede fertige Version (`vX.Y.Z`, `npm run release -- business`) erscheint zuerst im Kanal **Business**
  (privater Bereich, Download nur mit gültigem Schlüssel); vorher lief sie als Beta auf den Testservern.
- Nach **14 Tagen** wird dieselbe Version für **Community** veröffentlicht (öffentliches Release,
  `npm run release -- community`), das verweigert früher; die Frist gilt für **jeden** Stand,
  auch mit Sicherheitsfix und **ohne Ausnahme** (6.11.2026) (Entscheidung 6.11.2026: „Sicherheits- und neue Funktionen immer 2 Wochen
  verspätet“).
- Dass der Code in öffentlichen Repositories unter AGPL liegt, bleibt unberührt: wer will, baut sich
  jeden Stand selbst. Der Schlüssel öffnet den **fertigen, geprüften Paketweg** und (mit der Lizenz Support) die Tickets, kein
  Geheimnis.

## Punkte

| Punkt | Status |
|---|---|
| Edition und Schlüssel im Core: `edition.py` (Signatur prüfen, `DATA_DIR/edition.json`), `GET /api/edition`, `PUT/DELETE` mit frischer Anmeldung | ✅ |
| Werkzeug für den Hersteller: `core/tools/edition_token.py` (`gen-key`, `sign`) | ✅ |
| Anzeige: Abzeichen in der Kopfzeile (`Shell.svelte`), Karte „Edition“ in Einstellungen → Über | ✅ |
| Anzeige: Fußzeile und Anmeldeseite nennen die Edition („Community Edition“, „Business Edition“); `/api/auth/config` nennt nur die Edition, nie Kunde, Lizenz oder Schlüssel | ✅ (7.11.2026) |
| Installation: `install.sh --license-key-file` und `--license-key`, `MODULSTACK_LICENSE_KEY`, `WEBSUITE_LICENSE_KEY` in Docker und `.env.example` | ✅ |
| Schritt „Edition“ in der Einrichtung (`/einrichtung`), freiwillig, ohne Eingabe geht es weiter | ✅ |
| Update-Dienst: Business-Pakete nur mit gültigem Schlüssel, Kulanz von 30 Tagen, Rückfall auf Community; Kanal Alpha nur für die Rolle Test | ✅ (7.11.2026) |
| Kanal Beta in Einstellungen → Updates nur mit Business-Schlüssel und Rolle Test (`channels` in `/api/updates`, sonst `403`); Rolle Produktion oder Schlüssel weg → die App wählt wieder Business bzw. Community; Alpha nur, wenn bei der Installation gewählt (intern) | ✅ (7.11.2026, Tests: `test_edition.py`) |
| Betas für Kunden über den Lizenzserver: `/v1/channel/beta/latest?server_id=` und `/v1/download` geben Betas nur einem gemeldeten Server des Schlüssels (Test oder Produktion), Alpha nie; `update.sh` fragt im Kanal Beta mit Schlüssel dort, Alpha immer im Repository | ✅ (7.11.2026, Tests: `test_update_license.py`, Lizenzserver) |
| [Vom Testserver in die Produktion](#vom-testserver-in-die-produktion-entschieden-7112026): Produktivserver auf Beta mit Bestätigung; `test_server` in `/v1/check`, „Übernehmen“ (`/api/updates/adopt`, `target`); Sicherheits- und Funktionsupdates je **Direkt** oder **Über den Testserver** (`policy`, nachts in `update.sh`, `security` vom Lizenzserver) | ✅ (7.11.2026, Tests: `test_edition.py`, `test_update_license.py`, `test_update_tool.py`, Lizenzserver) |
| [Vorab-Funktionen](#vorab-funktionen-entschieden-und-gebaut-7112026): `"preview": true` – nur mit Business-Edition, von Haus aus aus, im Modul einzeln einschaltbar (`enabled` in `modules.json`); Abzeichen „Vorab“ | ✅ (7.11.2026, Tests: `test_modules_api.py`) |
| Rolle Produktion/Test in der Karte „Edition“, Abzeichen *Test* | ✅ |
| Server abmelden (am Lizenzserver): Knopf in der Karte „Edition“, `/v1/release` mit Schlüssel und `server_id`, danach Community; nicht erreichbar heißt nichts geändert; ein Schlüssel aus der Installation gilt danach hier nicht mehr | ✅ (7.11.2026) |
| Warnung ohne Schlüssel: Zeile mit Statuspunkt in Einstellungen → Updates („Version … für Business seit … Tagen, für Sie in … Tagen“, Schild bei Sicherheit), Toast für Administratoren höchstens einmal je Woche mit „Schlüssel eintragen“; die Version kommt öffentlich vom Lizenzserver (`/v1/channel/business/public`), `license_url` als Vorgabe im Produkt | ✅ (7.11.2026) |
| Zwei Lizenzen (`plan`: `updates`, `support`) im Token und in der Karte „Edition“ | ✅ (`plan` im Token, Karte „Edition“ zeigt Updates oder Support) |
| Support-Tickets (nur Lizenz Support): Dialog in der Support-Karte, „Meine Support-Tickets“, Meldung bei Antwort, Durchreichen an den Lizenzserver | ○ |
| Business-Support: Kontakt aus der Lizenz in der Support-Karte, „Fehler melden“ mit Kennzeichnung | ✅ (7.11.2026): Abschnitt „Support des Herstellers“ in der Support-Karte, nur für Administratoren; bei Business Updates ein Hinweis im Tooltip |
| Veröffentlichen: Frist von 14 Tagen in `npm run release -- community` (vorher `stable`) | ✅ (7.11.2026, [Kanäle](kanaele.md#öffentlich-nur-community-entschieden-7112026)) |
| [Docker-Images für Business](#docker-images-für-business-entschieden-7112026): private Organisation | ✅ (7.11.2026) |
| `npm run release beta --push` baut, prüft und lädt das Business-Image in die private Registry (`<version>` und `beta`); Docker ohne Schlüsselbund, fehlende Tags setzt es über die Registry | ✅ (7.11.2026) |
| Lizenzserver als Registry für Business-Images (`docker login` mit dem Schlüssel, nur Lesen, Weitergabe an die private Registry) | ✅ gebaut (7.11.2026); in Betrieb nehmen ○ (Betreiber) |
| Kunden-Seite der Schnittstelle: `/v1/check` beim Eintragen, nachts (`core.edition.check`) und mit „Jetzt prüfen“; gesperrt, unbekannt, `servers_max` → Community, nicht erreichbar 30 Tage Kulanz (`MODULSTACK_LICENSE_URL`, Docker `WEBSUITE_LICENSE_URL`); Tests mit Ersatz-Server und ein Durchlauf gegen den echten Lizenzserver | ✅ (7.11.2026) |
| Update-Dienst: Kanal Business mit Schlüssel und `MODULSTACK_LICENSE_URL` holt neueste Version, Paket und Code (Git-Bundle) über den Lizenzserver – kein Zugang zu Forgejo nötig; ohne Lizenzweg wie bisher aus dem Repository; abgelehnt oder nicht erreichbar: nichts geändert. `npm run release beta` hängt das Bundle (Schnappschuss des Stands) ans Release | ✅ (7.11.2026, Tests: `test_update_license.py`) |
| Lizenzserver: `/v1/check`, `/v1/channel/…/latest`, `/v1/download`, Schlüssel ausstellen und sperren, Registry – eigenes privates Produkt auf modulstack.app (im privaten Repository des Lizenzservers, Image in der privaten Registry) | ✅ gebaut (7.11.2026); in Betrieb nehmen ○ |
| Tests: Signatur, Rückfall bei ungültig und abgelaufen, Kulanz, Schlüssel nie im Protokoll, frische Anmeldung, Warnung nur für Administratoren | ✅ (`test_edition.py`, `test_update_license.py`, Tests des Lizenzservers) |
| Doku: Seite „Editionen“ für Kunden, Beta auf dem Mac ablösen | ✅ (7.11.2026): [Editionen](../../websuite/editionen.md); die Beta auf dem Mac ist nicht mehr im Repository |

**Fertig, wenn** ein Server mit Schlüssel als Business läuft, Business-Updates bekommt und den
Support-Weg zeigt, und ein Server ohne Schlüssel als Community läuft, seine Administratoren die
14-Tage-Warnung sehen und nichts gesperrt ist.

Erledigt (6.11.2026): `edition.py` mit Signaturprüfung (Ed25519), zwei Lizenzen und Ablauf, Schlüssel nur in
`edition.json` (0600) und nie in einer Antwort; `/api/edition` (lesen für alle, eintragen und entfernen nur
Administrator mit frischer Anmeldung und nur mit Sitzung); Abzeichen *Community*/*Business*/*Test* in der
Kopfzeile, Karte „Edition“ mit Dialog (Feld maskiert) in Einstellungen → Über; `MODULSTACK_LICENSE_KEY` für die
Installation; 31 Tests, Browser-Test mit Fotos hell/dunkel bei 390 und 1280 px. **Der öffentliche
Herstellerschlüssel ist noch nicht eingetragen:** bis dahin ist jeder Server Community und ein eingegebener
Schlüssel wird mit „kann Schlüssel noch nicht prüfen“ abgelehnt. Ausstellen: `python3 core/tools/edition_token.py
gen-key`, dann den öffentlichen Schlüssel als `MODULSTACK_EDITION_PUBLIC_KEY` (oder `DEFAULT_PUBLIC_KEY` in
`edition.py`) eintragen und mit `sign` Schlüssel für Kunden erzeugen. Der private Schlüssel gehört nie ins
Repository.

## Offen

- ~~Wer stellt Schlüssel aus, und wo?~~ **Entschieden 6.11.2026:** der Auftraggeber betreibt den
  Lizenzserver; Vertrag siehe [Schnittstelle](#schnittstelle-zum-lizenzserver).
- **Adresse und Betrieb des Lizenzservers** (Domain, Hosting, Ausfallsicherheit): beim Auftraggeber;
  die Adresse kommt als Vorgabe in `edition.py`.
- **Preis und Laufzeit** (je Server, je Benutzer, jährlich) – bestimmt die Felder im Token. Dazu
  der Preis der beiden Lizenzen **Updates** und **Support**.
- **Namen der Lizenzen:** Vorschlag „Business Updates“ und „Business Support“. Andere Namen sind
  später nur ein Austausch von Texten.
- **Antwortzeiten der Support-Lizenz** (etwa 1 Werktag) und was zählt als Support (Fehler,
  Fragen zur Bedienung, Einrichtung): legt der Hersteller fest, steht dann in der Lizenz (`support`).
- **Upgrade von Updates auf Support:** gleicher Schlüssel mit neuem Plan, oder neuer Schlüssel?
  Vorschlag: derselbe Schlüssel, der Lizenzserver liefert beim nächsten `/v1/check` den neuen `plan`.
- ~~Ausnahme für kritische Sicherheitslücken?~~ **Entschieden 6.11.2026: ohne Ausnahme.** Die
  Frist von 14 Tagen gilt für jeden Stand, auch bei einer kritischen Lücke. Die Doku und die Warnung
  in der Software sagen das offen; wer früher geschützt sein will, braucht Business.
- ~~Mehrere Server mit einem Schlüssel?~~ **Entschieden 6.11.2026:** ein Schlüssel für einen
  Produktions- und einen Testserver, siehe [Produktionsserver und Testserver](#produktionsserver-und-testserver).
- **Module:** gibt es Business-Module (etwa Support-Erweiterungen) oder nur Kanal und Support? Hier
  nur das Zweite geplant, Module bleiben in beiden Editionen gleich.
