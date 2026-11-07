"""
Der WebSuite-Container hinter einem Proxy (Libre Workspace, Traefik, websuite-proxy): die Bremse
gegen Passwort-Raten (`accounts/throttle.py`) zaehlt je Adresse des Browsers. Dafuer muss der Caddy
im Container die Adresse des Browsers weitergeben - nicht die des Proxys davor, und nicht, was der
Browser selbst in X-Forwarded-For schreibt.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from core.backend.accounts import throttle

DOCKER = Path(__file__).resolve().parents[1] / "docker"
CADDYFILE = (DOCKER / "Caddyfile").read_text(encoding="utf-8")


def test_caddy_glaubt_dem_proxy_und_gibt_eine_adresse_weiter():
    servers = re.search(r"servers \{(.*?)\n\t\}", CADDYFILE, re.S).group(1)
    assert "trusted_proxies static {$WEBSUITE_TRUSTED_PROXIES}" in servers
    assert re.search(r"client_ip_headers X-Forwarded-For X-Real-IP", servers)
    # Von rechts lesen: was der Browser links hineinschreibt, zaehlt nicht.
    assert re.search(r"^\s*trusted_proxies_strict\s*$", servers, re.M)
    proxy = re.search(r"reverse_proxy 127\.0\.0\.1:8000 \{(.*?)\n\t\t\}", CADDYFILE, re.S).group(1)
    assert re.search(r"^\s*header_up X-Forwarded-For \{client_ip\}\s*$", proxy, re.M)


def test_django_zaehlt_die_adresse_die_caddy_schickt(rf):
    # So kommt es hinter Proxy -> Caddy an: von 127.0.0.1, eine Adresse - die des Browsers.
    request = rf.get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_FORWARDED_FOR="198.51.100.7")
    assert throttle.client_ip(request) == "198.51.100.7"


@pytest.mark.skipif(shutil.which("caddy") is None, reason="caddy nicht installiert")
def test_caddyfile_ist_gueltig(tmp_path):
    result = subprocess.run(["caddy", "adapt", "--adapter", "caddyfile", "--config", str(DOCKER / "Caddyfile")],
                            capture_output=True, text=True, timeout=60,
                            env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(tmp_path),
                                 "WEBSUITE_TRUSTED_PROXIES": "private_ranges", "WEBSUITE_HSTS": "off"})
    assert result.returncode == 0, result.stderr[-2000:]


def test_compose_dienste_gehaertet():
    """Kein Dienst gewinnt Rechte dazu; Linux-Faehigkeiten nur, wo ein Dienst sie braucht."""
    import yaml

    compose = yaml.safe_load((DOCKER / "compose.yaml").read_text(encoding="utf-8"))
    for name, service in compose["services"].items():
        assert "no-new-privileges:true" in service.get("security_opt", []), name
        assert service.get("cap_drop") == ["ALL"], name
        assert not service.get("privileged"), name
    # Die Zeitplaene brauchen keine; websuite nur die, die die Datei caddy aus ihrem Image mitbringt.
    assert not compose["services"]["websuite-scheduler"].get("cap_add")
    assert compose["services"]["websuite"]["cap_add"] == ["NET_BIND_SERVICE"]
    assert compose["services"]["websuite-proxy"]["cap_add"] == ["NET_BIND_SERVICE"]


def _routes_with_frame_rule(node, found):
    """Alle Routen im JSON von `caddy adapt`, die `frame-ancestors 'self'` setzen - mit ihren Pfaden."""
    if isinstance(node, dict):
        handles = json.dumps(node.get("handle", []))
        if "frame-ancestors 'self'" in handles and "match" in node:
            found.append(sorted(p for m in node["match"] for p in m.get("path", [])))
        for value in node.values():
            _routes_with_frame_rule(value, found)
    elif isinstance(node, list):
        for value in node:
            _routes_with_frame_rule(value, found)
    return found


@pytest.mark.skipif(shutil.which("caddy") is None, reason="caddy nicht installiert")
def test_kunden_portal_nicht_in_fremden_rahmen(tmp_path):
    """Die Seiten des Kunden-Portals laufen nie im Rahmen einer fremden Seite (Clickjacking) - nur dort."""
    result = subprocess.run(["caddy", "adapt", "--adapter", "caddyfile", "--config", str(DOCKER / "Caddyfile")],
                            capture_output=True, text=True, timeout=60,
                            env={"PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin", "HOME": str(tmp_path),
                                 "WEBSUITE_TRUSTED_PROXIES": "private_ranges", "WEBSUITE_HSTS": "off"})
    assert result.returncode == 0, result.stderr[-2000:]
    found = _routes_with_frame_rule(json.loads(result.stdout), [])
    assert found == [["/kundenportal", "/kundenportal/*"]]
    assert "X-Frame-Options" in result.stdout


def test_container_schuetzt_was_die_module_nennen():
    """
    Was die Module als „nie eingebettet“ melden (`never_embedded` in module.json), schreibt auf Debian
    install.sh in den Caddy-Block (Core 1.3.8); der Caddy des Containers muss dieselben Pfade schuetzen.
    """
    import sys

    root = Path(__file__).resolve().parents[3]
    sys.path.insert(0, str(root / "core" / "deploy" / "linux"))
    import never_embedded

    declared = never_embedded.paths(root)
    assert "/kundenportal" in declared
    matcher = re.search(r"@kundenportal path (.+)", CADDYFILE).group(1).split()
    assert sorted(matcher) == sorted(p for path in declared for p in (path, path + "/*"))


def test_rumpf_begrenzt_und_im_portal_enger():
    """Wie im Betrieb eine Grenze fuer jede Anfrage; das Portal (Internet) nimmt nur, was seine Endpunkte brauchen."""
    from core.backend.platform.uploads import FORM_OVERHEAD, MAX_REQUEST_BYTES, MB
    from modules.tickets.public import ATTACHMENT_REQUEST_BYTES

    def size(block: str) -> int:
        return int(re.search(r"max_size (\d+)MiB", block).group(1)) * MB

    overall = re.search(r"\trequest_body \{(.*?)\}", CADDYFILE, re.S).group(1)
    assert MAX_REQUEST_BYTES + FORM_OVERHEAD <= size(overall) <= 2200 * MB
    assert re.search(r"@portal_api path /api/portal /api/portal/\*", CADDYFILE)
    portal = re.search(r"request_body @portal_api \{(.*?)\}", CADDYFILE, re.S).group(1)
    # Dokumente (25 MB je Datei, kundenportal.dokumente) sind kleiner als die Anhaenge eines Eintrags.
    assert max(ATTACHMENT_REQUEST_BYTES, 25 * MB) + FORM_OVERHEAD <= size(portal) <= 256 * MB
