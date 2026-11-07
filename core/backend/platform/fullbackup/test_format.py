"""Das Format der Voll-Sicherung: Passwort, Abschneiden, Veraendern, Vergleich der Systeme."""

import io
import os

import pytest

from core.backend.platform.fullbackup import archive, crypto, system
from core.backend.platform.fullbackup.crypto import BackupCryptoError

#: Schnelles scrypt fuer die Tests - das Format traegt N im Kopf.
FAST = 14


def _backup(password="richtig", payload=b"", log2_n=FAST) -> bytes:
    out = io.BytesIO()
    with archive.Writer(out, password, {"core": "1.4.0"}, log2_n=log2_n) as w:
        w.add_bytes("data/notiz.txt", b"Hallo")
        if payload:
            w.add_bytes("data/gross.bin", payload)
    return out.getvalue()


def test_hin_und_zurueck():
    payload = os.urandom(3 * crypto.CHUNK + 123)  # mehrere Stuecke
    data = _backup(payload=payload)
    assert data.startswith(crypto.MAGIC) and b"Hallo" not in data
    assert archive.read_manifest(io.BytesIO(data), "richtig")["core"] == "1.4.0"
    assert archive.verify(io.BytesIO(data), "richtig")["format"] == archive.FORMAT
    plain = b"".join(crypto.decrypt_chunks(io.BytesIO(data), "richtig"))
    assert payload in plain


def test_das_echte_scrypt_geht_auch():
    data = _backup(log2_n=crypto.LOG2_N)
    assert data[24] == crypto.LOG2_N
    assert archive.read_manifest(io.BytesIO(data), "richtig")["core"] == "1.4.0"


def test_falsches_passwort():
    with pytest.raises(BackupCryptoError, match="Passwort falsch"):
        archive.read_manifest(io.BytesIO(_backup()), "falsch")


def test_abgeschnitten():
    data = _backup(payload=os.urandom(2 * crypto.CHUNK))
    for cut in (len(data) - 1, len(data) - 20, len(data) - crypto.CHUNK // 2, 40):
        with pytest.raises(BackupCryptoError):
            archive.verify(io.BytesIO(data[:cut]), "richtig")


def test_letztes_stueck_weggelassen():
    """Ohne das als letztes markierte Stueck faellt die Datei auf - auch an einer Stueckgrenze."""
    data = _backup(payload=os.urandom(2 * crypto.CHUNK))
    offset, bounds = crypto.HEADER, []
    while offset < len(data):
        (value,) = __import__("struct").unpack(">I", data[offset:offset + 4])
        offset += 4 + (value & ~crypto.LAST)
        bounds.append(offset)
    with pytest.raises(BackupCryptoError, match="unvollständig"):
        archive.verify(io.BytesIO(data[:bounds[-2]]), "richtig")


def test_veraendert_umsortiert_angehaengt():
    data = bytearray(_backup(payload=os.urandom(2 * crypto.CHUNK)))
    kaputt = bytearray(data)
    kaputt[crypto.HEADER + 100] ^= 1
    with pytest.raises(BackupCryptoError):
        archive.verify(io.BytesIO(bytes(kaputt)), "richtig")

    kopf = bytearray(data)
    kopf[10] ^= 1  # das Salz - anderer Schluessel
    with pytest.raises(BackupCryptoError):
        archive.read_manifest(io.BytesIO(bytes(kopf)), "richtig")

    # Die ersten beiden Stuecke tauschen.
    first = crypto.HEADER
    a = 4 + (int.from_bytes(data[first:first + 4]) & ~crypto.LAST)
    b = 4 + (int.from_bytes(data[first + a:first + a + 4]) & ~crypto.LAST)
    swapped = data[:first] + data[first + a:first + a + b] + data[first:first + a] + data[first + a + b:]
    with pytest.raises(BackupCryptoError):
        archive.verify(io.BytesIO(bytes(swapped)), "richtig")

    with pytest.raises(BackupCryptoError, match="verändert"):
        archive.verify(io.BytesIO(bytes(data) + b"x"), "richtig")


def test_keine_sicherung():
    with pytest.raises(BackupCryptoError, match="keine Sicherung"):
        archive.read_manifest(io.BytesIO(b"PK\x03\x04" + b"0" * 100), "x")
    with pytest.raises(BackupCryptoError, match="fehlt"):
        archive.read_manifest(io.BytesIO(_backup()), "")


def test_ohne_manifest_vorn_keine_sicherung():
    out = io.BytesIO()
    writer = crypto.EncryptingWriter(out, "pw", log2_n=FAST)
    import tarfile

    with tarfile.open(fileobj=writer, mode="w|") as tar:
        info = tarfile.TarInfo("anderes.txt")
        info.size = 1
        tar.addfile(info, io.BytesIO(b"x"))
    writer.close()
    with pytest.raises(BackupCryptoError, match="keine Sicherung"):
        archive.read_manifest(io.BytesIO(out.getvalue()), "pw")


def test_verweise_kommen_nicht_mit(tmp_path):
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / "echt.txt").write_text("ja")
    (tmp_path / "d" / "link").symlink_to("/etc/passwd")
    out = io.BytesIO()
    with archive.Writer(out, "pw", {}, log2_n=FAST) as w:
        w.add_path("data", tmp_path / "d")
    import tarfile

    with tarfile.open(fileobj=crypto.DecryptingReader(io.BytesIO(out.getvalue()), "pw"), mode="r|") as tar:
        names = [m.name for m in tar]
    assert "data/echt.txt" in names and "data/link" not in names


def test_dateiname():
    from datetime import datetime

    assert archive.filename("büro server/1", datetime(2026, 10, 22, 9, 5)) == "websuite-b-ro-server-1-2026-10-22-0905.wsbak"
    assert archive.filename("", datetime(2026, 1, 1)).startswith("websuite-server-")


def test_systemangaben_dieses_servers():
    info = system.collect("0.9.1")
    assert info["hostname"] and info["cpu"]["cores"] >= 1 and info["disks"]
    assert info["libreworkspace"] == "0.9.1"


def test_vergleich_markiert_was_weniger_ist_oder_fehlt():
    alt = {
        "cpu": {"cores": 8}, "memory": 32 * 2**30,
        "disks": [{"path": "/", "size": 1000, "used": 600}],
        "mounts": [{"path": "/mnt/storagebox", "kind": "cifs", "source": "u1.your-storagebox.de"}],
        "libreworkspace": "0.9.1", "hostname": "alt",
    }
    neu = {"cpu": {"cores": 4}, "memory": 64 * 2**30, "disks": [{"path": "/", "size": 2000, "used": 1500}],
           "mounts": [], "libreworkspace": None, "hostname": "neu"}
    rows = {r["key"]: r for r in system.compare(alt, neu)}
    assert rows["cpu"]["worse"] and not rows["memory"]["worse"] and not rows["disk"]["worse"]
    assert rows["space"]["worse"]  # 600 belegt, nur 500 frei
    assert rows["mount"]["worse"] and rows["mount"]["new"] is None
    assert rows["libreworkspace"]["worse"] and not rows["hostname"]["worse"]
    gleich = {r["key"]: r["worse"] for r in system.compare(alt, {**alt, "disks": [{"path": "/", "size": 1000, "used": 0}]})}
    assert not any(gleich.values())
