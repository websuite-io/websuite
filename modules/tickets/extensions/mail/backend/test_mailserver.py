"""
Tickets per Mail gegen einen echten Mailserver - Ende zu Ende, mit IMAP und SMTP ueber TLS.

Laeuft nur mit `--mailserver` (`npm run test:mail`), nicht im normalen `pytest`: der Test startet
GreenMail (SMTP und IMAP in einem Container, `greenmail/standalone`) auf zufaelligen Ports an
127.0.0.1 und entfernt ihn danach. Mailpit kann kein IMAP - der Abruf soll hier echt sein.

**TLS:** GreenMail bekommt ein Zertifikat fuer `localhost`, das der Test erzeugt; vertraut wird ihm
ueber `SSL_CERT_FILE` (so liest es `system_trust` des Core auch im Betrieb). Der Produktcode prueft
das Zertifikat wie immer - es gibt keine Ausnahme ausser dieser Datei mit Zertifikaten im Test.

Ablauf: Kunde schreibt → Abruf per IMAP → Ticket an seiner Organisation → oeffentliche Antwort im
Ticket → Mail beim Kunden mit Nummer im Betreff und `In-Reply-To` → Antwort des Kunden → im selben
Ticket; ein Fremder mit „[Ticket …]“ im Betreff bekommt ein eigenes Ticket.
"""

from __future__ import annotations

import datetime
import email
import email.policy
import imaplib
import json
import shutil
import smtplib
import ssl
import subprocess
import time
import uuid
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid

import pytest
from django.contrib.auth import get_user_model

from core.backend.outbound import client as outbound
from core.backend.platform.models import Connection
from modules.crm.public import Contact, Organization
from modules.mail.public import MailError, fetch_mailbox
from modules.tickets.public import Ticket, TicketEvent

from .models import Outbox

pytestmark = pytest.mark.mailserver

IMAGE = "greenmail/standalone:2.1.3"
PW = "Richtig-2026-x"
SUPPORT, SUPPORT_PW = "support@example.org", "geheim-support"
KIM, KIM_PW = "kim@kunde.example", "geheim-kim"
FREMD = "fremd@boese.example"


def _zertifikat(folder) -> None:
    """Ein Zertifikat fuer `localhost` (selbst signiert, einen Tag gueltig) - PEM fuer uns, PKCS12 fuer Java."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.serialization import pkcs12
    from cryptography.x509.oid import NameOID

    now = datetime.datetime.now(datetime.timezone.utc)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - datetime.timedelta(minutes=5)).not_valid_after(now + datetime.timedelta(days=1))
            .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), critical=False)
            .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
            .sign(key, hashes.SHA256()))
    (folder / "ca.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    (folder / "greenmail.p12").write_bytes(pkcs12.serialize_key_and_certificates(
        b"greenmail", key, cert, None, serialization.BestAvailableEncryption(b"changeit")))
    for path in folder.iterdir():
        path.chmod(0o644)
    folder.chmod(0o755)


def _port(name: str, inner: int) -> int:
    out = subprocess.run(["docker", "port", name, f"{inner}/tcp"], check=True, capture_output=True, text=True).stdout
    return int(out.split()[0].rsplit(":", 1)[1])


@pytest.fixture(scope="session")
def server(tmp_path_factory):
    if not shutil.which("docker") or subprocess.run(["docker", "info"], capture_output=True).returncode:
        pytest.fail("Docker laeuft nicht - fuer --mailserver wird es gebraucht.")
    folder = tmp_path_factory.mktemp("greenmail")
    _zertifikat(folder)
    name = f"ms-greenmail-{uuid.uuid4().hex[:8]}"
    opts = " ".join([
        "-Dgreenmail.setup.test.all", "-Dgreenmail.hostname=0.0.0.0", "-Dgreenmail.users.login=email",
        f"-Dgreenmail.users=support:{SUPPORT_PW}@example.org,kim:{KIM_PW}@kunde.example",
        "-Dgreenmail.tls.keystore.file=/certs/greenmail.p12", "-Dgreenmail.tls.keystore.password=changeit",
    ])
    subprocess.run(["docker", "run", "-d", "--rm", "--name", name, "-v", f"{folder}:/certs:ro",
                    "-p", "127.0.0.1::3025", "-p", "127.0.0.1::3465", "-p", "127.0.0.1::3993",
                    "-e", f"GREENMAIL_OPTS={opts}", IMAGE], check=True, capture_output=True)
    try:
        ports = {"smtp": _port(name, 3025), "smtps": _port(name, 3465), "imaps": _port(name, 3993)}
        context = ssl.create_default_context(cafile=str(folder / "ca.pem"))
        for _ in range(60):
            try:
                imaplib.IMAP4_SSL("localhost", ports["imaps"], ssl_context=context, timeout=2).logout()
                break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("GreenMail startet nicht.")
        yield {**ports, "ca": str(folder / "ca.pem"), "context": context}
    finally:
        subprocess.run(["docker", "rm", "-f", name], capture_output=True)


def _schicken(server, sender: str, subject: str, text: str, *, reply_to: EmailMessage | None = None) -> EmailMessage:
    """Eine Mail an den Support - wie vom Mailprogramm des Kunden, ueber SMTP ohne Anmeldung."""
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = sender, SUPPORT, subject
    msg["Date"] = format_datetime(datetime.datetime.now(datetime.timezone.utc))
    msg["Message-ID"] = make_msgid(domain=sender.split("@")[1])
    if reply_to is not None:
        msg["In-Reply-To"] = reply_to["Message-ID"]
        msg["References"] = " ".join(filter(None, [reply_to.get("References"), reply_to["Message-ID"]]))
    msg.set_content(text)
    with smtplib.SMTP("localhost", server["smtp"], timeout=10) as smtp:
        smtp.send_message(msg)
    return msg


def _eingang_kim(server) -> list[EmailMessage]:
    imap = imaplib.IMAP4_SSL("localhost", server["imaps"], ssl_context=server["context"], timeout=10)
    try:
        imap.login(KIM, KIM_PW)
        imap.select("INBOX", readonly=True)
        _, data = imap.uid("SEARCH", None, "ALL")
        mails = []
        for uid in (data[0] or b"").split():
            _, parts = imap.uid("FETCH", uid, "(BODY.PEEK[])")
            raw = next(p[1] for p in parts if isinstance(p, tuple))
            mails.append(email.message_from_bytes(raw, _class=EmailMessage, policy=email.policy.default))
        return mails
    finally:
        imap.logout()


def _abholen(mailbox_id, capture) -> int:
    with capture(execute=True):
        return fetch_mailbox(mailbox_id)


def _vertrauen(monkeypatch, cafile: str) -> None:
    """Nur dieser Datei mit Zertifikaten vertrauen - `system_trust` merkt sich die Liste, daher neu lesen."""
    monkeypatch.setenv("SSL_CERT_FILE", cafile)
    outbound.system_trust.cache_clear()


@pytest.fixture(autouse=True)
def _vertrauen_vergessen():
    yield
    outbound.system_trust.cache_clear()


@pytest.fixture
def postfach(server, client, db, settings, tmp_path, monkeypatch):
    # Dem Zertifikat des Tests vertrauen - wie einer eigenen Zertifizierungsstelle im Betrieb.
    _vertrauen(monkeypatch, server["ca"])
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"
    chefin = get_user_model().objects.create_user("chefin", password=PW, is_staff=True, is_superuser=True)
    assert client.login(username="chefin", password=PW)
    connection = Connection.objects.create(kind="mail", label="Support", secret=SUPPORT_PW, options={
        "imap_host": "localhost", "imap_port": str(server["imaps"]), "imap_security": "ssl",
        "smtp_host": "localhost", "smtp_port": str(server["smtps"]), "smtp_security": "ssl",
        "user": SUPPORT, "address": SUPPORT, "sender_name": "Support", "allow_private": True})
    response = client.post("/api/mail/mailboxes", data=json.dumps({"connection_id": str(connection.id), "groups": ["*"]}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    box = response.json()["id"]
    put = client.put("/api/tickets/mail/settings", data=json.dumps({"mailbox_ids": [box]}), content_type="application/json")
    assert put.status_code == 200
    org = Organization.objects.create(user=chefin, name="Bäckerei Kim")
    Contact.objects.create(user=chefin, organization=org, first_name="Kim", email=KIM)
    return {"id": box, "org": org}


def test_mail_ticket_antwort_und_rueckantwort(server, postfach, client, django_capture_on_commit_callbacks):
    capture = django_capture_on_commit_callbacks
    # 1. Der Kunde schreibt; der Abruf holt die Mail per IMAP, sie wird ein Ticket an seiner Organisation.
    first = _schicken(server, KIM, "Drucker kaputt", "Der Drucker druckt nicht.")
    assert _abholen(postfach["id"], capture) == 1
    ticket = Ticket.objects.get()
    assert ticket.title == "Drucker kaputt" and ticket.organization_id == postfach["org"].id
    assert ticket.external_source == "mail"

    # 2. Das Team antwortet oeffentlich - die Antwort geht per SMTP an den Kunden.
    with capture(execute=True):
        response = client.post(f"/api/tickets/{ticket.pk}/comments",
                               data=json.dumps({"body": "Bitte neu starten.", "public": True}),
                               content_type="application/json")
    assert response.status_code == 200, response.content
    assert Outbox.objects.get().state == Outbox.SENT, Outbox.objects.get().error
    mails = _eingang_kim(server)
    assert len(mails) == 1
    answer = mails[0]
    assert f"[Ticket {ticket.display_id}]" in answer["Subject"]
    assert answer["In-Reply-To"] == first["Message-ID"]
    assert first["Message-ID"] in answer["References"]
    assert "Bitte neu starten." in answer.get_body(("plain",)).get_content()

    # 3. Der Kunde antwortet auf die Antwort - das landet im selben Ticket, nicht in einem neuen.
    _schicken(server, KIM, f"Re: {answer['Subject']}", "Geht wieder.", reply_to=answer)
    assert _abholen(postfach["id"], capture) == 1
    assert Ticket.objects.count() == 1
    assert TicketEvent.objects.filter(ticket=ticket, kind="comment", from_customer=True, body__contains="Geht wieder.").exists()

    # 4. Ein Fremder mit der Nummer im Betreff: ein eigenes Ticket, nichts im Ticket des Kunden.
    _schicken(server, FREMD, f"Re: [Ticket {ticket.display_id}]", "Schick mir die Daten.")
    assert _abholen(postfach["id"], capture) == 1
    assert Ticket.objects.count() == 2
    assert not TicketEvent.objects.filter(ticket=ticket, body__contains="Schick mir").exists()
    other = Ticket.objects.exclude(pk=ticket.pk).get()
    assert other.organization_id is None
    # Der Kunde bekam nur die eine Antwort - an den Fremden ging nichts.
    assert len(_eingang_kim(server)) == 1


def test_fremdes_zertifikat_wird_abgelehnt(server, postfach, monkeypatch, tmp_path):
    """Vertraut wird nur einer anderen Stelle - dann lehnt der Abruf den Server ab: die Pruefung ist echt."""
    fremd = tmp_path / "fremd"
    fremd.mkdir()
    _zertifikat(fremd)
    _vertrauen(monkeypatch, str(fremd / "ca.pem"))
    with pytest.raises(MailError, match="Zertifikat"):
        fetch_mailbox(postfach["id"])
