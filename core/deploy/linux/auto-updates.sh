#!/usr/bin/env bash
#
# Sicherheitsupdates des Systems (PHP, OpenSSL, Kernel … aus Debian) - eingebunden von install.sh,
# fuer sich aufrufbar: `sudo core/deploy/linux/auto-updates.sh [--no-auto-updates]`.
#
# - Mit Libre Workspace: nichts doppelt einrichten. Libre Workspace spielt jede Nacht
#   `apt-get dist-upgrade` ein (update_everything.sh), solange SYSTEM_AUTOMATIC_UPDATES nicht
#   „False“ ist. Hier wird nur gemeldet, ob das an ist.
# - Ohne Libre Workspace: `unattended-upgrades` mit der Vorgabe von Debian (nur Sicherheitsupdates)
#   einschalten - es sei denn, ein Administrator hat es ausdruecklich abgeschaltet
#   (`Unattended-Upgrade "0"`), oder --no-auto-updates ist gesetzt.
#
# Plan dazu: docs/roadmap/v1-3-2/sicherheitshinweise.md.

set -euo pipefail

# Meldungen in der Sprache des einbindenden Skripts (`m deutsch english`); allein oder von einem
# aelteren Skript eingebunden: MODULSTACK_LANG, sonst die Shell, sonst Englisch.
if ! declare -F m >/dev/null; then
  case "${MODULSTACK_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in de*) MODULSTACK_LANG=de ;; *) MODULSTACK_LANG=en ;; esac
  m() { if [ "$MODULSTACK_LANG" = de ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }
fi

LW_CONF="${LW_CONF:-/etc/libre-workspace/libre-workspace.conf}"
AUTO_CONF="${AUTO_CONF:-/etc/apt/apt.conf.d/20auto-upgrades}"

security_updates() {
  local wanted="${1:-1}"
  if [ -f "$LW_CONF" ]; then
    local value
    value="$( (set +u; . "$LW_CONF" >/dev/null 2>&1; echo "${SYSTEM_AUTOMATIC_UPDATES:-}") )"
    if [ "$value" = "False" ]; then
      m "  ! Libre Workspace: automatische Systemupdates sind AUS - Sicherheitsupdates (etwa fuer PHP)
    kommen dann nicht von selbst. Im Portal von Libre Workspace unter Updates einschalten.
" "  ! Libre Workspace: automatic system updates are OFF - security updates (e.g. for PHP)
    will not arrive by themselves. Turn them on in the Libre Workspace portal under Updates.
"
      return 0
    fi
    echo "  ✓ $(m "Libre Workspace spielt jede Nacht die Systemupdates ein" "Libre Workspace installs system updates every night") (update_everything.sh)."
    return 0
  fi
  if [ "$wanted" = 0 ]; then
    echo "  ! --no-auto-updates: $(m "keine automatischen Sicherheitsupdates - bitte selbst aktualisieren." "no automatic security updates - please update yourself.")"
    return 0
  fi
  if grep -qs 'Unattended-Upgrade "0"' "$AUTO_CONF"; then
    echo "  ! $(m "Automatische Sicherheitsupdates sind ausdruecklich abgeschaltet" "Automatic security updates are explicitly turned off") ($AUTO_CONF) - $(m "bleibt so." "left as is.")"
    return 0
  fi
  if ! dpkg -s unattended-upgrades >/dev/null 2>&1; then
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq unattended-upgrades >/dev/null
  fi
  cat > "$AUTO_CONF" <<'CONF'
// Von modulstack.app eingeschaltet (core/deploy/linux/auto-updates.sh): taeglich die Paketlisten holen
// und Sicherheitsupdates einspielen - welche, sagt die Vorgabe von Debian in 50unattended-upgrades.
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
CONF
  echo "  ✓ $(m "Automatische Sicherheitsupdates von Debian sind an" "Automatic Debian security updates are on") (unattended-upgrades)."
}

if [ "${BASH_SOURCE[0]}" = "$0" ]; then
  [ "$(id -u)" -eq 0 ] || { echo "Bitte als root (sudo) aufrufen." >&2; exit 1; }
  security_updates "$([ "${1:-}" = "--no-auto-updates" ] && echo 0 || echo 1)"
fi
