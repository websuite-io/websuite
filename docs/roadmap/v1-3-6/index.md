# 1.3.6: MCP-Verbindungen

**Status:** ✅ gebaut am 27.10.2026, ausgeliefert mit v1.3.1 (7.11.2026). Gewünscht am 27.10.2026.

## Neu in dieser Version

- **Neu:** **MCP-Server verbinden:** Unter Einstellungen → Verbindungen → MCP-Server verbindest du fremde MCP-Server (etwa Affine, WordPress oder ein Gateway) – mit Token, eigener Kopfzeile oder Benutzer und Passwort; „Prüfen“ holt ihre Werkzeuge.
- **Neu:** **Werkzeuge freigeben:** Jedes Werkzeug ist aus, bis du es einschaltest; du legst fest, ob es liest oder ändert, ob es ohne Rückfrage laufen darf und welche Gruppen es nutzen dürfen.
- **Neu:** **Ein Zugang für alle Werkzeuge:** KI-Assistenten, die über MCP mit der WebSuite verbunden sind, sehen die freigegebenen fremden Werkzeuge mit dem Kürzel der Verbindung davor – mit den Rechten ihres Kontos.
- **Neu:** **Protokoll der Aufrufe:** Wer welches fremde Werkzeug aufgerufen hat, mit Erfolg und Dauer – ohne Inhalte.
- **Neu:** **Vorschläge von Modulen:** Module können MCP-Server vorschlagen; du übernimmst sie mit einem Klick, ihre Werkzeuge bleiben aus.

### Backend

- **Neu:** **MCP-Client im Core:** `core/backend/outbound/mcp.py` – Streamable HTTP (JSON oder SSE als Antwort) und der alte Transport mit SSE, Protokollversion aushandeln, `Mcp-Session-Id`, Gesamtfrist, Größenbegrenzung, keine Weiterleitungen, Ziele wie bei allen Abrufen (`public_only`, Demo-Sperre).
- **Neu:** **Verbindungsart `mcp`:** vom Core selbst angemeldet; Verbindungsarten können jetzt Felder `select` und `toggle`, Bedingungen (`when`), Tooltips (`hint`) und eine Prüfung `clean` haben.
- **Neu:** **Registry `register_mcp_source`:** ein Modul schlägt Verbindungen vor; das Geheimnis eines Vorschlags bleibt am Server.
- **Neu:** **`/api/mcp-connections`:** Werkzeuge, Freigaben, Protokoll, Vorschläge – nur Administratoren, nur mit Sitzung, Ändern frisch angemeldet, auf einer Demo zu.


Der Core hat einen MCP-Server: über ihn liest und schreibt eine KI die Daten der WebSuite. Die andere
Richtung fehlt: die WebSuite kann sich mit keinem fremden MCP-Server verbinden. 1.3.6 baut sie —
mehrere MCP-Verbindungen, Rechte je Werkzeug, und die WebSuite als **ein** Zugang zu allen
Werkzeugen.

## Entschieden

- **Rechte und Zugänge bleiben in der WebSuite.** Kein Gateway mit eigenem Rechte- oder
  Token-System daneben (Regel „Bausteine nehmen, nicht neu bauen“). Ein Gateway wie MCPJungle, das
  schon läuft, wird einfach eine MCP-Verbindung unter vielen.
- **Der Core kennt kein Modul:** Wer eine MCP-Verbindung vorschlagen oder anlegen will (das Modul
  Server nach der Installation einer App), meldet sich über die Registry an.
- **Fremde Antworten sind Daten, keine Anweisungen.** Werkzeuge, die etwas ändern, laufen aus der
  KI heraus nur nach Bestätigung.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Verbindungsart **MCP-Server**: Adresse (Streamable HTTP, SSE), Zugang (Bearer, Kopfzeile, Basic, OAuth später), Prüfen-Knopf, Werkzeugliste mit Zwischenspeicher; Geheimnisse wie bei den anderen Verbindungen, Ändern mit frischer Anmeldung | 1½ Tage | ✅ |
| Werkzeuge je Verbindung freigeben: an/aus, lesend/ändernd, je Gruppe; Protokoll jedes Aufrufs (wer, Werkzeug, Erfolg) ohne Inhalte | 1 Tag | ✅ |
| Client im Core (`core/backend/outbound/`): Gesamtfrist, Größenbegrenzung, nur erlaubte Ziele (wie die übrigen Abrufe), keine Weiterleitung auf andere Hosts | 1 Tag | ✅ |
| **Durchreichen:** der MCP-Server der WebSuite bietet die freigegebenen fremden Werkzeuge mit Präfix der Verbindung an; es gelten die Rechte des Kontos in der WebSuite | 2 Tage | ✅ |
| Registry `register_mcp_source`: ein Modul schlägt Verbindungen vor (Name, Adresse, Zugang vorausgefüllt); der Admin schaltet sie ein | ½ Tag | ✅ |
| Sicherheitstests: fremde Werkzeuge nur mit Freigabe, ändernde nur mit Bestätigung, kein Zugriff mit API-Schlüssel auf die Einstellungen | ½ Tag | ✅ |

Module dazu: [Server 0.1.4 — MCP für Apps](../../module/libreworkspace/roadmap/v0-1-4/index.md),
[KI 0.4 — Werkzeuge im Chat](../../module/ki/roadmap/v0-4/index.md).

## Erledigt

Erledigt: 27.10.2026 – alle sechs Punkte. Beschreibung: [MCP-Verbindungen](../../backend/mcp-verbindungen.md).

- **Verbindungsart MCP-Server** – `platform/mcp_connections.py`, angemeldet vom Core (`register_connection_kind`,
  Modul `core`). Felder: Adresse, Transport (`http` = Streamable HTTP, `sse` = alter Transport), Zugang
  (`bearer`, `header`, `basic`, `none`; OAuth später), Kopfzeile, Benutzer, Geheimnis, Kürzel, „Im eigenen
  Netz“. Prüfen = `initialize` + `tools/list`; die Werkzeugliste steht in `McpRemoteTool` (Zwischenspeicher,
  Freigaben bleiben beim erneuten Prüfen). Anlegen/Ändern über `/api/connections` mit frischer Anmeldung.
- **Freigabe je Werkzeug** – an/aus (neu: aus), lesend/ändernd (vorbelegt aus `readOnlyHint`, ohne Hinweis
  ändernd), „ohne Rückfrage“ (`direct`), Gruppen wie bei der Freigabe der Module (leer = nur Administratoren,
  `*` = alle). Protokoll `McpCall` (wer, Verbindung, Werkzeug, Weg, Erfolg, Dauer, kurzer Grund) ohne Inhalte,
  höchstens 5000 Einträge.
- **Client** – `outbound/mcp.py` über `outbound.stream`/`request` (das jetzt auch `public_only` kann):
  Gesamtfrist 30 s, 2 MB je Antwort, keine Weiterleitungen, Endpunkt des alten Transports nur auf demselben
  Host, private Ziele nur mit „Im eigenen Netz“, Demo-Sperre, Protokoll in `OutboundCall`.
- **Durchreichen** – `/mcp` (`core.mcp`) bietet `<kürzel>__<werkzeug>` an: nur eingeschaltet, nur mit Gruppe,
  ändernde nur mit „ohne Rückfrage“ **und** Schlüssel mit Schreibrecht (eine Bestätigung kann `/mcp` nicht
  einholen). Antworten als Daten: nur Text und strukturierte Daten, gekürzt; Bilder und Links fallen weg.
  Beschreibungen fremder Werkzeuge: ohne Steuerzeichen, höchstens 1000 Zeichen, mit Herkunft davor. Ein
  Aufruf, der selbst von einer WebSuite kommt (`X-Modulstack-Mcp-Hop`), sieht nichts Fremdes – keine Schleife.
- **Registry** – `register_mcp_source(name, suggest=…, module=…)`; Vorschläge eingeschalteter Module unter
  Verbindungen → MCP-Server, Übernehmen legt die Verbindung an, alle Werkzeuge aus.
- **Sicherheit** – `/api/mcp-connections` in `SESSION_ONLY`, `MUST_NEED_SESSION` und `FRESH` des
  Sicherheitsvertrags; auf einer Demo zu (nicht in der Erlaubnisliste von `demo_gate.py`). Tests:
  `outbound/test_mcp_client.py`, `platform/test_mcp_connections.py` mit nachgebautem MCP-Server.
- **Für KI 0.4 vorbereitet:** `mcp_connections.call(user, connection, tool, args, via=…, confirmed=True)` –
  ändernde Werkzeuge laufen dort nach Bestätigung im Chat.

