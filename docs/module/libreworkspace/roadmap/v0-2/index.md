# Libre Workspace 0.2 — App-Fenster

**Status:** ○ geplant. Braucht [Core 1.3](../../../../roadmap/v1-3/index.md#fensterarten):
Fensterarten.

Das App-Fenster aus WebSuite (`app/AppWindow.svelte`) als Fensterart des Moduls; seine
Bereiche als **Erweiterungen** in `modules/libreworkspace/extensions/`:

| Erweiterung | Aus WebSuite |
|---|---|
| `env` | `.env`-Editor (Kommentare und Form bleiben, Geheimnisse verdeckt) |
| `files` | Dateibrowser mit Monaco, Überlagerungen und Abweichungen |
| `docker` | Zustand der Container; neu: [Versionen je Container](#versionen-je-container) |
| `plugin-bridge` | Einstellungsseiten der Apps im abgeschotteten Rahmen (MessageChannel, erlaubte Aktionen) |

## App aus einer Vorlage installieren

Gewünscht am 20.10.2026 für [ERPNext 0.2](../../../erpnext/roadmap/v0-2/index.md). Heute macht
die Erweiterung aus einer hochgeladenen Compose-Datei oder einem Git-Repository ein Modul von
Libre Workspace (`server/websuite/api/custom_app.py`). Dazu kommt:

| Punkt | Status |
|---|---|
| Vorlage eines Moduls installieren: Libre Workspace ist der Installer für die App-Vorlagen des Core (`backend/installer.py`, siehe unten) | ✅ |
| Vorlage aus dem Katalog statt hochgeladener Datei (Compose, Werte, Subdomain wie `erp.$DOMAIN`) | ○ |
| Nacharbeit nach dem Start: Befehle im Container (bei ERPNext `bench new-site`, `install-app`, `setup.provision`), Ergebnis (API-Schlüssel) zurück an die WebSuite | ○ |
| OIDC-Client für die App in Libre Workspace anlegen und ihre Daten an die Nacharbeit geben | ○ |

### Erledigt: Vorlagen der Module installieren

✅ **Erledigt** (24.10.2026, gewünscht am selben Tag: „alles über Libre Workspace“). Module melden
eine **App-Vorlage** beim Core an ([Apps](../../../../roadmap/v1-3/apps.md#erledigt-app-vorlagen-über-libre-workspace)),
zuerst n8n und Activepieces für die [Automationen](../../../automationen/index.md). Dieses Modul
meldet sich als **Installer** (`register_app_installer`, `backend/installer.py`):

1. Die Vorlage wird bei der Erweiterung eine eigene App (`POST /apps/`, wie „Eigene App aus
   Compose“): Modulordner mit Skripten, Caddy-Block für `<subdomain>.<domain>`. Die Geheimnisse
   der Vorlage (`__SECRET_…__`) setzt vorher der Core ein, jede Installation neue.
2. Installiert wird wie jede App über die Warteschlange (`POST /apps/<id>/action/`), mit
   Hardware-Prüfung („Trotzdem installieren“) und Fortschritt im Aufgaben-Center.
3. Danach meldet die App-Quelle die App mit `app_id` = Kennung; das Modul der Vorlage findet sie.

Gibt es die App schon (eine Installation scheiterte), wird nur neu installiert. **Geändert in der
Erweiterung:** Das Setup-Skript einer eigenen App schreibt `DOMAIN` und `IP` in die `.env` neben
der Compose-Datei. `docker compose` setzt daraus `${DOMAIN}` ein — auch beim nächtlichen Update,
dem die Variablen fehlen (`custom_app._env_lines`). Tests: `backend/test_installer.py`,
`server/websuite/api/tests/test_custom_app.py` (dieser nur in der VM).

**Noch nicht gegen die VM geprüft:** Die Vorlagen liefen lokal mit `docker compose` (mit `.env`),
der Weg über die Erweiterung nur gegen eine nachgebaute.

## Versionen je Container

Gewünscht am 24.10.2026: im App-Fenster sehen, welche Version eine App hat und auf welcher
Laufzeit (Node.js, PHP, Python) sie läuft. Etwa ein halber Tag.

| Punkt | Status |
|---|---|
| Version der App: Tag des Images; bei `latest` und Ähnlichem das Label `org.opencontainers.image.version` (aus `docker inspect` des Containers, der die Labels des Images trägt) | ✅ |
| Laufzeit aus der Umgebung des Images (`NODE_VERSION`, `PHP_VERSION`, `PYTHON_VERSION`, auch Java, Go, Ruby, Bun, PostgreSQL, MariaDB, MySQL, Redis, nginx) — ohne etwas im Container auszuführen; nur diese Variablen verlassen den Server, nie Passwörter aus der Umgebung | ✅ |
| Wo sie fehlt: `docker exec <container> node --version` / `php -v`, nur feste Befehle, nur bei laufendem Container | ○ |
| Anzeige im App-Fenster: Abschnitt „Container“ unter der Übersicht (Zustand, Image, Version, Laufzeit), bis der ganze Bereich `docker` kommt | ✅ |

Apps, die Libre Workspace als Paket statt als Container betreibt, haben diese Angaben nicht.

✅ **Erledigt** (24.10.2026): `server/websuite/api/container_versions.py` (rein, ohne Django und
Docker), `views_app_docker.py` hängt `version`, `version_source`, `runtimes` an jeden Dienst (ein
`docker inspect` für alle Container), Oberfläche `ws/components/app/AppContainers.svelte` im
`AppWindow`. Tests: `server/websuite/api/tests/test_container_versions.py` (laufen auch ohne VM).
Gegen echte Container geprüft: Activepieces 0.82.0 auf Node.js 24.14.0, Mailpit v1.20; die
Oberfläche mit nachgestellten Antworten der Erweiterung, hell/dunkel bei 390 und 1280 px. Nebenbei:
die Übersicht zeigt RAM und Platte jetzt binär gerechnet („2 GB“ statt „2,048 GB“). Offen bleibt
der Rückgriff über `docker exec`, wo ein Image seine Laufzeit nicht nennt.

