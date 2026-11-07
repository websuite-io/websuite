# WebSuite als Add-on für Libre Workspace

Die WebSuite lässt sich als **Add-on** in Libre Workspace hochladen: eine Datei, ein Klick, die
Einrichtung läuft von selbst. Das ist derselbe Weg wie `get.sh`, nur ohne Terminal und ohne Zugang zu
Forgejo – alles steckt im Paket.

## Benutzen

1. Bauen: `npm run lw-addon` → `dist/websuite-libre-workspace-addon_<version>.zip` (etwa 30 MB; daneben das
   Paket selbst, `libre-workspace-module-websuite_<version>_all.deb`).
2. In Libre Workspace als Administrator: **Add-on-Center → Lokale Add-ons → Add-on hochladen**, die ZIP wählen.
   Libre Workspace packt sie aus und installiert das Paket darin.
3. Libre Workspace meldet „Die Einrichtung läuft im Hintergrund“. Nach einigen Minuten ist die WebSuite da:
   - mit Domain unter `https://websuite.<domain>` (Kachel im Dashboard),
   - ohne Domain (Lite) unter `https://<ip>:23817`.

   Angemeldet wird mit dem Konto von Libre Workspace.

**Aktualisieren:** ein neueres Paket genauso hochladen. Die Einrichtung läuft noch einmal und behält alle
Daten (der Code wird nur vorgespult).

**Wieder installieren** nach dem Deinstallieren: **Module verwalten → WebSuite → Installieren**. Dieselbe ZIP
noch einmal hochzuladen reicht nicht – apt sieht dieselbe Version schon installiert und tut nichts.

**Deinstallieren:** **Module verwalten → WebSuite → Deinstallieren**. Dienste, Caddy-Block, Erweiterung
und der OIDC-Client sind danach weg; die **Daten bleiben** (PostgreSQL, `/var/lib/modulstack`). Ganz
löschen: `sudo remove-modulstack --purge` vor dem Deinstallieren. Danach unter **Add-ons** das Paket
entfernen.

## Was im Paket steckt

`/usr/lib/libre-workspace/modules/websuite/`, Format der Add-ons von Libre Workspace:

| Datei | Wozu |
|---|---|
| `websuite.conf` | Name, Beschreibung, Subdomain `websuite`, Bedarf (1 GB RAM, 6 GB Platte), im neuen Tab öffnen |
| `setup_websuite.sh` | packt Oberfläche und Code aus und ruft `setup-modulstack` – dieselbe Einrichtung wie `get.sh` |
| `rebuild_websuite.sh` | dieselbe Einrichtung noch einmal (Module verwalten → Neu einrichten) |
| `update_websuite.sh` | tut nachts nichts – aktualisiert wird mit einem neuen Paket |
| `remove_websuite.sh` | `remove-modulstack`, OIDC-Client entfernen, `/root/websuite` weg |
| `payload/websuite.bundle` | der Code als Git-Bundle des Zweigs `main`, mit Verlauf |
| `payload/websuite-prebuilt.tar.gz` | Oberfläche, Doku und Rust-Teil (amd64, arm64), fertig gebaut |

**Warum die Einrichtung nicht im `postinst` läuft:** Libre Workspace installiert ein hochgeladenes Paket
mit `apt install` in seiner Warteschlange. Die Einrichtung ruft selbst `apt-get` auf (PostgreSQL, Python),
und apt hält während des `postinst` seine Sperre. Der `postinst` stellt die Einrichtung darum nur in die
Warteschlange (`unix.setup_module('websuite')`); sie läuft als nächste Aufgabe, wenn apt fertig ist, und
ihr Protokoll steht in Libre Workspace bei den Aufgaben.

Gebaut wird ohne `dpkg-deb` (`modules/libreworkspace/addon/build_addon.py`); das Bundle enthält den
**committeten** Stand, nicht committete Änderungen brechen den Bau ab (`--allow-dirty` für Versuche).

## Testen

**Ohne Maschine** (Aufbau, Felder, Rechte, Skripte, `dpkg-deb` im Debian-Container):

```
.venv/bin/pytest modules/libreworkspace/addon
```

**Ende zu Ende in OrbStack** mit einem echten Libre Workspace aus dem apt-Paket:

```
npm run lw-addon -- --allow-dirty
bash modules/libreworkspace/addon/test/e2e-orbstack.sh
```

Der Test klont eine frische Maschine, durchläuft den Assistenten von Libre Workspace über die
Weboberfläche (Lite, Zugang über Port), lädt das Paket hoch wie ein Administrator, wartet auf die
Einrichtung und prüft: Dienste, `https://<ip>:23817/api/health`, Oberfläche, OIDC-Client, Schlüssel der
Erweiterung, Rust-Teil, Eintrag unter Add-ons, keine Geheimnisse im Protokoll. Dann deinstalliert er über
Module verwalten und prüft, dass Dienste, Erweiterung und Caddy-Block weg sind, Libre Workspace weiterläuft
und die Daten bleiben. Zertifikate werden gegen die Zertifizierungsstelle von Caddy auf der Maschine
**geprüft**, nicht abgeschaltet.

| Variable | Vorgabe | Wozu |
|---|---|---|
| `VM` | `lw-addon-test` | Name der Testmaschine (wird ersetzt) |
| `VORLAGE` | `libreworkspace-test-frisch` | Libre Workspace installiert, Assistent noch nicht durchlaufen |
| `LW_PASSWORD` | ein Testpasswort | Passwort des Administrators im Assistenten |
| `BEHALTEN` | – | `1`: Maschine nach dem Test laufen lassen |

**Die Vorlage** entsteht einmal (amd64, Debian 13):

```
orb create -a amd64 --memory 4G --disk 20G debian:trixie libreworkspace-test
# in der Maschine die apt-Quelle von Libre Workspace eintragen (Doku von Libre Workspace), dann
sudo apt install libre-workspace-portal python3-requests
orb stop libreworkspace-test && orb clone libreworkspace-test libreworkspace-test-frisch
```

**Stand 6.11.2026:** alle 18 Prüfungen grün mit Libre Workspace 26.4.1 (amd64, Lite ohne Domain), auch das
Hochladen einer neueren Fassung über eine abgebrochene Einrichtung. Was der Test bei Libre Workspace selbst
gefunden und abgefangen hat, steht in [Libre Workspace 0.1.6](roadmap/v0-1-6/index.md#funde-aus-dem-ende-zu-ende-test-6112026).

Plan und Stand: [Libre Workspace 0.1.6](roadmap/v0-1-6/index.md).
