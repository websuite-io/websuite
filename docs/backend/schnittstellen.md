# Schnittstellen – API und MCP

Von außen kommt man auf zwei Wegen an modulstack.app heran, beide eingerichtet unter
**Einstellungen → Verbindungen**:

| Weg | Für | Anmeldung |
|---|---|---|
| **API** `/api/…` | eigene Skripte, Automationen, `curl` | Schlüssel im Header |
| **MCP** `/mcp` | KI-Assistenten: Claude Code, claude.ai | Schlüssel (Claude Code) oder OAuth (claude.ai) |

## Schlüssel

Ein Schlüssel (`ms_…`) wird in den Einstellungen angelegt und **genau einmal** angezeigt;
gespeichert wird nur sein SHA-256 (`ApiKey` in
[`platform/models.py`](../../core/backend/platform/models.py)). Je Schlüssel gilt
„nur lesen“ oder „lesen und schreiben“. Widerrufen wirkt sofort.

```bash
curl -H "Authorization: Bearer ms_…" "http://localhost:5173/api/db/crm_organizations?limit=5"
```

Die Bearer-Anmeldung steht **neben** der Sitzung (`auth=[ApiKeyAuth(), django_auth]` in
[`api.py`](../../core/backend/platform/api.py)). Der Schlüssel kommt zuerst: `django_auth`
prüft CSRF, bevor es nach der Sitzung sieht. Stand es vorn, scheiterte jedes Schreiben mit
Schlüssel an „CSRF check Failed“ (behoben am 21.10.2026, `platform/test_bearer_write.py`). Den
Kopf `Authorization` kann keine fremde Seite im Browser setzen, CSRF braucht der Schlüssel also
nicht; ohne Kopf gilt die Sitzung samt CSRF wie bisher. Zwei Grenzen
([`access.py`](../../core/backend/platform/access.py)):

- **Nur lesen** heißt nur `GET` – alles andere wird mit 403 abgewiesen.
- **Nicht ans Konto:** `/api/auth`, `/api/account`, `/api/settings`, `/api/keys` und
  `/api/api-keys` bleiben der Sitzung vorbehalten. Wer einen Schlüssel erbeutet, kann damit weder
  das Passwort ändern noch sich weitere Schlüssel ausstellen.

**Eine Erweiterung des Core** (`core.api_keys`, `core/extensions/api_keys/`, seit 1.3.2): Schlüssel
anlegen (`POST /api/api-keys`), mit ihnen die API und MCP erreichen, der Abschnitt „API“ und
„Schlüssel“ unter Einstellungen → Verbindungen. Im Core bleiben die Tabelle, das Prüfen eines
Geheimnisses, die Liste der eigenen Zugänge und das Widerrufen (`GET`/`DELETE /api/keys`) —
widerrufen geht immer. Welche Art von Zugang gilt, melden Erweiterungen an
(`register_access_kind`: `key` von `core.api_keys`, `oauth` von `core.mcp`); `find_key` lässt nur
Arten angeschalteter Erweiterungen herein. Aus heißt aus: kein Schlüssel gilt mehr, auch kein schon
ausgestellter, Anlegen antwortet mit 404 (`test_api_keys.py`). n8n und Activepieces in
Automationen nennen `core.api_keys` in `depends_on`.

Schlüssel stehen nicht in der Sicherung und nicht in `/api/db` – ein Zugang gehört auf genau
diesen Server.

## MCP

**Eine Erweiterung des Core** (`core.mcp`, `core/extensions/mcp/`, seit 1.3.1). Von Haus aus an;
unter Einstellungen → Module und Apps → „Erweiterungen des Core“ lässt sie sich ausschalten. Aus
heißt aus: `/mcp`, `/oauth/…` und `/.well-known/oauth-…` antworten mit 404, der Abschnitt MCP in
den Einstellungen fehlt. Die Werkzeuge (`register_mcp_tools`) und die Tabellen der Anmeldung
(`ApiKey`, `OAuthClient`, `OAuthCode`) bleiben im Core — die Regeln der Automationen nutzen die
Werkzeuge auch ohne MCP.

`/mcp` ist ein MCP-Server nach der Spezifikation (Streamable HTTP), in der einfachsten
erlaubten Form: zustandslos, jede Anfrage ein `POST` mit einer JSON-RPC-Nachricht, jede
Antwort JSON; `GET` antwortet 405. Unterstützt: `initialize`, `ping`, `tools/list`,
`tools/call` (Protokollversionen 2025-06-18, 2025-03-26, 2024-11-05). Kein MCP-Paket als
Abhängigkeit – dessen HTTP-Teil ist ASGI, modulstack.app läuft unter WSGI
([`server.py`](../../core/extensions/mcp/backend/server.py)).

**Werkzeuge bringen die Module mit.** Der Core kennt nur ihre Form (`McpTool` in der
[Registry](registry.md)); jedes Modul meldet seine in `ready()` an:

```python
from core.backend.registry import register_mcp_tools
from .mcp_tools import TOOLS

register_mcp_tools(TOOLS, module="crm")
```

Ein Werkzeug läuft in einer Transaktion und mit `acting_as(user)` – die CRM-Chronik nennt also
das Konto, dem der Zugang gehört. Ein `McpToolError` geht als lesbarer Fehler an das Modell
zurück, damit es seine Eingabe verbessern kann. Werkzeuge mit `writes=True` sieht ein Zugang
„nur lesen“ gar nicht.

| Modul | Werkzeuge |
|---|---|
| Skript | `scripts_list`, `scripts_get`, `scripts_progress`, `scripts_create` (Format wie der JSON-Import), `scripts_update_section`, `scripts_add_section`, `scripts_add_branch`, `scripts_update_branch` |
| CRM | `crm_search`, `crm_list_organizations`, `crm_get_organization`, `crm_create_organization`, `crm_create_contact`, `crm_update_organization`, `crm_log_activity`, Dubletten und Wiedervorlagen (seit CRM 0.9 ohne Lead-Werkzeuge) |

**Claude Code:**

```bash
claude mcp add --transport http modulstack http://localhost:5173/mcp \
  --header "Authorization: Bearer ms_…"
```

## OAuth für claude.ai

claude.ai nimmt keinen eingefügten Schlüssel, sondern meldet sich an, wie die
MCP-Spezifikation es beschreibt ([`oauth.py`](../../core/extensions/mcp/backend/oauth.py)):

1. `/mcp` ohne Token → 401 mit `WWW-Authenticate: Bearer resource_metadata="…"`.
2. `/.well-known/oauth-protected-resource` (RFC 9728) nennt den Aussteller: diesen Server.
3. `/.well-known/oauth-authorization-server` (RFC 8414) nennt die Endpunkte.
4. `/oauth/register` (RFC 7591): claude.ai registriert sich selbst; nur HTTPS- oder
   localhost-Rücksprungadressen.
5. `/oauth/authorize`: eigene Freigabeseite – anmelden, „lesen und schreiben“ oder „nur lesen“
   wählen, erlauben. Eine fremde Rücksprungadresse wird nie angesprungen.
6. `/oauth/token`: Code gegen Token mit PKCE (S256), Code gilt einmal; Token 1 Stunde,
   Refresh-Token 30 Tage, bei jeder Erneuerung beide neu.

Das Token ist eine Zeile `ApiKey(kind="oauth")`, gilt **nur für `/mcp`** (RFC 8707) und
erscheint in den Einstellungen als „verbundener Dienst“ zum Trennen.

**Öffentliche Adresse.** claude.ai erreicht nur HTTPS-Adressen im Internet. Bis zum Server
([Core 1.1](../roadmap/v1-1/index.md)) geht das über einen Tunnel auf Port 8000; dessen
Adresse als `MODULSTACK_PUBLIC_URL` setzen – daraus folgen `ALLOWED_HOSTS`,
`CSRF_TRUSTED_ORIGINS` (für das Freigabeformular) und die Adressen in den Metadaten. Im
Betrieb muss der Proxy `/mcp`, `/oauth` und `/.well-known` an Django geben; im Entwickeln tut
das der Vite-Proxy.

## Geprüft

[`test_mcp.py`](../../core/extensions/mcp/backend/test_mcp.py) (Schlüssel, Grenzen, Protokoll, der ganze
OAuth-Weg), `modules/*/backend/test_mcp_tools.py` (Werkzeuge, Rechte, Chronik-Autor) – und
einmal mit dem offiziellen MCP-Python-SDK als Client: Anmeldung wie claude.ai, alle
Werkzeuge, Lesen und Schreiben.
