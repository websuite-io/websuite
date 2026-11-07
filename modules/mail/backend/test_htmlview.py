"""Mail 0.2: HTML-Ansicht - bereinigt, Bilder von aussen blockiert, nur auf Klick ueber den Server geholt."""

import json
from datetime import datetime, timezone
from email.message import EmailMessage

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.outbound import client as outbound
from core.backend.registry.rights import write_rights

from . import htmlview, store
from .models import Message
from .testing import make_mailbox

AT = datetime(2026, 10, 30, 9, 0, tzinfo=timezone.utc)
PW = "Richtig-2026-x"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40

BOESE = """<html><head><title>Titel</title><style>body{background:url(https://spion.example/css)}</style>
<meta http-equiv="refresh" content="0;url=https://spion.example/"><base href="https://spion.example/"></head>
<body onload="alert(1)"><p style="color:red;background-image:url(https://spion.example/bg);position:fixed">Hallo
<a href="https://ziel.example/pfad?a=1&amp;b=&quot;2" title="https://bank.example" onclick="x()">Link</a>
<a href="javascript:alert(1)">js</a> <a href="data:text/html,x">data</a> <a href="/relativ">rel</a></p>
<img src="https://spion.example/pixel.gif" onerror="alert(1)"><img src="data:image/png;base64,iVBORw0KGgo=">
<img src="data:image/svg+xml;base64,PHN2Zz4="><img src="cid:bild1">
<form action="https://spion.example/"><input name="pw"><button>Senden</button></form>
<script>alert(1)</script><iframe src="https://spion.example/"></iframe><svg><script>alert(2)</script></svg>
<object data="https://spion.example/x"></object><table><tr><td colspan="2" onmouseover="x()">Zelle</td></tr></table>
</body></html>"""


def html_mail(html: str, text: str = "") -> bytes:
    message = EmailMessage()
    message["From"] = "Kim <kim@kunde.example>"
    message["To"] = "support@example.org"
    message["Subject"] = "Newsletter"
    message["Message-ID"] = "<html-1@kunde.example>"
    if text:
        message.set_content(text)
        message.add_alternative(html, subtype="html")
    else:
        message.set_content(html, subtype="html")
    return message.as_bytes()


def test_html_wird_bereinigt():
    clean = htmlview.sanitize(BOESE)
    for verboten in ("<script", "onload", "onerror", "onclick", "onmouseover", "javascript:", "<form", "<input",
                     "<iframe", "<svg", "<object", "<style", "<meta", "<base", "background-image", "position",
                     "spion.example/css", "spion.example/bg", "data:text/html", "/relativ", "image/svg", "cid:",
                     "Titel", 'title="https://bank.example"'):
        assert verboten not in clean, verboten
    assert '<td colspan="2">Zelle</td>' in clean and 'style="color:red"' in clean
    assert 'src="data:image/png;base64,iVBORw0KGgo="' in clean
    # Bilder von aussen bleiben im Gespeicherten - blockiert wird beim Zeigen.
    assert htmlview.external_images(clean) == ["https://spion.example/pixel.gif"]


def test_dokument_blockiert_bilder_und_zeigt_das_ziel():
    document, blocked = htmlview.document(htmlview.sanitize(BOESE))
    assert blocked == 1 and "spion.example/pixel.gif" not in document
    assert f'<meta http-equiv="Content-Security-Policy" content="{htmlview.CSP}">' in document
    assert "default-src 'none'" in htmlview.CSP and "img-src data:" in htmlview.CSP
    # Links: neuer Tab, ohne Opener und Referrer, das Ziel als Tooltip - kein eigener Titel der Mail.
    link = 'href="https://ziel.example/pfad?a=1&amp;b=&quot;2" title="https://ziel.example/pfad?a=1&amp;b=&quot;2"'
    assert link in document
    assert 'target="_blank"' in document and "noopener noreferrer" in document
    # Mit geladenen Bildern: eingebettet als data:, nichts von aussen.
    document, blocked = htmlview.document(htmlview.sanitize(BOESE),
                                          {"https://spion.example/pixel.gif": "data:image/gif;base64,R0lG"})
    assert blocked == 0 and 'src="data:image/gif;base64,R0lG"' in document


def test_abholen_speichert_nur_bereinigtes_html(db):
    box = make_mailbox()
    message = store.ingest(box, html_mail(BOESE, text="Hallo als Text"))
    assert message.text == "Hallo als Text"
    assert message.html and "<script" not in message.html and "onerror" not in message.html
    nur_text = store.ingest(box, html_mail("", text="nur Text").replace(b"html-1", b"html-2"))
    assert nur_text.html == ""


class Antwort:
    def __init__(self, status=200, body=b"", headers=None):
        self.status_code, self.headers, self.body = status, headers or {}, body


class Teile:
    def __init__(self, body):
        self.body, self.closed = body, False

    def __iter__(self):
        yield self.body

    def close(self):
        self.closed = True


@pytest.fixture
def netz(monkeypatch):
    """Ein Netz im Speicher fuer `outbound.stream`: Adresse → (Status, Inhalt, Kopf)."""
    seiten, aufrufe = {}, []

    def stream(method, url, **kwargs):
        aufrufe.append((url, kwargs))
        status, body, headers = seiten.get(url, (404, b"", {}))
        return Antwort(status, body, headers), Teile(body)

    monkeypatch.setattr(outbound, "stream", stream)
    return seiten, aufrufe


def test_bilder_laden_holt_der_server_ohne_cookies(netz):
    seiten, aufrufe = netz
    html = ('<img src="https://bilder.example/a.png"><img src="https://bilder.example/seite.html">'
            '<img src="https://bilder.example/gross.png"><img src="https://bilder.example/weiter">')
    seiten["https://bilder.example/a.png"] = (200, PNG, {})
    seiten["https://bilder.example/seite.html"] = (200, b"<script>alert(1)</script>", {})
    seiten["https://bilder.example/gross.png"] = (200, PNG + b"\x00" * htmlview.MAX_IMAGE_BYTES, {})
    seiten["https://bilder.example/weiter"] = (302, b"", {"location": "/a.png"})
    loaded = htmlview.load_images(html)
    assert set(loaded) == {"https://bilder.example/a.png", "https://bilder.example/weiter"}
    assert all(v.startswith("data:image/png;base64,") for v in loaded.values())
    # Jeder Abruf (auch nach einer Umleitung) nur ins Internet, ohne Cookies oder Anmeldung.
    assert aufrufe and all(kw["public_only"] is True for _, kw in aufrufe)
    assert all("cookies" not in kw and "Cookie" not in (kw.get("headers") or {}) for _, kw in aufrufe)
    document, blocked = htmlview.document(html, loaded)
    assert blocked == 2 and "bilder.example" not in document.split("<body>")[1]


def test_bilder_laden_scheitert_still_am_eigenen_netz(monkeypatch):
    def privat(method, url, **kwargs):
        assert kwargs["public_only"] is True
        raise outbound.PrivateTarget("intern")

    monkeypatch.setattr(outbound, "stream", privat)
    assert htmlview.load_images('<img src="https://intern.example/a.png">') == {}


# --- API ------------------------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"


def team(client, name="anna", group="team"):
    user = get_user_model().objects.create_user(name, password=PW)
    user.groups.add(Group.objects.get_or_create(name=group)[0])
    from django.conf import settings

    write_rights(settings.DATA_DIR, {"groups": {group: ["mail.read"]}, "users": {}})
    assert client.login(username=name, password=PW)
    return user


def test_html_ansicht_ueber_die_api(client, db, netz):
    seiten, _ = netz
    seiten["https://spion.example/pixel.gif"] = (200, b"GIF89a" + b"\x00" * 20, {})
    box = make_mailbox(groups=["team"])
    message = store.ingest(box, html_mail(BOESE, text="Text"))
    ohne = store.ingest(box, html_mail("", text="nur Text").replace(b"html-1", b"html-2"))
    team(client)
    thread = client.get(f"/api/mail/threads/{message.id}").json()
    assert thread["messages"][0]["has_html"] is True and "html" not in thread["messages"][0]
    view = client.get(f"/api/mail/messages/{message.id}/html").json()
    assert view["blocked"] == 1 and "<script" not in view["document"] and "spion.example/pixel" not in view["document"]
    assert client.get(f"/api/mail/messages/{ohne.id}/html").status_code == 404
    # Bilder nur mit POST (es geht etwas nach aussen) - ein Link von fremder Seite (GET) holt nichts.
    assert client.get(f"/api/mail/messages/{message.id}/html/images").status_code == 405
    loaded = client.post(f"/api/mail/messages/{message.id}/html/images", data=json.dumps({}),
                         content_type="application/json").json()
    assert loaded["blocked"] == 0 and 'src="data:image/gif;base64,' in loaded["document"]


def test_html_nur_wer_die_mail_sieht(client, db):
    box = make_mailbox(groups=["vertrieb"])
    message = store.ingest(box, html_mail(BOESE, text="Text"))
    team(client)
    assert client.get(f"/api/mail/messages/{message.id}/html").status_code == 404
    assert client.post(f"/api/mail/messages/{message.id}/html/images").status_code == 404
    assert Message.objects.filter(pk=message.pk).exists()
