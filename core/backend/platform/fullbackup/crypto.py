"""
Das verschluesselte Format der Voll-Sicherung (`docs/roadmap/v1-3-2/voll-sicherung.md`).

    Kopf   b"WSBAK\\x00\\x01\\x00" | Salz (16) | log2(N) fuer scrypt (1) | Nonce-Praefix (8)
    Stuecke  Laenge (4, hoechstes Bit = letztes Stueck) | AES-256-GCM(Klartext) mit Tag

- Der Schluessel kommt aus dem Passwort mit **scrypt** (N aus dem Kopf, r=8, p=1).
- Jedes Stueck (hoechstens `CHUNK` Bytes Klartext) hat seine eigene Nonce: Praefix + Zaehler.
  Als zusaetzliche Daten (AAD) gehen Kopf, Zaehler und „letztes Stueck“ mit hinein - wer Stuecke
  vertauscht, weglaesst, anhaengt oder die Datei abschneidet, faellt beim Lesen auf.
- Ein falsches Passwort und eine beschaedigte Datei sehen gleich aus: das erste Stueck laesst sich
  nicht entschluesseln. Mehr verraet die Meldung nicht.
"""

from __future__ import annotations

import io
import os
import struct

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

MAGIC = b"WSBAK\x00\x01\x00"
#: Klartext je Stueck.
CHUNK = 1024 * 1024
#: scrypt mit N = 2^17 braucht 128 MiB - genug gegen Raten, wenig fuer einen Server.
LOG2_N = 17
HEADER = len(MAGIC) + 16 + 1 + 8
LAST = 0x80000000


class BackupCryptoError(ValueError):
    """Passwort falsch oder Datei beschaedigt - ein Satz fuer die Oberflaeche."""


def _key(password: str, salt: bytes, log2_n: int) -> bytes:
    if not password:
        raise BackupCryptoError("Das Passwort fehlt.")
    if not 14 <= log2_n <= 22:
        raise BackupCryptoError("Diese Datei ist keine Sicherung der WebSuite.")
    return Scrypt(salt=salt, length=32, n=2 ** log2_n, r=8, p=1).derive(password.encode())


def _aad(header: bytes, counter: int, last: bool) -> bytes:
    return header + struct.pack(">QB", counter, 1 if last else 0)


class EncryptingWriter(io.RawIOBase):
    """Schreibt verschluesselt in `raw` - zuerst den Kopf, am Ende (`close`) das letzte Stueck."""

    def __init__(self, raw, password: str, log2_n: int = LOG2_N):
        super().__init__()
        self._raw = raw
        salt, prefix = os.urandom(16), os.urandom(8)
        self._header = MAGIC + salt + bytes([log2_n]) + prefix
        self._aes = AESGCM(_key(password, salt, log2_n))
        self._prefix = prefix
        self._counter = 0
        self._buffer = bytearray()
        raw.write(self._header)

    def writable(self) -> bool:
        return True

    def write(self, data) -> int:
        self._buffer += data
        while len(self._buffer) > CHUNK:
            self._emit(bytes(self._buffer[:CHUNK]), last=False)
            del self._buffer[:CHUNK]
        return len(data)

    def _emit(self, plain: bytes, last: bool) -> None:
        nonce = self._prefix + struct.pack(">I", self._counter)
        sealed = self._aes.encrypt(nonce, plain, _aad(self._header, self._counter, last))
        self._raw.write(struct.pack(">I", len(sealed) | (LAST if last else 0)) + sealed)
        self._counter += 1

    def close(self) -> None:
        if not self.closed:
            self._emit(bytes(self._buffer), last=True)
            self._buffer.clear()
        super().close()


def decrypt_chunks(raw, password: str):
    """Die Stuecke im Klartext - wirft `BackupCryptoError`, sobald etwas nicht stimmt."""
    header = raw.read(HEADER)
    if len(header) != HEADER or not header.startswith(MAGIC):
        raise BackupCryptoError("Diese Datei ist keine Sicherung der WebSuite.")
    salt, log2_n, prefix = header[8:24], header[24], header[25:33]
    aes = AESGCM(_key(password, salt, log2_n))
    counter = 0
    while True:
        size = raw.read(4)
        if len(size) != 4:
            raise BackupCryptoError("Die Datei ist unvollständig - das letzte Stück fehlt.")
        (value,) = struct.unpack(">I", size)
        last, length = bool(value & LAST), value & ~LAST
        if length > CHUNK + 16:
            raise BackupCryptoError("Passwort falsch oder Datei beschädigt.")
        sealed = raw.read(length)
        if len(sealed) != length:
            raise BackupCryptoError("Die Datei ist unvollständig.")
        try:
            plain = aes.decrypt(prefix + struct.pack(">I", counter), sealed, _aad(header, counter, last))
        except InvalidTag as exc:
            raise BackupCryptoError("Passwort falsch oder Datei beschädigt.") from exc
        yield plain
        counter += 1
        if last:
            if raw.read(1):
                raise BackupCryptoError("Hinter dem letzten Stück steht noch etwas - die Datei ist verändert.")
            return


class DecryptingReader(io.RawIOBase):
    """Liest entschluesselt - fuer `tarfile.open(fileobj=…, mode="r|")`."""

    def __init__(self, raw, password: str):
        super().__init__()
        self._chunks = decrypt_chunks(raw, password)
        self._buffer = b""
        self._done = False

    def readable(self) -> bool:
        return True

    def readinto(self, target) -> int:
        while not self._buffer and not self._done:
            try:
                self._buffer = next(self._chunks)
            except StopIteration:
                self._done = True
        n = min(len(target), len(self._buffer))
        target[:n] = self._buffer[:n]
        self._buffer = self._buffer[n:]
        return n
