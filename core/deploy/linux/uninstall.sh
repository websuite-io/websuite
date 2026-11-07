#!/usr/bin/env bash
#
# modulstack.app vom Server nehmen - eingerichtet mit install.sh.
#
#   sudo ./uninstall.sh [--caddyfile /etc/caddy/Caddyfile] [--purge] [--lang de|en]
#
# Ohne --purge bleiben Daten, Datenbank und Einstellungen liegen (eine neue Installation findet
# sie wieder). Mit --purge ist alles weg: Datenbank, /var/lib/modulstack, /etc/modulstack, der
# Benutzer - nicht rueckgaengig zu machen.

set -euo pipefail

CADDYFILE=""; PURGE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --caddyfile) CADDYFILE="$2"; shift 2 ;;
    --purge) PURGE=1; shift ;;
    --lang) MODULSTACK_LANG="$2"; shift 2 ;;
    *) echo "Unknown option / Unbekannte Option: $1" >&2; exit 2 ;;
  esac
done

# Sprache der Meldungen: --lang, sonst MODULSTACK_LANG (Umgebung oder Einstellungsdatei), sonst die
# Shell; ohne Angabe Englisch.
[ -n "${MODULSTACK_LANG:-}" ] || MODULSTACK_LANG="$(sed -n 's/^MODULSTACK_LANG="\{0,1\}\([a-z]*\).*/\1/p' /etc/modulstack/modulstack.env 2>/dev/null | head -1 || true)"
case "${MODULSTACK_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in de*) MODULSTACK_LANG=de ;; *) MODULSTACK_LANG=en ;; esac
export MODULSTACK_LANG
m() { if [ "$MODULSTACK_LANG" = de ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }
[ "$(id -u)" -eq 0 ] || { echo "$(m "Bitte als root (sudo) aufrufen." "Please run as root (sudo).")" >&2; exit 1; }

systemctl disable --now modulstack.service modulstack-schedules.service 2>/dev/null || true

# Die Firewall-Regel von install.sh (Adresse :PORT): der Port aus der Adresse in den Einstellungen.
PORT_FREI="$(sed -n 's#^MODULSTACK_PUBLIC_URL="https\{0,1\}://[^/:]*:\([0-9]*\)".*#\1#p' /etc/modulstack/modulstack.env 2>/dev/null | head -1 || true)"
if [ -n "$PORT_FREI" ] && command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "^$PORT_FREI/tcp .*# WebSuite"; then
  ufw delete allow "$PORT_FREI/tcp" >/dev/null || true
fi
rm -f /etc/systemd/system/modulstack.service /etc/systemd/system/modulstack-schedules.service /etc/sudoers.d/modulstack
systemctl daemon-reload

if [ -n "$CADDYFILE" ] && grep -q '# >>> modulstack' "$CADDYFILE"; then
  cp "$CADDYFILE" "$CADDYFILE.vor-entfernen"
  python3 - "$CADDYFILE" <<'PY'
import re, sys
path = sys.argv[1]
text = open(path).read()
open(path, "w").write(re.sub(r"\n*# >>> modulstack.*?# <<< modulstack\n?", "\n", text, flags=re.S))
PY
  caddy validate --config "$CADDYFILE" --adapter caddyfile >/dev/null 2>&1 && caddy reload --config "$CADDYFILE" --adapter caddyfile
fi

rm -rf /opt/modulstack
if [ "$PURGE" -eq 1 ]; then
  sudo -u postgres dropdb --if-exists modulstack
  sudo -u postgres psql -q -c "DROP ROLE IF EXISTS modulstack"
  rm -rf /var/lib/modulstack /etc/modulstack
  gpasswd -d caddy modulstack 2>/dev/null || true
  userdel modulstack 2>/dev/null || true
  echo "$(m "modulstack.app ist entfernt, samt Daten." "modulstack.app is removed, including its data.")"
else
  echo "$(m "modulstack.app ist entfernt. Daten, Datenbank und /etc/modulstack bleiben." "modulstack.app is removed. Data, database and /etc/modulstack are kept.")"
fi
