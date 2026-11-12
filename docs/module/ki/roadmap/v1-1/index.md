# KI 1.1 — Agenten über n8n

**Status:** 🚧 gebaut und mit n8n 2.44.5 geprüft am 11.11.2026 (Beta) – fertig wird die Version nach [KI 1.0](../v1-0/index.md), auf der sie aufbaut. Baut auf [KI 1.0](../v1-0/index.md) auf. Braucht Core
[1.3.11](../../../../roadmap/v1-3-11/index.md) (verschlüsselte Geheimnisse der Verbindungen).

Neben den Modellen gibt es im Chat **Agenten**. Ein Agent ist ein Workflow in n8n hinter einem
Webhook, mit dem AI Agent von n8n, LiteLLM und lesenden Werkzeugen. Die WebSuite bleibt Eigentümerin
der Unterhaltungen, prüft Rechte und Grenzen vor n8n, und Adresse und Token des Webhooks verlassen den
Server nie. Einfache Chats gehen weiter direkt an das Modell. Plan: [Agenten über n8n](n8n.md),
geprüft mit EGM am 11.11.2026.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Antwortwege im Modul:** Steckplatz `engines` (`register_engine`), über den eine Erweiterung neben den Modellen eigene Auswahl anbietet; Weiche vor der Verbindung `ki`, ein Setup nur mit Agenten geht (`backend/engines.py`, Tests `test_engines.py`). **Gebaut:** 11.11.2026 | 1 Tag | 🚧 gebaut |
| **Agenten im Chat:** Gruppe „Agenten“ im Modell-Menü, ohne Werkzeuge der WebSuite. **Gebaut:** 11.11.2026 | ½ Tag | 🚧 gebaut |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **Streaming von n8n:** die Antwort Stück für Stück, wenn der Webhook „Streaming“ antwortet – [Plan](#streaming-von-n8n); gegen n8n 2.44.5 mit Modell geprüft (erstes Stück nach 5,7 s statt der ganzen Antwort), Tests in `test_n8n.py`. **Gebaut:** 11.11.2026 | ½ Tag | 🚧 gebaut |
| **`ki.n8n`:** Agent als Verbindung „n8n-Agent (KI)“ (Webhook, Token, Gruppen), Aufruf über `outbound`, Antwort als JSON aus „Respond to Webhook“ (`extensions/n8n/backend/agent.py`). **Gebaut:** 11.11.2026 | 1½ Tage | 🚧 gebaut |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Tests:** Rechte vor dem Aufruf, nur erlaubte Felder an n8n, kein Geheimnis im Browser, alle Antwortformen und Fehler, Aus heißt aus, SSRF (`test_n8n.py`, 23 Tests); im Browser Verbindung, Modell-Menü und Antwort aus einem laufenden n8n mit Fotos hell/dunkel bei 390 und 1280 px (`ki.browser.mjs`, mit `KI_N8N_URL`). **Gebaut:** 11.11.2026 | — | 🚧 gebaut |
| **Doku für n8n:** Workflow für n8n 2.44.5, Regeln, Risiken und Grenzen ([Agenten über n8n](../../n8n.md)); am 11.11.2026 genau so gegen ein laufendes n8n 2.44.5 geprüft, aus dem Chat über AI Agent bis zum Modell (Ollama über die OpenAI-Schnittstelle) und zurück, mit Verlauf und `user` über Extra Body | ½ Tag | ✅ |

## Später

- JWT je Anfrage statt festem Token
- Werkzeuge der WebSuite mit den Rechten der fragenden Person (Rückweg)
- Abbrechen eines Laufs in n8n, Knopf „Prüfen“ (`{"action":"ping"}`)

## Streaming von n8n

Mit einem echten Modell wartet man heute die ganze Antwort ab (mit `gemma3:4b` etwa 9 Sekunden). Antwortet
der Webhook in n8n im Modus **Streaming** und hat der AI Agent **Enable Streaming** an, schickt n8n die
Antwort Stück für Stück. Gemessen an n8n 2.44.5 (11.11.2026):

- `Content-Type: application/json; charset=utf-8`, `chunked` – am Kopf ist Streaming **nicht** zu erkennen.
- Je Zeile ein JSON-Objekt: `{"type":"begin"}` sofort, dann `{"type":"item","content":"Rot"}` …, am Ende
  `{"type":"end"}`; jedes mit `metadata.nodeId`/`nodeName`.
- Ein Fehler ist `{"type":"error","content":"model 'x' not found"}` – bei **Status 200**. Der Text kommt
  aus n8n und dem Modell und geht nie in den Chat.

**So liest `ki.n8n` die Antwort** (`agent.py`):

1. Die erste Zeile entscheidet: ein Objekt mit `type` `begin`/`item`/`end`/`error` → Streaming; sonst
   wie bisher das ganze JSON aus „Respond to Webhook“. Beide Formen bleiben gültig.
2. Gelesen wird **bis zum ersten `item`**, bevor der Chat antwortet: kommt vorher `error` oder das Ende,
   ist es ein Fehler vor der Antwort – die Frage bleibt nicht stehen (wie heute).
3. Danach jedes `item` als Stück im Chat. Nur die Stücke des Knotens, der als erster eins schickt
   (`nodeId`) – andere Knoten mit Streaming mischen sich nicht hinein.
4. `error` mitten im Strom: was schon da ist, bleibt gespeichert, dazu „Der Agent hat abgebrochen.“
   Endet der Strom ohne `end`: „Die Verbindung zum Agenten ist abgerissen.“
5. Unbekannte `type` werden übersprungen; eine Zeile, die kein JSON ist: „keine lesbare Antwort“.
   Grenzen wie bisher: 800 KB insgesamt, die Frist des Chats je Stück und für alles.

Tests in `test_n8n.py` mit dem mitgeschnittenen Format; im Browser-Test eine zweite Vorlage mit
Streaming. Die Vorlage `vorlage/websuite-agent.json` antwortet danach mit Streaming.

