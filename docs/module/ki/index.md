# KI

**Aktuelle Version:** v0.4.0 (Beta)

**Status:** 🚧 Chat gebaut am 26.10.2026 (gewünscht am 25.10.2026; Vorschläge an Textfeldern am 22.10.2026 als
„KI-Assistent“) · **Art:** System-Modul · **Repository:** eigenes, sobald es Code gibt

Die KI von Libre Workspace in der WebSuite: ein **Chat** unten rechts, der sich zu einer großen
Ansicht oder einem Fenster aufziehen lässt, und **Vorschläge an Textfeldern** (Antwort auf ein
Ticket, Mail an einen Lead). Bis 25.10.2026 waren das zwei Pläne; jetzt ein Modul.

Seit 0.3 dazu, als Erweiterungen der anderen Module: **„Fragen Sie uns“ im Kunden-Portal**
(`kundenportal.ki`: Kunden fragen nach ihren Leistungen, Projekten, Rechnungen und Anliegen; die
KI sieht nur, was der Zugang im Portal sieht) und **Antwortentwürfe an Tickets** (`tickets.ki`:
bei einem neuen Anliegen aus dem Portal ein Vorschlag, den das Team übernimmt oder verwirft) —
[KI 0.3](roadmap/v0-3/index.md).

Seit 0.4 nutzt der Chat die **Werkzeuge der MCP-Verbindungen** (Core 1.3.6), die für das Konto
freigegeben sind: über der Eingabe wählt man, welche Verbindungen mitlaufen; lesende Werkzeuge laufen
sofort, ändernde erst nach „Ausführen“ auf einer Karte im Chat. Nicht im Kunden-Portal —
[KI 0.4](roadmap/v0-4/index.md).

Seit 8.11.2026 steht davor die Quelle **„WebSuite“**: die eigenen Werkzeuge der Module (CRM, Tickets, Projekte,
Skripte, eigene Tabellen …), mit denselben Rechten wie über MCP (`core/backend/platform/local_tools.py`). Wer sie
wählt, kann die KI etwa nach einem Kunden fragen oder eine Wiedervorlage anlegen lassen – Änderndes erst nach
„Ausführen“. Hat die KI Daten aus der WebSuite gelesen, wartet ein Werkzeug eines fremden Servers danach auf
Bestätigung, damit nichts ohne Klick hinausgeht.

## Wie es aussieht

| Ansicht | Was |
|---|---|
| **Knopf** | rund, unten rechts auf jeder Seite (nicht im Kunden-Portal), Symbol „Sparkles“ |
| **Mini-Chat** | Klick öffnet ein Fenster über dem Knopf (Popover, etwa 380 × 560): Verlauf, Eingabe, „Stopp“; oben „Groß“ und „Als Fenster“ |
| **Groß** | eigene Seite `/ki` mit der Liste der Unterhaltungen links (`AppSidebarLayout`) |
| **Fenster** | im Fenstersystem der App (wie die Fenster der Apps) - verschieben, Größe ändern, neben der Arbeit |

Antworten kommen **gestreamt** (Wort für Wort), Markdown mit Code-Blöcken; Abbrechen jederzeit.

## Technik - entschieden nach der Recherche vom 25.10.2026

**Selbst bauen, aus fertigen Bausteinen.** Fremde Chat-Programme passen nicht:

| Kandidat | Warum nicht |
|---|---|
| Open WebUI | Lizenz seit v0.6.6 mit Branding-Klausel - nicht frei, nicht mit AGPL vereinbar |
| LobeHub / LobeChat | Apache-2.0 mit Zusatz: abgeleitete Werke nur mit kommerzieller Lizenz |
| LibreChat, AnythingLLM | MIT, aber eigene Benutzer, Datenbank und Oberfläche; ein iFrame ginge an Sitzung und Rechten der WebSuite vorbei („jeder Weg prüft gleich“) |

**Bausteine** (alle MIT oder Apache-2.0):

| Teil | Baustein |
|---|---|
| Nachrichten, Scrollen beim Streamen | shadcn-svelte `message`, `message-scroller`, `bubble`, `code-block` (offiziell, CLI 1.7) |
| Eingabe | `prompt-input` aus [Svelte AI Elements](https://svelte-ai-elements.vercel.app) (Port von Vercels AI Elements), an die Designrichtlinie angepasst |
| Zustand im Browser | `@ai-sdk/svelte` (`Chat` mit Runes: Verlauf, Status, Senden, Stopp) über `DefaultChatTransport` an unseren Server |
| Markdown | `svelte-streamdown` - rohes HTML aus, Links und Bilder nur erlaubte Quellen, Links zusätzlich über `safeHref`; kein `{@html}` |
| Server | django-ninja-Route, `openai`-Paket mit `base_url` des Gateways, Antwort als SSE im „UI Message Stream“-Format des AI SDK; `X-Accel-Buffering: no`, in Caddy `flush_interval -1` und kein `encode` für diese Route |

## Anbindung an Libre Workspace

Das **KI-Gateway von Libre Workspace** (Anindus AI Gateway mit Lizenzplätzen und Stufen je
Benutzer, oder lokal Ollama/vLLM/LiteLLM) spricht OpenAI-kompatibel. Zugang je Benutzer steuert
Libre Workspace (Stufe `none` = kein Zugang). Die Zugangsdaten holt man dort **im Server**
(`ai_service.get_user_ai_credentials`).

- Die WebSuite fragt über die vorhandene Verbindung zu Libre Workspace (Erweiterung auf dem Server
  von Libre Workspace, `modules/libreworkspace/server/`) nach Adresse und Schlüssel **für das
  angemeldete Konto** - ein neuer Endpunkt dort, der die Stufe prüft.
- Der Schlüssel bleibt auf dem Server der WebSuite, nie im Browser; jede Anfrage prüft Sitzung,
  CSRF und das Recht `ki.chat`; mit API-Schlüssel nicht erreichbar.
- Ohne Libre Workspace: eine eigene Verbindung `ki` (OpenAI-kompatibel: Adresse, Schlüssel, Modell).

## Grenzen und Verbrauch (KI 1.0)

Unter **KI → Einstellungen** (Administratoren), gezählt am Server in der Datenbank (`backend/limits.py`):

| Grenze | Vorgabe | Was passiert |
|---|---|---|
| Verlauf je Antwort | 60 000 Zeichen | die ältesten Nachrichten gehen nicht mehr an den Dienst; die letzte Frage immer, eine Runde mit Werkzeugen nur ganz |
| Laufzeit je Antwort | 300 Sekunden | gilt für alle Runden mit Werkzeugen zusammen, auch wenn der Dienst nur Leeres schickt; dann endet der Strom |
| Anfragen je Konto und Tag | 300 | jede Frage, jede Runde mit Werkzeugen, jeder Vorschlag, jede Antwort im Kunden-Portal; danach 429 bis zum nächsten Tag |
| Token je Konto und Tag | 0 (keine) | zählt, was der Dienst meldet (`stream_options.include_usage`) |

Je Konto eine eigene Grenze unter „Verbrauch“ (Tabelle `ki_kiaccountlimit`); dort Anfragen und Token
heute und in sieben Tagen (`ki_kiusage`, je Konto und Tag; Aufgaben im Hintergrund ohne Konto).
Nicht in `/api/db` und nicht in der Sicherung des Kontos - Einspielen setzt den Zähler nicht zurück.
Die Bremse je Minute und Stunde bleibt daneben.

Im Chat steht neben jedem Link sein Ziel (Host, wie der Browser ihn auflöst) - der Text eines Links
kommt vom Modell und kann täuschen.

## Datenschutz

- Was an die KI geht, ist sichtbar: im Chat die eigene Nachricht; bei Vorschlägen steht der
  Kontext vor dem Senden da.
- Unterhaltungen gespeichert je Konto (nur der Besitzer sieht sie), löschbar; in der Sicherung des Kontos.

Roadmap: [KI](roadmap/index.md).
