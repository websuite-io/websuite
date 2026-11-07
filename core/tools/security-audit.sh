#!/usr/bin/env bash
#
# Die Sicherheitspruefungen, die Netz brauchen - `npm run security`. Vor jedem Release und
# mindestens einmal im Monat (docs/konzept/sicherheit.md, „Pruefen“).
#
#   1. Bekannte Luecken in npm-Paketen (ab „moderate“ scheitert es).
#   2. Bekannte Luecken in Python-Paketen (pip-audit, in einer eigenen Umgebung - nicht im Projekt).
#   3. Djangos Pruefung fuer den Betrieb (`check --deploy`) mit Betriebseinstellungen, jede Warnung
#      scheitert; HSTS und HTTPS-Weiterleitung setzt Caddy (settings.py, SILENCED_SYSTEM_CHECKS).
#   4. Geheimnisse in der ganzen Git-Historie (gitleaks, Pflicht; .gitleaks.toml, .gitleaksignore).
#   5. Lieferkette des Rust-Teils (core/native): cargo deny (Luecken, Lizenzen, Quellen) und cargo audit.
#   6. Trivy ueber das Repository: Luecken in allen Sperrdateien (npm, pip, cargo) und Geheimnisse, ab HIGH.
#      Das Docker-Image prueft `npm run security:image`.
#
# Die Pruefungen ohne Netz laufen bei jedem `npm run check` (check-security.mjs) und `pytest`
# (test_security_contract.py).

set -uo pipefail
cd "$(dirname "$0")/../.."
FAILED=0
step() { printf '\n→ %s\n' "$*"; }

step "npm audit (ohne Entwicklungspakete, ab moderate)"
npm audit --omit=dev --audit-level=moderate || FAILED=1

step "pip-audit"
AUDIT_VENV="${MODULSTACK_AUDIT_VENV:-$HOME/.cache/modulstack-pip-audit}"
if [ ! -x "$AUDIT_VENV/bin/pip-audit" ]; then
  python3 -m venv "$AUDIT_VENV" && "$AUDIT_VENV/bin/pip" install -q pip-audit || { echo "pip-audit nicht installierbar"; FAILED=1; }
fi
if [ -x "$AUDIT_VENV/bin/pip-audit" ]; then
  "$AUDIT_VENV/bin/pip-audit" -r core/backend/requirements.txt -r docs/requirements.txt --progress-spinner off || FAILED=1
fi

step "Django check --deploy (Betriebseinstellungen)"
TMP_DATA="$(mktemp -d)"
MODULSTACK_ENV=prod \
MODULSTACK_SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(50))')" \
MODULSTACK_PUBLIC_URL=https://websuite.example.org \
MODULSTACK_SMTP_HOST=smtp.example.org \
MODULSTACK_DATA_DIR="$TMP_DATA" \
  .venv/bin/python core/backend/manage.py check --deploy --fail-level WARNING || FAILED=1
rm -rf "$TMP_DATA"

step "Geheimnisse in der ganzen Historie (gitleaks)"
if command -v gitleaks >/dev/null 2>&1; then
  # Was veroeffentlicht wird: Zweige, Tags und origin - nicht lokale Stashes oder fremde Remotes.
  gitleaks git --no-banner --redact --log-opts="--branches --tags --remotes=origin" . || FAILED=1
else
  echo "gitleaks fehlt (brew install gitleaks) - ohne diese Pruefung kein gruenes Ergebnis."
  FAILED=1
fi

step "Rust: cargo deny und cargo audit (core/native)"
# rustup aus Homebrew ist nicht verlinkt - der Pfad wie in core/tools/native.mjs.
RUST_PATH="$HOME/.cargo/bin:/opt/homebrew/opt/rustup/bin:/usr/local/opt/rustup/bin:$PATH"
if PATH="$RUST_PATH" command -v cargo-deny >/dev/null 2>&1 && PATH="$RUST_PATH" command -v cargo-audit >/dev/null 2>&1; then
  (cd core/native && PATH="$RUST_PATH" cargo deny check && PATH="$RUST_PATH" cargo audit) || FAILED=1
else
  echo "cargo-deny oder cargo-audit fehlt (brew install cargo-deny cargo-audit)."
  FAILED=1
fi

step "Trivy (Luecken in npm, pip und cargo, Geheimnisse - ab HIGH)"
if command -v trivy >/dev/null 2>&1; then
  trivy fs --quiet --ignorefile .trivyignore.yaml --exit-code 1 --scanners vuln,secret --severity HIGH,CRITICAL \
    --skip-dirs node_modules --skip-dirs .venv --skip-dirs build --skip-dirs dist --skip-dirs core/native/target \
    --skip-dirs .svelte-kit --skip-dirs core/data . || FAILED=1
else
  echo "trivy fehlt (brew install trivy) - ohne diese Pruefung kein gruenes Ergebnis."
  FAILED=1
fi

if [ "$FAILED" -ne 0 ]; then
  printf '\nSicherheitsprüfung: es gibt Befunde (siehe oben).\n' >&2
  exit 1
fi
printf '\nSicherheitsprüfung: ohne Befunde.\n'
