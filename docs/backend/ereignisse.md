# Ereignisse und Webhooks

Module melden, was bei ihnen geschieht („Lead angelegt“), und der Core schickt es als Webhook an
andere Programme, etwa an n8n. Der Core kennt dabei kein Modul: Ereignisse werden angemeldet wie
Tabellen und Zeitpläne. Plan und Begründung: [Core 1.3 – Ereignisse und Webhooks](../roadmap/v1-3/ereignisse.md).

**Seit Core 1.3.2** sind die Webhooks die Core-Erweiterung **`core.webhooks`**
(`core/extensions/webhooks/`, Schalter unter Einstellungen → Module und Apps). Im Core bleiben die
Ereignisse (`platform/events.py`: `emit`, Empfänger, Ereignisspeicher, `GET /api/events`), die
Tabellen der Abonnements und `events.subscribe` — Module legen ihre Abonnements auch an, wenn die
Erweiterung aus ist. Die Erweiterung empfängt jedes Ereignis wie ein Modul und stellt zu
(`delivery.py`), dazu `/api/webhooks` und der Abschnitt unter Einstellungen → Verbindungen (Platz
`core.settings.webhooks`, seit 26.10.2026 unter Einstellungen → Verbindungen → Webhooks). Aus heißt aus: nichts kommt in die Warteschlange, der Zeitplan
`core.webhooks` ruht, `/api/webhooks` antwortet mit 404. Was Zustellungen braucht, nennt
`core.webhooks` in `depends_on` (`automationen.n8n`, `automationen.activepieces`).

## Ein Ereignis anmelden und senden

```python
# apps.py, in ready()
from core.backend.registry import register_event

register_event("crm.lead.created", label="crm.events.leadCreated", module="crm",
               example={"id": "56", "title": "Webseite neu"})

# wo es geschieht
from core.backend.platform.events import emit

emit("crm.lead.created", {"id": str(lead.pk), "title": lead.title})
```

- **Name** `<modul>.<sache>.<was>`, klein, im ganzen System eindeutig. Eine Erweiterung sendet
  unter dem Namen ihres Moduls.
- **`label`** ist ein Schlüssel für `t()` in den Texten des Moduls; `example` zeigt die Felder.
- **`emit` wartet auf den Commit** (`transaction.on_commit`). Ein abgeschaltetes Modul sendet
  nichts. Ein nicht angemeldeter Name ist ein Fehler (`RegistryError`).
- **Inhalt:** Kennung und die wichtigsten Felder, kein ganzer Datensatz. Mehr holt die
  Gegenseite über `/api/db` mit ihrem Schlüssel.
- **Nicht beim Einlesen** einer Sicherung oder eines Imports — das prüft das Modul (`raw`,
  `importing()`).

Heute senden: [CRM](../module/crm/index.md) (`modules/crm/backend/webhook_events.py`) und
[Tickets](../module/tickets/index.md) (`modules/tickets/backend/webhook_events.py`).

## Ereignisspeicher

Jedes gesendete Ereignis landet zusätzlich im **Ereignisspeicher** (`EventRecord`,
`platform/event_log.py`) — mit Bezug aus dem Namen (`crm.lead.created` → `crm.lead`, Kennung
`data["id"]`) und dem Konto, das gerade schreibt (`acting_as`). Nach außen geht davon nichts.
Für Ereignisse ohne Webhook, etwa Ausfälle:

```python
from core.backend.platform.event_log import record

record("webseiten.site.down", source="webseiten", subject_type="webseiten.site", subject_id=site.id,
       properties={"status": 503})
```

Für Meldungen des Systems, die zugleich als Webhook hinausgehen sollen (Ausfälle), gibt es
`events.notify(name, data)`: wie `emit`, wirft aber nie. Was ein Modul anmeldet, zeigt der
**Datenkatalog** (Einstellungen → Module und Apps → „Daten“, `GET /api/modules/<id>/data`) —
deshalb melden auch solche Quellen ihre Ereignisse mit `register_event` an.

Gelesen wird mit `platform/event_query.py`: `run(spec, companies=…, user=…)` rechnet eine
Auswertung (Zeitreihe, Trichter, Dauer, Häufigkeit, Zeilen), `kinds(days, companies=…, user=…)`
listet die Arten im Speicher. Mit `companies` zählen nur Ereignisse dieser Unternehmen (und die ohne),
mit `user` nur Ereignisse aus Modulen, die das Konto sieht (`hidden_sources(user)`) — die
Eigenschaften eines Ereignisses tragen Inhalte des Moduls. Wer für ein Konto auswertet (KPI,
Dashboard), gibt beides mit.

`record` wirft nie. Aufbewahrt wird `MODULSTACK_EVENT_LOG_DAYS` Tage (Vorgabe 400). Plan und
Ausbau: [Ereignisspeicher](../roadmap/v1-3/ereignisspeicher.md).

## Im eigenen Prozess empfangen

Ein Modul, das Ereignisse selbst verarbeitet (die Regeln von [Automationen](../module/automationen/index.md)),
meldet einen Empfänger an. Er bekommt denselben Rumpf wie ein Webhook, nach dem Commit, nur
solange das Modul an ist; Fehler werden protokolliert und halten das Speichern nicht auf. Er soll
nur eine Zeile in die eigene Warteschlange schreiben — die Arbeit macht ein Zeitplan.

```python
from core.backend.registry import register_event_handler

register_event_handler(rules.on_event, module="automationen")
```

## Abonnements

Ein Abonnement (`Webhook` in [`platform/models.py`](../../core/backend/platform/models.py)) ist
Adresse, Geheimnis und eine Liste von Ereignissen. Angelegt wird es unter
**Einstellungen → Verbindungen → Webhooks**, über `/api/webhooks` oder von einem Modul:

```python
from core.backend.platform.events import subscribe, unsubscribe

hook = subscribe(url, ["crm.lead.created"], label="n8n: Neuen Lead begrüßen", module="automationen")
```

Ein Abonnement mit `module` verwaltet nur dieses Modul; die Einstellungen schalten es nur ein und
aus. Ist das Modul abgeschaltet, ruht es. Adressen nur mit `https://` (oder `localhost`), wie bei
den [Verbindungen](verbindungen.md). Abonnements stehen weder in `/api/db` noch in der Sicherung.

## Zustellung

Je Ereignis und Abonnement eine Zeile `WebhookDelivery`. Zugestellt wird nie in der Anfrage,
sondern von der Aufgabe `core.webhooks` ([Zeitpläne](zeitplaene.md)), jede Minute, solange es ein
eingeschaltetes Abonnement gibt.

```http
POST <adresse>
Content-Type: application/json
X-Modulstack-Event: crm.lead.created
X-Modulstack-Delivery: <uuid der Zustellung>
X-Modulstack-Timestamp: 1792578950
X-Modulstack-Signature: sha256=<HMAC-SHA256 mit dem Geheimnis über "<timestamp>.<rumpf>">

{"id": "<uuid des Ereignisses>", "event": "crm.lead.created", "at": "2026-10-21T10:35:37+00:00", "data": {…}}
```

Die `id` ist je Ereignis gleich, auch beim erneuten Senden — daran erkennt die Gegenseite
Doppeltes. Prüfen auf der Gegenseite:

```python
expected = "sha256=" + hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
hmac.compare_digest(expected, signature)
```

| Antwort | Folge |
|---|---|
| 2xx | zugestellt |
| Netzfehler, 408, 429, 5xx | nächster Versuch nach 1, 5, 30, 120, 360, 720, 240 Minuten; danach gescheitert |
| anderer Status ab 300 | sofort gescheitert |

Nach 50 gescheiterten Zustellungen in Folge schaltet sich ein Abonnement ab (Grund steht dabei).
Das Protokoll bleibt 7 Tage (zugestellt) bzw. 30 Tage (gescheitert). „Testereignis senden“
(`core.webhook.test`) geht sofort hinaus und zählt nicht als Fehler.

## API

| Endpunkt | Wer | Was |
|---|---|---|
| `GET /api/events` | jedes Konto | Ereignisse der eingeschalteten Module |
| `GET`, `POST /api/webhooks` | Administratoren | Liste; anlegen — das Geheimnis steht nur in dieser Antwort |
| `PUT`, `DELETE /api/webhooks/{id}` | Administratoren | ändern, ein/aus, löschen |
| `POST /api/webhooks/{id}/secret` | Administratoren | neues Geheimnis |
| `GET /api/webhooks/{id}/deliveries` | Administratoren | die letzten 50 Zustellungen |
| `POST /api/webhooks/{id}/test` | Administratoren | Testereignis |
| `POST /api/webhooks/deliveries/{id}/resend` | Administratoren | erneut senden |

**Nur mit Sitzung, nicht mit Schlüssel** (`SESSION_ONLY` in `platform/access.py`, seit dem
Sicherheits-Review vom 21.10.2026): Ein Abonnement leitet alle Ereignisse dauerhaft ab — mit einem
erbeuteten Schlüssel bliebe es auch nach dessen Widerruf bestehen. Module legen ihre Abonnements in
Python an (`subscribe`).

## Geprüft

[`platform/test_events.py`](../../core/backend/platform/test_events.py) (erst nach dem Commit,
Unterschrift, Wiederholen, Abschalten, API und Rechte),
`modules/*/backend/test_webhook_events.py` (Ereignisse der Module).
