#!/usr/bin/env bash
# Tests gegen PostgreSQL in einem Wegwerf-Container (npm run test:postgres).
#
#   bash core/tools/pg-test.sh [leer] [upgrade] [pytest] [--von <tag>] [-- <pytest-Argumente>]
#
# Ohne Schritt laufen alle drei:
#   leer     - `migrate` auf eine leere Datenbank
#   upgrade  - der Stand einer Beta (Vorgabe: der neueste Tag v*-beta.*) in einem temporaeren
#              git worktree: `migrate` und Demo-Daten auf eine frische Datenbank, danach `migrate`
#              im aktuellen Baum weiter
#   pytest   - der volle pytest-Lauf auf PostgreSQL (pytest-django legt `test_<name>` an)
#
# Der Container (postgres:17) lauscht nur an 127.0.0.1 auf einem freien Port und wird am Ende
# entfernt, auch bei Fehlern oder Strg-C - ebenso der worktree.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
PY="$ROOT/.venv/bin/python"
IMAGE="postgres:17"
STEPS=()
FROM=""
PYTEST_ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    leer|upgrade|pytest) STEPS+=("$1"); shift ;;
    --von) FROM="$2"; shift 2 ;;
    --) shift; PYTEST_ARGS=("$@"); break ;;
    *) echo "Unbekannt: $1 (leer, upgrade, pytest, --von <tag>, -- <pytest-Argumente>)" >&2; exit 2 ;;
  esac
done
[[ ${#STEPS[@]} -eq 0 ]] && STEPS=(leer upgrade pytest)

if ! docker info >/dev/null 2>&1; then
  echo "Docker laeuft nicht (OrbStack/Docker Desktop starten)." >&2
  exit 1
fi

NAME="ms-pg-test-$$"
PASSWORD="test-$(openssl rand -hex 8)"
TMP="$(mktemp -d)"
WORKTREE=""
cleanup() {
  docker rm -f "$NAME" >/dev/null 2>&1 || true
  if [[ -n "$WORKTREE" ]]; then git -C "$ROOT" worktree remove --force "$WORKTREE" >/dev/null 2>&1 || true; fi
  rm -rf "$TMP"
}
trap cleanup EXIT INT TERM

docker run -d --rm --name "$NAME" -e POSTGRES_PASSWORD="$PASSWORD" -p 127.0.0.1::5432 "$IMAGE" >/dev/null
PORT="$(docker port "$NAME" 5432/tcp | head -1 | sed 's/.*://')"
for _ in $(seq 1 60); do
  docker exec "$NAME" pg_isready -U postgres -h 127.0.0.1 >/dev/null 2>&1 && break
  sleep 1
done
docker exec "$NAME" pg_isready -U postgres -h 127.0.0.1 >/dev/null
echo "PostgreSQL ($IMAGE) an 127.0.0.1:$PORT"

export MODULSTACK_DB_USER=postgres MODULSTACK_DB_PASSWORD="$PASSWORD" MODULSTACK_DB_HOST=127.0.0.1 \
  MODULSTACK_DB_PORT="$PORT" MODULSTACK_DB_CONN_MAX_AGE=0

# Eine frische Datenbank und ein eigener Datenordner je Schritt.
fresh() {
  docker exec "$NAME" createdb -U postgres "$1"
  export MODULSTACK_DB_NAME="$1" MODULSTACK_DATA_DIR="$TMP/data-$1"
  mkdir -p "$MODULSTACK_DATA_DIR"
}

FAILED=()
for step in "${STEPS[@]}"; do
  echo
  echo "== $step"
  case "$step" in
    leer)
      fresh ms_leer
      if (cd "$ROOT" && "$PY" core/backend/manage.py migrate --noinput >"$TMP/leer.log" 2>&1); then
        echo "migrate von leer: ok ($(grep -c ' OK$' "$TMP/leer.log") Migrationen)"
      else
        tail -30 "$TMP/leer.log"; FAILED+=(leer)
      fi
      ;;
    upgrade)
      tag="${FROM:-$(git -C "$ROOT" tag --list 'v*-beta.*' --sort=-v:refname | head -1)}"
      WORKTREE="$TMP/beta"
      git -C "$ROOT" worktree add --detach "$WORKTREE" "$tag" >/dev/null 2>&1
      fresh ms_upgrade
      ok=1
      if ! (cd "$WORKTREE" && "$PY" core/backend/manage.py migrate --noinput >"$TMP/alt.log" 2>&1); then
        echo "migrate im Stand $tag gescheitert:"; tail -30 "$TMP/alt.log"; ok=0
      fi
      if [[ $ok -eq 1 ]]; then
        # Demo-Daten im alten Stand - damit Datenmigrationen auch Zeilen sehen.
        (cd "$WORKTREE" && "$PY" core/backend/manage.py shell >"$TMP/demo.log" 2>&1 <<'PYEOF'
from django.contrib.auth import get_user_model
from django.core.management import call_command, get_commands

User = get_user_model()
if not User.objects.filter(username="demo").exists():
    User.objects.create_superuser("demo", "demo@example.org", "Demo-Upgrade-2026")
for name, kwargs in [("crm_demo", {"user": "demo"}), ("scripts_demo", {"user": "demo"}),
                     ("kundenportal_demo", {"user": "demo", "auch_im_betrieb": True})]:
    if name not in get_commands():
        continue
    try:
        call_command(name, **kwargs)
        print("Demo:", name, "ok")
    except Exception as error:
        print("Demo:", name, "gescheitert:", error.__class__.__name__, error)
PYEOF
        ) || true
        grep '^Demo:' "$TMP/demo.log" || true
        if (cd "$ROOT" && "$PY" core/backend/manage.py migrate --noinput >"$TMP/neu.log" 2>&1); then
          echo "migrate von $tag auf den aktuellen Stand: ok ($(grep -c ' OK$' "$TMP/neu.log") neue Migrationen)"
        else
          echo "migrate von $tag auf den aktuellen Stand gescheitert:"; tail -30 "$TMP/neu.log"; ok=0
        fi
      fi
      git -C "$ROOT" worktree remove --force "$WORKTREE" >/dev/null 2>&1 || true
      WORKTREE=""
      [[ $ok -eq 1 ]] || FAILED+=(upgrade)
      ;;
    pytest)
      export MODULSTACK_DB_NAME=modulstack
      unset MODULSTACK_DATA_DIR
      if ! (cd "$ROOT" && "$ROOT/.venv/bin/pytest" -q --create-db ${PYTEST_ARGS[@]+"${PYTEST_ARGS[@]}"}); then
        FAILED+=(pytest)
      fi
      ;;
  esac
done

echo
if [[ ${#FAILED[@]} -gt 0 ]]; then
  echo "PostgreSQL: gescheitert - ${FAILED[*]}"
  exit 1
fi
echo "PostgreSQL: alles gruen (${STEPS[*]})"
