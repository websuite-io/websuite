#!/bin/bash
#
# Module verwalten → Deinstallieren: Dienste, Caddy-Block, DNS-Eintrag, Erweiterung und den
# OIDC-Client entfernen. Die Daten (Datenbank, /var/lib/modulstack) bleiben, bis jemand sie mit
# `remove-modulstack --purge` loescht - eine Deinstallation soll nichts unwiderruflich vernichten.

set -uo pipefail

if [ -x /usr/lib/libre-workspace-modulstack/bin/remove-modulstack ]; then
  bash /usr/lib/libre-workspace-modulstack/bin/remove-modulstack || echo "remove-modulstack meldete einen Fehler - weiter mit dem Rest." >&2
fi
if command -v libre-workspace-remove-oidc-client >/dev/null; then
  libre-workspace-remove-oidc-client "WebSuite" >/dev/null 2>&1 || true
fi
# Die eigene Kachel im Dashboard (nur ohne Domain angelegt, siehe setup_websuite.sh).
(
  cd /usr/lib/libre-workspace/portal 2>/dev/null || exit 0
  PY=/var/lib/libre-workspace/portal/venv/bin/python; [ -x "$PY" ] || PY=python3
  if [ -f /etc/libre-workspace/portal/portal.conf ]; then set -a; . /etc/libre-workspace/portal/portal.conf; set +a; fi
  WEBSUITE_CARD=entfernen "$PY" manage.py shell </usr/lib/libre-workspace/modules/websuite/dashboard_card.py
) || true
rm -rf /root/websuite
echo "WebSuite ist deinstalliert. Die Daten liegen weiter unter /var/lib/modulstack und in PostgreSQL."
