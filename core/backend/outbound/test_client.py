"""Der Client nach aussen: Wiederholung, Grenzen, Protokoll - ohne Netz."""

import httpx
import pytest

from core.backend import outbound
from core.backend.outbound import client as client_module
from core.backend.platform.models import OutboundCall


@pytest.fixture
def netz(monkeypatch):
    """Ein Netz aus einer Liste von Antworten; jede Anfrage nimmt die naechste."""
    calls = []

    def install(*answers):
        queue = list(answers)

        def handler(request):
            calls.append(request)
            answer = queue.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(handler))
        monkeypatch.setattr(client_module, "BACKOFF", (0, 0))
        return calls

    return install


def test_ein_erfolg_wird_protokolliert(db, netz):
    calls = netz(httpx.Response(200, json={"ok": True}))
    response = outbound.request("GET", "https://nocodb.example/api/x?token=geheim", purpose="crm.nocodb",
                                headers={"xc-token": "geheim"})
    assert response.json() == {"ok": True}
    assert calls[0].headers["User-Agent"].startswith("Modulstack/")
    row = OutboundCall.objects.get()
    assert (row.ok, row.status, row.host, row.path, row.purpose) == (True, 200, "nocodb.example", "/api/x", "crm.nocodb")
    # Weder Abfrage noch Header im Protokoll.
    assert "geheim" not in f"{row.path}{row.error}"


def test_get_wird_bei_netzfehler_und_503_wiederholt(db, netz):
    calls = netz(httpx.ConnectError("weg"), httpx.Response(503), httpx.Response(200))
    assert outbound.request("GET", "https://x.example/").status_code == 200
    assert len(calls) == 3
    assert OutboundCall.objects.get().attempts == 3


def test_post_wird_nicht_von_selbst_wiederholt(db, netz):
    calls = netz(httpx.ConnectError("weg"), httpx.Response(201))
    with pytest.raises(outbound.OutboundError, match="nicht erreichbar"):
        outbound.request("POST", "https://x.example/rows", json={"a": 1})
    assert len(calls) == 1


def test_post_mit_retry_darf_wiederholen(db, netz):
    netz(httpx.ConnectError("weg"), httpx.Response(201))
    assert outbound.request("POST", "https://x.example/rows", json={"a": 1}, retry=True).status_code == 201


def test_ein_fehlerstatus_wird_zu_outbound_error(db, netz):
    netz(httpx.Response(401, json={"msg": "nein"}))
    with pytest.raises(outbound.OutboundError) as info:
        outbound.request("GET", "https://x.example/")
    assert info.value.status == 401
    assert OutboundCall.objects.get().ok is False


def test_ohne_raise_kommt_die_antwort_zurueck(db, netz):
    netz(httpx.Response(404))
    assert outbound.request("GET", "https://x.example/", raise_for_status=False).status_code == 404


def test_zeitlimit_nach_allen_versuchen(db, netz):
    netz(httpx.ReadTimeout("langsam"), httpx.ReadTimeout("langsam"), httpx.ReadTimeout("langsam"))
    with pytest.raises(outbound.OutboundError, match="Zeitlimit"):
        outbound.request("GET", "https://x.example/")
    row = OutboundCall.objects.get()
    assert (row.ok, row.attempts, row.status) == (False, 3, None)


def test_zertifikate_des_systems_gelten(monkeypatch, tmp_path):
    """Eine eigene Zertifizierungsstelle, der der Server vertraut (Caddy bei `tls internal`), gilt auch hier."""
    import ssl

    import certifi

    liste = tmp_path / "ca-certificates.crt"
    liste.write_text(open(certifi.where()).read())
    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    monkeypatch.setattr(client_module, "SYSTEM_CA_FILES", (str(tmp_path / "fehlt.crt"), str(liste)))
    client_module.system_trust.cache_clear()
    try:
        assert isinstance(client_module.system_trust(), ssl.SSLContext)
        # Ohne Liste des Systems bleibt es bei der von Python.
        monkeypatch.setattr(client_module, "SYSTEM_CA_FILES", (str(tmp_path / "fehlt.crt"),))
        client_module.system_trust.cache_clear()
        assert client_module.system_trust() is True
        # SSL_CERT_FILE geht vor.
        monkeypatch.setenv("SSL_CERT_FILE", str(liste))
        client_module.system_trust.cache_clear()
        assert isinstance(client_module.system_trust(), ssl.SSLContext)
    finally:
        client_module.system_trust.cache_clear()


def test_ein_zertifikatsfehler_sagt_das(db, netz):
    netz(*[httpx.ConnectError("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed")] * 3)
    with pytest.raises(outbound.OutboundError, match="Zertifikat nicht vertrauenswürdig"):
        outbound.request("GET", "https://intern.example/", purpose="test")


def test_stream_reicht_stueckweise_durch(db, monkeypatch):
    import httpx

    from core.backend.outbound import client as client_module
    from core.backend.outbound import stream

    inhalt = b"x" * (3 * 1024 * 1024 + 5)
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(
        lambda request: httpx.Response(200, content=inhalt, headers={"Content-Type": "video/mp4"})))
    response, chunks = stream("GET", "https://lw.example/datei", purpose="test", chunk_size=1024 * 1024)
    assert response.headers["content-type"] == "video/mp4"
    teile = list(chunks)
    assert len(teile) == 4 and b"".join(teile) == inhalt


def test_nur_ziele_im_internet(monkeypatch):
    """`public_only`: kein Abruf ins eigene Netz (SSRF) - auch nicht ueber einen Namen."""
    import socket

    import pytest

    from core.backend.outbound import OutboundError, check_public

    adressen = {"intern.example": "192.168.1.5", "metadaten.example": "169.254.169.254",
                "lokal.example": "127.0.0.1", "v6.example": "::1", "draussen.example": "93.184.216.34"}
    monkeypatch.setattr(socket, "getaddrinfo",
                        lambda host, *a, **k: [(socket.AF_INET, 1, 6, "", (adressen[host], 443))])
    for host in ("intern.example", "metadaten.example", "lokal.example", "v6.example"):
        with pytest.raises(OutboundError, match="interne Netz"):
            check_public(f"https://{host}/")
    check_public("https://draussen.example/")
    with pytest.raises(OutboundError):
        check_public("file:///etc/passwd")


def test_verbindet_zur_geprueften_adresse(monkeypatch):
    """Kein zweites Aufloesen nach der Pruefung (DNS-Rebinding) - IP fest, Name fuer Host und SNI."""
    import socket

    seen = []

    class Netz(httpx.HTTPTransport):
        def handle_request(self, request):
            seen.append(request)
            return httpx.Response(200)

    monkeypatch.setattr(client_module, "_transport", Netz())
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET, 1, 6, "", ("93.184.216.34", 443))])
    client_module.request("GET", "https://beispiel.example/pfad?x=1", public_only=True)
    request = seen[0]
    assert request.url.host == "93.184.216.34" and request.url.path == "/pfad" and request.url.query == b"x=1"
    assert request.headers["Host"] == "beispiel.example"
    assert request.extensions["sni_hostname"] == "beispiel.example"

    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: [(socket.AF_INET, 1, 6, "", ("10.0.0.5", 443))])
    with pytest.raises(client_module.OutboundError, match="interne Netz"):
        client_module.request("GET", "https://beispiel.example/", public_only=True)


def test_stream_schliesst_auch_ungelesen(db, monkeypatch):
    """`close()` gibt die Verbindung frei, auch wenn der Inhalt nie gelesen wurde (HEAD, Umleitung)."""
    from core.backend.outbound import stream

    def inhalt():
        yield b"x"  # als Strom - Bytes laese der nachgebaute Transport sofort ganz

    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(lambda request: httpx.Response(200, content=inhalt())))
    response, chunks = stream("HEAD", "https://lw.example/", purpose="test")
    assert not response.is_closed
    chunks.close()
    assert response.is_closed


def test_metadaten_der_cloud_nie_auch_ohne_public_only(monkeypatch):
    """
    Auch wo das eigene Netz erlaubt ist (Webhooks, Automationen, KI-Verbindung eines Admins): nie Link-Local und die
    Metadaten-Dienste der Cloud (169.254.169.254, 100.100.100.200, fd00:ec2::254) - dort liegen Zugangsdaten des Servers.
    Das eigene Netz und localhost bleiben erreichbar (Ollama auf 127.0.0.1).
    """
    import socket

    import pytest

    from core.backend.outbound import client as outbound
    from core.backend.outbound import OutboundError, check_never

    adressen = {"metadaten.example": "169.254.169.254", "alibaba.example": "100.100.100.200",
                "aws6.example": "fd00:ec2::254", "linklocal.example": "169.254.10.1", "fe80.example": "fe80::1",
                "intern.example": "192.168.1.5", "lokal.example": "127.0.0.1"}
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [
        (socket.AF_INET6 if ":" in adressen[host] else socket.AF_INET, 1, 6, "", (adressen[host], 80))])
    monkeypatch.setattr(outbound, "_transport", None)
    monkeypatch.setenv("MODULSTACK_OUTBOUND_ALLOW_PRIVATE", "1")
    for host in ("metadaten.example", "alibaba.example", "aws6.example", "linklocal.example", "fe80.example"):
        with pytest.raises(OutboundError, match="Metadaten|Link-Local"):
            check_never(f"http://{host}/latest/meta-data/")
        with pytest.raises(OutboundError):
            outbound.request("GET", f"http://{host}/latest/meta-data/", purpose="test", retry=False)
    # Auch als Adresse geschrieben - ohne DNS.
    for literal in ("http://169.254.169.254/", "http://[fd00:ec2::254]/", "http://[::ffff:169.254.169.254]/"):
        with pytest.raises(OutboundError, match="Metadaten"):
            check_never(literal)
    assert check_never("http://93.184.216.34/") is None
    assert check_never("http://intern.example/") == "192.168.1.5"
    assert check_never("http://lokal.example:11434/") == "127.0.0.1"
