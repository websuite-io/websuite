# WebSuite installieren

WebSuite läuft auf dem Server von Libre Workspace, neben dessen Diensten und hinter dessen Caddy.
Das Gerüst darunter – `install.sh`, `modulstack-update`, Kanäle, Härtung, Sicherung – ist das von
modulstack.app: [Betrieb auf einem Server](../backend/betrieb.md). Hier steht, was WebSuite dazu
tut.

Entschieden am 19.10.2026: die WebSuite läuft auf dem Server von Libre Workspace, mit dessen Caddy
(`/etc/caddy/Caddyfile`).

**Mit einem Befehl aus Forgejo** (seit 20.10.2026), solange das Repository privat ist mit einem
Token, der es lesen darf:

```bash
export WEBSUITE_TOKEN=<token>
curl -fsSL -H "Authorization: token $WEBSUITE_TOKEN" \
  https://forgejo.bit-tag.com/api/v1/repos/websuite-io/websuite/raw/get.sh | sudo -E bash
```

**Erst prüfen:** `… | sudo -E bash -s -- --check` zeigt, was passieren wird (Adresse, neu oder Update,
Ports, Speicher, Platz, Caddy, Sicherung) und ändert nichts; dafür braucht es keinen Token. Dieselbe
Prüfung läuft vor jeder Installation und bricht bei einem Problem ab, bevor etwas verändert wird.

**Sprache im Terminal:** Deutsch oder Englisch, nach der Sprache der Shell (`LANG`), sonst Englisch;
fest mit `… | sudo -E bash -s -- --lang de` (oder `en`). Die Sprache wird als `MODULSTACK_LANG` in
`/etc/modulstack/modulstack.env` gemerkt und gilt dann auch für `modulstack-update` (nachts) und
`uninstall.sh`; `--lang` geht bei jedem Skript.

`get.sh` nimmt das neueste Release (oder `--version v1.3.0-beta.1`), lädt dessen Paket
`websuite-prebuilt.tar.gz` mit Oberfläche und Doku, holt den Code zum selben Tag und ruft
`setup-modulstack --prebuilt` auf — auf dem Server wird nichts gebaut. Derselbe Befehl
aktualisiert. Der Token steht danach in `/opt/modulstack/.git/config`, nur für den Benutzer
`modulstack` lesbar.

**Vorabversionen:** Ein Tag mit `-beta.N` oder `-alpha.N` zeigt im Terminal eine Warnung (Fehler
und Sicherheitslücken möglich, vorher sichern) und installiert erst nach „ja“; ohne Terminal mit
`| sudo -E bash -s -- --yes`. Der Kanal landet als `MODULSTACK_CHANNEL` in den Einstellungen
(`install.sh --channel beta|alpha|release`): die App zeigt dann neben dem Logo „Beta“ mit Hinweis
im Tooltip, die Anmeldeseite eine Zeile mit der Warnung, und die Kurzfassung der Lizenz
(Einrichtung, Einstellungen → Lizenzen) beginnt mit ihr.

**Ein Release anlegen:** `npm run release -- beta --push` (siehe [Update-Kanäle](../backend/betrieb.md#update-kanäle)).
Danach aktualisiert sich der Server im Kanal Beta nachts selbst oder per Knopf in der App.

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

