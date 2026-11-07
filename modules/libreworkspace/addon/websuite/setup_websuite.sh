#!/bin/bash
#
# WebSuite als Add-on von Libre Workspace einrichten - laeuft als Aufgabe in dessen Warteschlange
# (root), eingereiht vom postinst des Pakets oder ueber Module verwalten → Installieren.
#
# Alles kommt aus dem Paket, nichts aus dem Netz von Forgejo: der Code als Git-Bundle
# (payload/websuite.bundle, mit Verlauf - ein spaeteres Paket spult nur vor) und Oberflaeche, Doku
# und Rust-Teil fertig gebaut (payload/websuite-prebuilt.tar.gz). Die eigentliche Einrichtung ist
# dieselbe wie mit get.sh: setup-modulstack (modules/libreworkspace/server/bin/). Ein zweiter Lauf
# aktualisiert und behaelt die Daten.

set -euo pipefail

ADDON=/usr/lib/libre-workspace/modules/websuite
PAYLOAD="$ADDON/payload"
[ -f /etc/libre-workspace/libre-workspace.env ] && { set -a; . /etc/libre-workspace/libre-workspace.env; set +a; }

for datei in websuite.bundle websuite-prebuilt.tar.gz; do
  [ -f "$PAYLOAD/$datei" ] || { echo "Abbruch: $PAYLOAD/$datei fehlt - Paket unvollstaendig." >&2; exit 1; }
done

# Die Kachel im Dashboard von Libre Workspace (dashboard_card.py, im Python von Libre Workspace).
karte() {
  local portal=/usr/lib/libre-workspace/portal py=/var/lib/libre-workspace/portal/venv/bin/python
  [ -x "$py" ] || py=python3
  ( cd "$portal" && { [ ! -f /etc/libre-workspace/portal/portal.conf ] || { set -a; . /etc/libre-workspace/portal/portal.conf; set +a; }; } \
    && WEBSUITE_CARD="$1" WEBSUITE_URL="${2:-}" "$py" manage.py shell <"$ADDON/dashboard_card.py" )
}

WORK="$(mktemp -d /var/tmp/websuite-addon.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT
chmod 755 "$WORK"

echo "1/3 Oberflaeche, Doku und Rust-Teil auspacken"
mkdir "$WORK/prebuilt"
tar -xzf "$PAYLOAD/websuite-prebuilt.tar.gz" -C "$WORK/prebuilt" --no-same-owner
chmod -R a+rX "$WORK/prebuilt"

echo "2/3 Einrichtungsprogramm aus dem mitgelieferten Stand holen"
git -c safe.directory='*' -c advice.detachedHead=false clone --quiet --branch main "$PAYLOAD/websuite.bundle" "$WORK/src"

echo "3/3 WebSuite einrichten (einige Minuten)"
case "${LANGUAGE_CODE:-de}" in de*) LANG_ARG=de ;; *) LANG_ARG=en ;; esac
bash "$WORK/src/modules/libreworkspace/server/bin/setup-modulstack" \
  --source "$PAYLOAD/websuite.bundle" --branch main --name websuite --prebuilt "$WORK/prebuilt" --lang "$LANG_ARG"

PUBLIC="$(sed -n 's/^MODULSTACK_PUBLIC_URL="\(.*\)"$/\1/p' /etc/modulstack/modulstack.env)"

# Ohne Domain (https://<ip>:23817) legt Libre Workspace keine Kachel an - dann eine eigene.
if [[ "$PUBLIC" =~ ^https://[0-9.]+:[0-9]+$ ]]; then
  karte anlegen "$PUBLIC" || echo "Kachel im Dashboard nicht angelegt - die WebSuite laeuft trotzdem." >&2
fi

# Libre Workspace sieht ein Add-on als installiert an, wenn /root/<id> besteht.
mkdir -p /root/websuite
echo "WebSuite ist eingerichtet: $PUBLIC"
