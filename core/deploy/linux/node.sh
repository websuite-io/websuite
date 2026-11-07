#!/usr/bin/env bash
#
# Node fuer modulstack.app - eingebunden von install.sh und update.sh.
#
# Ein Archiv von nodejs.org statt der Debian-Pakete `nodejs`/`npm`: Debian zerlegt npm in einige
# hundert Einzelpakete (auf einer beschaeftigten Platte ueber 20 Minuten), und Debian 13 bringt
# Node 20 - SvelteKit 3 braucht 22.17. Node braucht der Server auch mit fertiger Oberflaeche
# (--prebuilt): der Store baut sie neu, wenn er ein Modul installiert.
#
# Liegt unter $NODE_ROOT, root-eigen und fuer den Dienst nur lesbar: root ruft `node` selbst auf,
# ein Node im Baum des Dienst-Benutzers waere eine Tuer zu root. Die Dienste finden es ueber
# `PATH` (modulstack.service), Aufrufe mit sudo ueber `$NODE_BIN` (sudo setzt PATH zurueck).
#
# Neue Version: NODE_VERSION und beide Pruefsummen aus
# https://nodejs.org/dist/v<version>/SHASUMS256.txt (node-v…-linux-x64.tar.gz, …-arm64.tar.gz).
# Die Pruefsummen stehen hier und nicht nur auf nodejs.org - sonst bestaetigte der Server, von
# dem das Archiv kommt, sich selbst.

# Meldungen in der Sprache des einbindenden Skripts (`m deutsch english`); allein oder von einem
# aelteren Skript eingebunden: MODULSTACK_LANG, sonst die Shell, sonst Englisch.
if ! declare -F m >/dev/null; then
  case "${MODULSTACK_LANG:-${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}}" in de*) MODULSTACK_LANG=de ;; *) MODULSTACK_LANG=en ;; esac
  m() { if [ "$MODULSTACK_LANG" = de ]; then printf '%s' "$1"; else printf '%s' "$2"; fi; }
fi

NODE_VERSION=24.22.1
NODE_SHA256_X64=eb6728e77c576a35162c122c45ccadf224d89ff00abc8dae46cc2897c6002d7c
NODE_SHA256_ARM64=33c37be234ba8bee041961047b19160f4d7d0f164e8e246f78bdd10feff148b3
NODE_ROOT="${NODE_ROOT:-/usr/local/lib/modulstack-node}"
NODE_BIN="$NODE_ROOT/current/bin"

# Node $NODE_VERSION nach $NODE_ROOT, falls es fehlt; `current` zeigt darauf, aeltere gehen.
ensure_node() {
  local arch sum name dir tmp old
  case "$(uname -m)" in
    x86_64) arch=x64; sum="$NODE_SHA256_X64" ;;
    aarch64|arm64) arch=arm64; sum="$NODE_SHA256_ARM64" ;;
    *) echo "Node: $(m "Prozessor $(uname -m) wird nicht unterstuetzt (nur x86_64 und aarch64)." "processor $(uname -m) is not supported (only x86_64 and aarch64).")" >&2; return 1 ;;
  esac
  name="node-v$NODE_VERSION-linux-$arch"; dir="$NODE_ROOT/$name"
  install -d -o root -g root -m 755 "$NODE_ROOT"
  if [ ! -x "$dir/bin/node" ]; then
    # Daneben auspacken und erst fertig umbenennen - ein halbes Node sieht niemand.
    tmp="$(mktemp -d "$NODE_ROOT/.neu.XXXXXX")"
    if ! curl -fsSL --retry 3 -o "$tmp/node.tar.gz" "https://nodejs.org/dist/v$NODE_VERSION/$name.tar.gz"; then
      rm -rf "$tmp"; echo "Node $NODE_VERSION $(m "nicht ladbar (nodejs.org erreichbar?)." "cannot be downloaded (is nodejs.org reachable?).")" >&2; return 1
    fi
    if ! echo "$sum  $tmp/node.tar.gz" | sha256sum -c --quiet - >/dev/null 2>&1; then
      rm -rf "$tmp"; echo "Node $NODE_VERSION: $(m "Pruefsumme stimmt nicht - nicht installiert." "checksum does not match - not installed.")" >&2; return 1
    fi
    tar -xzf "$tmp/node.tar.gz" -C "$tmp" --no-same-owner --no-same-permissions
    chown -R root:root "$tmp/$name"; chmod -R go-w "$tmp/$name"
    rm -rf "$dir"; mv "$tmp/$name" "$dir"; rm -rf "$tmp"
  fi
  ln -sfn "$name" "$NODE_ROOT/current"
  for old in "$NODE_ROOT"/node-v*; do
    [ "$old" = "$dir" ] || rm -rf "$old"
  done
  echo "  ✓ Node $("$NODE_BIN/node" -v) $(m unter in) $NODE_ROOT"
}

# Die Dienste sehen dieses Node (der Store baut aus gunicorn heraus). Ein Drop-in, das dieses Skript
# selbst schreibt - update.sh uebernimmt keine Unit-Dateien aus dem Baum des Dienstes.
node_for_services() {
  local unit
  for unit in modulstack modulstack-schedules; do
    install -d -o root -g root -m 755 "/etc/systemd/system/$unit.service.d"
    printf '# Geschrieben von node.sh (modulstack.app).\n[Service]\nEnvironment="PATH=%s:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"\n' \
      "$NODE_BIN" >"/etc/systemd/system/$unit.service.d/node.conf"
  done
}
