# KI 0.1 — Chat

**Status:** 🚧 in Arbeit (Beta). Gewünscht am 25.10.2026, gebaut am 26.10.2026. Braucht Core 1.3.2
(Steckplatz `floating`). Zugang heute über eine eigene Verbindung `ki` (OpenAI-kompatibel);
Libre Workspace als Anbieter folgt.

## Neu in dieser Version

- **Neu:** **KI-Chat:** Unten rechts auf jeder Seite ein Knopf, der einen kleinen Chat öffnet; groß unter „KI“ mit allen Unterhaltungen, oder als Fenster neben der Arbeit.
- **Neu:** **Antworten Wort für Wort:** Antworten kommen Wort für Wort, mit Code-Blöcken; „Stopp“ bricht ab und behält, was schon da ist.
- **Neu:** **Unterhaltungen verwalten:** Unterhaltungen umbenennen und löschen, Modell wählen; sie gehören nur Ihnen und sind in der Sicherung Ihres Kontos.

| Punkt | Aufwand | Status |
|---|---|---|
| Libre Workspace: `GET /api/v2/ai/credentials/?sub=…` in der Server-Erweiterung (nur mit dem Schlüssel der WebSuite; Konto über den OIDC-`sub`; Stufe `none` → 404); in der WebSuite die Erweiterung `ki.libreworkspace` (Zugang 5 Minuten im Speicher des Prozesses, nie in Datenbank oder Browser). Reihenfolge: gewählte Verbindung `ki`, dann Libre Workspace, dann die einzige Verbindung `ki` | ½ Tag | 🚧 gebaut, auf einem echten Server zu prüfen |
| Server: Unterhaltungen und Nachrichten je Konto; Route mit Streaming (SSE, UI Message Stream des AI SDK), Recht `ki.chat`, nur Sitzung, Bremse (10/min, 120/h), höchstens 2 Antworten zugleich, Ende nach 600 s oder 200 000 Zeichen; Anfragen über den ausgehenden Client des Core (`outbound.stream`) statt des Pakets `openai` | 1½ Tage | ✅ |
| Verbindungsart `ki` (Adresse, Schlüssel, Vorgabe-Modell, Prüfung über `/models`); ohne Wahl gilt die einzige dieser Art | ½ Tag | ✅ |
| Oberfläche: Knopf und Mini-Chat (Steckplatz `floating`), große Ansicht `/ki`, Fenster; `@ai-sdk/svelte` 5.0.137, `ai` 7.0.137, `svelte-streamdown` 4.2.1 (rohes HTML aus, keine Bilder, Links über `safeHref`) | 2 Tage | ✅ |
| Modell wählen (aus `/v1/models`), neue Unterhaltung, umbenennen, löschen | ½ Tag | ✅ |
| Caddy: geprüft mit 2.11.7 — Ereignisse kommen auch mit `encode` einzeln an, Abbruch wird erkannt; `X-Accel-Buffering: no` für nginx. Ältere Caddy auf Libre-Workspace-Servern noch prüfen | ½ Tag | 🚧 |

**Offen, zu entscheiden mit Libre Workspace:** `get_user_ai_credentials` gibt heute den
Hauptschlüssel des Gateways heraus, keinen Schlüssel je Benutzer. Die WebSuite hält ihn nur im
Speicher und schickt dem Gateway den Benutzer im Feld `user` mit; ob das Anindus-Gateway so je
Benutzer zählt und ob der Hauptschlüssel herausgegeben werden soll, ist mit Libre Workspace zu
klären. Auf einem echten Server prüfen: `sub` = `str(user.id)`, `ai_service` vorhanden, gesperrte
LDAP-Konten.

**Offen:** `ki_*` sind über `/api/db` mit API-Schlüssel lesbar (eigene Unterhaltungen; Tabellen
von `/api/db` ausnehmen braucht den Core); die Grenze für gleichzeitige Antworten gilt je
Prozess; Toasts liegen kurz über dem Knopf; `npm audit` meldet drei niedrige Lücken in `katex`
und `mermaid` aus `svelte-streamdown` (beides nicht eingeschaltet).
