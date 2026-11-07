# Automationen

**Aktuelle Version:** v0.5.0 (Beta)

**Status:** 🚧 Beta (21.10.2026; gegen n8n 2.44 und Activepieces 0.82 geprüft) · **Art:** App, nur für Administratoren · **Code:** `modules/automationen/` (eigenes Repository folgt)

Fertige Automationen für die anderen Module aussuchen und mit einem Klick einschalten, zum
Beispiel „Neuen Lead begrüßen“ für das CRM. Ausgeführt und bearbeitet werden sie in **n8n** oder
**Activepieces** — je eine Erweiterung, einzeln ein- und ausschaltbar. Die WebSuite spielt sie dort
ein, zeigt, was läuft, und öffnet sie zum Bearbeiten im Programm. Die Erweiterung **Frappe** zeigt
zusätzlich, was in Frappe selbst automatisch läuft, und macht Frappe zum Auslöser und Ziel eigener
Regeln ([Frappe](#frappe)).

## Was dazugehört

- **Katalog:** Vorlagen je Modul. Eine Vorlage erscheint nur, wenn die Module eingeschaltet sind,
  die sie braucht.
- **Hinzufügen:** die Vorlage wird in n8n angelegt, mit Zugang zur WebSuite, und eingeschaltet.
  Das Abonnement für ihre Ereignisse legt der Core an ([Core 1.3](../../roadmap/v1-3/ereignisse.md)).
- **Eingeschaltete Automationen:** Status als Punkt mit Tooltip (zuletzt zugestellt, gescheitert,
  nach Zeitplan), ein/aus, „In n8n bearbeiten“, „Entfernen“.
- **Bearbeiten** öffnet den Workflow in n8n (`<n8n-adresse>/workflow/<id>`). Einen eigenen
  Editor gibt es nicht.
- **Läufe:** die letzten Läufe aus n8n je Automation, mit Link dorthin; ein gescheiterter letzter
  Lauf färbt den Punkt rot.
- **Regeln:** einfache Automationen als Formular in der WebSuite, ohne n8n — siehe
  [Eigene Regeln](#eigene-regeln).
- **Updates der Vorlagen** überschreiben nie, was jemand in n8n geändert hat: unverändert wird
  ersetzt (Zugänge bleiben), verändert kommt die neue Fassung daneben und die alte bleibt
  ausgeschaltet als „(alte Fassung)“ stehen.
- **Einstellungen:** welche Verbindung zu n8n bzw. Activepieces gilt (Platz `automationen.settings`,
  gefüllt von den Erweiterungen).

## Vorlagen

Jede Vorlage gibt es für beide Programme (`workflow.json` für n8n, `flow.json` für Activepieces).

| Modul | Vorlage | Startet | Im Programm einzutragen |
|---|---|---|---|
| CRM | Neuen Lead begrüßen — Mail an den Ansprechpartner einer neuen Organisation | `crm.organization.created` | Mail-Zugang, Absender und Text |
| CRM | Lead gewonnen — Mail ans Team | `crm.organization.status_changed` (Status „Kunde“) | Mail-Zugang, Adresse des Teams |
| CRM | Lead 14 Tage ohne Kontakt — Notiz in der Chronik | montags 8 Uhr | — |
| Tickets | Neues Ticket — Mail ans Team | `tickets.ticket.created` | Mail-Zugang, Adresse des Teams |
| Tickets | Ticket zwei Tage ohne Antwort — Mail ans Team | werktags 9 Uhr | Mail-Zugang, Adresse des Teams |

## Aufbau

| Teil | Wo | Was |
|---|---|---|
| Modul | `modules/automationen/` | Seite „Automationen“, Katalog, Liste, Tabelle `automationen_automation` (Vorlage, Programm, Version, Kennung dort, Abonnement im Core, Prüfsumme beim Einspielen); `/api/automationen` |
| Programme | `public/`: `Provider`, `Template`, `register_provider` | Das Modul kennt kein Programm. Eine Erweiterung meldet ihres an: einspielen, schalten, entfernen, Adresse zum Bearbeiten |
| Erweiterung n8n | `modules/automationen/extensions/n8n/` | Verbindungsart `n8n` (Adresse, API-Schlüssel), Einspielen über die REST-API von n8n (`/api/v1/workflows`, `/credentials`), Link zum Bearbeiten; `/api/automationen/n8n/settings` |
| Erweiterung Activepieces | `modules/automationen/extensions/activepieces/` | Verbindungsart `activepieces` (Adresse, E-Mail, Passwort), Einspielen über die REST-API von Activepieces (`/api/v1/flows`, `/app-connections`), Link zum Bearbeiten; `/api/automationen/activepieces/settings`. Siehe [Activepieces](#activepieces) |
| Vorlagen | `modules/automationen/extensions/n8n/vorlagen/<modul>/<name>/` | `vorlage.json` (Version, Name in n8n, `needs`, `events`, `setup`) und `workflow.json` (der Workflow, mit Platzhaltern `__WEBSUITE_URL__`, `__WEBHOOK_PATH__`, `__CREDENTIAL_ID__`, `__CREDENTIAL_NAME__`). Titel und Beschreibung stehen in den Texten der Erweiterung |
| n8n selbst | auf dem Server des Kunden oder extern | **Auf dem Server (Libre Workspace):** Die Einstellungen finden es unter den Apps des Systems (`/api/apps`, Feld `app_id` = `n8n`, sonst „n8n“ in Name oder Adresse) und bieten „Verbinden“ mit eingetragener Adresse an; den API-Schlüssel erzeugt man in n8n. Ist keins da und Libre Workspace an, führt „n8n installieren“ in den Store (Server-Apps). **Extern:** eine Verbindung „n8n“ von Hand, wie bei NocoDB. Später auch über den Docker-Installer der [Apps](../../roadmap/v1-3/apps.md) |

**Die Vorlagen importieren nichts aus anderen Modulen.** Sie sprechen über HTTP mit der WebSuite:
Ereignisse kommen als Webhook herein, geschrieben wird über `/api/db` und die Router der Module.
Deshalb braucht das Modul kein `depends_on`. Ob eine Vorlage passt, sagt `needs`.

**Beim ersten Hinzufügen** stellt die WebSuite einen Schlüssel für `/api` aus (Konto dessen, der
hinzufügt) und legt ihn in n8n als Anmeldung „WebSuite“ (Header Auth) an. Alle Vorlagen nutzen
sie. n8n muss die WebSuite unter ihrer öffentlichen Adresse erreichen (`MODULSTACK_PUBLIC_URL`),
die WebSuite n8n unter der Adresse der Verbindung.

**Das Modul hängt an keinem Programm.** Jede Erweiterung nutzt dieselbe Oberfläche, denselben
Katalog und dieselben Ereignisse und bringt ihre eigene Fassung der Vorlagen mit
(`workflow.json` für n8n, `flow.json` für Activepieces, später `flow.yaml` für Windmill). Der
Katalog zeigt das Programm an jeder Vorlage.

## Frappe

Erweiterung `modules/automationen/extensions/frappe/` ([0.5](roadmap/v0-5/index.md), `depends_on: frappe`),
nutzt die Verbindung des Moduls [Frappe](../frappe/index.md). Anders als n8n führt Frappe keine
Workflows der WebSuite aus; die Erweiterung bringt drei Dinge:

| Was | Wo | Wie |
|---|---|---|
| **In Frappe angelegt** | Automationen, eigener Abschnitt | Benachrichtigungen, Zuweisungsregeln, Wiederholungen, Workflows, Server-Skripte, Zeitpläne der Instanz mit Art, App, Stand und letztem Lauf. Ein- und ausschalten lassen sich Benachrichtigungen, Zuweisungsregeln, Wiederholungen und Zeitpläne; Workflows und Server-Skripte nur ansehen (die liest man in Frappe, bevor man sie anfasst). Bearbeitet wird in Frappe |
| **Auslöser** | Automationen → Einstellungen, „Frappe als Auslöser“ | DocType und Ereignis (angelegt, geändert, gebucht, storniert, gelöscht) wählen. Die WebSuite legt in Frappe einen Webhook „WebSuite: <DocType> <Ereignis>“ an, mit Geheimnis und den einfachen Feldern des DocType. Was ankommt, wird das Ereignis `frappe.<doctype>.<ereignis>` (`frappe.sales_invoice.on_submit`) — für Regeln, n8n, Activepieces und Webhooks |
| **Aktionen** | im Regel-Formular unter „Dann“ | „Dokument in Frappe anlegen“, „Feld in Frappe ändern“, „Dokument in Frappe buchen“, „Kommentar in Frappe“ — DocTypes und Felder schlägt das Formular aus der Instanz vor; Platzhalter wie in jeder Regel |

**Vorlagen** laufen als eigene Regel in der WebSuite (nicht in einem Programm) und stehen nach dem
Hinzufügen auch unter „Regeln“, wo man sie anpasst:

| Modul | Vorlage | Startet | Dann |
|---|---|---|---|
| CRM | Organisation wird Kunde — Kunde in ERPNext | `crm.organization.status_changed` (Status „Kunde“) | `frappe_insert` Customer |
| Frappe | Rechnung gebucht — Mail | `frappe.sales_invoice.on_submit` (legt den Webhook an) | Mail an den, der hinzufügt |
| Frappe | Neues Ticket im Helpdesk — Mail | `frappe.hd_ticket.after_insert` (legt den Webhook an) | Mail an den, der hinzufügt |

**Sicherheit:** Der Webhook `POST /api/automationen/frappe/hook/{token}/{ereignis}` ist ohne
Anmeldung erreichbar (Frappe hat keine Sitzung) und prüft selbst: Token in der Adresse, Signatur
`X-Frappe-Webhook-Signature` (base64 HMAC-SHA256 über den Rumpf mit dem Geheimnis), Bremse je Token,
höchstens 256 KB, nur gewählte Ereignisse; übernommen werden nur Text und Zahlen der Felder. Die
Einstellungen erreicht kein API-Schlüssel; Auslöser ändern und „Geheimnis erneuern“ nur frisch
angemeldet. Die Aktionen laufen mit dem Schlüssel der Verbindung, in Regeln nur für Administratoren.

## Eigene Regeln

Entschieden am 21.10.2026: Einfache Automationen brauchen kein fremdes Programm. Eine **Regel** ist
ein Formular in der WebSuite ([0.3](roadmap/v0-3/index.md)):

- **Wenn:** ein Ereignis des Core (`crm.organization.created` …) oder ein Zeitplan (Uhrzeit und
  Wochentage, Europe/Berlin, einmal am Tag).
- **Falls:** Bedingungen auf die Felder des Ereignisses — ist, ist nicht, enthält, ist leer, ist
  nicht leer; alle müssen gelten.
- **Dann:** eine Mail (über die Mail-Einstellungen des Servers), ein Webhook, oder eine Aktion
  eines Moduls. Die Aktionen sind die Werkzeuge, die Module für MCP anmelden und die schreiben
  (`crm_log_activity`, `tickets_comment` …) — ohne dass Automationen ein Modul kennt. Sie laufen
  mit den Rechten dessen, der die Regel angelegt hat.
- **Platzhalter** `{feld}` aus dem Ereignis in Texten und Feldern, dazu `{event}` und `{at}`.

Der Core meldet die Ereignisse an den Empfänger des Moduls (`register_event_handler`); der reiht
nur ein, die Aufgabe `automationen.rules` führt jede Minute aus. Läufe stehen mit Ergebnis oder
Fehler an der Regel. Einen eigenen Editor für ganze Abläufe gibt es nicht — den liefern n8n und
Activepieces. Workflows in n8n werden nie in der WebSuite bearbeitet (Lizenz).

## Activepieces

[Activepieces](https://github.com/activepieces/activepieces) als
`modules/automationen/extensions/activepieces/` (gewünscht am 24.10.2026), neben n8n. Dieselben
Vorlagen, dieselbe Oberfläche; ausgeführt und bearbeitet wird in Activepieces.

| | n8n | Activepieces |
|---|---|---|
| Für wen | Anwender: Bausteine zusammenklicken | Anwender: Bausteine („Pieces“) zusammenklicken, schlichter |
| Anmeldung der WebSuite | API-Schlüssel | E-Mail und Passwort eines Kontos (API-Schlüssel nur in der Enterprise Edition) |
| Zugang zur WebSuite dort | Anmeldung „WebSuite“ (Header Auth) | Verbindung „WebSuite“ (geheimer Text, Kennung `websuite`) |
| Bedarf | ein Container | ein Container (mit PostgreSQL und Redis, oder eingebaut: `AP_DB_TYPE=PGLITE`, `AP_QUEUE_MODE=MEMORY`) |
| Lizenz | Sustainable Use License | Community Edition: MIT; Ordner `ee/` kommerziell |

**Einspielen:** Die WebSuite meldet sich an (`/authentication/sign-in`), legt im Projekt des Kontos
einen Flow an, füllt ihn (`IMPORT_FLOW`) und veröffentlicht ihn (`LOCK_AND_PUBLISH`, schaltet ihn
auch ein). Ereignisse gehen an `<adresse>/api/v1/webhooks/<flow>`. Bearbeiten öffnet
`<adresse>/flows/<flow>`, ein Lauf `<adresse>/runs/<lauf>`.

**Der Schlüssel der WebSuite steht nie im Flow.** Er liegt verschlüsselt als Verbindung in
Activepieces; die Vorlagen holen ihn mit `{{connections.websuite.secret_text}}` in den Kopf
`Authorization`. Wechselt die Verbindung oder ist der Schlüssel widerrufen, stellt das nächste
Hinzufügen einen neuen aus und widerruft den alten.

**Fehlt eine Verbindung, bleibt der Flow aus.** Activepieces veröffentlicht auch einen Flow, dessen
Mail-Schritt keine SMTP-Verbindung hat — seine Läufe scheiterten dann. Darum prüft die Erweiterung
vor dem Einschalten, ob es jede Verbindung gibt, die der Flow nennt (die Vorlagen nennen `smtp`).
Fehlt eine, bleibt er aus, mit Grund und Schritt. Der Kunde legt sie in Activepieces an, wählt sie
im Schritt und schaltet in der WebSuite ein. Welche Verbindung ein Schritt nutzt, zählt bei
Updates nicht als Änderung und wird übernommen.

### Geprüft mit Activepieces

Am 24.10.2026 gegen **Activepieces 0.82.0** (Community Edition) im Container, mit Mailpit als
Mailserver: Hinzufügen ohne und mit SMTP, Ereignis → Webhook → Mail, Läufe, alle Vorlagen gültig,
Update an Ort und Stelle und als neue Fassung daneben, Entfernen. Was dabei auffiel und im Code
steckt:

| Activepieces 0.82 tut | Folge in der WebSuite |
|---|---|
| Lehnt einen Import ab, wenn einem Schritt `lastUpdatedDate` fehlt | Die Erweiterung setzt ihn; die Vorlagen lassen ihn weg |
| Löst `{{connections['x']['feld']}}` falsch auf (schneidet ein Zeichen zu viel ab) | Die Vorlagen schreiben `{{connections.websuite.secret_text}}` |
| Veröffentlicht einen Flow, dem eine Verbindung fehlt | Die Erweiterung prüft vorher (siehe oben) |
| Der SMTP-Baustein (0.4.9) scheitert ohne `attachments` | Die Vorlagen setzen `attachments: []` |
| Hebt die Version eines Bausteins beim Import auf eine genaue an (`~0.4.9` → `0.4.9`) | Die Prüfsumme lässt Versionen weg |
| Antwortet kurz nach dem Löschen mit 409 („already being DELETING“) | Gilt als gelöscht |
| Kennt Bausteine direkt nach dem ersten Start manchmal noch nicht („piece_metadata_not_found“) | Unkritisch: nach einem Neustart des Containers da |

**Selbst nachstellen:**

```bash
docker run -d --name ap-test -p 8080:80 -e AP_DB_TYPE=PGLITE -e AP_QUEUE_MODE=MEMORY \
  -e AP_ENCRYPTION_KEY=$(openssl rand -hex 16) -e AP_JWT_SECRET=$(openssl rand -hex 32) \
  -e AP_FRONTEND_URL=http://localhost:8080 -e AP_INTERNAL_URL=http://127.0.0.1:80 \
  activepieces/activepieces:0.82.0
# Konto in der Oberfläche (http://localhost:8080) anlegen
MODULSTACK_PUBLIC_URL=http://host.docker.internal:8000 MODULSTACK_OUTBOUND_ALLOW_PRIVATE=1 ./dev.sh
```

Dann unter Einstellungen → Verbindungen eine Verbindung „Activepieces“ mit `http://localhost:8080`,
E-Mail und Passwort anlegen und unter Automationen → Einstellungen wählen. Ohne `AP_INTERNAL_URL`
erreicht die Engine im Container ihren eigenen Server nicht, und jeder Lauf endet mit
`INTERNAL_ERROR`.

## Später: Windmill als zweite Erweiterung

[Windmill](https://github.com/windmill-labs/windmill) als `modules/automationen/extensions/windmill/`
(entschieden am 21.10.2026: n8n zuerst, Windmill als Möglichkeit offenhalten).

| | n8n | Windmill |
|---|---|---|
| Für wen | Anwender: Bausteine zusammenklicken | Entwickler: Flows aus Skripten (Python, TypeScript, Go, Bash, SQL …) |
| Fertige Anbindungen | sehr viele Bausteine | weniger, Skripte aus dem WindmillHub |
| Auslöser | Webhook, Zeitplan | Webhook, Zeitplan, HTTP-Route, Kafka, E-Mail |
| Vorlagen einspielen | JSON über die REST-API | Skripte und Flows (JSON/YAML) über die REST-API |
| Bedarf | ein Container | PostgreSQL plus Worker (etwa 1 vCPU und 1–2 GB RAM je Worker) |
| Lizenz | Sustainable Use License | AGPLv3, siehe unten |

**Lizenz von Windmill:** Es gibt zwei Fassungen.

- **Community Edition** (die offiziellen Images): AGPL- und Apache-Code plus proprietäre Teile.
  Frei für die interne Nutzung, auch über die API; nicht verkaufen, nicht als Managed Service
  betreiben; Weitergeben an eigene Nutzer oder Einbauen in ein verkauftes Produkt nur mit
  kommerzieller Lizenz; SSO für bis zu 10 Nutzer. Beim Kunden betrieben gilt also dasselbe wie
  für n8n.
- **Selbst gebaut ohne das Flag `enterprise`:** reine AGPLv3. Weil modulstack.app selbst unter der
  AGPL steht, dürfte die WebSuite diese Fassung mitliefern und tiefer einbinden. Dafür ein eigenes
  Image bauen und pflegen, ohne die proprietären Teile.

**Wann Windmill:** wenn vor allem Entwickler die Automationen schreiben, oder wenn die WebSuite
eine Automationsplattform rechtlich sauber mitliefern soll.

## n8n und Activepieces installieren

Gewünscht am 24.10.2026: alles über Libre Workspace. Beide Erweiterungen bringen eine
**App-Vorlage** mit (`extensions/<programm>/app/docker-compose.yml`, angemeldet mit
`register_app_template`, siehe [Apps](../../roadmap/v1-3/apps.md#erledigt-app-vorlagen-über-libre-workspace)).
Unter Automationen → Einstellungen:

1. **„… installieren“** — läuft dieses Programm noch nicht auf dem Server, installiert Libre
   Workspace es als eigene App unter `n8n.<domain>` bzw. `activepieces.<domain>` (über die
   Warteschlange, Fortschritt im Aufgaben-Center). Jede Installation bekommt eigene Schlüssel.
2. **„Einrichten“** — die frisch installierte App steht oben als gefunden. Der Dialog fragt
   E-Mail und Passwort, mit denen man sich dort künftig anmeldet, und legt damit das erste Konto
   an. Bei **n8n** stellt die WebSuite dann mit dessen Sitzung einen API-Schlüssel aus
   (`/rest/owner/setup`, `/rest/api-keys` — die interne API, geprüft mit 2.44); bei
   **Activepieces** nutzt sie Konto und Passwort selbst (`/authentication/sign-up`). Die
   Verbindung wird angelegt und gewählt.
3. **„Verbinden“** bleibt für eine App, die schon länger läuft: Adresse ist eingetragen,
   Schlüssel bzw. Passwort trägt man ein.

| | n8n | Activepieces |
|---|---|---|
| Image | `n8nio/n8n:2.44.5` | `activepieces/activepieces:0.82.0` mit PostgreSQL 14 und Redis 7 |
| Port (nur `127.0.0.1`, davor Caddy) | 12781 | 12780 |
| Bedarf | 1 GB RAM, 2 GB Platte | 2 GB RAM, 4 GB Platte |

„Einrichten“ geht nur für eine Adresse, die die Apps des Systems als n8n bzw. Activepieces
melden, und nur solange sie noch nicht verbunden ist. Hat die App schon ein Konto, sagt es das,
und man verbindet von Hand. Geprüft am 24.10.2026: beide Vorlagen lokal mit `docker compose`
(Geheimnisse eingesetzt, Domain aus der `.env`), „Einrichten“ gegen beide Container; der Weg
über Libre Workspace nur gegen eine nachgebaute Erweiterung, noch nicht in der VM.

## Lizenz von n8n

n8n steht unter der **Sustainable Use License**, nicht unter einer Open-Source-Lizenz
([FAQ](https://docs.n8n.io/n8n-community-license/community-license/license-faq.md)). Daraus
folgt der Aufbau:

- **n8n läuft beim Kunden**, auf dessen eigenem Server, als offizielles Image. Bearbeitet er dort
  seine Workflows, ist das seine eigene interne Nutzung.
- **Kein Code von n8n in diesem Repository**, kein eingebetteter Editor, kein entferntes
  Branding. „Bearbeiten“ führt in die Oberfläche von n8n.
- **Nicht erlaubt** wäre: eine n8n-Instanz für mehrere Kunden betreiben, auf der diese Workflows
  bauen.
- Vorlagen aus der Bibliothek auf n8n.io gehören ihren Autoren. Der Katalog enthält nur eigene.

!!! warning "Vor dem Verkauf klären"
    Wird die WebSuite verkauft und bringt n8n mit, nennt die FAQ „extra conditions“. Den Aufbau
    vorher an license@n8n.io schicken (siehe [Offen](#offen)).

## Offen

- **Ein eigenes Konto für Activepieces:** Die WebSuite meldet sich mit E-Mail und Passwort an; am
  besten ein Konto nur dafür, nicht das des Administrators.

- **Bestätigung von n8n** zum Aufbau: n8n beim Kunden, Vorlagen aus der WebSuite, Bearbeiten in
  n8n.
- **API-Schlüssel ohne Klicken** geht (geprüft mit 2.44): Besitzer anlegen
  (`POST /rest/owner/setup`), dann mit dessen Sitzung `POST /rest/api-keys` mit `label`,
  `expiresAt: null` und `scopes` (siehe [unten](#geprüft-mit-n8n)). Das ist die interne API von
  n8n, nicht die öffentliche — für den Docker-Installer der [Apps](../../roadmap/v1-3/apps.md)
  brauchbar, bei jedem Update von n8n neu zu prüfen. Heute trägt der Administrator den Schlüssel
  einmal in der Verbindung ein.
- **Zugänge für Mails:** Die WebSuite könnte den SMTP-Zugang in n8n selbst anlegen, aus den
  Mail-Einstellungen des Servers. Dann wären auch die Mail-Vorlagen sofort an.
- **Anmeldung in n8n:** Single Sign-on ist dort eine Enterprise-Funktion. Ohne sie hat der Kunde
  ein eigenes Konto in n8n.
- **Wessen Schlüssel** nutzt n8n in der WebSuite? Heute der des Administrators, der die erste
  Vorlage hinzufügt; die Chronik im CRM nennt ihn. Vorschlag: ein eigenes Konto „Automationen“.

## Geprüft mit n8n

Am 21.10.2026 gegen **n8n 2.44.5** im Container, mit Mailpit als Mailserver. Was dabei auffiel und
im Code steckt:

| n8n 2.x tut | Folge in der WebSuite |
|---|---|
| Schaltet keinen Workflow ein, dem ein Zugang fehlt („Missing required credential: smtp“) | Die Automation bleibt aus, mit Grund; eingeschaltet wird später (`problem`) |
| Löscht keinen eingeschalteten Workflow („Cannot delete a published workflow“) | Entfernen schaltet erst aus |
| Antwortet kurz nach dem Ausschalten mit 409 („still being unpublished“) | Löschen wird mit Pausen wiederholt (`DELETE_PAUSES`) |
| Registriert den Webhook erst einige Sekunden nach dem Einschalten | Unkritisch: die Warteschlange stellt frühestens nach Sekunden zu |
| API-Schlüssel haben Rechte (`scopes`) | Nötig: `workflow:create`, `workflow:read`, `workflow:update`, `workflow:delete`, `workflow:list`, `workflow:activate`, `workflow:deactivate`, `credential:create`; für Läufe ([0.2](roadmap/v0-2/index.md)) `execution:read`, `execution:list` |

**Selbst nachstellen:**

```bash
docker run -d --name n8n-test -p 5678:5678 -e N8N_SECURE_COOKIE=false \
  -e WEBHOOK_URL=http://localhost:5678/ n8nio/n8n:2.44.5
# Besitzer und API-Schlüssel in der Oberfläche (http://localhost:5678) oder über /rest (oben)
MODULSTACK_PUBLIC_URL=http://host.docker.internal:8000 ./dev.sh
```

Dann unter Einstellungen → Verbindungen eine Verbindung „n8n“ mit `http://localhost:5678` und dem
Schlüssel anlegen, unter Automationen → Einstellungen wählen. `MODULSTACK_PUBLIC_URL` braucht es,
damit n8n im Container die WebSuite erreicht (`host.docker.internal`) und Django den Namen zulässt.

## Roadmap

[Roadmap: Automationen](roadmap/index.md)
