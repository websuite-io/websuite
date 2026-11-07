"""
Mail 0.2: Kennung des eigenen Mailservers in `Authentication-Results`, Grenze je Postfach und Tag, Frist fuer den
ganzen Abruf, Sende-Bremse unter Sperre.
"""

import socket
import threading
import time
from datetime import datetime, timedelta, timezone

import pytest
from django.contrib.auth import get_user_model

from . import net, send, store
from .demo import raw_mail
from .models import Mailbox, Message
from .parse import parse
from .testing import FakeIMAP, FakeSMTP, make_mailbox

AT = datetime(2026, 10, 30, 9, 0, tzinfo=timezone.utc)
FREMD = "boese.example; dmarc=pass header.from=kunde.example"
EIGEN_PASS = "mx.example.org; dmarc=pass header.from=kunde.example"
EIGEN_FAIL = "mx.example.org; dmarc=fail header.from=kunde.example"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def imap(monkeypatch):
    fake = FakeIMAP()
    monkeypatch.setattr(net, "connect_imap", lambda acc: fake)
    return fake


def _mail(*results, subject="Frage"):
    headers = "".join(f"Authentication-Results: {v}\r\n" for v in results)
    return f"{headers}From: Kim <kim@kunde.example>\r\nSubject: {subject}\r\n\r\nText".encode()


# --- Kennung des eigenen Mailservers --------------------------------------------------------------


def test_parser_zaehlt_nur_die_kennung_des_eigenen_servers():
    ids = ("mx.example.org",)
    # Eine mitgeschickte Kopfzeile eines anderen „Servers“ zaehlt nicht - auch nicht zuoberst.
    assert parse(_mail(FREMD), trusted_ids=ids).sender_check == ""
    assert parse(_mail(FREMD, EIGEN_FAIL), trusted_ids=ids).sender_check == "fail"
    assert parse(_mail(EIGEN_PASS, FREMD), trusted_ids=ids).sender_check == "pass"
    # Kennung mit Version und Kommentar (RFC 8601), gross geschrieben.
    assert parse(_mail("MX.example.org 1 (Rspamd); dmarc=pass header.from=kunde.example"),
                 trusted_ids=ids).sender_check == "pass"
    # Ohne Kennung am Postfach wie bisher: die oberste.
    assert parse(_mail(FREMD)).sender_check == "pass"


def test_mitgeschickte_pruefung_macht_den_absender_nicht_vertrauenswuerdig(db):
    """Runde Mail 30.10.2026 (M4): ohne eigene Kopfzeile des Servers zaehlte die des Angreifers."""
    box = make_mailbox(authserv_id="mx.example.org")
    angreifer = store.ingest(box, _mail(FREMD, subject="Angriff"))
    assert angreifer.sender_check == "" and not angreifer.sender_trusted
    echt = store.ingest(box, _mail(EIGEN_PASS, FREMD, subject="Echt"))
    assert echt.sender_check == "pass" and echt.sender_trusted
    # Auch bei „Immer“: die fremde zaehlt nicht.
    Mailbox.objects.filter(pk=box.pk).update(sender_check=Mailbox.REQUIRE)
    boese = store.ingest(Mailbox.objects.get(pk=box.pk), _mail(FREMD, subject="Noch einer"))
    assert not Message.objects.select_related("mailbox").get(pk=boese.pk).sender_trusted


def test_kennung_wird_beim_speichern_geprueft(client, db):
    from .test_mail import PW, post

    get_user_model().objects.create_user("chefin", password=PW, is_staff=True, is_superuser=True)
    assert client.login(username="chefin", password=PW)
    session = client.session
    from core.backend.accounts.reauth import SESSION_KEY

    session[SESSION_KEY] = time.time()
    session.save()
    box = make_mailbox()
    body = {"label": "Support", "connection_id": box.connection_id, "authserv_id": "mx.example.org, mx2.example.org",
            "max_mb_per_day": 50}
    response = post(client, "/api/mail/mailboxes", body)
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["authserv_id"] == "mx.example.org, mx2.example.org" and data["max_mb_per_day"] == 50
    assert post(client, "/api/mail/mailboxes", {**body, "authserv_id": "mx; dmarc=pass"}).status_code == 400
    assert post(client, "/api/mail/mailboxes", {**body, "max_mb_per_day": 0}).status_code == 400


# --- Grenze je Postfach und Tag ---------------------------------------------------------------------


def test_grenze_je_tag(db, imap):
    """Runde Mail 30.10.2026 (M5): ohne Grenze fuellte ein Postfach Platte und Datenbank beliebig."""
    imap.mails = {i: raw_mail(f"p{i}@kunde.example", "P", f"Mail {i}", "x" * 600, AT) for i in range(1, 5)}
    size = len(imap.mails[1])
    box = make_mailbox(max_bytes_per_day=int(size * 2.5))
    assert store.fetch_mailbox(box) == 2
    box.refresh_from_db()
    assert box.last_uid == 2 and box.last_fetch_ok is False and "Grenze" in box.last_error
    # Nicht geholt heisst: weder Kopf noch Inhalt der dritten Mail kam vom Server.
    assert not any(c[1] == "FETCH" and c[2] == "3" and "BODY" in c[3] for c in imap.calls if c[0] == "uid")
    # Am naechsten Tag geht es weiter - nichts geht verloren.
    Message.objects.update(created_at=datetime.now(timezone.utc) - timedelta(days=1))
    assert store.fetch_mailbox(box) == 2
    assert Message.objects.count() == 4


def test_erste_mail_des_tages_kommt_immer(db, imap):
    imap.mails = {1: raw_mail("p@kunde.example", "P", "Gross", "x" * 5000, AT)}
    box = make_mailbox(max_bytes_per_day=100)
    assert store.fetch_mailbox(box) == 1


# --- Frist fuer den ganzen Abruf -------------------------------------------------------------------


def test_frist_beendet_einen_tropfenden_server():
    """Runde Mail 30.10.2026 (M7): die Frist galt je Socket-Vorgang - ein Byte alle paar Sekunden hielt ewig."""
    ours, theirs = socket.socketpair()
    stop = threading.Event()

    def tropfen():
        while not stop.is_set():
            try:
                theirs.send(b"x")
            except OSError:
                return
            time.sleep(0.05)

    threading.Thread(target=tropfen, daemon=True).start()
    ours.settimeout(5)
    started = time.monotonic()
    received = 0
    try:
        with net.Deadline(0.5) as deadline:
            deadline.attach(ours)
            while time.monotonic() - started < 3:
                try:
                    chunk = ours.recv(1)
                except OSError:
                    break
                if not chunk:
                    break
                received += 1
    finally:
        stop.set()
        ours.close()
        theirs.close()
    assert deadline.expired and received > 0
    assert time.monotonic() - started < 3


def test_abruf_endet_an_der_frist(db, imap, monkeypatch):
    imap.mails = {i: raw_mail(f"p{i}@kunde.example", "P", f"Mail {i}", "x", AT) for i in range(1, 6)}
    langsam = imap.uid

    def uid(command, *args):
        if command == "FETCH" and "BODY" in args[1]:
            time.sleep(0.15)
        return langsam(command, *args)

    imap.uid = uid
    monkeypatch.setattr(store, "FETCH_DEADLINE", 0.4)
    box = make_mailbox()
    new = store.fetch_mailbox(box)
    box.refresh_from_db()
    assert 0 < new < 5 and box.last_uid == new and "Zeitgrenze" in box.last_error
    monkeypatch.setattr(store, "FETCH_DEADLINE", 30)
    assert store.fetch_mailbox(box) == 5 - new


# --- Sende-Bremse unter Sperre ----------------------------------------------------------------------


def test_bremse_zaehlt_vor_dem_senden(db, monkeypatch):
    """
    Runde Mail 30.10.2026 (M7): gezaehlt wurde vor, eingetragen erst nach dem Senden - zwei Antworten zugleich
    kamen beide an der Grenze vorbei. Hier sendet die zweite, waehrend die erste noch beim SMTP-Server ist.
    """
    monkeypatch.setattr(send, "PER_USER_HOUR", 1)
    box = make_mailbox()
    user = get_user_model().objects.create_user("eva")
    original = store.ingest(box, b"From: kim@kunde.example\r\nMessage-ID: <1@k>\r\n\r\nx")
    zweite = []

    class Gleichzeitig(FakeSMTP):
        def sendmail(self, sender, recipients, data):
            if not zweite:
                zweite.append(None)
                try:
                    send.reply(original, "zweite", user=user)
                except net.MailError as error:
                    zweite[0] = str(error)
            super().sendmail(sender, recipients, data)

    fake = Gleichzeitig()
    monkeypatch.setattr(net, "connect_smtp", lambda acc: fake)
    send.reply(original, "erste", user=user)
    assert zweite[0] and "Zu viele" in zweite[0]
    assert len(fake.sent) == 1 and Message.objects.filter(direction="out").count() == 1


def test_gescheitertes_senden_zaehlt_nicht(db, monkeypatch):
    box = make_mailbox()
    original = store.ingest(box, b"From: kim@kunde.example\r\nMessage-ID: <1@k>\r\n\r\nx")

    class Abgelehnt(FakeSMTP):
        def sendmail(self, sender, recipients, data):
            raise OSError("abgelehnt")

    monkeypatch.setattr(net, "connect_smtp", lambda acc: Abgelehnt())
    with pytest.raises(net.MailError, match="nicht angenommen"):
        send.reply(original, "Antwort")
    assert not Message.objects.filter(direction="out").exists()
