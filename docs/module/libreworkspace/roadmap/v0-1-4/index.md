# Server 0.1.4: MCP für Apps

**Status:** ○ geplant. Gewünscht am 27.10.2026. **Braucht Core:** [1.3.6](../../../../roadmap/v1-3-6/index.md)
(MCP-Verbindungen, `register_mcp_source`). **Braucht die Erweiterung auf dem Server:** MCP-Katalog,
Installieren, Zugang auslesen.

Ist eine App installiert, soll ihr MCP-Server möglichst ohne Handarbeit mit der WebSuite verbunden
sein. In den Einstellungen der App steht dann „MCP“ mit Zustand und Schalter.

## Drei Arten

| Art | Beispiel | Was die WebSuite tut |
|---|---|---|
| **Eingebaut** — die App bringt den MCP-Server selbst mit | WordPress mit MCP-Plugin, n8n | erkennt ihn, legt den Zugang an (etwa ein Anwendungspasswort), schlägt die Verbindung vor. Fehlt ein Plugin, ein Hinweis; ein bezahltes (Elementor Pro) installiert sie nicht selbst |
| **Daneben** — eigener MCP-Server als Docker Compose neben der App | Affine | Knopf „MCP-Server installieren“: Compose aus dem Katalog, Zugang aus der App ausgelesen und eingesetzt, Verbindung vorgeschlagen |
| **Extern** — der Dienst läuft nicht auf dem Server | Lexware Office | MCP-Server als Compose aus dem Katalog; den Zugang (API-Schlüssel) trägt der Admin ein |

## Katalog

Die vorhandenen Compose-Dateien für MCP-Server kommen in den Katalog des Moduls, je Server ein Ordner
mit `compose.yaml` und `mcp.json`:

```json
{
  "id": "affine-mcp",
  "label": "Affine",
  "app": "affine",
  "art": "daneben",
  "transport": "streamable-http",
  "port": 8080,
  "pfad": "/mcp",
  "zugang": [
    {"feld": "AFFINE_URL", "quelle": "app-adresse"},
    {"feld": "AFFINE_TOKEN", "quelle": "befehl", "befehl": "token-erzeugen"},
    {"feld": "AFFINE_WORKSPACE", "quelle": "hand", "label": "Workspace-ID"}
  ]
}
```

- `quelle`: `app-adresse` (aus der installierten App), `app-env` (eine Variable aus der `.env`
  der App), `befehl` (ein fester Befehl, den die Erweiterung kennt), `hand` (Formular). Was sich
  nicht auslesen lässt, fragt das Formular ab.
- Ein `befehl` ist ein Name, kein Shell-Text: die Befehle stehen im Code der Erweiterung (etwa
  `wp user application-password create` für WordPress), laufen ohne Shell und nur für die App,
  zu der der Eintrag gehört.
- Ein eigener Katalog-Eintrag lässt sich hinzufügen wie eine eigene App aus Compose — dann ohne
  `befehl`, nur mit `app-env` und `hand`.

## Sicherheit

- Installieren ist „Code installieren“: nur Administratoren, frische Anmeldung, nicht mit
  API-Schlüssel.
- Der MCP-Server bekommt einen eigenen, möglichst schwachen Zugang zur App (eigener Benutzer oder
  Token mit nur den nötigen Rechten), nie das Konto des Admins.
- Ports nur im Docker-Netz bzw. an `127.0.0.1`; die WebSuite spricht ihn über den Server an.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| Katalog mit `mcp.json`, die vorhandenen Compose-Dateien übernehmen (Affine, Lexware Office …) | 1 Tag | ○ |
| Erweiterung: MCP-Server installieren, Zugang auslesen (`app-adresse`, `app-env`, `befehl`), Zustand in der Gesundheit | 1½ Tage | ○ |
| Modul: „MCP“ in den Einstellungen der App, Formular für fehlende Werte, Vorschlag über `register_mcp_source` | 1 Tag | ○ |
| Erste eingebaute App: WordPress (Plugin erkennen, Anwendungspasswort anlegen) | 1 Tag | ○ |
| Je weitere App | ½–1 Tag | ○ |
