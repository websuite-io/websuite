"""
Rust und ssh-keygen pruefen Signaturen gleich (Core 1.3.10, `core/native/modulstack_safe/src/sshsig.rs`).

Jeder Fall laeuft durch beide Wege: `signatures.verify` (Rust, wo es kann) und
`signatures.verify_ssh_keygen` - derselbe Name oder beide `None`. Die Signaturen macht ein echtes
`ssh-keygen -Y sign`; geprueft werden falscher Schluessel, falscher Zweck, veraenderte Daten, Listen
von Zwecken, mehrere Namen, kaputte Signaturen und was Rust an ssh-keygen weiterreicht.
"""

import random
import shutil
import subprocess
from pathlib import Path

import pytest

from core.backend import native
from core.backend.platform import signatures

pytestmark = [
    pytest.mark.skipif(not native.available(), reason="Rust-Teil nicht gebaut (`npm run native`)"),
    pytest.mark.skipif(not shutil.which("ssh-keygen"), reason="ssh-keygen fehlt"),
]


def schluessel(folder: Path, name: str, art: str = "ed25519") -> tuple[Path, str]:
    key = folder / name
    extra = ["-b", "2048"] if art == "rsa" else []
    subprocess.run(["ssh-keygen", "-q", "-t", art, *extra, "-N", "", "-C", name, "-f", str(key)], check=True)
    return key, " ".join(key.with_suffix(".pub").read_text().split()[:2])


def signiere(key: Path, data: bytes, namespace: str, folder: Path) -> bytes:
    datei = folder / "daten"
    datei.write_bytes(data)
    (folder / "daten.sig").unlink(missing_ok=True)  # ssh-keygen ueberschreibt keine alte Signatur
    subprocess.run(["ssh-keygen", "-q", "-Y", "sign", "-f", str(key), "-n", namespace, str(datei)], check=True,
                   capture_output=True)
    return (folder / "daten.sig").read_bytes()


def gleich(data: bytes, sig: bytes, namespace: str, allowed: Path, erwartet: str | None):
    rust = signatures._verify_native(data, sig, namespace, allowed)
    keygen = signatures.verify_ssh_keygen(data, sig, namespace, allowed)
    assert keygen == erwartet
    assert signatures.verify(data, sig, namespace, allowed) == erwartet
    return rust


@pytest.fixture
def paar(tmp_path):
    a, a_pub = schluessel(tmp_path, "a")
    b, b_pub = schluessel(tmp_path, "b")
    return tmp_path, (a, a_pub), (b, b_pub)


def test_faelle(paar):
    folder, (a, a_pub), (b, b_pub) = paar
    allowed = folder / "allowed_signers"
    allowed.write_text(
        f"# Kommentar\n\nalice {a_pub}\nbob namespaces=\"katalog,hinweise\" {b_pub}\n", encoding="utf-8")
    data = b"katalog-inhalt\n" * 50
    sig_a = signiere(a, data, "katalog", folder)
    sig_b = signiere(b, data, "katalog", folder)
    sig_b_fremd = signiere(b, data, "anderes", folder)

    assert gleich(data, sig_a, "katalog", allowed, "alice") == "alice"
    assert gleich(data, sig_b, "katalog", allowed, "bob") == "bob"
    # Falscher Zweck beim Pruefen, Zweck nicht erlaubt, veraenderte Daten, kaputt, leer.
    assert gleich(data, sig_a, "hinweise", allowed, None) is None
    assert gleich(data, sig_b_fremd, "anderes", allowed, None) is None
    assert gleich(data + b"x", sig_a, "katalog", allowed, None) is None
    assert gleich(data, sig_a[:-40] + sig_a[-1:], "katalog", allowed, None) is None
    assert gleich(data, b"keine signatur", "katalog", allowed, None) is None
    assert gleich(data, b"", "katalog", allowed, None) is None


def test_unbekannter_schluessel(paar):
    folder, (a, _), (_, b_pub) = paar
    allowed = folder / "allowed_signers"
    allowed.write_text(f"bob {b_pub}\n", encoding="utf-8")
    sig = signiere(a, b"x", "katalog", folder)
    assert gleich(b"x", sig, "katalog", allowed, None) is None


def test_reihenfolge_der_namen(paar):
    """Derselbe Schluessel unter zwei Namen - der erste Name der Liste gewinnt, wie in Python."""
    folder, (a, a_pub), (_, b_pub) = paar
    allowed = folder / "allowed_signers"
    allowed.write_text(f"erst {b_pub}\nzweit {a_pub}\nerst {a_pub}\n", encoding="utf-8")
    sig = signiere(a, b"x", "katalog", folder)
    assert gleich(b"x", sig, "katalog", allowed, "erst") == "erst"


def test_zufaellig_veraenderte_signaturen(paar):
    folder, (a, a_pub), _ = paar
    allowed = folder / "allowed_signers"
    allowed.write_text(f"alice {a_pub}\n", encoding="utf-8")
    data = b"daten"
    sig = signiere(a, data, "katalog", folder)
    zufall = random.Random(1310)
    for _ in range(60):
        kaputt = bytearray(sig)
        for _ in range(zufall.randint(1, 3)):
            kaputt[zufall.randrange(len(kaputt))] = zufall.randrange(256)
        rust = signatures._verify_native(data, bytes(kaputt), "katalog", allowed)
        keygen = signatures.verify_ssh_keygen(data, bytes(kaputt), "katalog", allowed)
        # Rust darf nur weiterreichen (dann entscheidet ssh-keygen), sonst muss es dasselbe sagen.
        assert rust is signatures._UNSURE or rust == keygen, bytes(kaputt)


@pytest.mark.parametrize("zeile", [
    'alice valid-before="20990101" {key}',
    "ali* {key}",
    'alice namespaces="kat*" {key}',
    "alice,bob {key}",
    'alice cert-authority {key}',
])
def test_an_ssh_keygen_weitergereicht(paar, zeile):
    folder, (a, a_pub), _ = paar
    allowed = folder / "allowed_signers"
    allowed.write_text(zeile.format(key=a_pub) + "\n", encoding="utf-8")
    sig = signiere(a, b"x", "katalog", folder)
    assert signatures._verify_native(b"x", sig, "katalog", allowed) is signatures._UNSURE
    assert signatures.verify(b"x", sig, "katalog", allowed) == signatures.verify_ssh_keygen(
        b"x", sig, "katalog", allowed)


def test_rsa_geht_an_ssh_keygen(tmp_path):
    key, pub = schluessel(tmp_path, "r", "rsa")
    allowed = tmp_path / "allowed_signers"
    allowed.write_text(f"rsa {pub}\n", encoding="utf-8")
    sig = signiere(key, b"x", "katalog", tmp_path)
    assert signatures._verify_native(b"x", sig, "katalog", allowed) is signatures._UNSURE
    assert signatures.verify(b"x", sig, "katalog", allowed) == "rsa"


def test_rsa_signatur_bei_ed25519_liste(paar, tmp_path):
    folder, _, (_, b_pub) = paar
    key, _ = schluessel(tmp_path, "r2", "rsa")
    allowed = folder / "allowed_signers"
    allowed.write_text(f"bob {b_pub}\n", encoding="utf-8")
    sig = signiere(key, b"x", "katalog", tmp_path)
    assert signatures.verify(b"x", sig, "katalog", allowed) is None


def test_ohne_rust(paar, monkeypatch):
    folder, (a, a_pub), _ = paar
    allowed = folder / "allowed_signers"
    allowed.write_text(f"alice {a_pub}\n", encoding="utf-8")
    sig = signiere(a, b"x", "katalog", folder)
    monkeypatch.setenv("MODULSTACK_NATIVE", "0")
    native.reset_for_tests()
    try:
        assert signatures._verify_native(b"x", sig, "katalog", allowed) is signatures._UNSURE
        assert signatures.verify(b"x", sig, "katalog", allowed) == "alice"
    finally:
        monkeypatch.delenv("MODULSTACK_NATIVE")
        native.reset_for_tests()
