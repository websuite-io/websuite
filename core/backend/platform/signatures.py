"""
Signaturen pruefen (SSHSIG) - Ed25519 im Rust-Teil des Core (`sshsig.rs`, Bibliothek `ssh-key`),
alles andere mit `ssh-keygen -Y verify`. Eigene Kryptographie gibt es nicht.

Wem vertraut wird, steht in `core/keys/allowed_signers` (Format von ssh-keygen): ein Name, die
Zwecke (`namespaces`) und der oeffentliche Schluessel. Der private Schluessel bleibt beim, der
freigibt (`npm run module:release -- … --katalog …` mit `MODULSTACK_SIGNING_KEY`).

Genutzt vom Store fuer den Katalog (Einzel-Updates, Stufe 7): der Katalog nennt die Pruefsumme
jedes Pakets, eine gueltige Signatur auf ihm sichert also auch die Pakete. Spaeter auch fuer die
Sicherheitshinweise (Core 1.3.2). Ohne eingetragenen Schluessel oder ohne `ssh-keygen` ist nichts
gueltig signiert - das ist kein Fehler, nur „nicht signiert“.

Rust kennt nur, was es genau wie ssh-keygen auswertet (Ed25519, `namespaces="…"`, Namen ohne
Platzhalter); bei allem anderen meldet es „unsupported“, und ssh-keygen entscheidet. Die Python-Fassung
bleibt, solange Rust neu ist (`MODULSTACK_NATIVE=0`).
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

TRUSTED = Path(__file__).resolve().parents[2] / "keys" / "allowed_signers"


def principals(allowed: Path | None = None) -> list[str]:
    allowed = allowed or TRUSTED
    try:
        lines = allowed.read_text().splitlines()
    except OSError:
        return []
    return [line.split()[0] for line in lines if line.strip() and not line.lstrip().startswith("#")]


_UNSURE = object()


def _verify_native(data: bytes, signature: bytes, namespace: str, allowed: Path) -> str | None | object:
    """Mit Rust - `_UNSURE`, wenn es Rust nicht gibt oder es ssh-keygen fragen will."""
    from core.backend import native

    module = native.module()
    if module is None:
        return _UNSURE
    try:
        text = allowed.read_text(encoding="utf-8")
    except OSError:
        return None
    except UnicodeDecodeError:
        return _UNSURE
    try:
        return module.sshsig_verify(data, signature, namespace, text)
    except native.error_type():
        return _UNSURE


def verify(data: bytes, signature: bytes, namespace: str, allowed: Path | None = None) -> str | None:
    """Wer `data` signiert hat (ein Name aus `allowed`) - oder `None`, wenn niemand Vertrautes."""
    allowed = allowed or TRUSTED
    found = _verify_native(data, signature, namespace, allowed)
    return verify_ssh_keygen(data, signature, namespace, allowed) if found is _UNSURE else found


def verify_ssh_keygen(data: bytes, signature: bytes, namespace: str, allowed: Path | None = None) -> str | None:
    """Wie `verify`, immer mit ssh-keygen."""
    allowed = allowed or TRUSTED
    names = principals(allowed)
    tool = shutil.which("ssh-keygen")
    if not names or not tool or not signature:
        return None
    with tempfile.TemporaryDirectory() as folder:
        sig = Path(folder) / "signatur.sig"
        sig.write_bytes(signature)
        for name in names:
            try:
                result = subprocess.run(
                    [tool, "-Y", "verify", "-f", str(allowed), "-I", name, "-n", namespace, "-s", str(sig)],
                    input=data, capture_output=True, timeout=15,
                )
            except (OSError, subprocess.SubprocessError):
                return None
            if result.returncode == 0:
                return name
    return None
