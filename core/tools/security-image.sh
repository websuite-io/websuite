#!/usr/bin/env bash
#
# Das Docker-Image pruefen - `npm run security:image`. Vor jedem Veroeffentlichen eines Images.
#
# Baut das Image aus products/websuite/docker/Containerfile (wie compose.build.yaml) und laesst Trivy darueber
# laufen: bekannte Luecken im Betriebssystem und in allen Paketen des Images, dazu Geheimnisse in seinen
# Dateien - ab HIGH scheitert es. Was ins Image darf, bestimmt Containerfile.dockerignore (Positivliste).

set -uo pipefail
cd "$(dirname "$0")/../.."
command -v docker >/dev/null || { echo "docker fehlt" >&2; exit 1; }
command -v trivy >/dev/null || { echo "trivy fehlt (brew install trivy)" >&2; exit 1; }
TAG="${WEBSUITE_SCAN_IMAGE:-websuite-security-scan:local}"
# Welches Image: Vorgabe die App; die Doku-Seite (products/websuite/docs-site/Containerfile) geht genauso durch.
CONTAINERFILE="${WEBSUITE_SCAN_CONTAINERFILE:-products/websuite/docker/Containerfile}"

echo "→ Image bauen ($TAG)"
# --pull: die Basis-Images frisch - sonst prueft man einen alten Stand aus dem Zwischenspeicher.
docker build -q --pull -f "$CONTAINERFILE" -t "$TAG" . >/dev/null || exit 1
echo "→ Trivy (Luecken und Geheimnisse, ab HIGH)"
trivy image --quiet --ignorefile .trivyignore.yaml --exit-code 1 --scanners vuln,secret --severity HIGH,CRITICAL --ignore-unfixed "$TAG"
