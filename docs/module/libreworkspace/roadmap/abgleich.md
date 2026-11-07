# Abgleich mit dem Portal von Libre Workspace

**Stand:** 20. Oktober 2026, geprüft an Libre Workspace auf `ms-lw-test` (alle Seiten unter
`/usr/lib/libre-workspace/portal/*/urls.py`, alle Formulare, die REST-API, die Befehle unter
`/usr/bin/libre-workspace-*`).

**Ziel:** Alles, was man im Portal von Libre Workspace einstellt, geht auch unter **Server** in
der WebSuite — dann braucht niemand mehr das Portal. Die Erweiterung
(`server/websuite/api/`) ruft dafür die Bibliotheken von Libre Workspace auf; geändert wird an
Libre Workspace nichts.

Zeichen: ✅ im Modul Server · 🚧 teilweise · ○ fehlt (mit Version, in der es geplant ist).

## Was das Modul Server heute kann

| Bereich | Was | Seit |
|---|---|---|
| Apps | installierte Apps mit Zustand, installieren, entfernen, aktualisieren, neu bauen, App Center (Katalog), eigene App aus Compose | 0.1 |
| Aufgaben | Warteschlange von Libre Workspace, Protokoll je Aufgabe, abbrechen | 0.1 |
| Dashboard | Kacheln (Liste an Desktop-Kacheln) und Footer | 0.1 |
| Benutzer und Gruppen | anlegen, ändern, Passwort, Gruppen, löschen | 0.4 |
| Sicherungen | Stand, „Jetzt sichern“, durchsuchen, suchen, herunterladen, zurückholen, Protokoll | 0.4 |
| Zustand | CPU, RAM, Platten, Zustand der Apps | 0.1 |

## Was im Portal geht und im Modul fehlt

### Sicherung (`/unix/backup_settings`, `…/additional_backup_configurations`)

| Einstellung | Felder | Geplant |
|---|---|---|
| Sicherung einrichten und ändern | an/aus, Repository, Verschlüsselung, Passphrase, Uhrzeit, Aufräumen an/aus, behalten täglich/wöchentlich/monatlich, „Repository auf Synology“, eigene Borg-Optionen | ○ [0.4](v0-4/index.md#einstellungen-der-sicherung) |
| Assistent „Sicherung per SSH“ | Port, Benutzer, Host, Pfad, Passphrase, Optionen; zeigt den öffentlichen Schlüssel des Servers | ○ 0.4 |
| Schlüssel der Sicherung | `BORG_KEY` ansehen und herunterladen (für den Notfall) | ○ 0.4 |
| Weitere Sicherungen | zweite und dritte Sicherung an andere Ziele, je mit eigenem Dashboard | ○ 0.4 |
| Ganze Pfade zurückholen | `recover_path`, Auswahl des Wiederherstellungsziels | 🚧 0.4 (einzelne Dateien und Ordner ✅) |

### Benutzer, Anmeldung, Zugänge (`/idm/…`)

| Einstellung | Felder | Geplant |
|---|---|---|
| Mehr am Benutzer | aktiv/gesperrt, Benutzerverwaltung (`user_admin`), KI-Stufe (`ai_tier`), persönliches Mailkonto, Willkommens-Mail senden, 2FA zurücksetzen | 🚧 [0.4](v0-4/index.md#mehr-an-benutzern-und-gruppen) (Grundfelder ✅) |
| Als Benutzer anmelden | `impersonate_user` – für Hilfe am Konto | ○ 0.4, nur Administratoren, protokolliert |
| Gruppen | Beschreibung, Standardgruppe | ✅ |
| OIDC-Clients | Liste, anlegen (Name, Typ, Antworttypen, Weiterleitungen, ID, Geheimnis, Algorithmus, Zustimmung), ändern, löschen | ○ 0.4 |
| API-Schlüssel von Libre Workspace | Liste, anlegen (Name, Ablauf, Rechte), Details, löschen | ○ 0.4 |
| Eigenes Konto | Passwort ändern, 2FA (TOTP, WebAuthn/Passkeys) anlegen, umbenennen, löschen, Sprache | ○ [0.9](v0-9/index.md) |

### System (`/unix/system_configuration`, `/unix/…`)

| Einstellung | Felder | Geplant |
|---|---|---|
| Name von Libre Workspace | Name | ○ [0.7](v0-7/index.md) |
| IP-Adresse des Servers | IP | ○ 0.7 |
| Master-Passwort | altes, neues Passwort | ○ 0.7 |
| Updates | System, Libre Workspace, Module jetzt aktualisieren; automatische Updates je Bereich (`set_update_configuration`, `update_module_now`) | ○ 0.7 |
| Neustart, Herunterfahren, Dienste | `reboot_system`, `shutdown_system`, `start_all_services`, `stop_all_services` | ○ 0.7 |
| Automatisch herunterfahren | an/aus, Art, Uhrzeit, Wochentag | ○ 0.7 |
| E-Mail des Servers | SMTP-Server, Port, Benutzer, Absender, Passwort, Verschlüsselung, Vorlage der Willkommens-Mail, Test-Mail | ○ 0.7 |
| Sonstiges | einfaches Dashboard, Benutzerverwaltung in Nextcloud aus, „Passwort vergessen“ aus, 2FA erzwingen, alle Felder beim Anlegen verlangen, weitere Empfänger für Systemmails, Offline-Mails aus, alle Überwachungsmails aus, Warnschwellen CPU/RAM/Platte, KI-Gateway (Adresse, Schlüssel, Test) | ○ 0.7 |
| Zusätzliche Dienste | Skripte beim Starten und Anhalten (`start/stop_additional_services`) – die WebSuite trägt dort schon ihren Abschnitt ein | ○ 0.7, ohne den Abschnitt der WebSuite anzufassen |
| Ignorierte Domains | Liste, hinzufügen, entfernen (Prüfung der Erreichbarkeit) | ○ 0.7 |
| Gesundheitswert | Zahl und Einzelheiten (`health_score_details`) | 🚧 0.7 (Zustand ✅) |
| Daten für den Support | `get_system_data_for_support` | ○ 0.7 |
| Desktop von Libre Workspace | Desktop-Passwort | ○ 0.7 |

### Daten (`/unix/data_management`, `/unix/file_explorer`)

| Einstellung | Felder | Geplant |
|---|---|---|
| Platten und Partitionen | einhängen, aushängen | ○ [0.8](v0-8/index.md) |
| Datenexport | Ziel wählen, starten, abbrechen | ○ 0.8 |
| Datenimport | zweistufig, Ordner wählen | ○ 0.8 |
| Dateiexplorer | Ordner des Servers ansehen | ○ 0.8 (mit den Regeln der Sicherung: nur Administratoren, erneut anmelden, Protokoll) |

### Apps und Erweiterungen von Libre Workspace

| Einstellung | Geplant |
|---|---|
| Modulverwaltung, App Center | ✅ |
| Hardware-Prüfung übergehen („Ich weiß, was ich tue“) | ○ 0.7 |
| Eigene Add-ons hochladen und entfernen (`/unix/addons`), Add-on-Ersteller | ○ [0.10](v0-10/index.md) |
| App-Fenster: `.env`, Dateien, Container, Einstellungsseiten der Apps | ○ [0.2](v0-2/index.md) |

### Webserver (`/caddy_configuration/`)

| Einstellung | Geplant |
|---|---|
| Einträge im Caddyfile anlegen, ändern, löschen; Reverse Proxy (Name, Domain, Port, internes HTTPS, Ziel) | ○ [0.6](v0-6/index.md) |

### Mail (`/mail/…`, Modul `mail`)

| Einstellung | Geplant |
|---|---|
| Postfächer: Übersicht, Hauptadresse, Aliase | ○ [0.9](v0-9/index.md) |
| Abwesenheitsnotiz: an/aus, Betreff, Text | ○ 0.9 |
| Weiterleitungen: an/aus, Kopie behalten, Ziele | ○ 0.9 |
| MTA-Anbindung: API-Adresse, Schlüssel, Instanz, Domain | ○ 0.9 |
| DNS-Einträge für Mail anzeigen | ○ 0.9 |

### Geräte und WordPress

| Einstellung | Geplant |
|---|---|
| m23: Rechner im Netz – Liste, hinzufügen, löschen, Gruppen, Skript ausführen, Neustart, Herunterfahren, SSH-Schlüssel, Pakete suchen, installieren, entfernen | ○ [0.10](v0-10/index.md) |
| WordPress-Instanzen: anlegen, ändern, löschen, ansehen, optimieren | ○ 0.10 – zusammen mit dem Modul [Webseiten](../../webseiten/index.md) |

### Einrichtung (`/welcome/…`)

| Einstellung | Geplant |
|---|---|
| Erstes Einrichten: Start, Passwort, Apps wählen, DNS, „Lite“, Zugang, `/etc/hosts` | ○ [0.3](v0-3/index.md) |

## Was die API von Libre Workspace kann

Libre Workspace hat eine kleine REST-API unter `/api/` (Kopf `API-Key`, Schlüssel aus dem Portal
oder `libre-workspace-add-api-key`), dokumentiert unter `/api/schema/swagger-ui/`:

| Endpunkt | Kann | Recht |
|---|---|---|
| `addons/` | Liste, Einzelheiten, `install`, `uninstall`, `update` | Administrator |
| `users/` | Liste, anlegen, ändern, löschen, `enable`, `disable`, `reset_2fa`, `set_password` | Administrator |
| `groups/` | Liste, anlegen, ändern, löschen | Administrator |
| `status/` | Systemzustand mit Sicherungen (`last_seven_backups`, `currently_backup_running`), Gesundheitswert | jeder mit Schlüssel |

Daneben Befehle auf dem Server: `libre-workspace-add-oidc-client`, `-remove-oidc-client`,
`-add-api-key`, `-register-domain`, `-deregister-domain`, `-remove-webserver-entry`,
`-reset-2fa`, `-send-mail`, `-set-local-admin-password`, `-generate-secret`,
`-portal-export-dashboard`, `-portal-import-dashboard`, `-mta-client`, `-config-tool`.

Was v2 dafür noch braucht, Endpunkt für Endpunkt: [API v2 vollständig](api.md).

**Was das heisst:** Für alles außer Benutzern, Gruppen, Add-ons und dem Zustand gibt es keine
API – Sicherung, System, Mail, Daten, Webserver, OIDC-Clients stehen nur in den Seiten des
Portals und in den Bibliotheken (`unix.unix_scripts.unix`, `idm.ldap`, `mail`, …). Deshalb
bleibt die Erweiterung der Weg: eigene Endpunkte unter `/api/v2/`, die dieselben Funktionen
aufrufen wie das Portal (so wie bei Benutzern, Gruppen und Sicherungen). Die REST-API von Libre
Workspace nutzt sie nicht – ihre Schlüssel wären jeder ein voller Administrator.

## Reihenfolge

Nach Nutzen für den Betrieb: erst, was man im Alltag braucht und heute nur im Portal geht.

1. **0.4 fertig machen:** Einstellungen der Sicherung, mehr an Benutzern, OIDC-Clients, API-Schlüssel.
2. **0.7 System:** Updates, Neustart, E-Mail des Servers, Sonstiges, Name, IP, Master-Passwort.
3. **0.6 Webserver** (geplant), dann **0.8 Daten**, **0.9 Mail und eigenes Konto**, **0.10 Geräte,
   WordPress, Add-ons**.
