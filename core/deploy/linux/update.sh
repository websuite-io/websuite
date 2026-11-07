#!/usr/bin/env bash
#
# modulstack.app auf dem Server aktualisieren - eingerichtet mit install.sh.
#
#   sudo modulstack-update --channel          neueste Version des eigenen Kanals (Paket aus dem Release)
#   sudo modulstack-update [zweig-oder-tag] [--prebuilt DIR]    von Hand, aus Git (wie bisher)
#   sudo modulstack-update --setup-units      die systemd-Units fuer App, Nacht, Neustart und Haertung
#   --lang de|en    Sprache der Meldungen (Vorgabe: MODULSTACK_LANG aus der Einstellungsdatei)
#
# Eingerichtet von install.sh als root-eigene Kopie unter /usr/local/sbin. Aus /opt/modulstack
# heraus laeuft es nicht: der Ordner gehoert dem Dienst-Benutzer, ein Skript darin, das root
# ausfuehrt, waere eine Tuer von `modulstack` zu root. Aus demselben Grund liegen node.sh,
# channels.py und das Programm modulstack-update-tool (Rust, `core/native/modulstack_update/`) als
# root-eigene Kopien unter /usr/local/lib/modulstack. Was root an fremden Daten liest (Tags, den Auftrag
# der App, den letzten Stand), liest das Programm; fehlt es, die Python-Fassung wie bisher.
#
# **Kanal** (`docs/roadmap/v1-3/kanaele.md`): die App schreibt Kanal und „automatisch“ nach
# $DATA/update.json und einen Auftrag nach $DATA/update-request; `--request` (Unit .path) und
# `--auto` (Unit .timer, nachts) starten von dort. Ist die neueste Version des Kanals nicht neuer
# als die laufende, geschieht nichts - so wartet ein Wechsel nach unten. Sonst: Paket laden und
# pruefen (Dienst-Benutzer), Datenbank sichern, Code zum Tag, tauschen, migrieren, neu starten;
# antwortet der Server danach nicht, kommen Code, Oberflaeche und Datenbank zurueck. Der Stand
# steht in $STATE/status.json, fuer die App lesbar.
#
# **Von Hand** holt den Code (nur vorspulen), baut die Oberflaeche (oder nimmt `--prebuilt DIR`:
# DIR/app und DIR/docs, auf einem anderen Rechner gebaut), migriert und startet neu.

set -euo pipefail

APP=/opt/modulstack; DATA=/var/lib/modulstack/data; USER_NAME=modulstack; HOME_DIR=/var/lib/modulstack
ENVFILE=/etc/modulstack/modulstack.env; LIB=/usr/local/lib/modulstack
STATE=/var/lib/modulstack-update; BACKUPS=/var/backups/modulstack
ASSET=websuite-prebuilt.tar.gz
REF=""; PREBUILT=""; MODE=manual; TRIGGER=manual
while [ $# -gt 0 ]; do
  case "$1" in
    --prebuilt) PREBUILT="$(cd "$2" && pwd)"; shift 2 ;;
    --channel) MODE=channel; shift ;;
    --request) MODE=channel; TRIGGER=request; shift ;;
    --auto) MODE=channel; TRIGGER=auto; shift ;;
    --setup-units) MODE=units; shift ;;
    --lang) MODULSTACK_LANG="$2"; shift 2 ;;
    -h|--help) sed -n '3,26p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    -*) echo "Unknown option / Unbekannte Option: $1" >&2; exit 2 ;;
    *) REF="$1"; shift ;;
  esac
done

# Sprache der Meldungen: --lang, sonst MODULSTACK_LANG aus der Einstellungsdatei (root-eigen; nachts
# laeuft dieses Skript ohne Shell), sonst die Shell; ohne Angabe Englisch.
[ -n "${MODULSTACK_LANG:-}" ] || MODULSTACK_LANG="$(sed -n 's/^MODULSTACK_LANG="\{0,1\}\([a-z]*\).*/\1/p' "$ENVFILE" 2>/dev/null | head -1 || true)"
case "${MODULSTACK_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in de*) MODULSTACK_LANG=de ;; *) MODULSTACK_LANG=en ;; esac
export MODULSTACK_LANG
m() { if [ "$MODULSTACK_LANG" = de ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }

[ "$(id -u)" -eq 0 ] || { echo "$(m "Bitte als root (sudo) aufrufen." "Please run as root (sudo).")" >&2; exit 1; }

# Nur aus Dateien, die root gehoeren und die sonst niemand schreiben darf - also nicht aus $APP.
root_owned() { [ -f "$1" ] && [ "$(stat -c %u "$1")" = 0 ] && [ -z "$(find "$1" -perm /022 2>/dev/null)" ]; }
SELF="$(readlink -f "$0")"
if ! root_owned "$SELF" || [ "${SELF#"$APP"/}" != "$SELF" ]; then
  echo "$(m "Dieses Skript laeuft als root nur aus einer root-eigenen Kopie" "As root this script only runs from a root-owned copy"): sudo modulstack-update" >&2
  echo "($(m "Fehlt sie: install.sh aus einem eigenen Checkout erneut ausfuehren." "If it is missing: run install.sh again from a checkout of your own."))" >&2
  exit 1
fi

if [ "$MODE" = units ]; then
  # Die Units schreibt dieses Skript selbst - keine Unit-Datei aus dem Baum des Dienstes.
  install -d -o root -g "$USER_NAME" -m 750 "$STATE"
  cat >/etc/systemd/system/modulstack-update-request.service <<UNIT
# Geschrieben von modulstack-update --setup-units: ein Auftrag aus der App (Einstellungen → Updates).
[Unit]
Description=modulstack.app aktualisieren (Auftrag aus der App)
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/modulstack-update --request
StandardOutput=append:$STATE/update.log
StandardError=append:$STATE/update.log
UNIT
  cat >/etc/systemd/system/modulstack-update-request.path <<UNIT
[Unit]
Description=modulstack.app: auf einen Update-Auftrag der App warten
[Path]
PathExists=$DATA/update-request
Unit=modulstack-update-request.service
[Install]
WantedBy=multi-user.target
UNIT
  cat >/etc/systemd/system/modulstack-update-auto.service <<UNIT
# Geschrieben von modulstack-update --setup-units: nachts, wenn „automatisch“ an ist.
[Unit]
Description=modulstack.app aktualisieren (nachts)
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/modulstack-update --auto
StandardOutput=append:$STATE/update.log
StandardError=append:$STATE/update.log
UNIT
  cat >/etc/systemd/system/modulstack-update-auto.timer <<UNIT
[Unit]
Description=modulstack.app: nachts nach Updates sehen
[Timer]
OnCalendar=*-*-* 03:30
RandomizedDelaySec=30min
Persistent=true
[Install]
WantedBy=timers.target
UNIT
  # Neustart nach dem Installieren eines Moduls: die App schreibt $DATA/restart-request, root startet
  # neu. Frueher erlaubte eine sudo-Regel der App `systemctl restart` - ohne sie laufen die Dienste
  # mit NoNewPrivileges (Sicherheits-Review vom 22.10.2026). root liest und schreibt die Datei nie.
  cat >/etc/systemd/system/modulstack-restart.service <<UNIT
# Geschrieben von modulstack-update --setup-units: Neustart auf Wunsch der App (Modul installiert).
[Unit]
Description=modulstack.app neu starten (Auftrag aus der App)
[Service]
Type=oneshot
ExecStart=/usr/bin/systemctl restart modulstack.service modulstack-schedules.service
UNIT
  cat >/etc/systemd/system/modulstack-restart.path <<UNIT
[Unit]
Description=modulstack.app: auf einen Neustart-Auftrag der App warten
[Path]
PathChanged=$DATA/restart-request
Unit=modulstack-restart.service
[Install]
WantedBy=multi-user.target
UNIT
  # Haertung der beiden Dienste - als Drop-in, das nur dieses root-eigene Skript schreibt. Schreiben
  # duerfen sie nur in ihren Baum und ihre Daten; kein Weg zu mehr Rechten (setuid, sudo).
  for unit in modulstack modulstack-schedules; do
    install -d -o root -g root -m 755 "/etc/systemd/system/$unit.service.d"
    cat >"/etc/systemd/system/$unit.service.d/haertung.conf" <<UNIT
# Geschrieben von modulstack-update --setup-units (Sicherheits-Review vom 22.10.2026).
# Abschalten zur Fehlersuche: diese Datei loeschen, dann systemctl daemon-reload und restart.
[Service]
NoNewPrivileges=yes
ProtectSystem=strict
ReadWritePaths=$APP $HOME_DIR
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectKernelLogs=yes
ProtectControlGroups=yes
ProtectClock=yes
ProtectHostname=yes
RestrictSUIDSGID=yes
RestrictRealtime=yes
RestrictNamespaces=yes
LockPersonality=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6
SystemCallArchitectures=native
UMask=0027
UNIT
  done
  # Die App startet ab jetzt ueber die Datei neu, nicht mehr mit sudo.
  if [ -f "$ENVFILE" ]; then
    sed -i -e '/^MODULSTACK_RESTART_CMD=/d' -e '/^MODULSTACK_RESTART_FILE=/d' "$ENVFILE"
    echo "MODULSTACK_RESTART_FILE=\"$DATA/restart-request\"" >>"$ENVFILE"
  fi
  rm -f /etc/sudoers.d/modulstack
  systemctl daemon-reload
  systemctl enable --quiet --now modulstack-update-request.path modulstack-update-auto.timer modulstack-restart.path
  systemctl try-restart modulstack.service modulstack-schedules.service
  echo "  ✓ $(m "Updates aus der App und nachts, Neustart ohne sudo, Haertung der Dienste eingerichtet" "Updates from the app and at night, restart without sudo, service hardening set up")"
  exit 0
fi

[ -d "$APP/.git" ] || { echo "$(m "Keine Installation unter $APP - erst install.sh." "No installation in $APP - run install.sh first.")" >&2; exit 1; }
for lib in node.sh channels.py; do
  if ! root_owned "$LIB/$lib"; then
    echo "$LIB/$lib $(m "fehlt (aeltere Installation). Pruefen und uebernehmen:" "is missing (older installation). Check and install it:")" >&2
    src="$APP/core/deploy/linux/$lib"; [ "$lib" = channels.py ] && src="$APP/core/backend/platform/channels.py"
    echo "  less $src" >&2
    echo "  sudo install -D -o root -g root -m 644 $src $LIB/$lib" >&2
    exit 1
  fi
done
# shellcheck source=node.sh
. "$LIB/node.sh"

# Nur einer zur Zeit - App, Nacht und Hand koennen sich sonst kreuzen.
exec 9>/run/modulstack-update.lock
flock -n 9 || { echo "$(m "Ein Update laeuft schon." "An update is already running.")" >&2; exit 1; }

say() { printf '\n→ %s\n' "$*"; }
get_env() { sed -n "s/^$1=//p" "$ENVFILE" | head -1 | sed 's/^"\(.*\)"$/\1/'; }

# Das Programm des Update-Dienstes (Rust) - nur root-eigen, nur wenn es antwortet, und nicht mit
# MODULSTACK_NATIVE=0 in der Einstellungsdatei (Rueckweg, solange es neu ist).
TOOL=""
if root_owned "$LIB/modulstack-update-tool" && [ "$(get_env MODULSTACK_NATIVE)" != 0 ] \
  && "$LIB/modulstack-update-tool" version >/dev/null 2>&1; then
  TOOL="$LIB/modulstack-update-tool"
fi
channels() { if [ -n "$TOOL" ]; then "$TOOL" channels "$@"; else python3 -I "$LIB/channels.py" "$@"; fi; }
run_as() { sudo -u "$USER_NAME" bash -c 'set -a; . /etc/modulstack/modulstack.env; set +a; exec "$@"' _ "$@"; }
# Alles im Baum des Dienst-Benutzers ($APP, $DATA) tut der Dienst-Benutzer selbst - auch das Oeffnen
# von Log-Dateien. Schriebe root dort, koennte ein uebernommener Dienst vorher einen symbolischen
# Link legen, und root ueberschriebe dessen Ziel (Sicherheits-Review w3 vom 21.10.2026, F1).
as_user() { sudo -u "$USER_NAME" "$@"; }
ugit() { sudo -u "$USER_NAME" git -c advice.detachedHead=false -C "$APP" "$@"; }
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

# Der Stand fuer die App: $STATE gehoert root, die App liest nur (Gruppe).
CHANNEL=""; RUNNING=""; TARGET=""
status() {
  install -d -o root -g "$USER_NAME" -m 750 "$STATE"
  if [ -n "$TOOL" ]; then
    "$TOOL" status "$STATE/status.json" "$1" "$2" "$CHANNEL" "$RUNNING" "$TARGET" "$TRIGGER" "$(scripts_outdated)"
  else
  python3 -I - "$STATE/status.json" "$1" "$2" "$CHANNEL" "$RUNNING" "$TARGET" "$TRIGGER" "$(scripts_outdated)" <<'PY'
import json, os, sys, datetime
path, state, message, channel, running, target, trigger, outdated = sys.argv[1:]
data = {"state": state, "message": message, "channel": channel, "running": running, "target": target,
        "trigger": trigger, "scripts_outdated": outdated == "1",
        "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
tmp = path + ".neu"
with open(tmp, "w") as f:
    json.dump(data, f)
os.replace(tmp, path)
PY
  fi
  chgrp "$USER_NAME" "$STATE/status.json"; chmod 640 "$STATE/status.json"
  echo "[$(date -Is)] $1: $2"
}
# Haben sich die root-eigenen Skripte im Code geaendert? Uebernommen werden sie nie still. Verglichen
# wird als Dienst-Benutzer und mit Zeitlimit: eine FIFO in $APP haelt sonst root an.
scripts_outdated() {
  if timeout 10 sudo -u "$USER_NAME" bash -c 'cmp -s "$1" "$2" && cmp -s "$3" "$4" && cmp -s "$5" "$6"' _ \
    "$SELF" "$APP/core/deploy/linux/update.sh" "$LIB/node.sh" "$APP/core/deploy/linux/node.sh" \
    "$LIB/channels.py" "$APP/core/backend/platform/channels.py"; then echo 0; else echo 1; fi
}

OLD_COMMIT="$(ugit rev-parse HEAD)"
DUMP=""

if [ "$MODE" = channel ]; then
  # Was die App will - gelesen vom Dienst-Benutzer, geprueft hier (nur bekannte Werte).
  [ "$TRIGGER" = request ] && as_user rm -f "$DATA/update-request"
  read_request() { if [ -n "$TOOL" ]; then "$TOOL" request; else python3 -I -c "$1"; fi; }
  read -r WANT_CHANNEL WANT_AUTO WANT_HOLD < <(timeout 5 sudo -u "$USER_NAME" head -c 4096 "$DATA/update.json" 2>/dev/null | read_request '
import json, sys
try:
    d = json.loads(sys.stdin.read() or "{}")
except ValueError:
    d = {}
d = d if isinstance(d, dict) else {}
c = d.get("channel") if d.get("channel") in ("alpha", "beta", "release") else "-"
a = {True: "1", False: "0"}.get(d.get("auto"), "-")
h = "1" if d.get("hold") is True else "0"
print(c, a, h)') || true
  CHANNEL="${WANT_CHANNEL:--}"; [ "$CHANNEL" = - ] && CHANNEL="$(get_env MODULSTACK_CHANNEL)"
  case "$CHANNEL" in alpha|beta|release) ;; *) CHANNEL=release ;; esac
  AUTO="${WANT_AUTO:--}"; [ "$AUTO" = - ] && { [ "$CHANNEL" = release ] && AUTO=0 || AUTO=1; }
  [ "$TRIGGER" = auto ] && [ "$AUTO" != 1 ] && exit 0

  # Was zuletzt scheiterte - bevor der neue Stand den alten ueberschreibt.
  FAILED_TARGET="$(if [ -n "$TOOL" ]; then "$TOOL" failed-target "$STATE/status.json"; else python3 -I -c '
import json, sys
try:
    old = json.load(open(sys.argv[1]))
except (OSError, ValueError):
    old = {}
print(old.get("target", "") if old.get("state") == "failed" else "")' "$STATE/status.json"; fi)"
  status checking "$(m "Suche die neueste Version im Kanal" "Looking for the newest version in channel") $CHANNEL"
  ugit fetch --quiet --tags --prune-tags --force origin || { status failed "$(m "Das Repository ist nicht erreichbar." "The repository is not reachable.")"; exit 1; }
  RUNNING="$(ugit describe --tags --abbrev=0 --match 'v[0-9]*' 2>/dev/null || true)"
  TARGET="$(ugit tag --list 'v*' | channels latest "$CHANNEL")"
  if [ -z "$TARGET" ]; then status current "$(m "Im Kanal $CHANNEL gibt es noch keine Version." "There is no version in channel $CHANNEL yet.")"; exit 0; fi
  if ! channels newer "$TARGET" "$RUNNING" \
    || [ "$(ugit rev-list -n 1 "$TARGET")" = "$OLD_COMMIT" ]; then
    if channels newer "$RUNNING" "$TARGET"; then
      status waiting "$(m "$RUNNING ist neuer als $TARGET - Updates kommen wieder, wenn der Kanal $CHANNEL gleichzieht." "$RUNNING is newer than $TARGET - updates resume when channel $CHANNEL catches up.")"
    else
      status current "$(m "$RUNNING ist die neueste Version im Kanal $CHANNEL." "$RUNNING is the newest version in channel $CHANNEL.")"
    fi
    exit 0
  fi

  # Nachts wartet der Core, solange ein installiertes Modul die neue Version nicht zulaesst
  # (`hold`, gesetzt von der App) - aus der App oder von Hand geht es trotzdem.
  if [ "$TRIGGER" = auto ] && [ "${WANT_HOLD:-0}" = 1 ]; then
    status waiting "$(m "$TARGET wartet: ein installiertes Modul laesst diese Version noch nicht zu - erst die Module aktualisieren." "$TARGET is waiting: an installed module does not allow this version yet - update the modules first.")"
    exit 0
  fi

  # Nachts nicht dieselbe gescheiterte Version immer wieder - aus der App oder von Hand schon.
  if [ "$TRIGGER" = auto ] && [ -n "$FAILED_TARGET" ] && [ "$FAILED_TARGET" = "$TARGET" ]; then
    status failed "$(m "$TARGET ist zuletzt gescheitert - nachts kein neuer Versuch, aus der App schon." "$TARGET failed last time - no new attempt at night, but from the app.")"
    exit 0
  fi
  status running "$(m Lade Downloading) $TARGET"
  PKG="$DATA/updates/$TARGET"
  # Paket und Pruefsumme laedt der Dienst-Benutzer (er hat den Token in seiner Git-Adresse);
  # MODULSTACK_PACKAGE_URL in der Einstellungsdatei (root) ersetzt die Adresse, etwa fuer einen Spiegel.
  if ! as_user bash -s -- "$APP" "$TARGET" "$PKG" "$ASSET" "$(get_env MODULSTACK_PACKAGE_URL)" <<'SH'
set -euo pipefail
app="$1" tag="$2" dir="$3" asset="$4" base="$5" token=""
url="$(git -C "$app" remote get-url origin)"
if [ -z "$base" ]; then
  re='^https://(([^:@/]+):([^@/]+)@)?([^/]+)/([^/]+)/([^/]+)/?$'
  [[ "$url" =~ $re ]] || { echo "origin ist keine https-Adresse eines Forgejo-Repositorys." >&2; exit 1; }
  token="${BASH_REMATCH[3]}"; repo="${BASH_REMATCH[6]%.git}"
  base="https://${BASH_REMATCH[4]}/${BASH_REMATCH[5]}/$repo/releases/download"
fi
rm -rf "$dir"; mkdir -p "$dir"
for f in "$asset" "$asset.sha256"; do
  # Der Token geht ueber die Standardeingabe an curl, nicht in die Prozessliste.
  printf 'header = "Authorization: token %s"\n' "$token" | if [ -n "$token" ]; then
    curl -fsSL --retry 3 -K - -o "$dir/$f" "$base/$tag/$f"
  else
    curl -fsSL --retry 3 -o "$dir/$f" "$base/$tag/$f"
  fi
done
(cd "$dir" && sha256sum -c --quiet "$asset.sha256")
mkdir "$dir/x" && tar -xzf "$dir/$asset" -C "$dir/x"
[ -f "$dir/x/app/index.html" ]
SH
  then
    as_user rm -rf "$PKG"
    status failed "$(m "Das Paket von $TARGET liess sich nicht laden oder pruefen - nichts geaendert." "The package of $TARGET could not be downloaded or verified - nothing changed.")"
    exit 1
  fi

  DB="$(get_env MODULSTACK_DB_NAME)"
  if [ -n "$DB" ]; then
    status running "$(m "Sichere die Datenbank" "Backing up the database")"
    install -d -o root -g root -m 700 "$BACKUPS"
    DUMP="$BACKUPS/$(date +%Y%m%d-%H%M%S)-${RUNNING:-unbekannt}.dump"
    if ! sudo -u postgres pg_dump -Fc "$DB" >"$DUMP"; then
      rm -f "$DUMP"; as_user rm -rf "$PKG"
      status failed "$(m "Die Datenbank liess sich nicht sichern - nichts geaendert." "The database could not be backed up - nothing changed.")"
      exit 1
    fi
    # Die letzten fuenf bleiben.
    ls -1t "$BACKUPS"/*.dump 2>/dev/null | tail -n +6 | xargs -r rm -f
  fi
  REF="$TARGET"
fi

say "Node"
ensure_node || exit 1
node_for_services
systemctl daemon-reload

say "Code"
if [ -z "$REF" ] && [ "$(ugit rev-parse --abbrev-ref HEAD)" = HEAD ]; then
  echo "$(m "Diese Installation folgt einem Kanal (kein Zweig)" "This installation follows a channel (not a branch)"): sudo modulstack-update --channel" >&2
  exit 1
fi
BRANCH="${REF:-$(ugit rev-parse --abbrev-ref HEAD)}"
[ "$MODE" = channel ] && status running "$(m Installiere Installing) $TARGET"
ugit fetch --quiet --tags origin
# --force: was der Store seit dem letzten Core-Update an Modulen im Baum geaendert hat, haelt den
# Checkout nicht auf - es kommt gleich aus DATA/packages zurueck (`kept.py`, Einzel-Updates Stufe 6).
ugit checkout --quiet --force "$BRANCH"
if ugit rev-parse --verify --quiet "origin/$BRANCH" >/dev/null; then
  ugit merge --ff-only --quiet "origin/$BRANCH"
fi
echo "$(m Stand Version): $(ugit log -1 --format='%h %s')"

# Die Pakete aus dem Store wieder einspielen, die neuer sind als die im Baum (als Dienst-Benutzer,
# ohne Django - `core/backend/installer/kept.py`). Druckt, was zurueckkam.
restore_kept() {
  (cd "$APP" && run_as "$APP/.venv/bin/python" -m core.backend.installer.kept restore "$APP" "$DATA")
}

# Die Doku-Konfiguration des Produkts (products/<name>/mkdocs.yml), sonst die des Core. Ohne Angabe
# das einzige Produkt mit Doku - wie `resolve_product` in der App.
docs_config() {
  local product="${1:-}" found=()
  if [ -n "$product" ] && [ -f "$APP/products/$product/mkdocs.yml" ]; then echo "products/$product/mkdocs.yml"; return; fi
  for f in "$APP"/products/*/mkdocs.yml; do [ -f "$f" ] && found+=("${f#"$APP"/}"); done
  if [ "${#found[@]}" -eq 1 ]; then echo "${found[0]}"; else echo core/mkdocs.yml; fi
}
# Scheitert etwas vor dem Tauschen: der vorige Code zurueck - die laufende Fassung bleibt.
rollback() {
  as_user rm -rf "$APP/build/app-next" "$APP/build/docs-next"
  ugit checkout --quiet --force "$OLD_COMMIT"
  restore_kept >/dev/null || true
  [ "$MODE" = channel ] && status failed "$1 - $RUNNING $(m "laeuft weiter." "keeps running.")"
  echo "$1 - $(m "der vorige Stand (${OLD_COMMIT:0:7}) ist zurueck, die laufende Fassung bleibt." "the previous version (${OLD_COMMIT:0:7}) is back, the running one stays.")" >&2
  exit 1
}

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

say "$(m Pakete Packages)"
as_user "$APP/.venv/bin/pip" install -q -r "$APP/core/backend/requirements.txt" -r "$APP/docs/requirements.txt" \
  || rollback "$(m "pip gescheitert" "pip failed")"
if [ "$MODE" = channel ]; then install_native "$PKG/x"; elif [ -n "$PREBUILT" ]; then install_native "$PREBUILT"; fi

say "$(m "Module aus dem Store" "Modules from the store")"
RESTORED="$(restore_kept)" || rollback "$(m "Module aus dem Store nicht wiederhergestellt" "Modules from the store not restored")"
if [ -n "$RESTORED" ]; then echo "$(m "Wieder eingespielt" "Restored"): $(echo $RESTORED)"; fi

as_user rm -rf "$APP/build/app-next" "$APP/build/docs-next"
if [ "$MODE" = channel ] && [ -n "$RESTORED" ]; then
  # Die vorgebaute Oberflaeche kennt die Module aus dem Store nicht - neu bauen, mit ihnen.
  [ -d "$PKG/x/docs" ] && { as_user mv "$PKG/x/docs" "$APP/build/docs-next" || true; }
  as_user rm -rf "$PKG"
  (cd "$APP" && sudo -u "$USER_NAME" env HOME="$HOME_DIR" PATH="$NODE_BIN:$PATH" npm ci --silent --no-audit --no-fund) \
    || rollback "$(m "npm ci gescheitert" "npm ci failed")"
  say "$(m "Bauen (mit den Modulen aus dem Store)" "Building (with the modules from the store)")"
  (cd "$APP" && run_logged "$DATA/logs/build.log" env HOME="$HOME_DIR" PATH="$NODE_BIN:$PATH" MODULSTACK_BUILD_DIR="$APP/build/app-next" \
    npm run build --silent) || rollback "$(m "Bau gescheitert, siehe" "Build failed, see") $DATA/logs/build.log"
elif [ "$MODE" = channel ]; then
  as_user mv "$PKG/x/app" "$APP/build/app-next" || rollback "$(m "Oberflaeche nicht uebernommen" "Interface not taken over")"
  if [ -d "$PKG/x/docs" ]; then as_user mv "$PKG/x/docs" "$APP/build/docs-next" || true; fi
  as_user rm -rf "$PKG"
elif [ -n "$PREBUILT" ]; then
  say "$(m "Oberflaeche und Doku aus" "Interface and docs from") $PREBUILT"
  [ -f "$PREBUILT/app/index.html" ] || rollback "--prebuilt: $PREBUILT/app/index.html $(m fehlt "is missing")"
  stage_copy "$PREBUILT/app" "$APP/build/app-next" || rollback "$(m "Kopieren gescheitert" "Copying failed")"
  if [ -d "$PREBUILT/docs" ]; then stage_copy "$PREBUILT/docs" "$APP/build/docs-next" || true; fi
else
  (cd "$APP" && sudo -u "$USER_NAME" env HOME="$HOME_DIR" PATH="$NODE_BIN:$PATH" npm ci --silent --no-audit --no-fund) \
    || rollback "$(m "npm ci gescheitert (zu wenig Speicher? dann mit --prebuilt)" "npm ci failed (not enough memory? then use --prebuilt)")"
  say "$(m Bauen Building)"
  (cd "$APP" && run_logged "$DATA/logs/build.log" env HOME="$HOME_DIR" PATH="$NODE_BIN:$PATH" MODULSTACK_BUILD_DIR="$APP/build/app-next" \
    npm run build --silent) || rollback "$(m "Bau gescheitert, siehe" "Build failed, see") $DATA/logs/build.log"
  (cd "$APP" && run_logged "$DATA/logs/docs.log" "$APP/.venv/bin/mkdocs" build -q -f "$(docs_config "$(get_env MODULSTACK_PRODUCT)")" -d "$APP/build/docs-next") || true
fi
# Tauschen - auch das tut der Dienst-Benutzer in seinem Baum. Die vorige Fassung bleibt als
# `*-prev`, bis der Server wieder antwortet.
as_user bash -c 'rm -rf "$1/app-prev" "$1/docs-prev"; mv "$1/app" "$1/app-prev" 2>/dev/null; mv "$1/app-next" "$1/app"' _ "$APP/build"
as_user bash -c 'if [ -d "$1/docs-next" ]; then mv "$1/docs" "$1/docs-prev" 2>/dev/null; mv "$1/docs-next" "$1/docs"; fi' _ "$APP/build"
as_user chmod -R g+rX "$APP/build"

# Der Kanal der laufenden Version - die App zeigt danach „Beta“ oder nichts.
if [ "$MODE" = channel ]; then
  sed -i '/^MODULSTACK_CHANNEL=/d' "$ENVFILE"
  STAGE="$(channels stage "$TARGET")"
  [ "$STAGE" = release ] || echo "MODULSTACK_CHANNEL=\"$STAGE\"" >>"$ENVFILE"
fi

# Nach dem Tauschen: antwortet der Server nicht, kommt alles zurueck - auch die Datenbank.
API_PORT="$(get_env MODULSTACK_API_PORT)"; API_PORT="${API_PORT:-8150}"
# Antwortet der Server, und passt die Datenbank zum Code? `/api/health` allein fragt sie nicht.
healthy() {
  (cd "$APP" && run_as "$APP/.venv/bin/python" core/backend/manage.py migrate --check >/dev/null 2>&1) || return 1
  for _ in $(seq 1 45); do
    curl -fsS -m 3 -o /dev/null "http://127.0.0.1:$API_PORT/api/health" 2>/dev/null && return 0
    sleep 1
  done
  return 1
}
restore() {
  echo "$1 - $(m "stelle $RUNNING wieder her." "restoring $RUNNING.")" >&2
  systemctl stop modulstack.service modulstack-schedules.service || true
  ugit checkout --quiet --force "$OLD_COMMIT"
  restore_kept >/dev/null || true
  as_user bash -c 'for d in app docs; do if [ -d "$1/$d-prev" ]; then rm -rf "$1/$d" && mv "$1/$d-prev" "$1/$d"; fi; done' _ "$APP/build"
  as_user "$APP/.venv/bin/pip" install -q -r "$APP/core/backend/requirements.txt" || true
  local db_note; db_note="$(m "die Datenbank aus der Sicherung vor dem Update" "the database from the backup before the update")"
  if [ -n "$DUMP" ]; then
    # root oeffnet die Sicherung (nur root darf $BACKUPS lesen) und reicht sie an pg_restore.
    # Geloescht wird erst, wenn die Datei da ist; pg_restore schreibt in eine leere Datenbank.
    if [ -s "$DUMP" ] && sudo -u postgres dropdb --if-exists "$DB" && sudo -u postgres createdb -O "$USER_NAME" "$DB" \
      && sudo -u postgres pg_restore --no-owner --role="$USER_NAME" --exit-on-error -d "$DB" <"$DUMP"; then
      :
    else
      db_note="$(m "DIE DATENBANK LIESS SICH NICHT ZURUECKSPIELEN - Sicherung" "THE DATABASE COULD NOT BE RESTORED - backup"): $DUMP (sudo -u postgres pg_restore -d $DB < $DUMP)"
    fi
  fi
  [ -n "$RUNNING" ] && [ "$(channels stage "$RUNNING")" != release ] \
    && { sed -i '/^MODULSTACK_CHANNEL=/d' "$ENVFILE"; echo "MODULSTACK_CHANNEL=\"$(channels stage "$RUNNING")\"" >>"$ENVFILE"; }
  systemctl restart modulstack.service modulstack-schedules.service
  if healthy; then
    status failed "$1 - $RUNNING $(m "ist wieder da" "is back"), $db_note."
  else
    status failed "$1 - $(m "auch $RUNNING laeuft nicht wieder an; $db_note. Bitte von Hand pruefen." "$RUNNING does not start again either; $db_note. Please check by hand.")"
  fi
  exit 1
}

say "$(m "Datenbank, Dateien, Neustart" "Database, files, restart")"
if [ "$MODE" = channel ]; then
  (cd "$APP" && run_as "$APP/.venv/bin/python" core/backend/manage.py migrate --no-input) || restore "$(m "Migration gescheitert" "Migration failed")"
else
  (cd "$APP" && run_as "$APP/.venv/bin/python" core/backend/manage.py migrate --no-input)
fi
(cd "$APP" && run_as "$APP/.venv/bin/python" core/backend/manage.py collectstatic --no-input -v 0)
as_user chmod -R g+rX "$DATA/static"
systemctl restart modulstack.service modulstack-schedules.service
if [ "$MODE" = channel ]; then
  healthy || restore "$(m "Der Server antwortet nach dem Update nicht" "The server does not answer after the update")"
  status done "$TARGET $(m installiert installed) ($(m vorher before) ${RUNNING:-$(m unbekannt unknown)})."
fi
as_user rm -rf "$APP/build/app-prev" "$APP/build/docs-prev"
echo "$(m Aktualisiert. Updated.)"
# Eine neue Fassung dieses Skripts wird nicht still uebernommen - sie kommt aus $APP und waere sonst
# wieder die Tuer zu root. Wer sie will, prueft den Unterschied und installiert sie selbst.
if [ "$(scripts_outdated)" = 1 ]; then
  echo
  echo "$(m "Hinweis: Skripte fuer root haben sich geaendert. Unterschied pruefen und dann uebernehmen:" "Note: scripts for root have changed. Check the difference, then install them:")"
  echo "  diff $SELF $APP/core/deploy/linux/update.sh"
  echo "  diff $LIB/node.sh $APP/core/deploy/linux/node.sh"
  echo "  diff $LIB/channels.py $APP/core/backend/platform/channels.py"
  echo "  sudo install -o root -g root -m 755 $APP/core/deploy/linux/update.sh $SELF"
  echo "  sudo install -o root -g root -m 644 $APP/core/deploy/linux/node.sh $APP/core/backend/platform/channels.py $LIB/"
fi
