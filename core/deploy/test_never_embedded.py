"""
Seiten, die nie eingebettet werden (Core 1.3.8): ein Modul nennt sie in `module.json`, `install.sh`
schreibt daraus die Rahmen-Regel in den Caddy-Block - nur fuer Pfade des Moduls, nie eine Anweisung
aus der Datei in die Konfiguration.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
LINUX = ROOT / "core" / "deploy" / "linux"
sys.path.insert(0, str(LINUX))

import never_embedded  # noqa: E402


def _module(root: Path, name: str, data: dict, extension: str = "", ext_data: dict | None = None) -> None:
    folder = root / "modules" / name
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "module.json").write_text(json.dumps({"name": name, **data}), encoding="utf-8")
    if extension:
        ext = folder / "extensions" / extension
        ext.mkdir(parents=True)
        (ext / "extension.json").write_text(json.dumps(ext_data or {}), encoding="utf-8")


def test_pfade_der_module_und_erweiterungen(tmp_path):
    _module(tmp_path, "portal", {"never_embedded": ["/portal"]})
    _module(tmp_path, "shop", {}, "kasse", {"never_embedded": ["/shop/kasse"]})
    _module(tmp_path, "ohne", {})
    assert never_embedded.paths(tmp_path) == ["/portal", "/shop/kasse"]
    block = never_embedded.rule(never_embedded.paths(tmp_path))
    assert "@never_embedded path /portal /portal/* /shop/kasse /shop/kasse/*" in block
    assert "frame-ancestors 'self'" in block and 'X-Frame-Options "SAMEORIGIN"' in block


@pytest.mark.parametrize("entry", [
    "/", "/andere", "/portalx", "portal", "/portal/../andere", "/portal/*", "/Portal",
    "/portal\n}\nhandle {\n\trespond 200", '/portal" {', "/portal /andere", 7, None, {"path": "/portal"},
])
def test_nur_eigene_pfade_nie_anweisungen(tmp_path, entry, capsys):
    """Kein Modul sperrt die ganze App oder fremde Seiten, und nichts aus der Datei wird zu Caddy-Text."""
    _module(tmp_path, "portal", {"never_embedded": [entry]})
    assert never_embedded.paths(tmp_path) == []
    assert "ignoriert" in capsys.readouterr().err


def test_ohne_pfade_keine_regel(tmp_path):
    _module(tmp_path, "portal", {"never_embedded": "/portal"})
    snippet = "a {\n\t@@NEVER_EMBEDDED@@\n}\n"
    assert never_embedded.fill(snippet, tmp_path) == "a {\n}\n"


def test_der_block_des_core_hat_den_platzhalter():
    text = (LINUX / "Caddyfile.snippet").read_text(encoding="utf-8")
    assert text.count("@@NEVER_EMBEDDED@@") == 1
    install = (LINUX / "install.sh").read_text(encoding="utf-8")
    assert 'python3 -I "$HERE/never_embedded.py" "$APP"' in install


def _routes_with_frame_rule(node, found):
    if isinstance(node, dict):
        if "frame-ancestors 'self'" in json.dumps(node.get("handle", [])) and "match" in node:
            found.append(sorted(p for m in node["match"] for p in m.get("path", [])))
        for value in node.values():
            _routes_with_frame_rule(value, found)
    elif isinstance(node, list):
        for value in node:
            _routes_with_frame_rule(value, found)
    return found


@pytest.mark.skipif(shutil.which("caddy") is None, reason="caddy nicht installiert")
def test_caddy_nimmt_den_block_und_schuetzt_nur_diese_seiten(tmp_path):
    """Wie install.sh: Platzhalter ersetzen, dann prueft Caddy selbst - die Regel gilt nur fuer die Pfade."""
    _module(tmp_path, "portal", {"never_embedded": ["/portal"]})
    text = (LINUX / "Caddyfile.snippet").read_text(encoding="utf-8")
    for key, value in {"@@ADDRESS@@": "http://:8080", "@@TLS@@": "", "@@API_PORT@@": "8150", "@@HSTS@@": "",
                       "@@DATA@@": str(tmp_path / "data"), "@@APP@@": str(tmp_path)}.items():
        text = text.replace(key, value)
    script = subprocess.run([sys.executable, "-I", str(LINUX / "never_embedded.py"), str(tmp_path)], input=text,
                            capture_output=True, text=True, timeout=30, check=True)
    config = tmp_path / "Caddyfile"
    config.write_text(script.stdout, encoding="utf-8")
    result = subprocess.run(["caddy", "adapt", "--adapter", "caddyfile", "--config", str(config)],
                            capture_output=True, text=True, timeout=60,
                            env={"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": str(tmp_path)})
    assert result.returncode == 0, result.stderr[-2000:]
    assert _routes_with_frame_rule(json.loads(result.stdout), []) == [["/portal", "/portal/*"]]
    assert "X-Frame-Options" in result.stdout
