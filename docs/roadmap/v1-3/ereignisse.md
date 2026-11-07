# Ereignisse und Webhooks

**Teil von:** [Core 1.3](index.md) (gewünscht am 21.10.2026, in die laufende Version genommen).
**Für:** [Automationen 0.1](../../module/automationen/roadmap/v0-1/index.md).

Eine Automation beginnt fast immer mit einem Ereignis: ein Lead ist neu, ein Ticket ist
geschlossen, ein Projekt ist fertig. Der Core soll solche Ereignisse **nach außen** melden
können, an n8n und jedes andere Programm, das Webhooks annimmt. Der Core kennt dabei kein Modul.
Die Module melden ihre Ereignisse an, so wie heute Tabellen, Router und Zeitpläne.

## Was es heute gibt

| Richtung | Was | Wo |
|---|---|---|
| **Von außen lesen und schreiben** | `/api/db/<tabelle>` für jede angemeldete Tabelle, eigene Router der Module unter `/api/<modul>`, mit Schlüssel `ms_…` („nur lesen“ oder „lesen und schreiben“) | [Schnittstellen](../../backend/schnittstellen.md), [Datenmodell](../../backend/datenmodell.md) |
| **KI-Assistenten** | `/mcp` mit Werkzeugen, die die Module anmelden (`register_mcp_tools`) | [Schnittstellen](../../backend/schnittstellen.md#mcp) |
| **Webhooks herein** | `register_router(…, public=True, webhook=True)`, ohne CSRF, Aufrufer weist sich selbst aus (Schlüssel in der Adresse, HMAC) | [Registry](../../backend/registry.md#webhooks), Beispiel OpnForm in `modules/kampagnen/backend/api.py` |
| **Andere Server anrufen** | ausgehender HTTP-Client mit Zeitlimit und Wiederholung | `core/backend/outbound/` |
| **Regelmäßig etwas tun** | `register_schedule`, gestartet vom Dienst `run_schedules` | [Zeitpläne](../../backend/zeitplaene.md) |
| **Ereignisse zwischen Modulen** | Django-Signale **je Modul**, erreichbar über dessen `public/`: `record_changed` im CRM, `ticket_event_created` und `attachment_created` in den Tickets | `modules/crm/backend/events.py`, `modules/tickets/backend/events.py` |

**Was fehlt:** Die Ereignisse leben nur im Prozess, und nur ein Modul mit `depends_on` kann sie
hören. Es gibt keine Liste aller Ereignisse und keinen Weg, sie an ein fremdes Programm zu
schicken. n8n müsste heute nach Zeitplan nachsehen, ob sich etwas geändert hat.

## Ereignisse anmelden und senden

Ein Modul meldet in `ready()` an, welche Ereignisse es kennt, und sendet sie, wo sie entstehen.
Die Signale der Module bleiben, wie sie sind. Das Modul hängt `emit` an sein eigenes Signal.

```python
from core.backend.registry import register_event
from core.backend.platform.events import emit

register_event("crm.lead.created", label="events.crm.lead_created", module="crm")

emit("crm.lead.created", {"id": "L42", "title": "…", "status": "new", "organization_id": "O7"})
```

- **Name** `<modul>.<sache>.<was>`, im ganzen System eindeutig; **`label`** ist ein Schlüssel
  für `t()`.
- **Inhalt:** Kennung und die wichtigsten Felder, kein ganzer Datensatz. Wer mehr braucht, holt
  es über `/api/db` mit seinem Schlüssel. So gibt ein Webhook nie mehr heraus als die API.
- **Erst nach dem Speichern:** `emit` wartet auf `transaction.on_commit`. Ein Ereignis, dessen
  Transaktion scheitert, geht nie hinaus.
- **Nicht beim Einlesen** einer Sicherung, eines Imports oder bei `bulk_create`, wie die Signale
  heute.
- Ein abgeschaltetes Modul sendet nichts, seine Ereignisse stehen nicht in der Liste.

## Webhooks nach außen

Ein **Abonnement** ist: Adresse, Geheimnis, Liste der Ereignisse, ein/aus, Herkunft (von Hand
oder von einem Modul wie Automationen).

- **Tabellen** `core_webhook` (Abonnement) und `core_webhook_delivery` (jede Zustellung mit
  Stand, Antwortcode, Versuchen). Nicht in der Sicherung, wie die Schlüssel. Ein Abonnement
  gehört zu genau diesem Server.
- **Zustellung nie in der Anfrage**, sondern aus einer Warteschlange in der Datenbank. Die
  Aufgabe `core.webhooks` des Dienstes `run_schedules` arbeitet sie jede Minute ab. Eine
  langsame Gegenseite bremst so niemanden, der im CRM speichert.
- **Rumpf** als JSON: `{"id": "<uuid>", "event": "crm.lead.created", "at": "<ISO-Zeit>", "data": {…}}`.
  Die `id` ist je Ereignis eindeutig, damit die Gegenseite Doppeltes erkennt.
- **Signatur** `X-Modulstack-Signature: sha256=<HMAC-SHA256 über Zeit und Rumpf>` mit dem
  Geheimnis, dazu `X-Modulstack-Timestamp`. Wie die Signatur von OpnForm, nur andersherum.
- **Wiederholen** bei Netzfehler und 5xx mit wachsender Pause bis 24 Stunden, dann
  „gescheitert“. Nach 50 gescheiterten Zustellungen in Folge schaltet sich das Abonnement ab,
  mit einer Meldung im Core.
- **Adressen** prüft `check_url` wie bei den Verbindungen. `localhost` und interne Adressen nur,
  wenn das Ziel eine eingetragene App ist (n8n auf demselben Server).

## API und Einstellungen

- **`GET /api/events`:** Liste aller Ereignisse der eingeschalteten Module, mit Name, Modul und
  Beispiel des Inhalts.
- **`/api/webhooks`:** Abonnements anlegen, ändern, entfernen und ihre letzten Zustellungen
  lesen — nur mit Sitzung (geändert im Sicherheits-Review 21.10.2026: mit einem erbeuteten
  Schlüssel bliebe ein Abonnement über dessen Widerruf hinaus bestehen).
- **In Python** für Module: `subscribe(url, events, secret, module="automationen")` und
  `unsubscribe(…)`. Das Modul Automationen legt damit beim Installieren einer Vorlage das
  Abonnement für den Webhook in n8n an.
- **Einstellungen → Verbindungen → Webhooks:** Liste der Abonnements mit Status als Punkt mit
  Tooltip, letzte Zustellungen, „Erneut senden“, „Testereignis senden“. Abonnements eines
  Moduls lassen sich ansehen, aber nur im Modul ändern.

## Ereignisse der Module

Welche Ereignisse ein Modul anmeldet, steht in seiner eigenen Roadmap:
[CRM 0.6](../../module/crm/roadmap/v0-6/index.md) (Organisation, Kontakt, Lead, Statuswechsel,
Aktivität) und [Ticket 0.3](../../module/tickets/roadmap/v0-3/index.md) (neu, Kommentar,
Statuswechsel, erledigt).

## Stand

| Punkt | Status |
|---|---|
| Ereignisse anmelden (`register_event`) und senden (`emit`, nach dem Commit) | ✅ |
| Tabellen `core_webhook`, `core_webhookdelivery`; Aufgabe `core.webhooks` mit Unterschrift, Wiederholen, Abschalten, Aufräumen | ✅ |
| API `/api/events`, `/api/webhooks` (nur Administratoren, Webhooks nur mit Sitzung) | ✅ |
| Abonnements eines abgeschalteten Moduls ruhen | ✅ |
| Behoben: Schreiben über `/api` mit Schlüssel scheiterte an der CSRF-Prüfung (`auth=[ApiKeyAuth(), django_auth]`) — gefunden mit n8n, das über `/api/db` eine Notiz schreibt | ✅ |
| Einstellungen → Verbindungen → Webhooks: Liste mit Status, ein/aus, Testereignis, Zustellungen mit Inhalt und „Erneut senden“, Geheimnis einmal angezeigt | ✅ |

✅ **Erledigt** (21.10.2026): `core/backend/platform/events.py`, `events_api.py`, Modelle
`Webhook` und `WebhookDelivery` (Migration `0011_webhooks`), `register_event` in der Registry;
Oberfläche `core/frontend/platform/webhooks/`. Tests in `platform/test_events.py`; im laufenden
Server geprüft (Lead angelegt → Zustellung durch `run_schedules`, Unterschrift gültig).
Beschrieben unter [Ereignisse und Webhooks](../../backend/ereignisse.md).

## Offen

- **Ein eigener Dienst für die Zustellung** statt der Aufgabe im Minutentakt? Erst, wenn eine
  Minute zu lang ist.
- **Aktionen:** n8n schreibt heute über `/api/db` und die Router der Module. Eine Liste der
  Aktionen wie bei den MCP-Werkzeugen wäre der nächste Schritt, wenn Vorlagen mehr brauchen als
  Tabellen.
