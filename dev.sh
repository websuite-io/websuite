#!/usr/bin/env bash
#
# Startet beides: Django auf 8000 und das Frontend auf 5173 - dazu die Zeitpläne
# der Module (`run_schedules --loop`).
#
# Der Vite-Server proxyt /api und /admin auf Django, beides liegt also unter
# einem Ursprung - so wie später hinter dem Reverse Proxy auch.
#
# Strg+C beendet beide. Zwei Dinge, die dabei schiefgehen können und hier
# bewusst vermieden sind: `exec` für Vite würde die Shell ersetzen und damit
# den trap mitnehmen, und ein einfaches kill auf Django ließe dessen
# Autoreloader-Kind als Waise zurück, die den Port belegt hält.

set -euo pipefail
cd "$(dirname "$0")"

VENV=.venv/bin/python
MANAGE=core/backend/manage.py
DJANGO_PORT=8000
VITE_PORT=5173

if [ ! -x "$VENV" ]; then
  echo "Kein Python-venv gefunden. Einmalig einrichten:" >&2
  echo "  python3 -m venv .venv" >&2
  echo "  .venv/bin/pip install -r core/backend/requirements.txt -r core/backend/requirements-dev.txt" >&2
  exit 1
fi

# Ein belegter Port hat hier schon einmal Verwirrung gestiftet: Vite weicht
# sonst still auf den nächsten aus, und man sitzt vor der falschen App.
for port in "$DJANGO_PORT" "$VITE_PORT"; do
  if lsof -iTCP:"$port" -sTCP:LISTEN -P -n >/dev/null 2>&1; then
    echo "Port $port ist belegt - läuft schon ein Server?" >&2
    echo "  lsof -iTCP:$port -sTCP:LISTEN -P -n" >&2
    exit 1
  fi
done

# Vites Modul-Zwischenspeicher wird nach einer Konfigurations- oder
# Abhängigkeitsänderung inkonsistent: Er kann dann ein Style-Modul einer
# Svelte-Komponente ausliefern, bevor die Komponente übersetzt wurde, und
# Tailwind bekommt die ganze Datei statt des Style-Blocks zu sehen. Das
# äußert sich als "Invalid declaration" mitten im Bildschirm und kostet
# leicht eine halbe Stunde Suche.
if [ -d node_modules/.vite ]; then
  for config in vite.config.ts package.json core/designs/standard/app.css; do
    if [ "$config" -nt node_modules/.vite ]; then
      echo "→ $config ist neuer als der Vite-Cache, leere ihn"
      rm -rf node_modules/.vite
      break
    fi
  done
fi

# Ein Modellwechsel soll nicht erst beim ersten Klick auffallen.
echo "→ Migrationen"
"$VENV" "$MANAGE" migrate --no-input

# Bewusst OHNE `set -m`: Job control würde jedem Job eine eigene
# Prozessgruppe geben, und dann erreicht das Strg+C des Terminals weder
# Django noch Vite - es bliebe am Skript hängen, das seinerseits auf Vite
# wartet. So liegen beide in derselben Gruppe und bekommen das Signal direkt;
# der trap unten ist nur noch das Netz darunter.

echo "→ Django auf http://localhost:$DJANGO_PORT"
"$VENV" "$MANAGE" runserver "$DJANGO_PORT" &
DJANGO_PID=$!

# Die Zeitplaene der Module (Abgleich mit NocoDB u. a.) - sonst laeuft keine Aufgabe.
echo "→ Zeitpläne der Module"
"$VENV" "$MANAGE" run_schedules --loop &
SCHEDULES_PID=$!

cleanup() {
  echo
  echo "→ beende Django und die Zeitpläne"
  kill -TERM "$SCHEDULES_PID" 2>/dev/null || true
  # Der Autoreloader läuft als Kind von runserver und hält sonst den Port.
  pkill -TERM -P "$DJANGO_PID" 2>/dev/null || true
  kill -TERM "$DJANGO_PID" 2>/dev/null || true
  wait "$DJANGO_PID" 2>/dev/null || true
}
# Nur auf EXIT aufräumen; INT und TERM lösen den Ausstieg aus und laufen
# dann durch denselben Handler - sonst räumt er zweimal auf.
trap cleanup EXIT
trap 'exit 130' INT TERM

# Warten, bis Django wirklich antwortet - sonst läuft die erste Anfrage des
# Frontends ins Leere und man sieht einen Anmeldefehler, der keiner ist.
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30; do
  if curl -s -o /dev/null --max-time 1 "http://127.0.0.1:$DJANGO_PORT/api/auth/me"; then
    break
  fi
  sleep 0.3
done

echo "→ Frontend auf http://localhost:$VITE_PORT"
echo
# Im Vordergrund und ohne exec, damit der trap oben erhalten bleibt.
# strictPort statt stillem Ausweichen: lieber ein Abbruch als die falsche App.
npx vite dev --port "$VITE_PORT" --strictPort
