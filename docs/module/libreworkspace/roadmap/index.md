# Roadmap: Libre Workspace

**Aktuelle Version:** v0.1.5 (Beta) — steht in
[`modules/libreworkspace/module.json`](../../../../modules/libreworkspace/module.json).

Das Modul zählt seine Versionen selbst. Jede Version nennt die Core-Version, die sie braucht;
was der Core dafür bauen muss, steht in [Core 1.3](../../../roadmap/v1-3/index.md). Der
übergreifende Plan: [WebSuite zusammenführen](../../../roadmap/v1-3/websuite.md).

Was im Portal von Libre Workspace geht und im Modul noch fehlt, mit Version: [Abgleich mit dem Portal](abgleich.md).
Welche Endpunkte die API v2 dafür noch braucht: [API v2 vollständig](api.md).

| Version | Ziel | Braucht Core | Status |
|---|---|---|---|
| [1.0](v1-0/index.md) | Server ohne Portal verwalten: 0.3, 0.4, 0.7, 0.9, schreibende Wege abgenommen, Englisch — [Weg zu 1.0](../../weg-zu-1-0.md) | 1.1 + 1.3.8 | ○ geplant |
| [0.10](v0-10/index.md) | Geräte (m23), WordPress-Instanzen, eigene Add-ons | 1.3 | ○ geplant |
| [0.9](v0-9/index.md) | Mail (Postfächer, Abwesenheit, Weiterleitungen, MTA, DNS) und eigenes Konto (Passwort, zweiter Faktor) | 1.3 | ○ geplant |
| [0.8](v0-8/index.md) | Daten: Platten, Speicherorte und Dienste verschieben, Datenexport und -import, Dateiexplorer | 1.3 | ○ geplant |
| [0.7](v0-7/index.md) | System: Updates, Neustart, E-Mail des Servers, Warnschwellen, KI-Gateway, Name, IP, Master-Passwort | 1.3 | ○ geplant |
| [0.6](v0-6/index.md) | Webserver: Einstellungen von Libre Workspace in der WebSuite; Erreichbarkeit je Adresse und Pfad — öffentlich, nur VPN, dazu Tor | 1.3 + VPN 0.1 | ○ geplant |
| [0.5](v0-5/index.md) | Mehrere Libre-Workspace-Server verbinden, Übersicht aller Server | 1.3 (Verbindungen) | ○ geplant |
| [0.4](v0-4/index.md) | Benutzer, Gruppen, Backups; Einstellungen der Sicherung, OIDC-Clients, API-Schlüssel | 1.3 (Rollen und Gruppen) | 🚧 Benutzer, Gruppen und Sicherungen gebaut |
| [0.3](v0-3/index.md) | Einrichtungs-Assistent und Paket — der Umstieg | 1.3 (öffentliche Seiten, Betrieb, zwei Sprachen) | ○ geplant |
| [0.2](v0-2/index.md) | App-Fenster mit den Erweiterungen env, files, docker, plugin-bridge; App aus einer Vorlage installieren (zuerst ERPNext) | 1.3 (Fensterarten) | ○ geplant |
| [0.1.6](v0-1-6/index.md) | WebSuite als Add-on zum Hochladen in Libre Workspace; Libre Workspace aus dem eigenen Fork | 1.3 | 🚧 Add-on ✅, Fork offen |
| [0.1.5](v0-1-5/index.md) | Cockpit für Terminal und Eingreifen; Verläufe (PCP), SMART, RAID, LVM, Updates, Dienste und Timer in der Gesundheit; Protokoll der Anmeldungen, Befehle und Sitzungen | 1.3 | 🚧 Stufen 1–3 gebaut, Stufe 4 offen |
| [0.1.4](v0-1-4/index.md) | MCP für Apps: eingebaut, daneben (Compose aus dem Katalog), extern; Zugang automatisch auslesen | 1.3.6 | ○ geplant |
| [0.1.3](v0-1-3/index.md) | Gesundheit: alle Apps mit ihren Diensten, Server-Werte, Prüfung mit Logs, Bericht und Prompt für eine KI, Ausfälle mit Dauer und Verfügbarkeit, Uptime Kuma | 1.3 | ✅ fertig |
| 0.1.2 | Mit oder ohne Libre Workspace in der Einrichtung; Verbindung in der Oberfläche statt nur in der Umgebung | 1.3 (Schritte der Module) | ✅ fertig |
| 0.1.1 | Verwaltung passt zur schmaleren Kopfzeile (48 px) | 1.0.2 | ✅ fertig |
| [0.1](v0-1/index.md) | Brücke: Erweiterung als Dienst, Apps, Aktionen, Aufgaben, Zustand, Kacheln | 1.3 (OIDC, Fremdcode im Modul) | 🚧 Lesen und Verwaltung ✅, schreibend noch ungeprüft |

✅ fertig · 🚧 in Arbeit · ○ geplant

## Englisch

Gewünscht am 18. Oktober 2026: Der Core ist seit 1.3 auf Deutsch und Englisch
([zwei Sprachen](../../../roadmap/v1-3/lizenz-und-sprachen.md#zwei-sprachen)), dieses Modul noch nicht. Kommt mit der nächsten Version des
Moduls. Die Verwaltung kommt mit `messages` in `register()`. Die Fehlercodes der Erweiterung (`server/websuite/api/errors.py`) übersetzt die Oberfläche aus ihrem Katalog. Mit 0.3 hängt der Einrichtungs-Assistent seine Schritte an die Einrichtung des Core (`/einrichtung`), statt eine eigene zu bauen. Wie es geht: [Sprachen](../../../frontend/sprachen.md).
