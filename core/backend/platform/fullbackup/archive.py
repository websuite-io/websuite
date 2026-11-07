"""
Die Datei der Voll-Sicherung: ein tar-Strom, verschluesselt (`crypto.py`), vorn `manifest.json`.

Geschrieben wird nur nach vorn (`mode="w|"`), gelesen ebenso (`mode="r|"`) - die Datei kann
viele Gigabyte gross sein und wird nie ganz in den Speicher gelesen. Das Manifest steht als erstes
Mitglied darin; `read_manifest` liest nur bis dorthin und prueft dabei schon das Passwort.
"""

from __future__ import annotations

import io
import json
import re
import tarfile
import time
from datetime import datetime
from pathlib import Path

from core.backend.platform.fullbackup.crypto import BackupCryptoError, DecryptingReader, EncryptingWriter

FORMAT = 1
MANIFEST = "manifest.json"
#: Mehr steht in keinem Manifest - wer mehr schickt, schickt keine Sicherung.
MANIFEST_LIMIT = 1024 * 1024


def filename(hostname: str, at: datetime | None = None) -> str:
    """`websuite-<server>-<datum>.wsbak` - nur Zeichen, die in jedem Dateinamen gehen."""
    name = re.sub(r"[^A-Za-z0-9.-]+", "-", hostname or "server").strip("-.")[:60] or "server"
    return f"websuite-{name}-{(at or datetime.now()).strftime('%Y-%m-%d-%H%M')}.wsbak"


class Writer:
    """
    `with Writer(datei, passwort, manifest) as w: w.add_file(...); w.add_stream(...)`

    Das Manifest geht sofort als erstes Mitglied hinein; was danach kommt, nennt es unter `parts`.
    """

    def __init__(self, raw, password: str, manifest: dict, log2_n: int | None = None):
        self._crypt = EncryptingWriter(raw, password, **({"log2_n": log2_n} if log2_n else {}))
        self._tar = tarfile.open(fileobj=self._crypt, mode="w|", format=tarfile.PAX_FORMAT)
        self._add_bytes(MANIFEST, json.dumps({"format": FORMAT, **manifest}, indent=2).encode())

    def _add_bytes(self, name: str, data: bytes) -> None:
        info = tarfile.TarInfo(name)
        info.size, info.mtime, info.mode = len(data), int(time.time()), 0o600
        self._tar.addfile(info, io.BytesIO(data))

    def add_bytes(self, name: str, data: bytes) -> None:
        self._add_bytes(name, data)

    def add_path(self, name: str, path: Path) -> None:
        """Eine Datei oder einen Ordner - Verweise werden nicht verfolgt."""
        self._tar.add(str(path), arcname=name, recursive=True, filter=_no_links)

    def close(self) -> None:
        self._tar.close()
        self._crypt.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def _no_links(info: tarfile.TarInfo):
    # Verweise, Geraete und Pipes gehoeren in keine Sicherung - nur Dateien und Ordner.
    return info if info.isfile() or info.isdir() else None


def _manifest_from(tar: tarfile.TarFile) -> dict:
    first = tar.next()
    if first is None or first.name != MANIFEST or not first.isfile() or first.size > MANIFEST_LIMIT:
        raise BackupCryptoError("Diese Datei ist keine Sicherung der WebSuite.")
    try:
        data = json.loads(tar.extractfile(first).read())
    except ValueError as exc:
        raise BackupCryptoError("Diese Datei ist keine Sicherung der WebSuite.") from exc
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise BackupCryptoError("Diese Sicherung stammt aus einer anderen Version und lässt sich hier nicht lesen.")
    return data


def read_manifest(raw, password: str) -> dict:
    """Nur das Manifest - falsches Passwort und fremde Dateien fallen hier schon auf."""
    with tarfile.open(fileobj=DecryptingReader(raw, password), mode="r|") as tar:
        return _manifest_from(tar)


def verify(raw, password: str) -> dict:
    """Die ganze Datei lesen, ohne etwas abzulegen - erst wenn alles stimmt, wird eingespielt."""
    reader = DecryptingReader(raw, password)
    with tarfile.open(fileobj=reader, mode="r|") as tar:
        manifest = _manifest_from(tar)
        for member in tar:
            # Das Iterieren beginnt wieder beim Manifest - das ist schon gelesen.
            if member.isfile() and member.name != MANIFEST:
                stream = tar.extractfile(member)
                while stream.read(1024 * 1024):
                    pass
    # Bis zum letzten Stueck lesen: erst dort zeigt sich, ob die Datei vollstaendig ist.
    while reader.read(1024 * 1024):
        pass
    return manifest
