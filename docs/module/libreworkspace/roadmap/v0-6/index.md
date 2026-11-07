# Libre Workspace 0.6 — Webserver und Erreichbarkeit

**Status:** ○ geplant. Gewünscht am 20.10.2026. Braucht Core 1.3 und für „nur über VPN“
[VPN 0.1](../../../vpn/roadmap/v0-1/index.md).

**Die Einstellungen des Webservers von Libre Workspace stehen auch im Modul Server.** Dazu
bekommt jede Adresse eine **Erreichbarkeit**: öffentlich oder nur über VPN, und dazu wahlweise
über Tor. Caddy bleibt. Es wird nicht gegen Traefik getauscht, weil Libre Workspace seine
Blöcke selbst in `/etc/caddy/Caddyfile` schreibt und Caddy alles kann, was dafür nötig ist.

## Webserver

Was das Portal von Libre Workspace unter der Konfiguration von Caddy zeigt, kommt in die Seite
„Webserver“ des Moduls. Die Erweiterung arbeitet mit denselben Funktionen von Libre Workspace
(`caddy_configuration`), so wie heute schon beim Eintrag „Libre Workspace Portal Entry“:

- **Liste** aller Einträge: Adresse, Ziel (App oder Port), Zertifikat, Erreichbarkeit als Punkt
  mit Tooltip.
- **Anlegen, ändern, löschen** wie im Portal. Vor dem Neuladen läuft `caddy validate`. Schlägt
  das fehl, bleibt die alte Konfiguration, und es gibt einen Toast mit dem Fehler.

## Erreichbarkeit

Je Adresse, und auf Wunsch je Pfad:

| Wahl | Was passiert |
|---|---|
| **Öffentlich** | wie heute |
| **Nur über VPN** | Caddy lässt nur Adressen aus dem VPN durch, alle anderen bekommen 403. Geräte im VPN finden die Adresse per Split-DNS unter der VPN-Adresse des Servers. Den Bereich und den DNS liefert das Modul [VPN](../../../vpn/index.md). |
| **+ Tor** (Schalter) | Ein Tor-Container mit Onion-Dienst leitet auf Caddy weiter. Die Adresse hat dann zusätzlich eine `.onion`-Adresse, angezeigt mit Knopf zum Kopieren. |

**Ausnahmen je Pfad:** eine öffentliche Seite, deren Verwaltung nur über VPN erreichbar ist. Für
WordPress gibt es dafür eine Vorlage: `/wp-admin*`, `/wp-login.php` und `/xmlrpc.php` nur über VPN,
`/wp-admin/admin-ajax.php` bleibt offen.

**Wie es geschrieben wird:** Der Block von Libre Workspace bleibt, wie er ist, bis auf eine Zeile
`import erreichbarkeit/<adresse>.caddy`. Die Regeln stehen in dieser eigenen Datei, sodass
Updates von Libre Workspace sie nicht überschreiben. Ob ein Update den Block ganz neu schreibt,
wird vorher auf dem Server geprüft. Wenn ja, setzt die Erweiterung die Zeile danach wieder.

## Tor

- Ein Tor-Container für alle Adressen, installiert wie eine eigene App von Libre Workspace.
- Je Adresse mit Tor ein Onion-Dienst (`HiddenServiceDir`), der auf Caddy zeigt.
  Caddy bekommt dafür einen Block `http://<onion>.onion`.
- **Der Schlüssel ist die Adresse.** Die Schlüssel der Onion-Dienste kommen in die Sicherung.
- **Apps müssen die Onion-Adresse kennen.** Sonst leiten sie auf ihre Domain um. Für WordPress
  (`siteurl`/`home` je Host) und Nextcloud (`trusted_domains`, `overwrite.cli.url`) setzt die
  Erweiterung das mit. Für andere Apps gibt es einen Hinweis.

## Punkte

| Punkt | Status |
|---|---|
| Seite „Webserver“: Einträge lesen, anlegen, ändern, löschen über `caddy_configuration`; `caddy validate` vor dem Neuladen | ○ |
| Erreichbarkeit je Adresse und je Pfad; eigene Dateien mit `import`; Vorlage WordPress | ○ |
| „Nur über VPN“ mit Bereich und Split-DNS aus dem Modul [VPN](../../../vpn/roadmap/v0-1/index.md) | ○ |
| Tor: Container, Onion-Dienst je Adresse, Block in Caddy, Schlüssel in der Sicherung, Onion-Adresse bei WordPress und Nextcloud eintragen | ○ |
| Prüfen: Wird der Block bei Updates von Libre Workspace neu geschrieben? | ○ |

**Fertig, wenn** eine WordPress-Seite öffentlich lädt, `/wp-admin` nur mit VPN, und dieselbe
Seite über ihre `.onion`-Adresse im Tor-Browser erreichbar ist — alles eingestellt im Modul Server.

## Offen

- **Tor nur für öffentliche Adressen?** Eine Adresse „nur VPN + Tor“ wäre über Tor für alle
  offen. Vorschlag: Bei „nur VPN“ ist Tor gesperrt, oder es gibt eine Rückfrage.
- **Eigene Domain per Tor ohne öffentliche Adresse** (Server ganz ohne offenen Port 443) — erst
  später.
