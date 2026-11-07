# Libre Workspace 0.5 — Mehrere Server

**Status:** ○ geplant (19.10.2026). Braucht Core 1.3 ([Verbindungen](../../../../backend/verbindungen.md)).

**Heute** kennt das Modul genau einen Libre Workspace: `DATA_DIR/libreworkspace.json` bzw. die
Umgebung (`MODULSTACK_LW_EXT_URL`, `_KEY`, `_PORTAL_URL`), gelesen in `backend/connection.py`
und `backend/client.py`.

| Punkt | Status |
|---|---|
| Verbindungsart `libreworkspace` im Core (Name, Adresse der Erweiterung, Portal-Adresse, Schlüssel) mit Prüfung | ○ |
| Umzug: die bisherige Verbindung wird beim Start die erste („Standard“); `libreworkspace.json` und Umgebung gelten nur noch als Rückfall | ○ |
| `client.py` und alle Endpunkte nehmen die Verbindung als Angabe (`?server=<id>`); ohne Angabe gilt „Standard“ | ○ |
| Seitenleiste der App „Server“: eine Gruppe je Server (Apps, Aufgaben, Verwaltung), oben eine Übersicht aller Server | ○ |
| Übersicht: je Server erreichbar, Fassung, laufende Aufgaben, Speicher, Updates — als Status-Punkte | ○ |
| Widgets fürs Dashboard je Server; Fenster des Desktops wissen, zu welchem Server sie gehören | ○ |
| Einrichtung und Anmeldung: Die Anmeldung per OIDC bleibt bei **einem** Libre Workspace (dem, der in der Umgebung als Anbieter steht); die anderen werden nur verwaltet | ○ |

**Auf jedem Server** muss die Erweiterung (`libreworkspace-modulstack-ext`) laufen und einen
eigenen Schlüssel haben — die Anleitung bekommt einen Abschnitt „weiteren Server verbinden“.

**Fertig, wenn** zwei Libre-Workspace-Server verbunden sind, die Übersicht beide zeigt und
Aufgaben und Apps je Server bedient werden.
