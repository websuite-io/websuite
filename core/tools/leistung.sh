#!/usr/bin/env bash
#
# Leistungstest mit grossen Daten (Core 1.3.8) in einer Wegwerf-Datenbank:
#
#   npm run leistung -- --scale 1000          # 50 000 Organisationen, 100 000 Tickets, 20 000 Projekte
#   npm run leistung -- --scale 100 --behalten  # Datenordner danach nicht loeschen (Pfad steht in der Ausgabe)
#
# Legt einen eigenen MODULSTACK_DATA_DIR an, migriert, setzt MODULSTACK_DEMO=1, ruft
# `manage.py leistungstest` mit allen uebrigen Argumenten und loescht den Ordner danach.
# Mit MODULSTACK_LEISTUNG_DIR=<ordner> wird ein vorhandener Ordner genommen (und behalten),
# etwa fuer `--nur-messen` nach einer Aenderung.

set -euo pipefail
cd "$(dirname "$0")/../.."

keep=0
args=()
for arg in "$@"; do
  if [ "$arg" = "--behalten" ]; then keep=1; else args+=("$arg"); fi
done

if [ -n "${MODULSTACK_LEISTUNG_DIR:-}" ]; then
  dir="$MODULSTACK_LEISTUNG_DIR"
  keep=1
  mkdir -p "$dir"
else
  dir="$(mktemp -d "${TMPDIR:-/tmp}/modulstack-leistung.XXXXXX")"
fi
if [ "$keep" = 0 ]; then
  trap 'rm -rf "$dir"' EXIT
fi

export MODULSTACK_DATA_DIR="$dir" MODULSTACK_DEMO=1
echo "→ Wegwerf-Daten in $dir"
.venv/bin/python core/backend/manage.py migrate --no-input >/dev/null
.venv/bin/python core/backend/manage.py leistungstest ${args[@]+"${args[@]}"}
