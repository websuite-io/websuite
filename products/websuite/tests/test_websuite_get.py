"""
`get.sh` (Erstinstallation, curl | bash als root): ohne Token, und nichts wird entpackt oder ausgefuehrt, bevor
Pruefsumme und Signatur des Herstellers stimmen und der Code zum signierten Paket passt.
"""

from pathlib import Path

GET = (Path(__file__).resolve().parents[3] / "get.sh").read_text(encoding="utf-8")


def test_ohne_token():
    assert "WEBSUITE_TOKEN fehlt" not in GET
    assert 'SOURCE="$FORGEJO/$REPO.git"' in GET


def test_erst_pruefen_dann_entpacken_dann_ausfuehren():
    pruefsumme = GET.index("sha256sum -c")
    signatur = GET.index("ssh-keygen -Y verify")
    entpacken = GET.index("tar --no-same-owner")
    baum = GET.index("rev-parse 'HEAD^{tree}'")
    ausfuehren = GET.index("setup-modulstack\" \\")
    assert pruefsumme < signatur < entpacken < baum < ausfuehren


def test_ohne_schluessel_keine_installation():
    """Steht noch kein Schluessel im Skript, bricht es ab - ausser ausdruecklich `WEBSUITE_ALLOW_UNSIGNED=1`."""
    assert "SCHLUESSEL-FOLGT*)" in GET and 'WEBSUITE_ALLOW_UNSIGNED:-}" = 1 ] || fail' in GET
