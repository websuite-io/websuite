# Libre Workspace 0.1.6 — Add-on und eigener Fork

**Status:** 🚧 in Arbeit (6.11.2026) – Add-on fertig und Ende zu Ende geprüft, Fork offen. Braucht Core 1.3.

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| [WebSuite als Add-on](../../addon.md): ein Paket zum Hochladen in Libre Workspace, Einrichtung über die Warteschlange, Deinstallieren über Module verwalten (`npm run lw-addon`) | 1 Tag | ✅ (6.11.2026) |
| Tests: Aufbau des Pakets und `dpkg-deb` (pytest), Ende zu Ende in OrbStack mit echtem Libre Workspace (`test/e2e-orbstack.sh`) | ½ Tag | ✅ alle 18 Prüfungen grün mit Libre Workspace 26.4.1 |
| `remove-modulstack` schaltet die Erweiterung (root) mit ab – vorher lief sie nach dem Entfernen weiter | Stunden | ✅ |
| Ohne Domain (`:23817`) hinter `ufw` erreichbar: `install.sh` gibt den Port frei, `uninstall.sh` nimmt die Regel weg | Stunden | ✅ |
| Kunden-Portal startete auf Python 3.13 (Debian 13) nicht – Test wertet alle Typangaben aus wie 3.13 | Stunden | ✅ |
| [Libre Workspace aus dem eigenen Fork](#libre-workspace-aus-dem-eigenen-fork) | 2–3 Tage | ○ |

## Funde aus dem Ende-zu-Ende-Test (6.11.2026)

Der Test mit echtem Libre Workspace (26.4.1) fand Fehler, die keine andere Prüfung sah:

- **WebSuite:** das Kunden-Portal startete auf Python 3.13 nicht (`Rights` nur in einer Typangabe, am Mac
  mit Python 3.14 unsichtbar) – behoben, mit Test für alle Dateien. Ohne Domain war die WebSuite hinter
  `ufw` nicht erreichbar – behoben. `remove-modulstack` ließ die Erweiterung (root) weiterlaufen – behoben.
- **Libre Workspace selbst** (Kandidaten für den eigenen Fork und eine Meldung an Libre Workspace):
  - Der Assistent hebt mit `apt dist-upgrade` auch das Portal an; dessen Paket startet das Portal neu und
    beendet damit die Installation, die als dessen Kind läuft – bei einer Vorlage mit älterem Paket bricht
    die Einrichtung ab, ohne Meldung.
  - Debian schaltet `caddy` und `caddy-api` ein; startet `caddy-api` zuerst (`--resume`), hält es die Ports
    mit der alten Konfiguration, der Neustart von `caddy` scheitert und das Portal auf 23816 kommt nie.
  - Ein weiterer Fund in der Einrichtung ohne LDAP (Lite) – an Libre Workspace gemeldet bzw. zu melden.
  - Das **Add-on-Center** (`/addon_center/`) antwortet mit „Server Error (500)“: es lädt die Symbole der
    Add-ons mit `wget`, das keine Abhängigkeit des Pakets ist und auf einem schlanken Debian fehlt
    (`FileNotFoundError: 'wget'`). Mit `apt install wget` geht es. Betrifft nicht das Hochladen eigener
    Add-ons.

Der Test fängt diese Punkte ab (aktualisiert vor dem Assistenten, lädt Caddy über die Schnittstelle
neu, wartet auf das Ende der Installation) und sagt es in seiner Ausgabe.

## Libre Workspace aus dem eigenen Fork

**Gewünscht am 6.11.2026.** Heute holen Installation und Tests das **offizielle** Libre Workspace aus
dessen apt-Quelle. Künftig soll ein **eigener Fork auf dem Forgejo** geladen werden – mit so gut wie
keinen eigenen Änderungen an Libre Workspace selbst –, und dieser Fork wird **von Hand** auf neue Fassungen
von Libre Workspace gebracht.

Warum: Ein Update von Libre Workspace kommt erst auf die Server, wenn es geprüft ist; eine Fassung, die
die WebSuite stört (Warteschlange, Add-on-Format, OIDC, Caddyfile), erreicht keinen Kunden unbemerkt.

**Wie:**

- **Fork auf Forgejo:** ein eigenes Repository für Libre Workspace (`upstream` = Codeberg,
  `Libre_Workspace/libre-workspace`), Zweig `main` folgt dem offiziellen Stand. Der heutige Ordner
  `LibreWorkspace/` neben `modulstack-dev/` ist ein Fork mit eigener Oberfläche („WebSuite 0.7 …,
  eingefroren“) – der neue Fork ist davon getrennt und bleibt so nah am Original wie möglich.
- **Eigene Änderungen nur, wo es nicht anders geht**, als einzelne, benannte Commits über dem
  offiziellen Stand (etwa ein Fehler, der die WebSuite blockiert und upstream noch offen ist) – und
  jeweils auch als Vorschlag an Libre Workspace.
- **Pakete aus dem Fork:** die `.deb` von Libre Workspace (`build_deb.sh` im Repository) aus dem Fork
  bauen und in einer **eigenen apt-Quelle** auf dem Forgejo anbieten (Forgejo kann Debian-Pakete
  verwalten). Installation und `get.sh` tragen diese Quelle statt der offiziellen ein.
- **Von Hand aktualisieren:** `upstream` holen, auf den neuen Tag spulen, eigene Commits darauf setzen,
  Pakete bauen, mit dem Ende-zu-Ende-Test des Add-ons prüfen (`test/e2e-orbstack.sh` mit einer Vorlage aus
  dem Fork), dann veröffentlichen. Ein Ablauf mit Befehl (`npm run lw-fork`), nicht automatisch.
- **Tests:** die Vorlage der Testmaschine (`libreworkspace-test-frisch`) entsteht aus der eigenen
  apt-Quelle; ein zweiter Lauf gegen das offizielle Paket zeigt früh, was ein Upstream-Update brechen
  würde.

| Punkt | Status |
|---|---|
| Repository des Forks auf Forgejo, `upstream` Codeberg, Regeln für eigene Commits | ○ |
| Pakete aus dem Fork bauen, eigene apt-Quelle auf Forgejo | ○ |
| Installation, `get.sh` und Doku auf die eigene Quelle | ○ |
| `npm run lw-fork`: upstream holen, Tag wählen, Pakete bauen, Ende-zu-Ende-Test | ○ |
| Vorlage der Testmaschine aus dem Fork | ○ |

**Offen:** Name und Ort des Repositories auf Forgejo; ob die Kunden-Server die eigene Quelle **statt** der
offiziellen nutzen (dann kommen Sicherheitsupdates von Libre Workspace erst über den Fork) – die
Entscheidung steht mit „von Hand“ fest, sollte aber mit einer Frist für Sicherheitsupdates verbunden
werden.
