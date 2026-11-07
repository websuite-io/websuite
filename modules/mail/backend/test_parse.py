"""Der Parser haelt kaputte und boeswillige Mails aus - nie eine Ausnahme, immer Grenzen."""

from datetime import datetime, timezone

from .parse import MAX_ATTACHMENTS, MAX_PARTS, html_to_text, parse
from .demo import raw_mail

AT = datetime(2026, 10, 28, 9, 0, tzinfo=timezone.utc)


def test_einfache_mail():
    mail = parse(raw_mail("kunde@firma.example", "Kim Kunde", "Hallo", "Text\nzwei", AT))
    assert mail.from_addr == "kunde@firma.example" and mail.from_name == "Kim Kunde"
    assert mail.subject == "Hallo" and mail.text == "Text\nzwei" and mail.message_id.startswith("<")
    assert mail.date == AT and not mail.automatic


def test_kodierter_betreff_und_falscher_zeichensatz():
    raw = (b"From: =?utf-8?q?J=C3=BCrgen?= <j@x.example>\r\nSubject: =?utf-8?b?R3LDvMOfZQ==?=\r\n"
           b"Content-Type: text/plain; charset=gibtsnicht\r\n\r\nGr\xfc\xdfe")
    mail = parse(raw)
    assert mail.from_name == "Jürgen" and mail.subject == "Grüße"
    assert mail.text.startswith("Gr")  # Ersatzzeichen statt Absturz


def test_kopfzeilen_ohne_umbruch_und_steuerzeichen():
    raw = b"From: a@x.example\r\nSubject: Hallo\x07 Welt\r\n \r\nBcc: b@y.example\r\n\r\nText"
    mail = parse(raw)
    assert "\n" not in mail.subject and "\x07" not in mail.subject


def test_riesiger_kopf_wird_abgeschnitten():
    raw = b"From: a@x.example\r\n" + b"X-Lang: " + b"a" * 600_000 + b"\r\n\r\nText"
    mail = parse(raw)
    assert mail.truncated and mail.from_addr == "a@x.example"


def test_verschachtelte_multipart_bombe():
    depth = 60
    head = b"From: a@x.example\r\nContent-Type: multipart/mixed; boundary=b0\r\n\r\n"
    body = b""
    for level in range(depth):
        body += f"--b{level}\r\nContent-Type: multipart/mixed; boundary=b{level + 1}\r\n\r\n".encode()
    body += b"--b%d\r\nContent-Type: text/plain\r\n\r\ninnen\r\n" % depth
    mail = parse(head + body)
    assert mail.truncated


def test_viele_teile_werden_begrenzt():
    parts = b"".join(b"--x\r\nContent-Type: application/octet-stream\r\nContent-Disposition: attachment; "
                     b"filename=\"d%d.bin\"\r\n\r\nabc\r\n" % i for i in range(MAX_PARTS + 50))
    raw = b"From: a@x.example\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n" + parts + b"--x--\r\n"
    mail = parse(raw)
    assert mail.truncated and len(mail.attachments) <= MAX_ATTACHMENTS


def test_anhang_name_ohne_pfad():
    raw = (b"From: a@x.example\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n--x\r\nContent-Type: text/plain\r\n\r\n"
           b"Text\r\n--x\r\nContent-Type: text/html\r\nContent-Disposition: attachment; filename=\"../../etc/passwd.html\"\r\n\r\n"
           b"<script>alert(1)</script>\r\n--x--\r\n")
    mail = parse(raw)
    assert [a.name for a in mail.attachments] == ["passwd.html"] and mail.text == "Text"


def test_html_wird_text_ohne_skript():
    text = html_to_text('<p>Hallo <b>Welt</b></p><script>alert(1)</script><style>p{}</style>'
                        '<a href="https://x.example/a">Link</a><a href="javascript:alert(1)">böse</a><img src=x onerror=alert(1)>')
    assert "alert" not in text and "p{}" not in text and "javascript" not in text
    assert "Hallo Welt" in text and "(https://x.example/a)" in text


def test_nur_html_mail():
    raw = b"From: a@x.example\r\nContent-Type: text/html; charset=utf-8\r\n\r\n<div>Nur <i>HTML</i></div>"
    mail = parse(raw)
    assert mail.from_html and mail.text == "Nur HTML"


def test_automatische_mail():
    raw = raw_mail("a@x.example", "A", "Abwesend", "weg", AT, headers={"Auto-Submitted": "auto-replied"})
    assert parse(raw).automatic


def test_kaputtes_wird_nicht_zur_ausnahme():
    for raw in (b"", b"\x00\xff\xfe", b"Subject: x", b"Content-Type: multipart/mixed\r\n\r\nkein Rand", b"Date: morgen\r\n\r\n"):
        parse(raw)


def test_thread_kennungen():
    raw = (b"From: a@x.example\r\nMessage-ID: <neu@x>\r\nIn-Reply-To: <alt@y>\r\nReferences: <eins@y> <alt@y>\r\n\r\nText")
    mail = parse(raw)
    assert mail.message_id == "<neu@x>" and mail.in_reply_to == "<alt@y>" and mail.references == ["<eins@y>", "<alt@y>"]


def test_absender_mit_komma_ohne_anfuehrungszeichen():
    mail = parse(b"From: Marx, Achim <achim.marx@x.example>\r\nSubject: x\r\n\r\nText")
    assert mail.from_addr == "achim.marx@x.example" and mail.from_name == "Marx, Achim"


def test_datum_in_der_zukunft_gilt_nicht():
    from datetime import timedelta

    later = parse(raw_mail("k@firma.example", "Kim", "Hallo", "x", datetime(2199, 1, 1, tzinfo=timezone.utc)), AT)
    assert later.date is None
    soon = parse(raw_mail("k@firma.example", "Kim", "Hallo", "x", AT + timedelta(hours=3)), AT)
    assert soon.date == AT + timedelta(hours=3)  # falsche Uhr, innerhalb der Toleranz


def test_name_wie_eine_adresse_gilt_nicht():
    raw = b"From: chef@firma.example <boese@fremd.example>\r\nSubject: x\r\n\r\nText"
    mail = parse(raw)
    assert mail.from_addr == "boese@fremd.example" and mail.from_name == ""
    raw = b'From: "Chef (chef@firma.example)" <boese@fremd.example>\r\nSubject: x\r\n\r\nText'
    assert parse(raw).from_name == ""
    assert parse(raw_mail("k@firma.example", "Kim Kunde", "x", "y", AT)).from_name == "Kim Kunde"


def _with_results(*values, sender="kim@kunde.example"):
    from .parse import parse as parse_raw

    headers = "".join(f"Authentication-Results: {v}\r\n" for v in values)
    return parse_raw(f"{headers}From: Kim <{sender}>\r\nSubject: x\r\n\r\nText".encode())


def test_absender_pruefung_aus_authentication_results():
    assert _with_results().sender_check == ""
    assert _with_results("mx.example.org; dmarc=pass (p=reject) header.from=kunde.example").sender_check == "pass"
    assert _with_results("mx.example.org; spf=pass smtp.mailfrom=bounce.kunde.example; "
                         "dkim=pass header.d=kunde.example").sender_check == "pass"
    # DKIM einer fremden Domain, nur SPF, oder DMARC fuer eine andere Domain: nicht bestanden.
    assert _with_results("mx.example.org; spf=pass smtp.mailfrom=kunde.example; dkim=pass header.d=fremd.example"
                         ).sender_check == "fail"
    assert _with_results("mx.example.org; spf=pass smtp.mailfrom=kunde.example").sender_check == "fail"
    assert _with_results("mx.example.org; dmarc=pass header.from=fremd.example").sender_check == "fail"
    assert _with_results("mx.example.org; none").sender_check == "fail"


def test_nur_die_oberste_pruefung_zaehlt():
    # Die oberste setzt der eigene Server; eine mitgeschickte darunter zaehlt nicht.
    mail = _with_results("mx.example.org; dmarc=fail header.from=kunde.example",
                         "boese.example; dmarc=pass header.from=kunde.example")
    assert mail.sender_check == "fail"


def test_kodierter_name_wird_nie_zur_adresse():
    """Runde Mail 30.10.2026: die Adresse kommt aus dem rohen Kopf - die, die der Mailserver geprueft hat."""
    raw = (b"From: =?utf-8?q?=3Cchef=40firma.example=3E?= <x@fremd.example>\r\nSubject: Hallo\r\n"
           b"Message-ID: <1@fremd.example>\r\n\r\nText")
    mail = parse(raw)
    assert mail.from_addr == "x@fremd.example"
    assert "firma.example" not in mail.from_name
    # Ein gewoehnlicher kodierter Name bleibt ein Name.
    mail = parse(b"From: =?utf-8?q?J=C3=BCrgen_M=C3=BCller?= <j@x.example>\r\n\r\nT")
    assert (mail.from_name, mail.from_addr) == ("Jürgen Müller", "j@x.example")


def test_flache_bombe_wird_vor_dem_baum_abgeschnitten(monkeypatch):
    """Runde Mail 30.10.2026: 20 000 kleine Teile - der Parser baut nicht erst den ganzen Baum."""
    import email.message

    from . import parse as parse_module

    built = {"n": 0}
    original = email.message.Message.__init__

    def counting(self, *args, **kwargs):
        built["n"] += 1
        original(self, *args, **kwargs)

    monkeypatch.setattr(email.message.Message, "__init__", counting)
    parts = b"".join(b"--x\r\nContent-Type: text/plain\r\n\r\na\r\n" for _ in range(20_000))
    raw = b"From: a@x.example\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n" + parts + b"--x--\r\n"
    mail = parse(raw)
    assert mail.truncated and mail.from_addr == "a@x.example"
    assert built["n"] < 3 * parse_module.MAX_BOUNDARIES
