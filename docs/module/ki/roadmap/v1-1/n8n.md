# Agenten über n8n (`ki.n8n`)

**Status:** 🚧 gebaut am 11.11.2026, Fassung 2 nach EGM-Prüfung. Teil von [KI 1.1](index.md).

## Kontext

Der Bauplan „WebSuite KI-Chat“ (11.11.2026, liegt nicht im Repository) will:
- Chats in WebSuite speichern
- über n8n mit AI Agent und LiteLLM antworten lassen
- Rechte vor n8n prüfen
- Geheimnisse auf dem Server halten
- zuerst nur lesende Werkzeuge

Abgleich mit dem Code:

| Anforderung aus dem Bauplan | Stand |
|---|---|
| Chats, Nachrichten, Verbrauch dauerhaft | **schon da** in `modules/ki` (v0.4.0 Beta, `backend/models.py`, je Konto) |
| Laden, Fehler, Wiederholen, kein Doppelversand, Markdown sicher | **schon da** (`api.py`, `Markdown.svelte` ohne Bilder, `safeHref`) |
| Session, Rechte, Bremse | **schon da** (`session_only`, Recht `ki.chat`, `limits.py`) |
| Werkzeuge, schreibend nur mit Bestätigung | **schon da** für Modelle (`tools.py`) |
| Modelle über LiteLLM | **schon da** als Verbindung `ki` |
| `tenant_id`, `/api/ai/*`, eigene Tabellen | **entfällt** (eine Instanz je Kunde, Unternehmen über `CompanyOwned`) |
| **Agenten über n8n** | **neu, dieser Plan** |
| Streaming von n8n, Abbrechen, Quellen, Uploads | später (Quellen sind schon Punkt in KI 1.0) |

**Entschieden (11.11.2026):**
- n8n kommt **zusätzlich**: Agenten wählt man im Chat neben den Modellen. Einfache Chats gehen weiter direkt an LiteLLM.
- **WebSuite reicht den Kontext mit**, es gibt keinen MCP-Rückweg.

## Alternativen (verworfen)
- **n8n als OpenAI-kompatibles Modell hinter LiteLLM:** n8n bietet keine solche Schnittstelle, LiteLLM bräuchte einen eigenen Handler.
- **Vorhandene Verbindungsart `n8n` aus `automationen.n8n`:** Die enthält den API-Schlüssel für die REST-API, nicht den Webhook eines Agenten. Sie würde außerdem `depends_on: automationen` erzwingen. Darum eine eigene Art „n8n-Agent (KI)“.
- **Chat Trigger statt Webhook:** Der ist für das eigene Chat-Fenster von n8n gebaut. Ein Webhook mit Header Auth ist schlichter.
- **HMAC:** n8n kann das nicht ohne Code-Knoten. Für 1.1 reicht Header Auth über https, ein JWT je Anfrage kommt später.

## Ablauf

```
Browser ─SSE─> /api/ki/chat
   └─ engines.find(model)        ← VOR access_for/list_models
        ├─ kein Präfix  → heutiger Weg (LiteLLM, Werkzeuge)
        └─ agent:<uuid> → is_enabled? (409) → erlaubt? (403) → ki.n8n.stream()
              POST Webhook (outbound, ohne public_only → check_never; Bearer-Token)
              n8n: Webhook (Header Auth, „Respond to Webhook“) → AI Agent → LiteLLM → lesende Tools
              ← JSON {output, tokens?}  (gelesen über outbound.stream, Bytes gezählt)
        → speichern, Anfrage (+ Token, falls geliefert) zählen, wie bisher
```

## Bauschritte

### 1. Diese Seite
Geprüft mit EGM am 11.11.2026; die Befunde sind eingearbeitet. Braucht Core [1.3.11](../../../../roadmap/v1-3-11/index.md) (`SealedTextField`), baut auf [KI 1.0](../v1-0/index.md) auf.

### 2. Steckplatz `engines` im Modul `ki`
- **Neu** `modules/ki/backend/engines.py` (Muster `providers.py`):
  - `register_engine(prefix, *, module, choices(user) -> list[Choice], stream(user, question, history, deadline) -> Pieces)`
  - `Choice` = `id`, `label`, `description`.
  - Erlaubt ist, was `choices(user)` liefert. Eine eigene `allowed`-Funktion gibt es nicht.
  - `find(model_id)` → `(engine | None)`
  - `is_enabled(module)` wird beim Fragen geprüft.
- **Export** in `modules/ki/public/__init__.py`: `register_engine`, `Choice`, `Pieces`, `GatewayError`. `gateway.Pieces` wird wiederverwendet; der Vertrag ist `__iter__`, `close`, `tokens`, `tool_calls == []`.
- **Weiche in `modules/ki/backend/api.py`** in diesen Funktionen, jeweils **vor** `_access_or_error`/`list_models`:
  - `_offered` (Anlegen und PATCH der Unterhaltung)
  - `_model(strict=…)`: ein Agent fällt nie still auf das Standardmodell zurück
  - `chat`
  - `_answer`
  - `models`
  - `status`
  - `confirm`
- **Reihenfolge der Prüfung:**
  1. Präfix
  2. Erweiterung aus → 409
  3. nicht in `choices` → 403, ohne Aufruf
  4. sonst der heutige Weg
- **Ohne LiteLLM:** Ein Setup nur mit Agenten geht.
  - `access` ist `Access | None`.
  - Fällt LiteLLM aus, wird in `/models` nur die Modellgruppe leer.
  - `status.ready` ist wahr, sobald es ein Modell oder einen Agenten gibt.
  - `confirm` liefert bei einer Agent-Unterhaltung 409.
- **Bei Agenten:** keine Werkzeuge aus WebSuite, `ToolPicker` ausgeblendet.
  - `stream()` setzt den POST **sofort** ab. Ein `GatewayError` vor dem Strom löscht die gespeicherte Frage wie heute, dann gibt es keine doppelte Nachricht.
  - Fehler mit Text nach dem heutigen Muster: vor dem Strom 424, 429 bleibt 429, nach Beginn `ui_stream.error`, Frist über `too_slow()`.
- **`/models`:** `{"models": [str], "default": str, "agents": [{"id","label","description"}]}`. Das Feld `models` bleibt unverändert, damit `test_ki.py:333` grün bleibt.
- **Frontend:**
  - `modules/ki/frontend/api.ts` bekommt den neuen Typ.
  - `KiPage.svelte` und das Modell-Menü in `ChatPanel`/`KiWindow` bekommen die Gruppe „Agenten“.
  - `messages.ts` bekommt die Texte auf Deutsch und Englisch.
- **Tests in `modules/ki/backend/test_ki.py`** mit einem Fake-Antwortweg:
  - Weiche
  - 409, wenn abgeschaltet
  - 403 ohne Aufruf
  - Form von `/models`
  - `_offered`/PATCH mit `agent:x`
  - nur Agent ohne Verbindung `ki`
  - LiteLLM aus, Agenten bleiben sichtbar
  - Wechsel vom Modell zum Agenten

### 3. Erweiterung `modules/ki/extensions/n8n/`
Vorlage für die Verbindungsart ist `modules/automationen/extensions/activepieces/backend/apps.py`.

| Datei | Inhalt |
|---|---|
| `extension.json` | `ki.n8n`, `requires_module` passend zu 1.1, `permissions: ["network"]` |
| `__init__.py`, `backend/apps.py` | App-Label `ki_n8n`; `ready()`: Verbindungsart `ki.n8n` („n8n-Agent (KI)“), `register_engine("agent", …, module="ki.n8n")` |
| `backend/client.py` | Aufruf und Lesen der Antwort |
| `backend/messages.py` | Texte DE/EN |
| `backend/test_n8n.py` | Tests unten |

- **Agent = Verbindung** (`core/backend/platform/connections.py`):
  - `label` ist der Name.
  - `url` ist der Webhook, geprüft mit `check_url`: https, außer localhost.
  - `secret` ist das Header-Token (`SealedTextField`).
  - `options.description` ist ein Text.
  - `options.groups` ist ein Text mit Kommaliste, geprüft in `clean()` über `clean_groups` (`core/backend/platform/mcp_connections.py:239`).
    - Es gilt das Muster aus `core/backend/registry/access.py`: `*` heißt alle mit `ki.chat`, `@admin` heißt Admins.
    - Gruppen werden über ihren Namen gefunden. Wer eine Gruppe umbenennt, ändert damit, wer den Agenten sieht. Das kommt als Hinweis in den Dialog.
  - Ein Pflichthinweis im Dialog: „Wer den Agenten sieht, sieht alles, was die Zugänge des Workflows lesen dürfen.“
  - Verwaltet wird unter Einstellungen → Verbindungen, nur von Admins. Die Einstellungsseite der KI verlinkt dorthin; `<ModuleExtensions module="ki" />` gibt es dort schon.
  - Es gibt **kein „Prüfen“** in 1.1, denn ein POST würde einen echten Lauf starten.
- **Aufruf** über `core.backend.outbound.stream`, **ohne** `public_only`. Damit greift `check_never`: keine Cloud-Metadaten, kein Link-Local. Ein privater Host, den ein Admin einträgt, ist erlaubt, wie bei der Verbindung `ki` (`gateway.py:190`). `MODULSTACK_OUTBOUND_ALLOW_PRIVATE` wird nicht gebraucht.
  - `purpose="ki.n8n"`, `httpx.Timeout(answer_seconds, connect=5)`, kein `retry`.
  - Header `Authorization: Bearer <secret>`.
- **Rumpf** auf dem Server aus einer Erlaubnisliste:
  ```json
  {"action":"sendMessage","sessionId":"<conversation-uuid>","chatInput":"<aktuelle Frage>",
   "history":[{"role":"user|assistant","content":"…"}],
   "metadata":{"requestId":"<uuid>","agentId":"<connection-uuid>","user":{"id":<pk>,"language":"de"}}}
  ```
  - `history`: nur Text von `user` und `assistant`, nach `fit(history_chars)`, ohne die aktuelle Frage.
  - `system` und `tool` werden verworfen, damit keine Werkzeugdaten aus einem früheren Modell-Chat an n8n gehen.
  - Keinen Namen und keine E-Mail-Adresse mitschicken.
- **Antwort in 1.1, nur eine Form:**
  - Erwartet wird JSON aus „Respond to Webhook“: `{"output": "…", "tokens"?: int}`.
  - Gelesen wird als Strom, und die Bytes werden gezählt. Bei mehr als `MAX_ANSWER*4` (`api.py:56`) bricht der Aufruf ab.
  - Fälle:
    - 2xx ohne `output` (kein String) → Fehler.
    - `output` als Array mit genau einem Eintrag `{output}` wird angenommen, sonst Fehler.
    - Kein JSON → Fehler.
    - 401/403 → „Agent lehnt den Zugang ab“.
    - Sonst → „Agent nicht erreichbar“.
    - Zeitüberschreitung → `too_slow()`.
  - `tokens` geht an `Pieces.tokens`, sonst `None`.
  - Ein Fehlertext enthält nie URL, Token oder den Rumpf von n8n.
- **Verbrauch, ehrlich gesagt:**
  - Gezählt werden die Anfragen. Token nur, wenn der Workflow `tokens` mitschickt.
  - In der Doku steht: Der Workflow reicht `metadata.user.id` als `user` an LiteLLM weiter, damit dort Budgets je Person greifen.
  - Ein Abbruch im Browser stoppt den Lauf in n8n nicht.
  - Bei langen Antworten bleibt ein Thread belegt (`PARALLEL=2` je Person, gthread 4).

### 4. Doku der n8n-Seite: `docs/module/ki/n8n.md` (in `nav` eintragen)
- **Fertiger Vorschlag für n8n 2.44.5** (`n8nio/n8n:2.44.5`, wie in `modules/automationen/extensions/n8n/app/docker-compose.yml`):
  1. Webhook: POST, Header Auth mit Name `Authorization` und Wert `Bearer …`, Response „Using Respond to Webhook node“.
  2. AI Agent mit dem Prompt „Define below“: `{{$json.body.chatInput}}`. Der Verlauf kommt in die System-Nachricht über einen Ausdruck auf `$json.body.history`.
  3. Chat Model „OpenAI-kompatibel“ mit LiteLLM als Basis-URL und `user` = `{{$json.body.metadata.user.id}}`.
  4. Respond to Webhook: `{"output": {{$json.output}}}`.
- **Regeln:**
  - kein n8n-Memory
  - keine Agent-Werkzeuge, die frei ins Netz rufen (HTTP Request)
  - Zugänge nach dem kleinsten Recht, nur lesend
  - Ausführungsdaten nicht behalten (`EXECUTIONS_DATA_SAVE_ON_SUCCESS=none`, Aufräumen)
  - Der Webhook ist nur vom WebSuite-Host erreichbar, sonst nur mit Header Auth und https.
- **Abschnitt „Risiken und Grenzen“:**
  - Die Zugänge von n8n wirken wie ein Dienstkonto.
  - Prompt-Injection aus BookStack und ERPNext.
  - Abfluss über Links, die jemand anklickt. Bilder sind im Frontend schon gesperrt.
- **Lokal testen:** den Startbefehl angeben (`docker run -p 127.0.0.1:5678:5678 n8nio/n8n:2.44.5`), denn die Compose-Datei ist eine Vorlage.
- Die Felder an 2.44.5 nachprüfen, bevor die Seite fertig ist (`$json.body`, Respond-Format).

## Tests in `test_n8n.py`
- **Rechte:** Wer nicht in der Gruppe ist oder `ki.chat` nicht hat, sieht den Agenten nicht in `/models`. Der Chat liefert 403, ohne n8n aufzurufen.
- **Rumpf:** Nur Felder aus der Erlaubnisliste. Was der Browser zusätzlich schickt, landet nicht im Aufruf. Kein `system`/`tool` in `history`, und die Frage steht nur in `chatInput`.
- **Geheimnis:** URL und Token stehen nicht in `/models`, `/status`, `/settings`, Fehlertexten oder im Strom. Ausgenommen ist `GET /api/connections` für Admins, das zeigt `url` mit Absicht.
- **Antworten:** gültiges JSON, Array mit einem Eintrag, ohne `output`, kein JSON, zu groß, 401, 5xx, Zeitüberschreitung → gespeicherte Antwort oder Fehler. Bei einem Fehler entsteht keine doppelte Nutzernachricht, und das Wiederholen geht.
- **Token:** Kommen sie mit, steigt `KiUsage.tokens`.
- **Aus heißt aus:** Abgeschaltet gibt es keine Agenten, eine Unterhaltung mit `agent:x` liefert 409, und es gibt keinen Aufruf.
- **SSRF:** Cloud-Metadaten und Link-Local werden abgelehnt. Ein privater Host, den ein Admin einträgt, wird angenommen.

## Prüfen
- `.venv/bin/pytest modules/ki core/backend/registry/test_layers.py core/backend/platform/test_security_contract.py`, `npm run check`, `npm run docs:build`
- **Von Anfang bis Ende:**
  1. n8n 2.44.5 lokal starten.
  2. Den Workflow nach `n8n.md` bauen.
  3. Eine Verbindung „n8n-Agent“ anlegen.
  4. Im Chat den Agenten wählen und fragen. Die Antwort erscheint und steht nach dem Neuladen noch da.
  5. Ein Konto außerhalb der Gruppe sieht den Agenten nicht.
  6. In den DevTools stehen weder URL noch Token.
  7. Ohne Verbindung `ki` funktioniert der Agent trotzdem.
- Bildschirmfotos hell und dunkel bei 390 und 1280 px (Modell-Menü, Verbindungsdialog)
- `modules/ki/module.json` auf die Version 1.1 heben, wenn die Version fertig ist, und „Neu in dieser Version“ schreiben.
- Commits je grüner Etappe: (1) Doku, (2) `engines` mit Tests, (3) `ki.n8n`, (4) `n8n.md`

## Später
- Streaming von n8n: Webhook „Streaming“ mit den Ereignissen `begin`/`item`/`end`/`error`, nur `item` des Agent-Knotens
- JWT je Anfrage statt festem Token
- Werkzeuge aus WebSuite mit den Rechten der fragenden Person (Rückweg)
- Abbrechen eines Laufs in n8n
- Knopf „Prüfen“ über `{"action":"ping"}`
