# API v2: alles von Libre Workspace über eine Schnittstelle

**Stand:** Plan vom 20. Oktober 2026, geprüft an Libre Workspace auf `ms-lw-test` und am Code
der Erweiterung (`modules/libreworkspace/server/websuite/api/`). Gehört zum
[Abgleich mit dem Portal](abgleich.md).

**Ziel:** Jede Funktion von Libre Workspace ist über die API v2 erreichbar – lesen, ändern,
auslösen. Dann kann das Modul Server alles, ohne ins Portal zu schicken, und jedes andere
Programm (Skripte, MCP, ein zweiter Server) ebenso.

## Zwei APIs

| | API v1 (Libre Workspace) | API v2 (unsere Erweiterung) |
|---|---|---|
| Wo | `/api/` im Portal | `/api/v2/` – Dienst `libreworkspace-modulstack-ext` auf `127.0.0.1:11124`; früher im Fork `websuite-io/WebSuite` (WebSuite 0.7), seit 1.3 im Modul |
| Anmeldung | Kopf `API-Key`; Schlüssel mit Rechten `administrator` oder `read_only` (Portal oder `libre-workspace-add-api-key`) | `Authorization: Bearer` mit dem Schlüssel der WebSuite (nur sein SHA-256 liegt auf dem Server); im Fork-Betrieb auch die Sitzung des Portals |
| Antworten | JSON beim Lesen, **Text** bei Aktionen („User x has been successfully …“), Fehler als Text mit 400/500 | JSON; Fehler immer `{"error": {"code", "detail", "fields"}}`, die Oberfläche übersetzt den `code` |
| Lange Aktionen | laufen im Hintergrund, ohne Rückmeldung | Aufgabe in der Warteschlange von Libre Workspace, mit Kennung, Protokoll und Abbrechen |
| Umfang | Add-ons, Benutzer, Gruppen, Zustand | siehe unten – deutlich mehr, aber noch nicht alles |

### Was die API v1 kann

| Endpunkt | Methoden | Kann |
|---|---|---|
| `addons/` | GET, GET `<id>`, POST `<id>/install`, `<id>/uninstall`, `<id>/update` | Apps des App Centers auflisten, installieren, entfernen, aktualisieren |
| `users/` | GET, GET `<id>`, POST, PUT `<id>`, DELETE `<id>`, POST `<id>/enable`, `<id>/disable`, `<id>/reset_2fa`, `<id>/set_password` | Benutzer verwalten |
| `groups/` | GET, GET `<id>`, POST, PUT `<id>`, DELETE `<id>` | Gruppen verwalten |
| `status/` | GET | Systemzustand: CPU, RAM, Platten, Updates, letzte sieben Sicherungen, läuft eine Sicherung, Gesundheitswert |

Mehr nicht: Sicherung einstellen, System, Mail, Daten, Webserver, OIDC-Clients, Aufgaben, Kacheln
gibt es in v1 nicht. Und jeder Schlüssel mit `administrator` ist ein voller Administrator –
deshalb nutzt die WebSuite v1 nicht.

### Was die API v2 heute kann

| Bereich | Endpunkte | Kann |
|---|---|---|
| Zustand | `status/` | CPU (zwischen zwei Messungen), RAM, Platten, Hauptplatte |
| Apps | `apps/` (GET, POST eigene App), `apps/health/`, `apps/<id>/` (GET, DELETE), `apps/<id>/action/`, `apps/<id>/auto-updates/`, `apps/<id>/icon/` | installierte Apps und Katalog, Zustand, installieren, entfernen, aktualisieren, neu bauen, automatische Updates je App, Symbol |
| App-Fenster | `apps/<id>/env/`, `apps/<id>/files/`, `apps/<id>/overlay/`, `apps/<id>/docker/` | `.env` lesen und schreiben (Geheimnisse verdeckt), Dateien und Überlagerungen, Container |
| Einstellungsseiten der Apps | `apps/<id>/portal/session/`, `…/action/`, `…/config/`, `…/<token>/<datei>` | die Seiten der Module von Libre Workspace im abgeschotteten Rahmen |
| Aufgaben | `tasks/`, `tasks/<datei>/`, `tasks/<datei>/cancel/` | Warteschlange, Protokoll, abbrechen |
| Dashboard | `dashboard/cards/` (GET, POST), `dashboard/cards/<id>/` (PATCH, DELETE), `dashboard/cards/order/` | Kacheln samt Gruppen und Reihenfolge |
| Footer | `footer/` (GET, PUT) | Support-Eintrag und Links |
| Benutzer und Gruppen | `users/`, `users/<cn>/`, `users/<cn>/password/`, `users/<cn>/groups/`, `groups/`, `groups/<cn>/`, `groups/<cn>/members/` | anlegen, ändern, Passwort, Gruppen, Mitglieder, löschen – mit den Schutzregeln für System- und Admin-Konten |
| Sicherungen | `backups/`, `backups/run/`, `backups/archives/`, `backups/browse/`, `backups/search/`, `backups/file/`, `backups/restore/`, `backups/restore/<job>/`, `backups/close/` | Stand, jetzt sichern, durchsuchen, suchen, herunterladen, zurückholen |
| Einrichtung | `setup/state/`, `verify-code/`, `check/`, `dns-check/`, `start/`, `progress/`, `reset/` | Ersteinrichtung (im Dienst der WebSuite gesperrt, nur im Fork-Betrieb) |
| Anmeldung, Marke | `auth/…`, `branding/` | nur im Fork-Betrieb; im Dienst der WebSuite gesperrt |

## Was v2 noch braucht

Jede Zeile: neue Endpunkte, die Funktion von Libre Workspace dahinter, die Version des Moduls,
in der die Oberfläche dazu kommt. Alles nur für Administratoren, außer wo „jeder für sich“ steht.

### Sicherung – [0.4](v0-4/index.md#einstellungen-der-sicherung)

| Neu | Methoden | Dahinter |
|---|---|---|
| `backups/settings/` | GET, PUT | `unix.get_value`/`set_value` für `BORG_*`, `set_backup_enabled`; Passphrase nur schreiben |
| `backups/ssh-setup/` | GET (öffentlicher Schlüssel), POST | `get_public_key`, `setup_automatic_ssh_backup` – danach `/tmp/setup_backup.sh` löschen |
| `backups/key/` | GET | `BORG_KEY` – nur nach erneuter Anmeldung in der WebSuite |
| `backups/additional/`, `backups/additional/<id>/` | GET, POST, DELETE, dazu alles oben mit `?id=` | `additional_backup_configurations` |
| `backups/search/` über mehrere Archive, `backups/size/` | GET | `borg info --json` |

### Benutzer und Zugänge – [0.4](v0-4/index.md#mehr-an-benutzern-und-gruppen)

| Neu | Methoden | Dahinter |
|---|---|---|
| Felder an `users/<cn>/`: `enabled`, `user_admin`, `ai_tier`, `personal_mail` | PATCH | `idm.ldap` wie `edit_user` |
| `users/<cn>/welcome-mail/`, `users/<cn>/reset-2fa/` | POST | `send_welcome_mail`, `reset_2fa` |
| `users/<cn>/impersonate/` | POST → kurzlebiger Link ins Portal | `impersonate_user` – nur mit erneuter Anmeldung, im Protokoll |
| `oidc-clients/`, `oidc-clients/<id>/` | GET, POST, PATCH, DELETE | `oidc_provider.Client` wie `create/edit/delete_oidc_client` |
| `api-keys/`, `api-keys/<id>/` | GET, POST, PATCH, DELETE | `idm.ApiKey` – der Schlüssel erscheint einmal beim Anlegen |

### System – [0.7](v0-7/index.md)

| Neu | Methoden | Dahinter |
|---|---|---|
| `system/` | GET | Name, IP, Fassung von Libre Workspace, verfügbare Updates |
| `system/name/`, `system/ip/` | PUT | `change_libre_workspace_name`, `change_ip_address` (als Aufgabe) |
| `system/master-password/` | POST | `change_master_password` |
| `system/update/` | POST `{"scope": "system" \| "libre-workspace" \| "<modul>"}` | `update_system`, `update_libre_workspace`, `update_module_now` – Aufgabe |
| `system/update-config/` | GET, PUT | `set_update_configuration` |
| `system/power/` | POST `{"action": "reboot" \| "shutdown" \| "start-services" \| "stop-services"}` | `reboot_system`, `shutdown_system`, `start/stop_all_services` |
| `system/auto-shutdown/` | GET, PUT | `automatic_shutdown` |
| `system/mail/`, `system/mail/test/` | GET, PUT, POST | `email_configuration`, `test_mail`; Passwort nur schreiben |
| `system/settings/` | GET, PUT | `miscellaneous_settings` (alle Schalter und Schwellen) |
| `system/ai-gateway/test/` | POST | `test_ai_gateway` |
| `system/additional-services/` | GET, PUT | `additional_services` – der Abschnitt der WebSuite bleibt unangetastet |
| `system/ignored-domains/` | GET, POST, DELETE | `ignored_domains` |
| `system/health/` | GET | `health_score_details` |
| `system/support-data/` | GET | `get_system_data_for_support` (Datei) |
| `system/desktop/` | PUT | `desktop_settings` |
| `apps/` POST mit `force_hardware` | POST | `OverrideHardwareRequirementsForm` |

### Webserver – [0.6](v0-6/index.md)

| Neu | Methoden | Dahinter |
|---|---|---|
| `webserver/entries/`, `webserver/entries/<id>/` | GET, POST, PATCH, DELETE | `caddy_configuration` – `caddy validate` vor dem Neuladen |
| `webserver/reverse-proxy/` | POST | `caddy_create_reverse_proxy` |

### Daten – [0.8](v0-8/index.md)

| Neu | Methoden | Dahinter |
|---|---|---|
| `data/partitions/`, `data/partitions/<name>/mount/` | GET, POST, DELETE | `data_management`, `mount`, `umount` |
| `data/tiers/`, `data/moves/`, `data/moves/check/`, `data/moves/<job>/` | GET, POST, PATCH, DELETE | eigene Logik (rsync, Bind Mount, Registry) – siehe [Speicherorte und Dienste verschieben](v0-8/speicherorte.md) |
| `data/export/` | GET (Stand), POST, DELETE (abbrechen) | `data_export`, `abort_current_data_export` |
| `data/import/` | POST (zweistufig) | `data_import_1/2` |
| `files/browse/`, `files/file/` | GET | `file_explorer` – mit den Regeln der Sicherungen (Pfade, keine Verweise nach außen) |

### Mail und eigenes Konto – [0.9](v0-9/index.md)

| Neu | Methoden | Dahinter |
|---|---|---|
| `mail/mailboxes/`, `mail/mailboxes/<cn>/` | GET, PATCH (Hauptadresse, Aliase) | `mailbox_list`, `mailbox_detail` |
| `mail/mailboxes/<cn>/vacation/`, `…/forwards/` | GET, PUT, POST, DELETE | Abwesenheit, Weiterleitungen – **jeder für sich** über `me/…` |
| `mail/mta/`, `mail/dns/` | GET, PUT / GET | `mta_settings`, `dns_setup` |
| `me/password/`, `me/totp/`, `me/language/` | POST, GET/POST/DELETE, PUT | eigenes Konto – **jeder für sich**: die WebSuite reicht den angemeldeten Benutzer mit |
| Passkeys (`webauthn`) | – | **geht nicht über die WebSuite**: ein Passkey hängt an der Domain des Portals; die Seite zeigt einen Link dorthin |

### Geräte, WordPress, Add-ons – [0.10](v0-10/index.md)

| Neu | Methoden | Dahinter |
|---|---|---|
| `devices/clients/…`, `devices/groups/…`, `devices/clients/<name>/{script,reboot,shutdown,ssh-keys,packages}/` | GET, POST, DELETE | m23 (`m23software`) |
| `wordpress/sites/`, `wordpress/sites/<id>/`, `…/optimize/` | GET, POST, PATCH, DELETE, POST | `wordpress_manager` |
| `addons/custom/` | GET, POST (Datei), DELETE | `addons`, `add_addon`, `remove_addon` |

## Regeln für alle neuen Endpunkte

- **Nur Administratoren**; „jeder für sich“ nur mit dem Benutzer, den die WebSuite mitschickt
  (Kopf `X-Modulstack-User`, nur vom Dienst der WebSuite angenommen).
- **Geheimnisse nur schreiben:** Passwörter, Passphrasen, Schlüssel kommen nie zurück, nur
  „gesetzt“.
- **Lange Aktionen als Aufgabe** (Kennung zurück, Fortschritt unter `tasks/`).
- **Fehler mit `code`**, Feldfehler in `fields`.
- **Dieselben Funktionen wie das Portal** aufrufen, nichts nachbauen, Libre Workspace nicht
  ändern; was im Portal unsicher ist (etwa `chpasswd` mit der Shell), hier sicher, und als
  Vorschlag an Libre Workspace.
- **Tests** in der Entwicklungs-VM, je Endpunkt Administrator und Nicht-Administrator.
- **Schema:** OpenAPI unter `/api/v2/schema/` (drf-spectacular ist schon da) – damit ein anderes
  Programm v2 nutzen kann.

## Aufwand

| Bereich | Endpunkte | Aufwand |
|---|---|---|
| Sicherung | 5 | 1 Tag |
| Benutzer und Zugänge | 6 | 1–1½ Tage |
| System | 15 | 2–3 Tage |
| Webserver | 2 | ½ Tag (ohne Erreichbarkeit und Tor) |
| Daten | 5 | 1½ Tage |
| Mail und eigenes Konto | 7 | 1½–2 Tage |
| Geräte, WordPress, Add-ons | 6 | 2 Tage |

Dazu je Bereich die Seite im Modul Server. Zusammen etwa 2–3 Wochen; Reihenfolge wie im
[Abgleich](abgleich.md#reihenfolge).

## Offen

- **v2 an Libre Workspace geben?** Eine vollständige v2 wäre auch für Libre Workspace selbst
  nützlich (deren v1 kann wenig). Vorschlag: wenn sie steht, als eigene App für Libre Workspace
  anbieten oder Upstream vorschlagen – vorher Lizenzfrage klären (AGPL bei uns, GPL bei Libre
  Workspace; siehe [Repositories](../../../roadmap/v1-3/repositories.md#open-source-und-marke)).
