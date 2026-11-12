# Agenten über n8n

Mit der Erweiterung **Agenten über n8n** (`ki.n8n`, ab KI 1.1) stehen im Chat neben den Modellen
**Agenten**. Ein Agent ist ein Workflow in n8n: Webhook → AI Agent → Modell über LiteLLM → lesende
Werkzeuge → Antwort. Plan und Begründung: [KI 1.1 – Agenten über n8n](roadmap/v1-1/n8n.md).

Die WebSuite bleibt Eigentümerin der Unterhaltung: Sie speichert Fragen und Antworten, prüft Recht,
Gruppe und Grenzen **bevor** sie n8n fragt, und Adresse und Token des Webhooks verlassen den Server
nie. n8n bekommt je Frage den Verlauf mit und braucht kein eigenes Gedächtnis.

## Einrichten in der WebSuite

1. Die Erweiterung unter **KI → Einstellungen** einschalten.
2. Unter **Einstellungen → Verbindungen** eine Verbindung **n8n-Agent (KI)** anlegen:
    - **Name** – so heißt der Agent im Modell-Menü.
    - **Adresse des Webhooks** – die *Production URL* des Webhook-Knotens (`https://`, nur
      `localhost` geht auch ohne).
    - **Token** – das Geheimnis für „Header Auth“ (siehe unten).
    - **Beschreibung** – ein Satz für das Menü.
    - **Gruppen, die den Agenten sehen** – Namen mit Komma; `*` für alle mit dem Recht KI; leer
      heißt nur Administratoren.
3. **Prüfen** ruft n8n nicht an (jeder Aufruf startet einen echten Lauf) – es prüft nur, ob Adresse
   und Token eingetragen sind. Ausprobiert wird im Chat.

n8n darf im eigenen Netz liegen (`https://10.0.0.5/…`); Metadaten-Adressen der Cloud und Link-Local
ruft der Server nie ab.

## Der Workflow in n8n

**Vorlage:** [`modules/ki/extensions/n8n/vorlage/websuite-agent.json`](../../../modules/ki/extensions/n8n/vorlage/websuite-agent.json)
– in n8n über *Import from File* einlesen, die beiden Zugänge (Header Auth, LiteLLM) und das Modell
wählen, aktivieren. Sie enthält genau die Schritte unten mit Streaming, ohne Werkzeuge.

Für n8n 2.44.5 (`n8nio/n8n:2.44.5`, wie die Automationen). **Am 11.11.2026 genau so gegen ein
laufendes n8n 2.44.5 geprüft**, aus dem Chat bis zum Modell und zurück: Header Auth (ohne Token 403),
die Felder unter `$json.body`, AI Agent 3.1 mit dem Verlauf in der System-Nachricht (die zweite Frage
kannte die erste), OpenAI Chat Model 1.3 mit `user` über Extra Body, „Respond to Webhook“. Als Modell
lief Ollama (`gemma3:4b`) über dieselbe OpenAI-Schnittstelle, die LiteLLM anbietet – LiteLLM selbst
nicht. Lokal zum Ausprobieren:
`docker run --rm -p 127.0.0.1:5678:5678 n8nio/n8n:2.44.5`.

1. **Webhook** – Methode `POST`, Authentication **Header Auth** mit Name `Authorization` und Wert
   `Bearer <Token>`, Respond **Streaming**. Den Workflow aktivieren und die *Production URL* in die
   Verbindung eintragen.
2. **AI Agent** – Source for Prompt **Define below**, Prompt `{{ $json.body.chatInput }}`. Den Verlauf
   bekommt der Agent als System-Nachricht, etwa:
   `Bisheriges Gespräch: {{ JSON.stringify($json.body.history) }}`.
   Unter Options **Enable Streaming** an. **Kein Memory-Knoten** – der Verlauf kommt mit jeder Frage
   aus der WebSuite.
3. **Chat Model** – „OpenAI Chat Model“; im Zugang (OpenAI) als Base URL die Adresse von LiteLLM
   (`https://…/v1`) und dessen Schlüssel. **Use Responses API** aus – LiteLLM und Ollama sprechen
   `/v1/chat/completions`. Damit LiteLLM je Person zählen und begrenzen kann, unter Options **Extra
   Body** als Ausdruck
   `{{ JSON.stringify({ user: String($('Webhook').item.json.body.metadata.user.id) }) }}` – ein Feld
   „User“ hat der Knoten nicht.
4. **Werkzeuge** – nur lesende, mit Zugängen nach dem kleinsten Recht (ERPNext, BookStack …).
5. **Am Stück statt Streaming** (wahlweise): Webhook mit Respond **Using 'Respond to Webhook' Node**,
   hinter dem AI Agent **Respond to Webhook** – Respond With **JSON**, Response Body als Ausdruck:
   `{{ JSON.stringify({ output: $json.output }) }}` – `JSON.stringify` setzt Anführungszeichen und
   Zeilenumbrüche der Antwort richtig. Wer die Token kennt, gibt sie mit
   (`{{ JSON.stringify({ output: $json.output, tokens: … }) }}`); dann zählen sie für die Tagesgrenze
   der Person.

### Was n8n bekommt

```json
{
  "action": "sendMessage",
  "sessionId": "<Kennung der Unterhaltung>",
  "chatInput": "Welche Rechnungen sind offen?",
  "history": [{"role": "user", "content": "…"}, {"role": "assistant", "content": "…"}],
  "metadata": {"requestId": "<Kennung der Anfrage>", "agentId": "<Kennung der Verbindung>",
               "user": {"id": 7, "language": "de"}}
}
```

Nur diese Felder. Kein Name, keine E-Mail, kein System-Prompt der WebSuite, keine Ergebnisse von
Werkzeugen aus früheren Antworten eines Modells. Der Webhook-Knoten legt den Rumpf unter
`$json.body` ab.

### Was n8n antwortet

**Mit Streaming** je Zeile ein Ereignis: `begin`, dann `item` mit dem nächsten Stück in `content`,
am Ende `end` – der Chat zeigt jedes Stück sofort (gemessen: erstes Stück nach gut 5 Sekunden, statt
die ganze Antwort abzuwarten). Ein `error` vor dem ersten Stück ist ein Fehler ohne Antwort; mitten
im Strom bleibt, was schon da ist. Den Text eines `error` zeigt der Chat nie („Der Agent hat
abgebrochen.“) – er kommt aus n8n und dem Modell.

**Am Stück** `{"output": "<Antwort als Markdown>"}`, wahlweise mit `"tokens"`, auch als Liste mit
genau einem solchen Eintrag. Alles andere (kein JSON, kein `output`, mehr als 800 KB, Fehlerstatus) zeigt der Chat
als Fehler, ohne den Inhalt von n8n; die Frage bleibt dann nicht stehen und lässt sich wiederholen.
Welche Form kommt, erkennt der Chat an der ersten Zeile – beide sind `application/json`. Die Antwort
darf so lange dauern wie die Grenze unter **KI → Einstellungen → Grenzen**. Token zählen nur am Stück
(`tokens`); mit Streaming schickt n8n keine.

### Workflow ohne Modell zum Ausprobieren

Prüft den Weg WebSuite → n8n ohne KI: Webhook (wie oben) direkt an Respond to Webhook mit dem Ausdruck
`{{ JSON.stringify({ output: 'Echo: ' + $json.body.chatInput + ' (Verlauf: ' + $json.body.history.length + ')' }) }}`.
Im Chat antwortet der Agent dann „Echo: …“, ab der zweiten Frage mit Verlauf.

## Betrieb

- **Ausführungsdaten** von n8n enthalten Fragen und Antworten. Für Agenten-Workflows nicht behalten
  (`EXECUTIONS_DATA_SAVE_ON_SUCCESS=none`) oder regelmäßig aufräumen (`EXECUTIONS_DATA_PRUNE`,
  `EXECUTIONS_DATA_MAX_AGE`).
- **Erreichbarkeit:** den Webhook nur vom Server der WebSuite aus erreichbar machen; sonst nur über
  https und mit Header Auth.
- **Abbrechen** im Chat beendet nur das Warten; der Lauf in n8n geht weiter.

## Risiken und Grenzen

- **Die Zugänge von n8n wirken wie ein Dienstkonto.** Wer den Agenten sieht, sieht alles, was die
  Zugänge des Workflows lesen dürfen – unabhängig von seinen Rechten in der WebSuite. Darum die
  Gruppen eng wählen und je Zielgruppe einen eigenen Agenten mit eigenen Zugängen bauen.
- **Prompt-Injection:** Inhalte aus BookStack, ERPNext oder Dateien können Anweisungen enthalten.
  Ein Agent ist darum nur lesend und hat kein Werkzeug, das frei ins Netz ruft (HTTP Request).
- **Abfluss über Links:** Bilder aus Antworten lädt der Chat nicht; Links zeigen ihr Ziel. Ein Link,
  den jemand anklickt, kann trotzdem Daten in der Adresse tragen.
- **Verbrauch:** Gezählt werden die Anfragen; Token nur, wenn der Workflow sie mitschickt. Budgets je
  Person setzt LiteLLM über das Feld `user`.
- Werkzeuge der WebSuite (Tickets, CRM …) bekommt ein Agent in 1.1 nicht.
