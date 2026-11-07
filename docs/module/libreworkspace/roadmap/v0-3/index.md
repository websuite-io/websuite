# Libre Workspace 0.3 — Einrichtung und Paket

**Status:** ○ geplant. Braucht [Core 1.3](../../../../roadmap/v1-3/index.md): öffentliche
Seiten (✅), Betrieb neben Libre Workspace, zwei Sprachen.

## Ablauf

Gewünscht am 18. Oktober 2026: **ein** Befehl auf dem Server installiert beide Teile, danach
gibt es **eine** Einrichtung — die von WebSuite. Sie richtet auch Libre Workspace ein.

1. **Ein Befehl:** ein Skript nach dem Muster von `install-libreworkspace.sh` aus dem Fork trägt
   zwei apt-Quellen ein (Upstream und unsere) und installiert `libre-workspace-modulstack`.
   Dessen `Depends: libre-workspace-portal` holt Libre Workspace mit.
2. **Das Paket** startet modulstack.app und die Erweiterung und legt den Caddy-Block an.
3. **Im Browser:** `/einrichtung` → Sprache → Lizenz → mit oder ohne Libre Workspace → bei
   *mit* die Schritte des Assistenten → fertig.

**Vorrang ohne Eingriff:** Das Portal von Libre Workspace mit seinem eigenen Assistenten bleibt
auf seiner Adresse (`portal.$DOMAIN` bzw. `:23816`). Vorrang hat unsere Einrichtung allein
dadurch, dass der Server die Adresse von modulstack.app und den Setup-Code auf seinem Bildschirm
zeigt (`/etc/issue.d`, wie in `setup.py`). Der Weg von Libre Workspace bleibt über
„Klassischen Installer verwenden“ erreichbar.

## Punkte

| Punkt | Status |
|---|---|
| [Ein Installationsbefehl](#ein-installationsbefehl) | ○ |
| [Paket `libre-workspace-modulstack`](#paket-libre-workspace-modulstack) | 🚧 Skripte `setup-modulstack`/`remove-modulstack` ✅ (19.10.2026), das apt-Paket noch nicht |
| [Installationsskripte ins Modul](#installationsskripte-ins-modul) | ○ |
| [Einrichtungs-Assistent in `/einrichtung`](#einrichtungs-assistent-in-einrichtung) | ○ |
| [Klassischer Installer als Umschalter](#klassischer-installer-als-umschalter) | ○ |
| [Umstieg](#umstieg) | ○ |
| [Zeitlimit für Aufgaben](#zeitlimit-für-aufgaben) | ○ |
| [Installation im Terminal auf Englisch](#installation-im-terminal-auf-englisch) | ✅ |

## Ein Installationsbefehl

Vorbild ist `install-libreworkspace.sh` im Fork (`LibreWorkspace/`), das heute vom ISO beim
ersten Start läuft. Neu:

- trägt neben `repo.libre-workspace.org` unsere apt-Quelle mit eigenem Schlüssel ein;
- installiert nur `libre-workspace-modulstack`; Libre Workspace kommt über `Depends:`;
- ruft wie bisher `prepare_for_first_boot.sh` von Libre Workspace auf;
- ist als `curl … | sh` und für das ISO derselbe Code.

Offen: wo unsere apt-Quelle liegt (Forgejo-Pakete oder eigener Server).

## Paket `libre-workspace-modulstack`

Installiert Erweiterung und modulstack.app auf einem **unveränderten** Libre Workspace, richtet
beide Dienste und den Caddy-Block für `websuite.$DOMAIN` ein (ohne Domain: `:23817`). Der Block
folgt dem `Caddyfile.beta` des Core, nicht mehr dem alten `spa_build`.

## Installationsskripte ins Modul

`setup.py` liegt schon in `server/websuite/api/`, sucht `setup_install.sh` aber noch unter
`portal/websuite/` im Fork. Beide Skripte kommen nach `server/bin/`:

- `setup_install.sh`: führt das unveränderte `install.sh` von Libre Workspace aus, danach
  `enable_websuite.sh`, dann den Neustart. Bleibt fast gleich.
- `enable_websuite.sh`: **entfällt** — das Umstellen des Portals
  (`DJANGO_SETTINGS_MODULE=websuite.settings` in `portal.conf`) und der Caddy-Block auf
  `spa_build`/`:11123`. **Bleibt** — `websuite.$DOMAIN` mit DNS-Eintrag bei `int.de`,
  `:23817` ohne Domain, Prüfen mit `caddy validate` vor dem Neuladen. Zeigt auf modulstack.app.

## Einrichtungs-Assistent in `/einrichtung`

Der Assistent aus WebSuite (Setup-Code, Konto, Apps mit RAM/Platte, DNS, Fortschritt,
Neustart) hängt seine Schritte an die Einrichtung des Core, hinter den Schritt „mit oder ohne“
aus [0.1.2](../index.md) — keine zweite Einrichtung
([Lizenzen und Einrichtung](../../../../roadmap/v1-3/lizenz-und-sprachen.md#lizenzen-und-einrichtung)).
Der Core bietet dafür `register_router(..., public=True)` und `public` in `register()`
([Seiten ohne Anmeldung](../../../../backend/registry.md#seiten-ohne-anmeldung)).

Heute sperrt `api.py` `setup/` im Durchreichen (`NEVER`), und der Dienst der Erweiterung bietet
die Einrichtung nicht an (`LEFT_OUT` in `urls_service.py`). Beides muss auf — ohne Anmeldung,
nur solange der Server unkonfiguriert ist, mit Setup-Code und Sperre wie in `views_setup.py`.

## Klassischer Installer als Umschalter

Der Link „Klassischen Installer verwenden“ aus dem Fork-Frontend kommt in den Schritt des
Moduls: er führt zum Assistenten im Portal von Libre Workspace. Wer ihn nimmt, richtet dort ein;
`/einrichtung` erkennt danach den eingerichteten Server und überspringt die Schritte des
Assistenten.

## Umstieg

`websuite.$DOMAIN` zeigt modulstack.app; das Repository `websuite-io/WebSuite` wird stillgelegt
und archiviert, der Ordner `LibreWorkspace/` entfällt.

## Zeitlimit für Aufgaben

Aus WebSuite 0.7: Ein hängendes Skript blockiert heute die Warteschlange. Das Paket bringt
einen eigenen systemd-Timer mit, der laufende Aufgaben nach einer Frist über denselben Weg wie
„Abbrechen“ beendet — ohne `postinst` oder eine andere Datei von Libre Workspace.

## Installation im Terminal auf Englisch

**Gewünscht am 22.10.2026**, braucht Core 1.3 ([Installation im Terminal auf
Englisch](../../../../roadmap/v1-3/index.md#installation-im-terminal-auf-englisch)). `setup-modulstack` und
`remove-modulstack` (`server/bin/`) geben ihre Schritte und Fehler nur deutsch aus. Sie nehmen
`--lang de|en` (von `get.sh` durchgereicht), sollten die Texte des Core nutzen und
eigene für ihre Schritte mit (Domain aus Libre Workspace, OIDC-Client, Erweiterung).

✅ **Erledigt** (22.10.2026): beide nehmen `--lang de|en`, sonst `MODULSTACK_LANG` aus der Umgebung
(`get.sh` setzt es) oder der Einstellungsdatei, sonst die Shell; die Texte stehen mit `m "…" "…"`
im Skript (eine gemeinsame `lang.sh` gibt es nicht, siehe Core 1.3).
