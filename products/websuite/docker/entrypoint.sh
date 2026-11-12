#!/usr/bin/env bash
#
# Startskript des WebSuite-Containers.
#
#   web         Oberflaeche und API: Caddy auf :8080, dahinter gunicorn (wie im Betrieb)
#   scheduler   die Zeitplaene der Module (run_schedules --loop)
#   manage ARGS ein Befehl von manage.py, etwa `manage createsuperuser`
#   health      fuer den HEALTHCHECK des Images
#   shell       eine Shell im Container
#
# Eingestellt wird ueber WEBSUITE_* (compose.yaml, .env). Daraus setzt dieses Skript die Variablen
# des Core (MODULSTACK_*), die nur im Inneren des Containers vorkommen. Geheimnisse erscheinen nie
# im Protokoll.

set -euo pipefail

APP=/app
DATA=/data
ROLE_FILE=/tmp/websuite-role

case "${WEBSUITE_LANG:-de}" in en*) LANG_UI=en ;; *) LANG_UI=de ;; esac
m() { if [ "$LANG_UI" = de ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }
say() { printf 'WebSuite: %s\n' "$*" >&2; }
fail() { say "$(m Fehler Error): $*"; exit 1; }

# --- health: vor allem anderen und ohne Ausgabe -----------------------------------------------
if [ "${1:-}" = health ]; then
  role="$(cat "$ROLE_FILE" 2>/dev/null || true)"
  case "$role" in
    web) exec python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/api/health', timeout=4).status == 200 else 1)" ;;
    scheduler) kill -0 "$(cat /tmp/websuite-scheduler.pid 2>/dev/null || echo 0)" 2>/dev/null; exit $? ;;
    *) exit 0 ;;
  esac
fi

# --- WEBSUITE_* -> MODULSTACK_* -----------------------------------------------------------------
# Jede WEBSUITE_-Variable mit Wert gilt auch als MODULSTACK_-Variable desselben Namens, etwa
# WEBSUITE_SMTP_HOST -> MODULSTACK_SMTP_HOST. Leere Werte zaehlen nicht (sonst ueberdeckte ein
# leeres Feld aus compose.yaml die Vorgabe des Produkts). Was nur den Container betrifft, bleibt.
CONTAINER_ONLY=" IMAGE PORT BIND DOMAIN URL WORKERS THREADS TIMEOUT TIMEZONE LANG TRUSTED_PROXIES FRAME_ANCESTORS HTTP_PORT HTTPS_PORT MEMORY CPUS SCHEDULER DB_IMAGE FRAPPE_URL FRAPPE_PUBLIC_URL FRAPPE_DOMAIN FRAPPE_PORT FRAPPE_KEY_FILE "
# Was der Container selbst festlegt, kann die Umgebung nicht umbiegen.
FIXED=" CONTAINER ENV ROOT DATA_DIR DOCS_DIR STATIC_ROOT PRODUCT RESTART_FILE RESTART_CMD BUILD_CMD BUILD_DIR API_PORT USE_X_ACCEL UPDATE_STATE "
while IFS='=' read -r name _; do
  key="${name#WEBSUITE_}"
  case "$CONTAINER_ONLY$FIXED" in *" $key "*) continue ;; esac
  value="${!name}"
  [ -n "$value" ] && export "MODULSTACK_$key=$value"
done < <(env | grep -E '^WEBSUITE_[A-Z0-9_]+=' || true)

export MODULSTACK_ENV=prod
# Das Produkt legt das Image fest (`--build-arg PRODUCT=…`, Vorgabe websuite) - nicht die Umgebung (FIXED).
export MODULSTACK_ROOT="$APP" MODULSTACK_DATA_DIR="$DATA" MODULSTACK_PRODUCT="${MODULSTACK_PRODUCT:-websuite}"
export MODULSTACK_DOCS_DIR="$APP/build/docs" MODULSTACK_STATIC_ROOT="$APP/build/static"
export MODULSTACK_LANG="$LANG_UI"
# Die App weiss so, dass sie im Container laeuft (Texte unter Einstellungen -> Ueber und MCP): der
# Wert ist die Vorsilbe, unter der man ihn einstellt (WEBSUITE_URL, nicht MODULSTACK_PUBLIC_URL).
export MODULSTACK_CONTAINER=WEBSUITE
# Der Store fordert einen Neustart ueber diese Datei an; der Container beendet sich dann, und Docker
# startet ihn neu (restart: unless-stopped). Auf den Updater des Debian-Servers wird verzichtet:
# ein Update ist hier ein neues Image.
export MODULSTACK_RESTART_FILE="$DATA/restart-request"
export MODULSTACK_UPDATE_STATE="$DATA/.kein-update-im-container"
unset MODULSTACK_RESTART_CMD
[ -n "${WEBSUITE_TIMEZONE:-}" ] && export TZ="$WEBSUITE_TIMEZONE"

# Adresse von aussen: WEBSUITE_URL, sonst https://WEBSUITE_DOMAIN, sonst http://localhost:PORT.
if [ -n "${WEBSUITE_URL:-}" ]; then
  PUBLIC_URL="${WEBSUITE_URL%/}"
elif [ -n "${WEBSUITE_DOMAIN:-}" ]; then
  PUBLIC_URL="https://${WEBSUITE_DOMAIN}"
else
  PUBLIC_URL="http://localhost:${WEBSUITE_PORT:-8090}"
fi
export MODULSTACK_PUBLIC_URL="$PUBLIC_URL"
case "$PUBLIC_URL" in
  https://*) export MODULSTACK_INSECURE_HTTP=0 WEBSUITE_HSTS=on ;;
  http://*) export MODULSTACK_INSECURE_HTTP=1 WEBSUITE_HSTS=off ;;
  *) fail "$(m "WEBSUITE_URL muss mit https:// oder http:// beginnen." "WEBSUITE_URL must start with https:// or http://.")" ;;
esac
export WEBSUITE_TRUSTED_PROXIES="${WEBSUITE_TRUSTED_PROXIES:-127.0.0.0/8 172.16.0.0/12}"
# Wer die App einrahmen darf: sie selbst und die genannten https-Adressen - jede gegen eine enge Regel, nichts
# davon wird zu Caddy-Syntax.
frame="'self'"
set -f  # `https://*.example.org` ist eine Adresse, kein Muster fuer Dateien
for origin in ${WEBSUITE_FRAME_ANCESTORS:-}; do
  if printf '%s' "$origin" | grep -Eq '^https://(\*\.)?[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?(:[0-9]{1,5})?$'; then frame="$frame $origin"
  else echo "WEBSUITE_FRAME_ANCESTORS: uebergangen (keine https-Adresse): $origin" >&2; fi
done
set +f
export WEBSUITE_FRAME_ANCESTORS="$frame"

# Datenbank: PostgreSQL, wenn ein Name gesetzt ist (compose.yaml setzt websuite-db), sonst SQLite in /data.
[ -n "${MODULSTACK_DB_NAME:-}" ] && export MODULSTACK_DB_HOST="${MODULSTACK_DB_HOST:-websuite-db}"

# Schluessel fuer Sitzungen und Signaturen: aus WEBSUITE_SECRET_KEY, sonst einmal erzeugt in /data/secret.
if [ -z "${MODULSTACK_SECRET_KEY:-}" ]; then
  if [ ! -s "$DATA/secret" ]; then
    (umask 077 && python -c 'import secrets; print(secrets.token_urlsafe(50))' >"$DATA/secret.neu" && mv "$DATA/secret.neu" "$DATA/secret") \
      || fail "$(m "$DATA ist nicht beschreibbar (Volume websuite-data?)." "$DATA is not writable (volume websuite-data?).")"
    say "$(m "Schluessel erzeugt und in $DATA/secret abgelegt." "Key generated and stored in $DATA/secret.")"
  fi
  MODULSTACK_SECRET_KEY="$(cat "$DATA/secret")"
  export MODULSTACK_SECRET_KEY
fi

mkdir -p "$DATA/media" "$DATA/logs"
manage() { (cd "$APP" && python core/backend/manage.py "$@"); }

wait_for_db() {
  [ -n "${MODULSTACK_DB_NAME:-}" ] || return 0
  say "$(m "warte auf die Datenbank" "waiting for the database") (${MODULSTACK_DB_HOST}:${MODULSTACK_DB_PORT:-5432})"
  python - <<'PY' || fail "$(m "Datenbank nicht erreichbar - Name, Benutzer und Passwort pruefen (WEBSUITE_DB_*)." "Database not reachable - check name, user and password (WEBSUITE_DB_*).")"
import os, sys, time
import psycopg
deadline = time.time() + 120
while True:
    try:
        psycopg.connect(
            dbname=os.environ["MODULSTACK_DB_NAME"], user=os.environ.get("MODULSTACK_DB_USER", ""),
            password=os.environ.get("MODULSTACK_DB_PASSWORD", ""), host=os.environ["MODULSTACK_DB_HOST"],
            port=os.environ.get("MODULSTACK_DB_PORT", "5432"), connect_timeout=5,
        ).close()
        sys.exit(0)
    except psycopg.OperationalError as exc:
        # Nur die Art des Fehlers, nie die Verbindungsdaten.
        if "password" in str(exc).lower() or time.time() > deadline:
            sys.exit(1)
        time.sleep(2)
PY
}

# Module aus dem Store liegen in /data/packages (core/backend/installer/kept.py) - ein neues Image
# kennt sie nicht. Neuere als die im Image werden hier wieder eingespielt; dann braucht die
# Oberflaeche einen Neubau (nur der Dienst web, der sie ausliefert).
restore_packages() {
  local restored
  restored="$(cd "$APP" && python -m core.backend.installer.kept restore "$APP" "$DATA")" \
    || fail "$(m "Module aus $DATA/packages liessen sich nicht wieder einspielen." "Modules from $DATA/packages could not be restored.")"
  # Was dabei in den Papierkorb ging, ist die Fassung aus dem Image - die kommt mit ihm wieder.
  rm -rf "$DATA"/trash/*-kern-* 2>/dev/null || true
  [ -n "$restored" ] || return 0
  say "$(m "Module aus dem Store wieder eingespielt:" "Modules from the store restored:") $(echo "$restored" | tr '\n' ' ')"
  [ "${1:-}" = build ] || return 0
  say "$(m "Oberflaeche wird neu gebaut - dauert ein paar Minuten" "Rebuilding the interface - takes a few minutes")"
  rm -rf "$APP/build/app-next"
  if (cd "$APP" && MODULSTACK_BUILD_DIR="$APP/build/app-next" npm run build --silent >"$DATA/logs/build.log" 2>&1) \
     && [ -f "$APP/build/app-next/index.html" ]; then
    rm -rf "$APP/build/app" && mv "$APP/build/app-next" "$APP/build/app"
  else
    rm -rf "$APP/build/app-next"
    say "$(m "Neubau gescheitert (zu wenig Speicher?), siehe $DATA/logs/build.log - die Oberflaeche des Images bleibt." "Rebuild failed (not enough memory?), see $DATA/logs/build.log - the image's interface stays.")"
  fi
}

# Beendet sich, sobald der Store einen Neustart anfordert - Docker startet den Container dann neu.
watch_restart() {
  local file="$MODULSTACK_RESTART_FILE" before now
  before="$(stat -c %Y "$file" 2>/dev/null || echo 0)"
  while sleep 2; do
    now="$(stat -c %Y "$file" 2>/dev/null || echo 0)"
    if [ "$now" != "$before" ]; then
      say "$(m "Neustart angefordert" "Restart requested")"
      # Der Installer merkt sich das Paket erst nach der Anforderung (installer/runner.py).
      sleep 5
      return 0
    fi
  done
}

# Frappe (compose.frappe.yaml): die Verbindung `frappe` anlegen oder nachziehen, sobald die Instanz
# den API-Schluessel der WebSuite abgelegt hat (WEBSUITE_FRAPPE_KEY_FILE, nur lesend eingehaengt).
# Beim ersten Start richtet Frappe sich 10-20 Minuten lang ein - so lange wird gewartet, im
# Hintergrund. Schluessel und Geheimnis gehen nur in die Datenbank, nie ins Protokoll.
connect_frappe() {
  local file="${WEBSUITE_FRAPPE_KEY_FILE:-/run/frappe/websuite.json}" public waited=0
  if [ -n "${WEBSUITE_FRAPPE_PUBLIC_URL:-}" ]; then
    public="${WEBSUITE_FRAPPE_PUBLIC_URL%/}"
  elif [ -n "${WEBSUITE_FRAPPE_DOMAIN:-}" ]; then
    public="https://${WEBSUITE_FRAPPE_DOMAIN}"
  else
    public="http://localhost:${WEBSUITE_FRAPPE_PORT:-8095}"
  fi
  while [ ! -s "$file" ]; do
    [ "$waited" -eq 0 ] && say "$(m "warte auf den Schluessel von Frappe" "waiting for the key from Frappe") ($file)"
    if [ "$waited" -ge "${WEBSUITE_FRAPPE_WAIT:-3600}" ]; then
      say "$(m "kein Schluessel von Frappe - Verbindung unter Einstellungen → Verbindungen von Hand anlegen" "no key from Frappe - add the connection under Settings → Connections by hand")"
      return 0
    fi
    sleep 15
    waited=$((waited + 15))
  done
  manage frappe_connect --url "$WEBSUITE_FRAPPE_URL" --public-url "$public" --key-file "$file" \
    || say "$(m "Verbindung zu Frappe nicht angelegt (siehe oben)" "Connection to Frappe not created (see above)")"
}

# Mehrere Prozesse in einem Container: endet einer, enden alle (dann startet Docker neu).
PIDS=()
stop_all() { for pid in "${PIDS[@]}"; do kill -TERM "$pid" 2>/dev/null || true; done; wait || true; }
trap 'stop_all; exit 0' TERM INT
supervise() {
  local status=0
  wait -n || status=$?
  stop_all
  exit "$status"
}

cmd="${1:-web}"
[ $# -gt 0 ] && shift

case "$cmd" in
  web)
    echo web >"$ROLE_FILE"
    say "$(m "starte" "starting") ($PUBLIC_URL)"
    restore_packages build
    wait_for_db
    say "$(m "Datenbank wird aktualisiert" "Updating the database")"
    manage migrate --no-input -v 0
    caddy run --adapter caddyfile --config "$APP/products/websuite/docker/Caddyfile" &
    PIDS+=($!)
    gunicorn core.backend.config.wsgi:application --chdir "$APP" \
      --bind 127.0.0.1:8000 --workers "${WEBSUITE_WORKERS:-3}" --worker-class gthread \
      --threads "${WEBSUITE_THREADS:-4}" --timeout "${WEBSUITE_TIMEOUT:-120}" \
      --access-logfile - --error-logfile - &
    PIDS+=($!)
    watch_restart &
    PIDS+=($!)
    # Abgekoppelt (kein Kind dieser Shell): sein Ende beendet nicht den Container (supervise).
    [ -n "${WEBSUITE_FRAPPE_URL:-}" ] && (connect_frappe &)
    say "$(m "bereit auf Port 8080" "ready on port 8080")"
    supervise
    ;;
  scheduler)
    echo scheduler >"$ROLE_FILE"
    restore_packages
    wait_for_db
    say "$(m "Zeitplaene laufen" "schedules running")"
    manage run_schedules --loop &
    PIDS+=($!)
    echo "$!" >/tmp/websuite-scheduler.pid
    watch_restart &
    PIDS+=($!)
    supervise
    ;;
  migrate)
    wait_for_db
    manage migrate --no-input
    ;;
  manage)
    wait_for_db
    manage "$@"
    ;;
  shell)
    exec bash "$@"
    ;;
  *)
    fail "$(m "unbekannter Befehl" "unknown command"): $cmd (web, scheduler, migrate, manage, shell)"
    ;;
esac
