# WebSuite installieren

WebSuite läuft auf dem Server von Libre Workspace, neben dessen Diensten und hinter dessen Caddy.
Das Gerüst darunter – `install.sh`, `modulstack-update`, Kanäle, Härtung, Sicherung – ist das von
modulstack.app: [Betrieb auf einem Server](../backend/betrieb.md). Hier steht, was WebSuite dazu
tut.

Entschieden am 19.10.2026: die WebSuite läuft auf dem Server von Libre Workspace, mit dessen Caddy
(`/etc/caddy/Caddyfile`).

**Mit einem Befehl aus Forgejo** (seit 20.10.2026):

```bash
curl -fsSL https://forgejo.bit-tag.com/api/v1/repos/websuite-io/websuite/raw/get.sh | sudo bash
```

Nur für einen privaten Spiegel braucht es einen Token, der das Repository lesen darf:
`export WEBSUITE_TOKEN=<token>` vor dem Aufruf und `sudo -E bash` statt `sudo bash`.

**Erst prüfen:** `… | sudo bash -s -- --check` zeigt, was passieren wird (Adresse, neu oder Update,
Ports, Speicher, Platz, Caddy, Sicherung) und ändert nichts. Dieselbe Prüfung läuft vor jeder
Installation und bricht bei einem Problem ab, bevor etwas verändert wird.

**Sprache im Terminal:** Deutsch oder Englisch, nach der Sprache der Shell (`LANG`), sonst Englisch;
fest mit `… | sudo bash -s -- --lang de` (oder `en`). Die Sprache wird als `MODULSTACK_LANG` in
`/etc/modulstack/modulstack.env` gemerkt und gilt dann auch für `modulstack-update` (nachts) und
`uninstall.sh`; `--lang` geht bei jedem Skript.

`get.sh` nimmt das neueste Release (oder `--version v1.3.0-beta.1`), lädt dessen Paket
`websuite-prebuilt.tar.gz` mit Oberfläche und Doku, holt den Code zum selben Tag und ruft
`setup-modulstack --prebuilt` auf — auf dem Server wird nichts gebaut. Derselbe Befehl
aktualisiert.

**Signiert:** Jedes Paket ist vom Hersteller signiert. `get.sh` prüft vor dem Entpacken Prüfsumme
und Signatur und danach, dass der geladene Code genau der ist, für den das Paket gebaut wurde;
passt etwas nicht, installiert es nichts.

**Vorabversionen:** Ein Tag mit `-beta.N` oder `-alpha.N` zeigt im Terminal eine Warnung (Fehler
und Sicherheitslücken möglich, vorher sichern) und installiert erst nach „ja“; ohne Terminal mit
`| sudo bash -s -- --yes`. Der Kanal landet als `MODULSTACK_CHANNEL` in den Einstellungen
(`install.sh --channel community|business|beta|alpha`, Vorgabe `community`): bei einer Vorabversion
zeigt die App neben dem Logo „Beta“ mit Hinweis im Tooltip, die Anmeldeseite eine Zeile mit der
Warnung, und die Kurzfassung der Lizenz (Einrichtung, Einstellungen → Lizenzen) beginnt mit ihr.
Welche Edition welchen Kanal bekommt: [Editionen](editionen.md), Kanäle im Einzelnen:
[Update-Kanäle](../backend/betrieb.md#update-kanäle).

**Von Hand** aus einem ausgecheckten Stand:

```bash
sudo modules/libreworkspace/server/bin/setup-modulstack --source <git-adresse> [--branch main] [--prebuilt DIR]
sudo modules/libreworkspace/server/bin/remove-modulstack [--purge]
```

`setup-modulstack` liest die Domain aus `/etc/libre-workspace/libre-workspace.env` und die
Adresse des Portals aus dem Caddyfile (Zeile nach `# PORTAL-ENTRY`):

- **Portal mit Domain** → die WebSuite unter `websuite.$DOMAIN` (bei `int.de` mit eigenem
  Zertifikat), eingetragen im DNS von Libre Workspace (`libre-workspace-register-domain`).
- **Portal nur unter einer IP** (`https://<ip>:23816`) → die WebSuite auf derselben IP unter
  `:23817`, mit eigenem Zertifikat.
- **Anmeldung mit dem Konto von Libre Workspace:** ein OIDC-Client „WebSuite“
  (`libre-workspace-add-oidc-client`), `MODULSTACK_OIDC_*` in den Einstellungen.
- **Die Erweiterung** (`libreworkspace-modulstack-ext`): aus demselben Stand nach
  `/usr/lib/libre-workspace-modulstack`, als Dienst eingerichtet, Schlüssel hinterlegt.
- `--prebuilt DIR` reicht die fertige Oberfläche an `install.sh` durch.

Ein zweiter Aufruf aktualisiert und behält Client, Schlüssel und Daten.

