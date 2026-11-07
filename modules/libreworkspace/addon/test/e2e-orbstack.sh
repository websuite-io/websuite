#!/usr/bin/env bash
#
# Ende-zu-Ende-Test des Add-ons in OrbStack - mit einem echten Libre Workspace aus dem apt-Paket.
#
#   bash modules/libreworkspace/addon/test/e2e-orbstack.sh [paket.zip|paket.deb]
#
# Ablauf (jeder Schritt meldet ✓ oder ✗, am Ende eine Zusammenfassung):
#   1. Maschine: eine frische Kopie von $VORLAGE (Libre Workspace installiert, Assistent noch nicht
#      durchlaufen) als $VM - eine vorhandene $VM wird ersetzt.
#   2. Assistent ueber die Weboberflaeche: Sprache, Passwort, keine Apps (Lite), Zugang ueber Port.
#   3. Add-on hochladen wie ein Administrator (Add-ons → Add-on hochladen).
#   4. Warten, bis die Einrichtung durch ist (/root/websuite), Aufgaben-Protokoll bei Fehler.
#   5. Pruefen: Dienste, WebSuite antwortet unter https://IP:23817, Gesundheit, OIDC-Client, Rust-Teil,
#      Add-on in der Liste von Libre Workspace.
#   6. Deinstallieren ueber Module verwalten, pruefen, dass alles weg ist (auch die Erweiterung).
#
# Einstellbar: VM (lw-addon-test), VORLAGE (libreworkspace-test-frisch), LW_PASSWORD, BEHALTEN=1
# (Maschine nach dem Test laufen lassen), AB=3 (eine schon eingerichtete $VM nehmen und beim Hochladen
# beginnen - zum Wiederholen nach einer Aenderung am Paket), AB=4 (nicht hochladen, nur auf die laufende
# Einrichtung warten und pruefen), DEINSTALLIEREN=0 (am Ende installiert lassen - zum Ausprobieren). Ohne Paket wird das neueste in dist/ genommen (`npm run lw-addon`).
#
# Die Vorlage entsteht einmal so (siehe docs/module/libreworkspace/addon.md):
#   orb create -a amd64 --memory 4G --disk 20G debian:trixie libreworkspace-test
#   (apt-Quelle von Libre Workspace eintragen) sudo apt install libre-workspace-portal python3-requests
#   orb stop libreworkspace-test && orb clone libreworkspace-test libreworkspace-test-frisch

set -uo pipefail

ROOT="$(cd "$(dirname "$0")/../../../.." && pwd)"
VM="${VM:-lw-addon-test}"
VORLAGE="${VORLAGE:-libreworkspace-test-frisch}"
PASSWORD="${LW_PASSWORD:-WebSuite-Test-2026!}"
# Vorgabe: die ZIP, die ein Mensch hochlaedt (Add-on-Center → Lokale Add-ons → Add-on hochladen).
DEB="${1:-$(ls -t "$ROOT"/dist/websuite-libre-workspace-addon_*.zip 2>/dev/null | head -1)}"
WEB=("$ROOT/.venv/bin/python" "$ROOT/modules/libreworkspace/addon/test/lw_web.py")
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
CA="$TMP/caddy-root.crt"

ERGEBNIS=(); FEHLER=0
ok() { ERGEBNIS+=("✓ $1"); echo "✓ $1"; }
nein() { ERGEBNIS+=("✗ $1"); echo "✗ $1" >&2; FEHLER=1; }
pruefe() { local name="$1"; shift; if "$@" >"$TMP/out" 2>&1; then ok "$name"; else nein "$name"; sed 's/^/    /' "$TMP/out" | tail -15 >&2; fi; }
schritt() { printf '\n== %s\n' "$*"; }
vm() { ssh -o BatchMode=yes -o StrictHostKeyChecking=accept-new "$VM@orb" "$@"; }
warte_bis() {  # warte_bis SEKUNDEN BESCHREIBUNG BEFEHL...
  local frist="$1" was="$2"; shift 2
  local ende=$((SECONDS + frist))
  while [ $SECONDS -lt $ende ]; do "$@" >/dev/null 2>&1 && return 0; sleep 10; done
  echo "Zeit abgelaufen: $was" >&2; return 1
}
ende() {
  schritt Zusammenfassung
  printf '%s\n' "${ERGEBNIS[@]}"
  [ "${BEHALTEN:-0}" = 1 ] || orb stop "$VM" >/dev/null 2>&1 || true
  [ $FEHLER -eq 0 ] && echo "Alle Pruefungen gruen." || echo "Es gibt Fehler (siehe oben)." >&2
  exit $FEHLER
}

[ -f "$DEB" ] || { echo "Kein Paket - erst npm run lw-addon" >&2; exit 2; }
echo "Paket: $DEB"

if [ "${AB:-1}" -le 2 ]; then
schritt "1 Maschine $VM aus $VORLAGE"
orb delete -f "$VM" >/dev/null 2>&1 || true
pruefe "Maschine geklont" orb clone "$VORLAGE" "$VM"
orb start "$VM" >/dev/null 2>&1
warte_bis 120 "Maschine erreichbar" vm true || { nein "Maschine erreichbar"; ende; }
IP="$(vm "hostname -I | awk '{print \$1}'")"
echo "IP: $IP"
pruefe "Libre Workspace aus dem Paket installiert" vm "dpkg -s libre-workspace-portal | grep -q '^Status: install ok installed'"
# Auf den neuesten Stand wie bei einer frischen Installation. Sonst hebt der Assistent das Portal
# mit `apt dist-upgrade` an, dessen Paket startet das Portal neu - und beendet damit die Installation,
# die als dessen Kind laeuft (gefunden am 6.11.2026 mit einer Vorlage auf 26.3.5).
pruefe "Libre Workspace auf dem neuesten Stand" \
  vm "sudo DEBIAN_FRONTEND=noninteractive apt-get -qq update && sudo DEBIAN_FRONTEND=noninteractive apt-get -qq install -y --only-upgrade libre-workspace-portal libre-workspace-tools"
echo "Libre Workspace $(vm "dpkg-query -W -f='\${Version}' libre-workspace-portal")"
vm "sudo cat /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt" >"$CA" 2>/dev/null
warte_bis 120 "Portal antwortet" "${WEB[@]}" --ca "$CA" check --url "https://$IP/welcome/start" || { nein "Assistent erreichbar"; ende; }

schritt "2 Assistent"
pruefe "Assistent durchlaufen (Lite, Port)" "${WEB[@]}" --ca "$CA" welcome --base "https://$IP" --password "$PASSWORD"
echo "Libre Workspace richtet sich ein (einige Minuten) ..."
warte_bis 1800 "Libre Workspace eingerichtet" vm "sudo grep -q '^export LINUX_ARBEITSPLATZ_CONFIGURED=True' /etc/libre-workspace/portal/portal.conf" \
  && ok "Libre Workspace eingerichtet" || { nein "Libre Workspace eingerichtet"; ende; }
# Erst wenn die Installation durch ist: sie setzt das Passwort des Administrators in portal.conf, und das
# Portal kennt es erst nach seinem naechsten Start. Wer die Startseite vorher oeffnet, laesst Libre Workspace
# den Administrator ohne LDAP mit dem alten Wert anlegen (gefunden am 6.11.2026). `installation_running`
# taugt nicht als Zeichen: die Neustarts des Portals beenden das Installationsskript, bevor es die Datei
# wegraeumt. Also: kein Installationsskript mehr, und das Portal lief nach der letzten Aenderung neu an.
fertig_installiert() {
  # `[u]nix`: sonst faende pgrep die eigene Befehlszeile.
  vm 'pgrep -f "[u]nix_scripts/general/install.sh" >/dev/null && exit 1
      conf=$(sudo stat -c %Y /etc/libre-workspace/portal/portal.conf)
      start=$(date -d "$(systemctl show -p ActiveEnterTimestamp --value libre-workspace-portal)" +%s)
      [ "$start" -gt "$conf" ]'
}
warte_bis 1800 "Installation von Libre Workspace beendet" fertig_installiert \
  && ok "Installation von Libre Workspace beendet" || { nein "Installation von Libre Workspace beendet"; ende; }
# Debian schaltet `caddy` und `caddy-api` ein; startet `caddy-api` zuerst (`caddy run --resume`), haelt es
# die Ports mit der alten Konfiguration, und der Neustart von `caddy` durch Libre Workspace scheitert - das
# Portal auf 23816 kommt nie (gefunden am 6.11.2026). Neu geladen wird wie in install.sh ueber die
# Verwaltungsschnittstelle; das trifft, welcher der beiden Dienste auch laeuft.
if vm "systemctl is-active --quiet caddy-api && ! systemctl is-active --quiet caddy"; then
  echo "Hinweis: caddy-api haelt die Ports, caddy ist gescheitert - Konfiguration neu geladen."
  vm "sudo caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile" >/dev/null 2>&1 || true
fi
# Das Zertifikat kann beim Einrichten neu entstehen.
vm "sudo cat /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt" >"$CA" 2>/dev/null
PORTAL="https://$IP:23816"
warte_bis 600 "Portal unter $PORTAL" "${WEB[@]}" --ca "$CA" check --url "$PORTAL/idm/login" \
  && ok "Portal unter $PORTAL" || { nein "Portal unter $PORTAL"; ende; }
else
  schritt "1-2 vorhandene Maschine $VM"
  orb start "$VM" >/dev/null 2>&1 || true
  IP="$(vm "hostname -I | awk '{print \$1}'")"
  vm "sudo cat /var/lib/caddy/.local/share/caddy/pki/authorities/local/root.crt" >"$CA" 2>/dev/null
  PORTAL="https://$IP:23816"
  echo "IP: $IP, Libre Workspace $(vm "dpkg-query -W -f='\${Version}' libre-workspace-portal")"
fi

if [ "${AB:-1}" -le 3 ]; then
  schritt "3 Add-on hochladen"
  # Ab hier zaehlen Aufgaben - fruehere (etwa ein gescheiterter Lauf davor) nicht.
  vm "sudo touch /var/tmp/websuite-e2e-start"
  pruefe "Add-on hochgeladen" "${WEB[@]}" --ca "$CA" upload --base "$PORTAL" --password "$PASSWORD" --file "$DEB"
fi

schritt "4 Einrichtung (als Aufgaben in Libre Workspace)"
# Die Einrichtung nach dem Hochladen: eine Aufgabe mit setup_websuite.sh, fertig nach der Zeitmarke.
# Ausgabe: ihr Exit-Code (erste Zeile der Datei), leer, solange keine fertig ist.
setup_ergebnis() {
  vm "sudo sh -c 'for f in \$(ls -t /var/lib/libre-workspace/tasks/Completed/*setup_websuite.sh 2>/dev/null); do [ \"\$f\" -nt /var/tmp/websuite-e2e-start ] && { head -1 \"\$f\"; exit 0; }; done'"
}
FRIST=$((SECONDS + 2700)); CODE=""
while [ $SECONDS -lt $FRIST ]; do CODE="$(setup_ergebnis)"; [ -n "$CODE" ] && break; sleep 15; done
if [ "$CODE" = 0 ] && vm "sudo test -d /root/websuite"; then
  ok "Einrichtung durch (Aufgabe mit Exit 0, /root/websuite)"
else
  nein "Einrichtung durch (Exit ${CODE:-keiner - Zeit abgelaufen})"
  echo "Ende des Protokolls:" >&2
  vm "sudo sh -c 'f=\$(ls -t /var/lib/libre-workspace/tasks/Completed/*setup_websuite.sh 2>/dev/null | head -1); [ -n \"\$f\" ] && sed -n \"/---SCRIPT_START_MARKER---/q;p\" \"\$f\" | tail -40'" >&2
  ende
fi
pruefe "Paket in apt eingetragen" vm "dpkg -s libre-workspace-module-websuite | grep -q 'install ok installed'"

schritt "5 Pruefungen"
pruefe "Dienste modulstack, modulstack-schedules, Erweiterung laufen" \
  vm "systemctl is-active --quiet modulstack modulstack-schedules libreworkspace-modulstack-ext"
WS="https://$IP:23817"
pruefe "WebSuite antwortet: $WS/api/health" "${WEB[@]}" --ca "$CA" check --url "$WS/api/health"
pruefe "Oberflaeche wird ausgeliefert" "${WEB[@]}" --ca "$CA" check --url "$WS/" --contains "<html"
pruefe "Anmeldung ueber Libre Workspace eingerichtet (OIDC)" \
  vm "sudo grep -q '^MODULSTACK_OIDC_CLIENT_ID=\"modulstack-' /etc/modulstack/modulstack.env"
pruefe "Schluessel der Erweiterung hinterlegt" vm "sudo grep -q '^MODULSTACK_LW_EXT_KEY=' /etc/modulstack/modulstack.env"
pruefe "Rust-Teil aktiv" vm "sudo -u modulstack sh -c 'cd /opt/modulstack && .venv/bin/python -c \"import modulstack_native as n; assert n.version()\"'"
pruefe "Kachel im Dashboard von Libre Workspace" "${WEB[@]}" --ca "$CA" get --base "$PORTAL" --password "$PASSWORD" --path / --contains "$WS"
pruefe "Add-on in der Liste von Libre Workspace" "${WEB[@]}" --ca "$CA" get --base "$PORTAL" --password "$PASSWORD" --path /unix/addons --contains WebSuite
pruefe "Keine Geheimnisse im Protokoll der Einrichtung" \
  vm "sudo sh -c '! grep -h -E \"MODULSTACK_(LW_EXT_KEY|OIDC_CLIENT_SECRET|SECRET_KEY)=.{8}\" /var/lib/libre-workspace/tasks/Completed/*'"

if [ "${DEINSTALLIEREN:-1}" = 0 ]; then
  echo
  echo "Installiert gelassen: Portal $PORTAL, WebSuite $WS"
  ende
fi

schritt "6 Deinstallieren (Module verwalten)"
pruefe "Deinstallieren angestossen" "${WEB[@]}" --ca "$CA" get --base "$PORTAL" --password "$PASSWORD" --path /unix/module_management/uninstall/websuite
warte_bis 900 "/root/websuite entfernt" vm "sudo test ! -d /root/websuite" && ok "Als deinstalliert gemeldet" || nein "Als deinstalliert gemeldet"
pruefe "Dienste angehalten (auch die Erweiterung)" \
  vm "! systemctl is-active --quiet modulstack && ! systemctl is-active --quiet libreworkspace-modulstack-ext"
antwortet_nicht() { ! "${WEB[@]}" --ca "$CA" check --url "$WS/api/health"; }
pruefe "WebSuite antwortet nicht mehr" antwortet_nicht
kachel_weg() { ! "${WEB[@]}" --ca "$CA" get --base "$PORTAL" --password "$PASSWORD" --path / --contains "$WS"; }
pruefe "Kachel im Dashboard entfernt" kachel_weg
pruefe "Caddy-Block entfernt" vm "! sudo grep -q '# >>> modulstack' /etc/caddy/Caddyfile"
pruefe "Libre Workspace laeuft weiter" "${WEB[@]}" --ca "$CA" check --url "$PORTAL/idm/login"
pruefe "Daten bleiben (keine Loeschung ohne --purge)" vm "sudo test -d /var/lib/modulstack"

ende
