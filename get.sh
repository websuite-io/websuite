#!/usr/bin/env bash
#
# WebSuite auf einem Server mit Libre Workspace installieren oder aktualisieren - ein Befehl:
#
#   curl -fsSL https://forgejo.bit-tag.com/api/v1/repos/websuite-io/websuite/raw/get.sh | sudo -E bash
#
# Das Repository ist oeffentlich, ein Token braucht es nicht. Nur fuer einen privaten Spiegel:
# `export WEBSUITE_TOKEN=<token>` (Forgejo, „repository: Lesen“) vor dem Aufruf.
#
# Geprueft wird vor dem Entpacken: Pruefsumme und **Signatur des Herstellers** (Schluessel unten, `RELEASE_SIGNER`),
# und dass der geladene Code genau der ist, fuer den das Paket gebaut wurde (`release.txt`, Baum des Commits).
#
# Optionen, angehängt mit `| sudo -E bash -s -- …`:
#   --version TAG   eine bestimmte Version, z. B. v1.3.0-beta.1 (Vorgabe: die neueste)
#   --name NAME     Subdomain, Vorgabe: websuite → websuite.<domain von Libre Workspace>
#   --yes           die Warnung vor einer Beta ohne Rückfrage bestätigen
#   --check         nur prüfen, ob der Server bereit ist – nichts installieren, kein Token nötig
#   --lang de|en    Sprache im Terminal (Vorgabe: die der Shell, LANG; sonst Englisch) - gilt auch
#                   für install.sh und spätere Updates
#
# Holt die Version mit fertig gebauter Oberfläche (auf dem Server wird nichts gebaut) und ruft
# setup-modulstack auf: WebSuite unter der Subdomain, Anmeldung über Libre Workspace, dessen
# Erweiterung. Ein zweiter Aufruf aktualisiert und behält die Daten. Doku: docs/backend/betrieb.md.

set -euo pipefail

FORGEJO="${WEBSUITE_FORGEJO:-https://forgejo.bit-tag.com}"
REPO="${WEBSUITE_REPO:-websuite-io/websuite}"
ASSET="websuite-prebuilt.tar.gz"
# Wem dieses Skript Releases glaubt (Zweck websuite-release) - derselbe Schluessel wie in core/keys/allowed_signers.
# Steht hier fest, weil das Skript selbst der Anker ist: aus dem Paket kaeme er zu spaet.
RELEASE_SIGNER='modulstack-release namespaces="websuite-release" ssh-ed25519 SCHLUESSEL-FOLGT'
VERSION=""; NAME="websuite"; YES=0; CHECK_ONLY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --version) VERSION="$2"; shift 2 ;;
    --name) NAME="$2"; shift 2 ;;
    --yes) YES=1; shift ;;
    --check) CHECK_ONLY=1; shift ;;
    --lang) MODULSTACK_LANG="$2"; shift 2 ;;
    *) echo "Unknown option / Unbekannte Option: $1" >&2; exit 2 ;;
  esac
done

# Sprache der Meldungen: --lang, sonst MODULSTACK_LANG, sonst die Shell; ohne Angabe Englisch.
# Weitergereicht ueber die Umgebung (setup-modulstack, install.sh), gemerkt in modulstack.env.
case "${MODULSTACK_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in de*) MODULSTACK_LANG=de ;; *) MODULSTACK_LANG=en ;; esac
export MODULSTACK_LANG
m() { if [ "$MODULSTACK_LANG" = de ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }

say() { printf '\n→ %s\n' "$*"; }
fail() { echo "$(m Abbruch Aborted): $*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || fail "$(m "bitte mit sudo aufrufen." "please run with sudo.")"

# --- Vorabprüfung: was passieren wird, und ob der Server bereit ist - ändert nichts ---------------
PROBLEMS=0
ok() { printf '  ✓ %s\n' "$*"; }
note() { printf '  ! %s\n' "$*"; }
bad() { printf '  ✗ %s\n' "$*"; PROBLEMS=$((PROBLEMS + 1)); }

say "$(m "Vorabprüfung" "Pre-flight check")"
LW_ENV=/etc/libre-workspace/libre-workspace.env
if [ -f "$LW_ENV" ]; then
  DOMAIN="$(. "$LW_ENV"; echo "${DOMAIN:-}")"
  [ -n "$DOMAIN" ] && ok "$(m "Libre Workspace mit Domain" "Libre Workspace with domain") $DOMAIN" || bad "$(m "Libre Workspace ohne DOMAIN in" "Libre Workspace without DOMAIN in") $LW_ENV"
else
  bad "$(m "Libre Workspace fehlt. Ohne Libre Workspace: core/deploy/linux/install.sh." "Libre Workspace is missing. Without Libre Workspace: core/deploy/linux/install.sh.")"
  DOMAIN=""
fi
PORTAL="$(awk '/# PORTAL-ENTRY/ {getline; print $1; exit}' /etc/caddy/Caddyfile 2>/dev/null || true)"
[ -n "$PORTAL" ] && ok "$(m "Portal im Caddyfile" "Portal in the Caddyfile"): $PORTAL" || bad "$(m "Portal nicht im Caddyfile" "Portal not in the Caddyfile") (# PORTAL-ENTRY)"
if [[ "$PORTAL" =~ ^(https?://)?[0-9.]+(:[0-9]+)?$ ]]; then
  TARGET="https://$(hostname -I | awk '{print $1}'):23817"
  ok "$(m "WebSuite unter" "WebSuite at") $TARGET ($(m "Portal nur unter einer IP" "portal only on an IP address"))"
elif [ -n "$DOMAIN" ]; then
  TARGET="https://$NAME.$DOMAIN"
  ok "$(m "WebSuite unter" "WebSuite at") $TARGET"
  if getent hosts "$NAME.$DOMAIN" >/dev/null; then
    ok "$NAME.$DOMAIN $(m "löst auf" "resolves to"): $(getent hosts "$NAME.$DOMAIN" | awk '{print $1}' | head -1)"
  elif [ "$DOMAIN" = "int.de" ]; then
    note "$NAME.$DOMAIN $(m "löst noch nicht auf – Libre Workspace trägt den Namen in seinen DNS ein (internes Zertifikat)" "does not resolve yet – Libre Workspace adds the name to its DNS (internal certificate)")"
  else
    note "$NAME.$DOMAIN $(m "löst (noch) nicht auf – Libre Workspace trägt den Namen in seinen DNS ein; für ein Zertifikat von Let's Encrypt braucht es auch einen öffentlichen DNS-Eintrag (oder einen Platzhalter" "does not resolve (yet) – Libre Workspace adds the name to its DNS; a Let's Encrypt certificate also needs a public DNS record (or a wildcard") *.$DOMAIN)"
  fi
  if grep -qE "^[[:space:]]*$NAME\.$DOMAIN[[:space:]]*\{" /etc/caddy/Caddyfile 2>/dev/null && [ ! -d /opt/modulstack ]; then
    bad "$NAME.$DOMAIN $(m "steht schon im Caddyfile, gehört aber nicht zu dieser WebSuite – anderen Namen mit --name wählen" "is already in the Caddyfile but does not belong to this WebSuite – choose another name with --name")"
  fi
fi
if [ -d /opt/modulstack/.git ]; then
  ok "$(m "WebSuite ist schon installiert" "WebSuite is already installed") ($(git -c safe.directory='*' -C /opt/modulstack describe --tags 2>/dev/null || m unbekannt unknown)) – $(m "wird aktualisiert, Daten bleiben" "will be updated, data is kept")"
else
  ok "$(m "Neuinstallation nach /opt/modulstack, Daten unter /var/lib/modulstack" "New installation to /opt/modulstack, data in /var/lib/modulstack")"
fi
port_user() { ss -ltnpH "sport = :$1" 2>/dev/null | sed -nE 's/.*users:\(\("([^"]+)".*/\1/p' | head -1; }
user="$(port_user 8150)"
if [ -z "$user" ]; then ok "Port 8150 (WebSuite) $(m frei free)"
elif [ -d /opt/modulstack ]; then ok "Port 8150 $(m "belegt von" "used by") $user ($(m "eigene Installation" "this installation"))"
else bad "Port 8150 $(m "ist belegt von" "is used by") $user"; fi
user="$(port_user 5432)"
if [ -n "$user" ] && [ "$user" != postgres ]; then
  note "Port 5432 $(m "ist belegt von" "is used by") $user – $(m "das PostgreSQL der WebSuite (Debian) läuft dann auf einem anderen Port, der Installer stellt es ein" "the WebSuite's PostgreSQL (Debian) then runs on another port; the installer sets it up")"
fi
# Die Erweiterung von Libre Workspace: 11124, wenn frei - sonst ein freier daneben, gemerkt fuers naechste Mal.
EXT_PORT="$(sed -n 's/^Environment=MODULSTACK_EXT_PORT=//p' /etc/systemd/system/libreworkspace-modulstack-ext.service.d/port.conf 2>/dev/null || true)"
if [ -n "$EXT_PORT" ]; then
  ok "$(m "Erweiterung auf Port" "Extension on port") $EXT_PORT ($(m gemerkt remembered))"
else
  user="$(port_user 11124)"
  if [ -z "$user" ] || { [ -d /usr/lib/libre-workspace-modulstack ] && [[ "$user" =~ ^(python3|gunicorn)$ ]]; }; then
    EXT_PORT=11124
    if [ -n "$user" ]; then ok "Port 11124 $(m "belegt von" "used by") $user ($(m "eigene Installation" "this installation"))"; else ok "Port 11124 ($(m "Erweiterung" "extension")) $(m frei free)"; fi
  else
    for candidate in $(seq 11125 11199); do [ -z "$(port_user "$candidate")" ] && { EXT_PORT=$candidate; break; }; done
    [ -n "$EXT_PORT" ] && note "Port 11124 $(m "ist belegt von" "is used by") $user – $(m "die Erweiterung nimmt Port" "the extension uses port") $EXT_PORT" \
      || bad "$(m "Port 11124 und 11125–11199 sind belegt" "Ports 11124 and 11125–11199 are in use")"
  fi
fi
MEM_MB="$(awk '/MemAvailable/ {print int($2/1024)}' /proc/meminfo)"
[ "$MEM_MB" -ge 700 ] && ok "$(m "freier Arbeitsspeicher" "free memory"): ${MEM_MB} MB" || bad "$(m "nur ${MEM_MB} MB Arbeitsspeicher frei – mindestens 700 MB" "only ${MEM_MB} MB of memory free – at least 700 MB")"
for dir in /opt /var/lib; do
  FREE_GB="$(df -BG --output=avail "$dir" | tail -1 | tr -dc 0-9)"
  [ "$FREE_GB" -ge 3 ] && ok "$(m "freier Platz unter" "free space in") $dir: ${FREE_GB} GB" || bad "$(m "nur ${FREE_GB} GB frei unter $dir – mindestens 3 GB" "only ${FREE_GB} GB free in $dir – at least 3 GB")"
done
systemctl is-active --quiet caddy || systemctl is-active --quiet caddy-api && ok "$(m "Caddy läuft" "Caddy is running")" || bad "$(m "Caddy läuft nicht" "Caddy is not running")"
if [ -f /etc/libre-workspace/libre-workspace.conf ] && grep -q '^BORG_REPOSITORY=' /etc/libre-workspace/libre-workspace.conf; then
  LAST="$(ls /var/lib/libre-workspace/portal/history/borg_errors_*.log 2>/dev/null | sort | tail -1 | sed -E 's/.*_([0-9-]+)\.log/\1/')"
  ok "$(m "Sicherung von Libre Workspace eingerichtet, letzter Lauf" "Libre Workspace backup is set up, last run"): ${LAST:-$(m unbekannt unknown)}"
else
  note "$(m "keine Sicherung von Libre Workspace eingerichtet – vor der Installation eine anlegen" "no Libre Workspace backup set up – create one before installing")"
fi
for tool in curl git tar python3 ss; do command -v "$tool" >/dev/null || bad "$tool $(m fehlt "is missing") (apt install $tool)"; done
if [ "$MODULSTACK_LANG" = de ]; then
  echo "  Neu auf dem Server: Pakete python3-venv, postgresql (falls noch nicht da), Node von nodejs.org, Benutzer modulstack,"
  echo "  Dienste modulstack, modulstack-schedules, libreworkspace-modulstack-ext, ein Block im Caddyfile"
  echo "  (vorher gesichert als Caddyfile.vor-modulstack), ein OIDC-Client „WebSuite“ in Libre Workspace."
else
  echo "  New on the server: packages python3-venv, postgresql (if not there yet), Node from nodejs.org, user modulstack,"
  echo "  services modulstack, modulstack-schedules, libreworkspace-modulstack-ext, a block in the Caddyfile"
  echo "  (backed up first as Caddyfile.vor-modulstack), an OIDC client “WebSuite” in Libre Workspace."
fi
if [ "$PROBLEMS" -gt 0 ]; then
  fail "$PROBLEMS $(m "Problem(e) – nichts verändert." "problem(s) – nothing changed.")"
fi
[ "$CHECK_ONLY" = 1 ] && { echo; m "Bereit. Installieren: denselben Befehl ohne --check." "Ready. To install: run the same command without --check."; echo; exit 0; }

command -v ssh-keygen >/dev/null || fail "$(m "ssh-keygen fehlt (Paket openssh-client) - ohne kann die Signatur nicht geprueft werden." "ssh-keygen is missing (package openssh-client) - the signature cannot be checked without it.")"
case "$RELEASE_SIGNER" in *SCHLUESSEL-FOLGT*)
  [ "${WEBSUITE_ALLOW_UNSIGNED:-}" = 1 ] || fail "$(m "Dieses Skript kennt noch keinen Schluessel fuer Releases - nichts installiert." "This script does not know a release key yet - nothing installed.")" ;;
esac

# Ein Token nur, wenn gesetzt (privater Spiegel) - ueber die Standardeingabe, nie in der Prozessliste.
fetch() {
  if [ -n "${WEBSUITE_TOKEN:-}" ]; then
    printf 'header = "Authorization: token %s"\n' "$WEBSUITE_TOKEN" | curl -fsSL --proto '=https' -K - "$@"
  else
    curl -fsSL --proto '=https' "$@"
  fi
}
api() { fetch "$FORGEJO/api/v1/repos/$REPO/$1"; }

say "Version"
if [ -n "$VERSION" ]; then
  RELEASE="$(api "releases/tags/$VERSION")" || fail "$(m "Version $VERSION nicht gefunden." "Version $VERSION not found.")"
else
  RELEASE="$(api "releases?limit=1")" || fail "$(m "Keine Verbindung zu" "No connection to") $FORGEJO."
fi
read -r TAG URL < <(printf '%s' "$RELEASE" | python3 -c '
import json, sys
r = json.load(sys.stdin)
r = r[0] if isinstance(r, list) else r
url = next((a["browser_download_url"] for a in r.get("assets", []) if a["name"] == sys.argv[1]), "")
print(r["tag_name"], url)
' "$ASSET") || fail "$(m "Noch keine Version veröffentlicht." "No version published yet.")"
[ -n "$URL" ] || fail "$(m "Version $TAG hat kein Paket" "Version $TAG has no package") $ASSET."
echo "$TAG"

# Vorabversionen (…-beta.N, …-alpha.N): deutlich warnen und bestätigen lassen. Die Frage geht an das
# Terminal, nicht an stdin - das ist hier das Skript selbst (curl | bash).
case "$TAG" in *-alpha*) CHANNEL=alpha ;; *-beta*) CHANNEL=beta ;; *) CHANNEL=community ;; esac
if [ "$CHANNEL" != community ] && [ "$MODULSTACK_LANG" != de ]; then
  cat <<WARN

  ┌──────────────────────────────────────────────────────────────────────┐
  │  WARNING: $TAG is a pre-release ($CHANNEL).
  │
  │  It may contain bugs and security holes. Do not use it as the only
  │  place for important data, and back up the server first.
  │  Use at your own risk, without warranty (AGPL 3.0).
  └──────────────────────────────────────────────────────────────────────┘

WARN
elif [ "$CHANNEL" != community ]; then
  cat <<WARN

  ┌──────────────────────────────────────────────────────────────────────┐
  │  ACHTUNG: $TAG ist eine Vorabversion ($CHANNEL).
  │
  │  Sie kann Fehler und Sicherheitslücken enthalten. Nutze sie nicht als
  │  einzigen Ort für wichtige Daten, und sichere den Server vorher.
  │  Benutzung auf eigenes Risiko, ohne Gewährleistung (AGPL 3.0).
  └──────────────────────────────────────────────────────────────────────┘

WARN
fi
if [ "$CHANNEL" != community ]; then
  if [ "$YES" != 1 ]; then
    { : </dev/tty; } 2>/dev/null || fail "$(m "keine Rückfrage möglich - mit --yes bestätigen" "cannot ask - confirm with --yes"): | sudo -E bash -s -- --yes"
    printf '  %s ' "$(m "Trotzdem installieren? Tippe „ja“:" "Install anyway? Type “yes”:")" >/dev/tty
    read -r ANSWER </dev/tty
    case "$ANSWER" in ja|Ja|yes|Yes) ;; *) fail "$(m "nicht bestätigt, nichts geändert." "not confirmed, nothing changed.")" ;; esac
  fi
fi

WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
say "$(m "Oberfläche laden" "Downloading the interface")"
for f in "$ASSET" "$ASSET.sha256" "$ASSET.sig"; do
  [ "$f" = "$ASSET.sig" ] && [ "${WEBSUITE_ALLOW_UNSIGNED:-}" = 1 ] && case "$RELEASE_SIGNER" in *SCHLUESSEL-FOLGT*) continue ;; esac
  fetch -o "$WORK/$f" "${URL%/*}/$f" || fail "$(m "Nicht ladbar" "Cannot download"): ${URL%/*}/$f"
done
(cd "$WORK" && sha256sum -c --quiet "$ASSET.sha256") || fail "$(m "Die Pruefsumme des Pakets stimmt nicht." "The package checksum does not match.")"
if [ -f "$WORK/$ASSET.sig" ]; then
  printf '%s\n' "$RELEASE_SIGNER" >"$WORK/allowed_signers"
  ssh-keygen -Y verify -f "$WORK/allowed_signers" -I modulstack-release -n websuite-release -s "$WORK/$ASSET.sig" \
    <"$WORK/$ASSET" >/dev/null 2>&1 || fail "$(m "Die Signatur des Pakets stimmt nicht - nichts installiert." "The package signature does not match - nothing installed.")"
  echo "  $(m "Signatur geprueft" "Signature verified")"
fi
# Erst nach der Pruefung entpacken - ohne fremde Besitzer und Rechte aus dem Archiv.
mkdir "$WORK/prebuilt" && tar --no-same-owner --no-same-permissions -xzf "$WORK/$ASSET" -C "$WORK/prebuilt"
[ -f "$WORK/prebuilt/app/index.html" ] || fail "$(m "Das Paket enthält keine Oberfläche." "The package contains no interface.")"

say "Code $TAG"
# Mit Token (privater Spiegel) steht er in der Adresse - install.sh legt sie nur fuer den Dienst-Benutzer lesbar ab.
if [ -n "${WEBSUITE_TOKEN:-}" ]; then SOURCE="https://token:$WEBSUITE_TOKEN@${FORGEJO#https://}/$REPO.git"
else SOURCE="$FORGEJO/$REPO.git"; fi
git -c safe.directory='*' -c advice.detachedHead=false clone --quiet --depth 1 --branch "$TAG" "$SOURCE" "$WORK/src" \
  || fail "$(m "Code nicht ladbar." "Cannot download the code.")"
# Genau der Code, fuer den das (signierte) Paket gebaut wurde - ein umgehaengter Tag faellt hier auf.
WANT_TREE="$(sed -n 's/^tree \([0-9a-f]\{40\}\)$/\1/p' "$WORK/prebuilt/release.txt" 2>/dev/null || true)"
if [ -n "$WANT_TREE" ]; then
  [ "$(git -c safe.directory='*' -C "$WORK/src" rev-parse 'HEAD^{tree}')" = "$WANT_TREE" ] \
    || fail "$(m "Der Code von $TAG passt nicht zum signierten Paket - nichts installiert." "The code of $TAG does not match the signed package - nothing installed.")"
elif [ "${WEBSUITE_ALLOW_UNSIGNED:-}" != 1 ]; then
  fail "$(m "Das Paket nennt seinen Code nicht (release.txt) - zu alt fuer diese get.sh." "The package does not name its code (release.txt) - too old for this get.sh.")"
fi

# Nur wenn noetig - aeltere Fassungen von setup-modulstack kennen --ext-port nicht.
EXTRA=()
[ -n "${EXT_PORT:-}" ] && [ "$EXT_PORT" != 11124 ] && EXTRA=(--ext-port "$EXT_PORT")
bash "$WORK/src/modules/libreworkspace/server/bin/setup-modulstack" \
  --source "$SOURCE" --branch "$TAG" --name "$NAME" --prebuilt "$WORK/prebuilt" --channel "$CHANNEL" "${EXTRA[@]}"
