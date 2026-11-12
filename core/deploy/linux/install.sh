#!/usr/bin/env bash
#
# modulstack.app auf einem Debian-Server einrichten (ab Debian 13: Python 3.13, Caddy, PostgreSQL; Node
# kommt als Archiv von nodejs.org, siehe node.sh).
#
#   sudo ./install.sh --source <git-adresse-oder-pfad> --address websuite.example.org [--caddyfile /etc/caddy/Caddyfile]
#   sudo ./install.sh --source … --address :23817 --insecure-http      # ohne Domain, nur im eigenen Netz
#
# Optionen:
#   --source PFAD|URL   woher der Code kommt (git clone); Pflicht
#   --branch NAME       Zweig oder Tag (Vorgabe: main)
#   --address ADRESSE   Domain (HTTPS über Caddy) oder :PORT (HTTPS mit eigenem Zertifikat auf der IP)
#   --caddyfile DATEI   den Block dort eintragen, prüfen, Caddy neu laden; ohne: nur ausgeben
#   --frame-ancestors "URL …"  wer die App ausser ihr selbst einrahmen darf (https, etwa Libre Workspace)
#   --tls-internal      eigenes Zertifikat von Caddy (lokales Netz, z. B. int.de)
#   --insecure-http     ohne HTTPS (nur mit --address :PORT im eigenen Netz)
#   --product NAME      Produkt unter products/ (Vorgabe: das einzige dort)
#   --api-port PORT     Port von gunicorn auf 127.0.0.1 (Vorgabe: 8150)
#   --prebuilt DIR      Oberflaeche und Doku nicht hier bauen, sondern aus DIR/app und DIR/docs
#                       nehmen (auf einem anderen Rechner gebaut, gleicher Stand) - fuer Server mit
#                       wenig Speicher; `npm ci` braucht mehr als 2 GB
#   --channel KANAL     community (Vorgabe), business, beta oder alpha - der Kanal fuer Updates; beta nur
#                       fuer Testserver, alpha rein intern (Abzeichen, Warnung). Der alte Name release gilt weiter.
#                       Ohne Angabe bleibt, was gesetzt ist.
#   --license-key KEY   Business-Schluessel (wsb1.…) der Business Edition; ohne: Community Edition. Steht
#                       dann in der Prozessliste - besser --license-key-file oder die Umgebungsvariable
#                       MODULSTACK_LICENSE_KEY. Ein in der App eingetragener Schluessel geht vor.
#   --license-key-file DATEI   den Schluessel aus einer Datei lesen (erste Zeile)
#   --no-auto-updates   keine automatischen Sicherheitsupdates des Systems einschalten (sonst:
#                       unattended-upgrades, ausser Libre Workspace aktualisiert schon selbst)
#   --lang de|en        Sprache im Terminal (Vorgabe: MODULSTACK_LANG, sonst die der Shell, sonst
#                       Englisch); gemerkt als MODULSTACK_LANG fuer spaetere Updates
#
# Was es anlegt: Benutzer `modulstack`, Code unter /opt/modulstack, Daten unter
# /var/lib/modulstack, Einstellungen in /etc/modulstack/modulstack.env, Datenbank und Rolle
# `modulstack` in PostgreSQL, die Dienste modulstack und modulstack-schedules. Ein zweiter Aufruf
# behaelt Datenbank, Geheimnisse und Daten. Doku: docs/backend/betrieb.md.

set -euo pipefail

SOURCE=""; BRANCH="main"; ADDRESS=""; CADDYFILE=""; TLS=""; INSECURE=0; FRAME_ANCESTORS=""
PRODUCT=""; API_PORT="8150"; PREBUILT=""; CHANNEL="-"; AUTO_UPDATES=1
# Der Business-Schluessel: "-" = nichts angegeben (es bleibt, was gesetzt ist), sonst der Wert.
LICENSE_KEY="${MODULSTACK_LICENSE_KEY:--}"
APP=/opt/modulstack; HOME_DIR=/var/lib/modulstack; DATA=/var/lib/modulstack/data
ETC=/etc/modulstack; ENVFILE=/etc/modulstack/modulstack.env; USER_NAME=modulstack
HERE="$(cd "$(dirname "$0")" && pwd)"

while [ $# -gt 0 ]; do
  case "$1" in
    --source) SOURCE="$2"; shift 2 ;;
    --branch) BRANCH="$2"; shift 2 ;;
    --address) ADDRESS="$2"; shift 2 ;;
    --caddyfile) CADDYFILE="$2"; shift 2 ;;
    --frame-ancestors) FRAME_ANCESTORS="$2"; shift 2 ;;
    --tls-internal) TLS="tls internal"; shift ;;
    --insecure-http) INSECURE=1; shift ;;
    --product) PRODUCT="$2"; shift 2 ;;
    --api-port) API_PORT="$2"; shift 2 ;;
    --prebuilt) PREBUILT="$(cd "$2" && pwd)"; shift 2 ;;
    --channel) CHANNEL="$2"; shift 2 ;;
    --license-key) LICENSE_KEY="$2"; shift 2 ;;
    --license-key-file) LICENSE_KEY="$(head -n1 "$2" | tr -d '[:space:]')"; shift 2 ;;
    --no-auto-updates) AUTO_UPDATES=0; shift ;;
    --lang) MODULSTACK_LANG="$2"; shift 2 ;;
    -h|--help) sed -n '3,30p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown option / Unbekannte Option: $1" >&2; exit 2 ;;
  esac
done

# Sprache der Meldungen: --lang, sonst MODULSTACK_LANG (von get.sh/setup-modulstack oder aus der
# Einstellungsdatei), sonst die Shell; ohne Angabe Englisch.
[ -n "${MODULSTACK_LANG:-}" ] || MODULSTACK_LANG="$(sed -n 's/^MODULSTACK_LANG="\{0,1\}\([a-z]*\).*/\1/p' "$ENVFILE" 2>/dev/null | head -1 || true)"
case "${MODULSTACK_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in de*) MODULSTACK_LANG=de ;; *) MODULSTACK_LANG=en ;; esac
export MODULSTACK_LANG
m() { if [ "$MODULSTACK_LANG" = de ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }

say() { printf '\n→ %s\n' "$*"; }
fail() { echo "$(m Abbruch Aborted): $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || fail "$(m "bitte als root (sudo) aufrufen." "please run as root (sudo).")"
[ -n "$SOURCE" ] || fail "--source $(m fehlt. "is missing.")"
[ -n "$ADDRESS" ] || fail "--address $(m "fehlt (Domain oder :PORT)." "is missing (domain or :PORT).")"
if [ "$INSECURE" -eq 1 ] && [ "${ADDRESS#:}" = "$ADDRESS" ]; then
  fail "$(m "--insecure-http nur mit --address :PORT - eine Domain bekommt HTTPS." "--insecure-http only with --address :PORT - a domain gets HTTPS.")"
fi

if [ "${ADDRESS#:}" != "$ADDRESS" ]; then
  HOST_IP="$(hostname -I | awk '{print $1}')"
  if [ "$INSECURE" -eq 1 ]; then
    PUBLIC_URL="http://${HOST_IP}${ADDRESS}"; CADDY_ADDRESS="http://${ADDRESS}"
  else
    # Ohne Hostnamen kann Caddy kein Zertifikat ausstellen - die Adresse traegt die IP.
    PUBLIC_URL="https://${HOST_IP}${ADDRESS}"; CADDY_ADDRESS="https://${HOST_IP}${ADDRESS}"; TLS="${TLS:-tls internal}"
  fi
else
  PUBLIC_URL="https://${ADDRESS}"; CADDY_ADDRESS="${ADDRESS}"
fi

say "$(m Pakete Packages) (Python, PostgreSQL, Caddy, git)"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
# Node nicht aus Debian (einige hundert Pakete, zu alt) - siehe node.sh. Steht `nodejs` schon da,
# bleibt es: andere Programme koennen es brauchen.
apt-get install -y -qq python3 python3-venv postgresql caddy git sudo rsync openssl curl >/dev/null
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)' \
  || fail "$(python3 -V) $(m "ist zu alt - Django 6.1 braucht 3.12 (Debian 13)." "is too old - Django 6.1 needs 3.12 (Debian 13).")"

say "Node"
# shellcheck source=node.sh
. "$HERE/node.sh"
ensure_node || fail "$(m "Node liess sich nicht einrichten." "Node could not be set up.")"

say "$(m "Sicherheitsupdates des Systems" "System security updates")"
# shellcheck source=auto-updates.sh
. "$HERE/auto-updates.sh"
security_updates "$AUTO_UPDATES"

say "$(m "PostgreSQL starten" "Starting PostgreSQL")"
# Der Sammeldienst `postgresql` meldet „aktiv“, auch wenn kein Cluster laeuft (so auf einem
# Server mit Libre Workspace gesehen) - also jeden Cluster ausdruecklich starten und warten.
systemctl enable --quiet postgresql
pg_lsclusters --no-header | while read -r version cluster _; do
  systemctl enable --quiet "postgresql@${version}-${cluster}" 2>/dev/null || true
  pg_ctlcluster "$version" "$cluster" start 2>/dev/null || true
done
for _ in $(seq 1 30); do sudo -u postgres psql -tAc 'SELECT 1' >/dev/null 2>&1 && break; sleep 1; done
sudo -u postgres psql -tAc 'SELECT 1' >/dev/null 2>&1 || fail "$(m "PostgreSQL antwortet nicht (pg_lsclusters zeigt den Stand)." "PostgreSQL does not answer (pg_lsclusters shows its state).")"
# Der Port des PostgreSQL von Debian - nicht immer 5432: laeuft dort schon ein anderes (etwa in
# Docker), nimmt Debian 5433. psql findet es ueber den Socket, die WebSuite verbindet sich per TCP.
DB_PORT="$(sudo -u postgres psql -tAc 'SHOW port' 2>/dev/null | tr -dc 0-9)"
DB_PORT="${DB_PORT:-5432}"

say "$(m "Benutzer und Ordner" "User and folders")"
id "$USER_NAME" >/dev/null 2>&1 || useradd --system --home-dir "$HOME_DIR" --create-home --shell /usr/sbin/nologin "$USER_NAME"
# $HOME_DIR legt useradd an und gehoert dem Dienst - was darin entsteht, legt er selbst an.
install -d -o "$USER_NAME" -g "$USER_NAME" -m 750 "$HOME_DIR"
sudo -u "$USER_NAME" install -d -m 750 "$DATA" "$DATA/logs"
install -d -o root -g "$USER_NAME" -m 750 "$ETC"

if [ -n "$PREBUILT" ]; then
  [ -f "$PREBUILT/app/index.html" ] && [ -d "$PREBUILT/docs" ] || fail "--prebuilt: $PREBUILT/app/index.html $(m oder or) $PREBUILT/docs $(m fehlt. "is missing.")"
fi

say "$(m "Code nach" "Code to") $APP ($BRANCH)"
# Der Stand vor dem Update - scheitert der Bau, kommt er zurueck (siehe „Oberflaeche“).
OLD_COMMIT=""
if [ -d "$APP/.git" ]; then
  OLD_COMMIT="$(sudo -u "$USER_NAME" git -C "$APP" rev-parse HEAD 2>/dev/null || true)"
  # Die Quelle kann sich geaendert haben (neuer Schluessel, umgezogenes Repository).
  sudo -u "$USER_NAME" git -C "$APP" remote set-url origin "$SOURCE"
  sudo -u "$USER_NAME" git -C "$APP" fetch --quiet --tags origin
  sudo -u "$USER_NAME" git -c advice.detachedHead=false -C "$APP" checkout --quiet "$BRANCH"
  # Ein Zweig wird vorgespult, ein Tag steht schon richtig.
  if sudo -u "$USER_NAME" git -C "$APP" rev-parse --verify --quiet "origin/$BRANCH" >/dev/null; then
    sudo -u "$USER_NAME" git -C "$APP" merge --ff-only --quiet "origin/$BRANCH"
  fi
else
  install -d -o "$USER_NAME" -g "$USER_NAME" "$APP"
  sudo -u "$USER_NAME" git -c safe.directory='*' -c advice.detachedHead=false clone --quiet --branch "$BRANCH" "$SOURCE" "$APP"
fi
# Steckt ein Schluessel in der Quelle (privates Repository), liest ihn nur der Dienst-Benutzer.
sudo -u "$USER_NAME" chmod 600 "$APP/.git/config"

# Ein Wert aus der Einstellungsdatei, ohne Anfuehrungszeichen.
get_env() { [ -f "$ENVFILE" ] || return 0; sed -n "s/^$1=//p" "$ENVFILE" | head -1 | sed 's/^"\(.*\)"$/\1/'; }

say "$(m Datenbank Database)"
if [ -z "$(get_env MODULSTACK_DB_PASSWORD)" ]; then
  DB_PASSWORD="$(openssl rand -hex 24)"
  if sudo -u postgres psql -tAc "SELECT 1 FROM pg_roles WHERE rolname='$USER_NAME'" | grep -q 1; then
    sudo -u postgres psql -q -c "ALTER ROLE $USER_NAME WITH LOGIN PASSWORD '$DB_PASSWORD'"
  else
    sudo -u postgres psql -q -c "CREATE ROLE $USER_NAME WITH LOGIN PASSWORD '$DB_PASSWORD'"
  fi
else
  DB_PASSWORD="$(get_env MODULSTACK_DB_PASSWORD)"
fi
sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='$USER_NAME'" | grep -q 1 \
  || sudo -u postgres createdb -O "$USER_NAME" "$USER_NAME"

say "$(m Einstellungen Settings) ($ENVFILE)"
SECRET="$(get_env MODULSTACK_SECRET_KEY)"
[ -n "$SECRET" ] || SECRET="$(openssl rand -hex 48)"
# Was schon drinsteht und nicht von hier kommt (OIDC, SMTP, Libre Workspace …), bleibt erhalten.
# Wer die App einrahmen darf (Clickjacking): die Angabe, sonst was schon galt.
FRAME_ANCESTORS="${FRAME_ANCESTORS:-$(get_env MODULSTACK_FRAME_ANCESTORS)}"
KEEP="$(grep -v -E '^(MODULSTACK_(ENV|SECRET_KEY|PUBLIC_URL|INSECURE_HTTP|DATA_DIR|DOCS_DIR|PRODUCT|DB_[A-Z]+|API_PORT|RESTART_CMD|RESTART_FILE|ROOT|LANG|FRAME_ANCESTORS)|VITE_MODULSTACK_PRODUCT|DJANGO_SETTINGS_MODULE)=' "$ENVFILE" 2>/dev/null || true)"
umask 027
cat >"$ENVFILE" <<ENV
# modulstack.app - geschrieben von core/deploy/linux/install.sh. Eigene Zeilen unten bleiben beim
# naechsten Aufruf erhalten. Werte in Anfuehrungszeichen: systemd und die Shell lesen die Datei.
MODULSTACK_ENV="prod"
MODULSTACK_SECRET_KEY="$SECRET"
MODULSTACK_PUBLIC_URL="$PUBLIC_URL"
MODULSTACK_INSECURE_HTTP="$INSECURE"
MODULSTACK_DATA_DIR="$DATA"
MODULSTACK_DOCS_DIR="$APP/build/docs"
MODULSTACK_PRODUCT="$PRODUCT"
# Dasselbe fuer den Bau der Oberflaeche (src/modules.ts) - mit mehreren Produkten unter products/ Pflicht.
VITE_MODULSTACK_PRODUCT="$PRODUCT"
MODULSTACK_ROOT="$APP"
MODULSTACK_API_PORT="$API_PORT"
MODULSTACK_FRAME_ANCESTORS="$FRAME_ANCESTORS"
MODULSTACK_DB_NAME="$USER_NAME"
MODULSTACK_DB_USER="$USER_NAME"
MODULSTACK_DB_PASSWORD="$DB_PASSWORD"
MODULSTACK_DB_HOST="localhost"
MODULSTACK_DB_PORT="$DB_PORT"
MODULSTACK_RESTART_FILE="$DATA/restart-request"
MODULSTACK_LANG="$MODULSTACK_LANG"
DJANGO_SETTINGS_MODULE="core.backend.config.settings"
$KEEP
ENV
# Der Kanal fuer Updates (MODULSTACK_UPDATE_CHANNEL); nur Alpha zeigt ein Abzeichen (MODULSTACK_CHANNEL).
if [ "$CHANNEL" != "-" ]; then
  case "$CHANNEL" in release|"") CHANNEL=community ;; alpha|beta|business|community) ;;
    *) fail "--channel: alpha, beta, business oder community" ;; esac
  sed -i -e '/^MODULSTACK_CHANNEL=/d' -e '/^MODULSTACK_UPDATE_CHANNEL=/d' "$ENVFILE"
  echo "MODULSTACK_UPDATE_CHANNEL=\"$CHANNEL\"" >>"$ENVFILE"
  [ "$CHANNEL" = alpha ] && echo "MODULSTACK_CHANNEL=\"alpha\"" >>"$ENVFILE"
fi
# Der Business-Schluessel (MODULSTACK_LICENSE_KEY): ein Geheimnis - nur in dieser Datei (640), nie ausgegeben.
# Die Edition prueft der Server selbst (platform/edition.py); ein ungueltiger Schluessel macht ihn zu Community.
if [ "$LICENSE_KEY" != "-" ]; then
  sed -i '/^MODULSTACK_LICENSE_KEY=/d' "$ENVFILE"
  if [ -n "$LICENSE_KEY" ]; then
    case "$LICENSE_KEY" in *[!A-Za-z0-9._-]*) fail "$(m "Der Schluessel enthaelt unzulaessige Zeichen." "The key contains invalid characters.")" ;; esac
    printf 'MODULSTACK_LICENSE_KEY="%s"\n' "$LICENSE_KEY" >>"$ENVFILE"
  fi
fi
chown root:"$USER_NAME" "$ENVFILE"; chmod 640 "$ENVFILE"
umask 022

# Ein Befehl als `modulstack`, mit den Einstellungen in der Umgebung.
run_as() { sudo -u "$USER_NAME" bash -c 'set -a; . /etc/modulstack/modulstack.env; set +a; exec "$@"' _ "$@"; }
# Alles im Baum des Dienst-Benutzers ($APP, $DATA) tut der Dienst-Benutzer selbst - auch das Oeffnen
# von Log-Dateien. Schriebe root dort, koennte ein uebernommener Dienst vorher einen symbolischen
# Link legen, und root ueberschriebe dessen Ziel (Sicherheits-Review w3 vom 21.10.2026, F1).
as_user() { sudo -u "$USER_NAME" "$@"; }
# Befehl mit Einstellungen als Dienst-Benutzer; Ausgabe in eine Datei, die erst der Dienst oeffnet.
run_logged() {
  local log="$1"; shift
  sudo -u "$USER_NAME" bash -c 'set -a; . /etc/modulstack/modulstack.env; set +a; log="$1"; shift; exec "$@" >"$log" 2>&1' _ "$log" "$@"
}
# Dateien von aussen (--prebuilt) in den Baum des Dienstes: root kopiert nur in einen eigenen,
# frischen Ordner, hinein in $APP kopiert der Dienst-Benutzer.
stage_copy() {
  local src="$1" dst="$2" stage rc
  stage="$(mktemp -d)"
  cp -r "$src" "$stage/inhalt" && chown -R "$USER_NAME:$USER_NAME" "$stage/inhalt" && chmod 755 "$stage" \
    && sudo -u "$USER_NAME" cp -r "$stage/inhalt" "$dst"
  rc=$?
  rm -rf "$stage"
  return $rc
}


say "Python-Pakete"
[ -x "$APP/.venv/bin/python" ] || sudo -u "$USER_NAME" python3 -m venv "$APP/.venv"
sudo -u "$USER_NAME" "$APP/.venv/bin/pip" install -q --upgrade pip
# Mit Hashes (requirements.txt erzeugt `npm run pip:lock`): ein auf PyPI veraendertes Paket wird nicht installiert.
sudo -u "$USER_NAME" "$APP/.venv/bin/pip" install -q --require-hashes -r "$APP/core/backend/requirements.txt"

# Der Rust-Teil des Core (`core/native/`): das Paket fuer diese Architektur aus DIR/native, wenn es da
# ist. Fehlt es oder scheitert die Installation, laeuft der Core in Python weiter (`core.backend.native`) -
# darum bricht das hier nichts ab.
install_native() {
  local dir="$1" arch wheel
  case "$(uname -m)" in x86_64|amd64) arch=x86_64 ;; aarch64|arm64) arch=aarch64 ;; *) return 0 ;; esac
  wheel="$(ls "$dir"/native/modulstack_native-*manylinux*_"$arch".whl 2>/dev/null | head -1 || true)"
  [ -n "$wheel" ] || return 0
  as_user "$APP/.venv/bin/pip" install -q --no-deps --force-reinstall "$wheel" \
    || echo "$(m "Rust-Teil nicht installiert - es laeuft in Python weiter." "Rust part not installed - running in Python.")" >&2
}
[ -n "$PREBUILT" ] && install_native "$PREBUILT"

# Die Doku-Konfiguration des Produkts (products/<name>/mkdocs.yml), sonst die des Core. Ohne Angabe
# das einzige Produkt mit Doku - wie `resolve_product` in der App.
docs_config() {
  local product="${1:-}" found=()
  if [ -n "$product" ] && [ -f "$APP/products/$product/mkdocs.yml" ]; then echo "products/$product/mkdocs.yml"; return; fi
  for f in "$APP"/products/*/mkdocs.yml; do [ -f "$f" ] && found+=("${f#"$APP"/}"); done
  if [ "${#found[@]}" -eq 1 ]; then echo "${found[0]}"; else echo core/mkdocs.yml; fi
}
# Gebaut wird daneben (`build/app-next`, `build/docs-next`); erst wenn alles steht, wird getauscht.
# Scheitert der Bau, kommt der alte Code zurueck - neuer Code mit alter Oberflaeche liefe nicht.
build_failed() {
  as_user rm -rf "$APP/build/app-next" "$APP/build/docs-next"
  if [ -n "$OLD_COMMIT" ]; then
    sudo -u "$USER_NAME" git -C "$APP" reset --quiet --hard "$OLD_COMMIT"
    fail "$1 - $(m "der vorige Stand ($OLD_COMMIT) ist zurueck, es laeuft weiter wie vorher." "the previous version ($OLD_COMMIT) is back, everything runs as before.")"
  fi
  fail "$1"
}
as_user mkdir -p "$APP/build"
as_user rm -rf "$APP/build/app-next" "$APP/build/docs-next"
if [ -n "$PREBUILT" ]; then
  say "$(m "Oberflaeche und Doku aus" "Interface and docs from") $PREBUILT"
  stage_copy "$PREBUILT/app" "$APP/build/app-next" && stage_copy "$PREBUILT/docs" "$APP/build/docs-next" \
    || build_failed "$(m "Kopieren aus $PREBUILT gescheitert" "Copying from $PREBUILT failed")"
else
  say "$(m "Oberflaeche bauen (npm) - dauert ein paar Minuten" "Building the interface (npm) - takes a few minutes")"
  (cd "$APP" && sudo -u "$USER_NAME" env HOME="$HOME_DIR" PATH="$NODE_BIN:$PATH" npm ci --silent --no-audit --no-fund) \
    || build_failed "$(m "npm ci gescheitert (zu wenig Speicher? dann mit --prebuilt)" "npm ci failed (not enough memory? then use --prebuilt)")"
  (cd "$APP" && run_logged "$DATA/logs/build.log" env HOME="$HOME_DIR" PATH="$NODE_BIN:$PATH" MODULSTACK_BUILD_DIR="$APP/build/app-next" \
    npm run build --silent) || build_failed "$(m "Bau gescheitert, siehe" "Build failed, see") $DATA/logs/build.log"
  (cd "$APP" && run_logged "$DATA/logs/docs.log" "$APP/.venv/bin/mkdocs" build -q -f "$(docs_config "$PRODUCT")" -d "$APP/build/docs-next") \
    || m "Die Doku liess sich nicht bauen (siehe $DATA/logs/docs.log) - die App laeuft trotzdem.
" "The docs could not be built (see $DATA/logs/docs.log) - the app runs anyway.
"
fi
# Tauschen: erst jetzt sieht der Server den neuen Stand.
as_user bash -c 'rm -rf "$1/app" && mv "$1/app-next" "$1/app"' _ "$APP/build"
as_user bash -c 'if [ -d "$1/docs-next" ]; then rm -rf "$1/docs" && mv "$1/docs-next" "$1/docs"; fi' _ "$APP/build"

say "$(m "Datenbank einrichten, Dateien sammeln" "Setting up the database, collecting files")"
(cd "$APP" && run_as "$APP/.venv/bin/python" core/backend/manage.py migrate --no-input)
(cd "$APP" && run_as "$APP/.venv/bin/python" core/backend/manage.py collectstatic --no-input -v 0)

say "$(m Dienste Services)"
install -m 644 "$HERE/modulstack.service" "$HERE/modulstack-schedules.service" /etc/systemd/system/
# Nach dem Installieren eines Moduls startet die App ueber $DATA/restart-request neu (Unit
# modulstack-restart.path, eingerichtet von modulstack-update --setup-units) - ohne sudo.
node_for_services
systemctl daemon-reload
systemctl enable --quiet modulstack.service modulstack-schedules.service
systemctl restart modulstack.service modulstack-schedules.service

say "Caddy"
# HSTS nur mit HTTPS - ein Browser, der es einmal sah, ruft die Adresse nie mehr ohne auf.
HSTS='Strict-Transport-Security "max-age=31536000"'
if [ "$INSECURE" -eq 1 ]; then HSTS=""; fi
# Wer die App einrahmen darf: nur sie selbst und die genannten Adressen (Libre Workspace bettet sie in sein
# Portal ein, setup-modulstack nennt dessen Domain). Jede Angabe gegen eine enge Regel - nichts davon wird zu
# Caddy-Syntax; was nicht passt, faellt mit Hinweis weg.
FRAME="'self'"
set -f  # `https://*.example.org` ist eine Adresse, kein Muster fuer Dateien
for origin in $FRAME_ANCESTORS; do
  if [[ "$origin" =~ ^https://(\*\.)?[a-z0-9]([a-z0-9.-]{0,251}[a-z0-9])?(:[0-9]{1,5})?$ ]]; then FRAME="$FRAME $origin"
  else echo "$(m "Uebergangen (keine https-Adresse)" "Skipped (not an https address)"): $origin" >&2; fi
done
set +f
BLOCK="$(sed -e "s#@@ADDRESS@@#$CADDY_ADDRESS#" -e "s#@@TLS@@#$TLS#" -e "s#@@API_PORT@@#$API_PORT#" -e "s#@@HSTS@@#$HSTS#" \
  -e "s#@@FRAME_ANCESTORS@@#$FRAME#" \
  -e "s#@@DATA@@#$DATA#g" -e "s#@@APP@@#$APP#g" "$HERE/Caddyfile.snippet")"
# Seiten, die nie eingebettet werden (Core 1.3.8): aus den module.json der Module unter $APP - nur gelesen,
# jeder Pfad gegen eine enge Regel geprueft (never_embedded.py).
BLOCK="$(printf '%s\n' "$BLOCK" | python3 -I "$HERE/never_embedded.py" "$APP")" \
  || fail "$(m "Die Regel fuer eingebettete Seiten liess sich nicht schreiben" "Could not write the rule for embedded pages") (never_embedded.py)."
if [ -n "$CADDYFILE" ]; then
  cp "$CADDYFILE" "$CADDYFILE.vor-modulstack"
  # Einen alten Block (zwischen den Markierungen) ersetzen, sonst anhaengen.
  python3 - "$CADDYFILE" "$BLOCK" <<'PY'
import re, sys
path, block = sys.argv[1], sys.argv[2]
text = open(path).read()
pattern = re.compile(r"# >>> modulstack.*?# <<< modulstack\n?", re.S)
text = pattern.sub(lambda m: block + "\n", text) if pattern.search(text) else text.rstrip("\n") + "\n\n" + block + "\n"
open(path, "w").write(text)
PY
  # Caddy liest die Dateien als eigener Benutzer - in der Gruppe `modulstack`. Eine neue
  # Gruppe sieht Caddy erst nach einem Neustart, nicht nach `reload`.
  RESTART_CADDY=0
  if ! id -nG caddy | tr ' ' '\n' | grep -qx "$USER_NAME"; then
    usermod -a -G "$USER_NAME" caddy; RESTART_CADDY=1
  fi
  as_user chmod 750 "$APP"; as_user chmod -R g+rX "$APP/build" "$DATA/static"; as_user install -d -m 750 "$DATA/media"
  if caddy validate --config "$CADDYFILE" --adapter caddyfile >/dev/null 2>&1; then
    # Libre Workspace betreibt Caddy als `caddy-api` (`caddy run --resume`), sonst laeuft `caddy`.
    # Den laufenden Dienst nehmen - startete man den anderen, stritten sich beide um die Ports.
    # Neu geladen wird ueber die Schnittstelle von Caddy, das geht bei beiden.
    CADDY_UNIT=caddy
    if systemctl is-active --quiet caddy-api; then CADDY_UNIT=caddy-api; fi
    if [ "$RESTART_CADDY" -eq 1 ] || ! systemctl is-active --quiet "$CADDY_UNIT"; then
      systemctl restart "$CADDY_UNIT"; sleep 2
    fi
    caddy reload --config "$CADDYFILE" --adapter caddyfile >/dev/null 2>&1 \
      || fail "$(m "Caddy hat die Konfiguration nicht uebernommen" "Caddy did not accept the configuration") (caddy reload --config $CADDYFILE)."
  else
    cp "$CADDYFILE.vor-modulstack" "$CADDYFILE"
    caddy validate --config "$CADDYFILE" --adapter caddyfile || true
    fail "$(m "Der Caddy-Block passt nicht - die alte Datei ist zurueck." "The Caddy block does not fit - the old file is back.")"
  fi
else
  m "Diesen Block in die Caddy-Konfiguration eintragen:" "Add this block to the Caddy configuration:"; echo; echo; echo "$BLOCK"
fi

# Die Firewall: mit einer Adresse wie :23817 (ohne Domain, etwa neben Libre Workspace) den Port freigeben,
# wenn ufw laeuft - Libre Workspace schaltet ufw ein und laesst nur 80, 443, 22 und das Portal durch.
# Gefunden am 6.11.2026 im Ende-zu-Ende-Test des Add-ons. uninstall.sh nimmt die Regel wieder weg.
if [ "${ADDRESS#:}" != "$ADDRESS" ] && command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q '^Status: active'; then
  ufw allow "${ADDRESS#:}/tcp" comment 'WebSuite' >/dev/null \
    && echo "Firewall: ${ADDRESS#:}/tcp $(m freigegeben opened)." \
    || echo "Firewall: ${ADDRESS#:}/tcp $(m "nicht freigegeben - von Hand: ufw allow" "not opened - by hand: ufw allow") ${ADDRESS#:}/tcp" >&2
fi

# Das Update-Skript laeuft als root - es darf deshalb nicht in $APP liegen, das dem Dienst-Benutzer
# gehoert: ein uebernommener Django-Prozess oder ein Modul aus dem Store koennte es sonst umschreiben,
# und beim naechsten Update fuehrte root den Code aus (Sicherheits-Review 21.10.2026). Die Kopie
# kommt aus dem Ordner, aus dem dieses Skript gerade laeuft - nicht aus $APP.
install -o root -g root -m 755 "$HERE/update.sh" /usr/local/sbin/modulstack-update
# Was update.sh einbindet, ebenso root-eigen daneben.
install -d -o root -g root -m 755 /usr/local/lib/modulstack
install -o root -g root -m 644 "$HERE/node.sh" /usr/local/lib/modulstack/node.sh
install -o root -g root -m 644 "$HERE/../../backend/platform/channels.py" /usr/local/lib/modulstack/channels.py
# Wem der Server bei Releases vertraut (Signatur, Zweck websuite-release) - root-eigen, nie aus $APP gelesen.
install -o root -g root -m 644 "$HERE/../../keys/allowed_signers" /usr/local/lib/modulstack/allowed_signers
# Das Programm des Update-Dienstes (Rust, `core/native/modulstack_update/`) aus dem vorgebauten Paket,
# passend zur Architektur. Fehlt es oder antwortet es nicht, nimmt update.sh die Python-Fassung.
install_update_tool() {
  local dir="$1" lib="$2" arch
  case "$(uname -m)" in x86_64|amd64) arch=x86_64 ;; aarch64|arm64) arch=aarch64 ;; *) return 0 ;; esac
  [ -f "$dir/native/modulstack-update-tool-$arch" ] || return 0
  install -o root -g root -m 755 "$dir/native/modulstack-update-tool-$arch" "$lib/modulstack-update-tool"
  if ! "$lib/modulstack-update-tool" version >/dev/null 2>&1; then
    rm -f "$lib/modulstack-update-tool"
    echo "$(m "Programm des Update-Dienstes laeuft hier nicht - es nimmt Python." "Update service program does not run here - using Python.")" >&2
  fi
}
[ -n "$PREBUILT" ] && install_update_tool "$PREBUILT" /usr/local/lib/modulstack
# Updates aus der App (Einstellungen → Updates) und nachts - die Units schreibt modulstack-update.
/usr/local/sbin/modulstack-update --setup-units
m "Update kuenftig mit: sudo modulstack-update --channel (oder in der App: Einstellungen → Updates)" "Update from now on with: sudo modulstack-update --channel (or in the app: Settings → Updates)"; echo

say "$(m Fertig Done): $PUBLIC_URL"
m "Beim ersten Aufruf fuehrt die Einrichtung durch Sprache, Lizenz und das erste Konto." "On first visit, the setup guides you through language, licence and the first account."; echo
