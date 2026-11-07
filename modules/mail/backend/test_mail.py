"""Mail: Abruf (IMAP nachgebaut), Thread, Senden (SMTP nachgebaut), Rechte, Unternehmen, Anhaenge, Ziele."""

import json
from datetime import datetime, timedelta, timezone

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.accounts.reauth import SESSION_KEY
from core.backend.platform.models import Company
from core.backend.registry.rights import write_rights
from core.backend.registry.state import ModuleState, write_state

from . import net, send, store
from .demo import raw_mail
from .models import Attachment, Link, Mailbox, Message
from .targets import TARGETS, register_link_target
from .testing import FakeIMAP, FakeSMTP, make_connection, make_mailbox

AT = datetime(2026, 10, 28, 9, 0, tzinfo=timezone.utc)
PW = "Richtig-2026-x"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def imap(monkeypatch):
    fake = FakeIMAP()
    monkeypatch.setattr(net, "connect_imap", lambda acc: fake)
    return fake


@pytest.fixture
def smtp(monkeypatch):
    fake = FakeSMTP()
    monkeypatch.setattr(net, "connect_smtp", lambda acc: fake)
    return fake


@pytest.fixture
def chefin(client, db):
    user = get_user_model().objects.create_user("chefin", password=PW, is_staff=True, is_superuser=True)
    assert client.login(username="chefin", password=PW)
    return user


def team_user(client, name="anna", rights=("mail.read",), group="team"):
    user = get_user_model().objects.create_user(name, password=PW)
    user.groups.add(Group.objects.get_or_create(name=group)[0])
    from django.conf import settings

    write_rights(settings.DATA_DIR, {"groups": {group: list(rights)}, "users": {}})
    assert client.login(username=name, password=PW)
    return user


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


# --- Abruf --------------------------------------------------------------------------------------


def test_abruf_holt_neue_mails_einmal(db, imap):
    box = make_mailbox()
    imap.mails = {5: raw_mail("kim@kunde.example", "Kim", "Erste", "eins", AT),
                  6: raw_mail("kim@kunde.example", "Kim", "Zweite", "zwei", AT)}
    assert store.fetch_mailbox(box) == 2
    box.refresh_from_db()
    assert box.last_uid == 6 and box.uidvalidity == 7 and box.last_fetch_ok
    # Kein Neues: der Server liefert bei `UID 7:*` die letzte - sie wird nicht doppelt gespeichert.
    assert store.fetch_mailbox(box) == 0
    assert Message.objects.count() == 2
    # Nur lesen: BODY.PEEK und Ordner nur lesend, nie STORE oder EXPUNGE.
    assert ("select", '"INBOX"', True) in imap.calls
    assert all(c[1] != "STORE" for c in imap.calls if c[0] == "uid")
    assert any("BODY.PEEK[]" in str(c) for c in imap.calls)


def test_neue_uidvalidity_zaehlt_neu_ohne_doppelte(db, imap):
    box = make_mailbox()
    mail = raw_mail("kim@kunde.example", "Kim", "Erste", "eins", AT)
    imap.mails = {5: mail}
    store.fetch_mailbox(box)
    imap.uidvalidity, imap.mails = 8, {1: mail}
    assert store.fetch_mailbox(box) == 0 and Message.objects.count() == 1


def test_grenze_je_lauf(db, imap):
    box = make_mailbox()
    imap.mails = {i: raw_mail(f"p{i}@kunde.example", "P", f"Mail {i}", "x", AT) for i in range(1, 8)}
    assert store.fetch_mailbox(box, limit=3) == 3
    assert store.fetch_mailbox(box, limit=3) == 3 and Mailbox.objects.get().last_uid == 6


def test_nicht_gelieferte_mail_wird_wieder_versucht(db, imap, caplog):
    box = make_mailbox()
    imap.mails = {5: raw_mail("kim@kunde.example", "Kim", "Erste", "eins", AT),
                  6: raw_mail("kim@kunde.example", "Kim", "Zweite", "zwei", AT)}
    original = imap.uid
    broken = {6}

    def uid(command, *args):
        if command == "FETCH" and int(args[0]) in broken and args[1] != "(RFC822.SIZE)":
            return "NO", [b""]
        return original(command, *args)

    imap.uid = uid
    assert store.fetch_mailbox(box) == 1
    box.refresh_from_db()
    # Die 6 kam nicht - der naechste Lauf faengt bei ihr wieder an.
    assert box.last_uid == 5 and box.stuck_uid == 6 and box.stuck_attempts == 1
    broken.clear()
    assert store.fetch_mailbox(box) == 1
    box.refresh_from_db()
    assert box.last_uid == 6 and box.stuck_uid is None and Message.objects.count() == 2


def test_nicht_gelieferte_mail_nach_versuchen_uebersprungen(db, imap, caplog):
    box = make_mailbox()
    imap.mails = {5: raw_mail("kim@kunde.example", "Kim", "Erste", "eins", AT),
                  6: raw_mail("kim@kunde.example", "Kim", "Zweite", "zwei", AT)}
    original = imap.uid

    def uid(command, *args):
        if command == "FETCH" and int(args[0]) == 5 and args[1] != "(RFC822.SIZE)":
            return "NO", [b""]
        return original(command, *args)

    imap.uid = uid
    for _ in range(store.MAX_FETCH_ATTEMPTS - 1):
        assert store.fetch_mailbox(box) == 0
    assert Mailbox.objects.get().last_uid == 0
    assert store.fetch_mailbox(box) == 1
    box.refresh_from_db()
    assert box.last_uid == 6 and box.stuck_uid is None and "uebersprungen" in caplog.text


def test_mail_die_beim_einlesen_abstuerzt_haelt_das_postfach_nicht_fest(db, imap, monkeypatch):
    """Runde Mail 30.10.2026: endet der Lauf mitten im Einlesen (Speicher, Zeit), zaehlt es als Versuch."""
    box = make_mailbox()
    imap.mails = {5: raw_mail("kim@kunde.example", "Kim", "Gift", "eins", AT),
                  6: raw_mail("kim@kunde.example", "Kim", "Zweite", "zwei", AT)}
    original = store.ingest

    class Abgestuerzt(BaseException):
        """Wie ein beendeter Prozess - kein `Exception`, nichts faengt es ab."""

    def ingest(mailbox, raw, **kwargs):
        if kwargs.get("uid") == 5:
            raise Abgestuerzt()
        return original(mailbox, raw, **kwargs)

    monkeypatch.setattr(store, "ingest", ingest)
    for _ in range(store.MAX_FETCH_ATTEMPTS):
        with pytest.raises(Abgestuerzt):
            store.fetch_mailbox(box)
    assert store.fetch_mailbox(box) == 1
    box.refresh_from_db()
    assert box.last_uid == 6 and box.stuck_uid is None and Message.objects.get().subject == "Zweite"


def test_datum_aus_der_zukunft_wird_abholzeit(db):
    from django.utils import timezone as dj_timezone

    from modules.mail.public import linked_messages

    box = make_mailbox()
    spaet = store.ingest(box, raw_mail("boese@fremd.example", "X", "Zukunft", "x", datetime(2199, 1, 1, tzinfo=timezone.utc)))
    normal = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Heute", "y", AT))
    assert abs((spaet.date - dj_timezone.now()).total_seconds()) < 60
    for message in (spaet, normal):
        Link.objects.create(message=message, target="crm.organization", target_id="1")
    # „Zuletzt“ ist, was zuletzt abgeholt wurde - nicht, was das spaeteste Datum behauptet.
    assert [m["id"] for m in linked_messages("crm.organization", "1")] == [str(spaet.id), str(normal.id)]


def test_fehler_steht_am_postfach(db, monkeypatch):
    box = make_mailbox()

    def kaputt(acc):
        raise net.MailError("Der Mailserver hat die Anmeldung oder den Ordner abgelehnt.")

    monkeypatch.setattr(net, "connect_imap", kaputt)
    assert "Fehler" in store.run()
    box.refresh_from_db()
    assert box.last_fetch_ok is False and "abgelehnt" in box.last_error


def test_thread_ueber_in_reply_to_und_references(db):
    box = make_mailbox()
    first = store.ingest(box, b"From: a@x.example\r\nMessage-ID: <1@x>\r\nSubject: Start\r\n\r\nA")
    second = store.ingest(box, b"From: b@y.example\r\nMessage-ID: <2@y>\r\nIn-Reply-To: <1@x>\r\n\r\nB")
    third = store.ingest(box, b"From: a@x.example\r\nMessage-ID: <3@x>\r\nReferences: <1@x> <2@y>\r\n\r\nC")
    other = store.ingest(box, b"From: c@z.example\r\nMessage-ID: <4@z>\r\n\r\nD")
    assert first.thread_key == second.thread_key == third.thread_key == "<1@x>"
    assert other.thread_key == "<4@z>"


def test_anhaenge_typ_am_inhalt(db):
    box = make_mailbox()
    raw = (b"From: a@x.example\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n--x\r\nContent-Type: text/plain\r\n\r\nT\r\n"
           b"--x\r\nContent-Type: image/png\r\nContent-Disposition: attachment; filename=\"bild.png\"\r\n\r\n<html>keins</html>\r\n"
           b"--x--\r\n")
    message = store.ingest(box, raw)
    attachment = message.attachments.get()
    assert attachment.content_type == "application/octet-stream"  # die Angabe der Mail zaehlt nicht
    assert attachment.file.name.endswith(".png")


def test_ziel_im_eigenen_netz_abgelehnt(db, monkeypatch, settings):
    from core.backend.outbound import client

    def privat(url):
        raise client.PrivateTarget("intern")

    monkeypatch.setattr(client, "check_public", privat)
    acc = net.account(make_connection())
    with pytest.raises(net.MailError, match="eigene Netz"):
        net.resolve(acc.imap, acc.allow_private, "mail.imap")
    # Mit dem Schalter erlaubt (der Admin traegt es ausdruecklich ein).
    assert net.resolve(acc.imap, True, "mail.imap") is None


def test_demo_sperrt_den_abruf(db, settings):
    settings.DEMO, settings.DEMO_OUTBOUND = True, False
    acc = net.account(make_connection())
    from core.backend.outbound.client import DemoBlocked

    with pytest.raises(DemoBlocked):
        net.resolve(acc.imap, acc.allow_private, "mail.imap")


def test_tls_kontext_prueft_zertifikat():
    import ssl

    context = net.tls_context()
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED


def test_verbindung_pruefen_fasst_zusammen(db, imap, smtp):
    result = net.test_connection(make_connection())
    assert result["ok"] and "IMAP" in result["detail"] and "SMTP" in result["detail"]
    assert "geheim" not in json.dumps(result)


def test_verbindung_pruefen_ohne_wortlaut_des_servers(db, imap):
    import imaplib

    def abgelehnt(folder, readonly=False):
        raise imaplib.IMAP4.error("SELECT failed: interner-host-17 /var/mail/kim gesperrt")

    imap.select = abgelehnt
    result = net.test_connection(make_connection(smtp_host=""))
    assert not result["ok"] and "abgelehnt" in result["detail"]
    assert "interner-host" not in result["detail"] and "/var/mail" not in result["detail"]


def test_verbindung_wird_geprueft_vor_dem_speichern(db):
    connection = make_connection(imap_host="imap.example.org/../x")
    with pytest.raises(ValueError):
        net.clean(connection)
    connection = make_connection(imap_port="99999")
    with pytest.raises(ValueError):
        net.clean(connection)
    connection = make_connection(imap_port="", smtp_port="", address="")
    net.clean(connection)
    assert connection.options["imap_port"] == "993" and connection.options["address"] == "support@example.org"


# --- Senden -------------------------------------------------------------------------------------


def test_antwort_im_thread_mit_kopfzeilen(db, smtp):
    box = make_mailbox()
    original = store.ingest(box, b"From: Kim <kim@kunde.example>\r\nMessage-ID: <1@kunde>\r\nReferences: <0@kunde>\r\n"
                                 b"Subject: Frage\r\n\r\nHallo")
    sent = send.reply(original, "Danke!", tag="[Ticket T1]")
    sender, recipients, data = smtp.sent[0]
    assert sender == "support@example.org" and recipients == ["kim@kunde.example"]
    assert b"In-Reply-To: <1@kunde>" in data and b"References: <0@kunde> <1@kunde>" in data
    assert b"Subject: Re: Frage [Ticket T1]" in data
    assert sent.thread_key == original.thread_key and sent.direction == Message.OUTBOUND


def test_fremdes_reply_to_wird_nicht_befolgt(db, smtp):
    box = make_mailbox()
    fremd = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Frage", "x", AT,
                                       headers={"Reply-To": "abgreifer@fremd.example"}))
    send.reply(fremd, "Antwort")
    assert smtp.sent[-1][1] == ["kim@kunde.example"]
    assert fremd.reply_to_ignored
    eigen = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Frage 2", "x", AT,
                                       headers={"Reply-To": "team@kunde.example"}))
    send.reply(eigen, "Antwort")
    assert smtp.sent[-1][1] == ["team@kunde.example"] and not eigen.reply_to_ignored


def test_absender_trauen_nach_einstellung(db):
    box = make_mailbox()
    ohne = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Eins", "x", AT))
    falsch = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Zwei", "x", AT, headers={
        "Authentication-Results": "mx.example.org; dmarc=fail header.from=kunde.example"}))
    assert ohne.sender_trusted and not falsch.sender_trusted
    Mailbox.objects.filter(pk=box.pk).update(sender_check=Mailbox.REQUIRE)
    ohne.refresh_from_db()
    ohne = Message.objects.select_related("mailbox").get(pk=ohne.pk)
    assert not ohne.sender_trusted
    Mailbox.objects.filter(pk=box.pk).update(sender_check=Mailbox.OFF)
    assert Message.objects.select_related("mailbox").get(pk=falsch.pk).sender_trusted


def test_keine_header_injection(db, smtp):
    box = make_mailbox()
    original = store.ingest(box, b"From: kim@kunde.example\r\nMessage-ID: <1@k>\r\n\r\nx")
    Message.objects.filter(pk=original.pk).update(subject="Frage\r\nBcc: alle@fremd.example")
    original.refresh_from_db()
    send.reply(original, "Antwort")
    data = smtp.sent[0][2]
    assert b"\r\nBcc:" not in data and smtp.sent[0][1] == ["kim@kunde.example"]


def test_bremse(db, smtp):
    box = make_mailbox()
    user = get_user_model().objects.create_user("eva")
    original = store.ingest(box, b"From: kim@kunde.example\r\nMessage-ID: <1@k>\r\n\r\nx")
    for _ in range(send.PER_USER_HOUR):
        Message.objects.create(mailbox=box, company_id=box.company_id, direction="out", thread_key="t", sent_by=user)
    with pytest.raises(net.MailError, match="Zu viele"):
        send.reply(original, "noch eine", user=user)


def test_nicht_an_sich_selbst(db, smtp):
    box = make_mailbox()
    original = store.ingest(box, b"From: support@example.org\r\nMessage-ID: <1@k>\r\n\r\nx")
    with pytest.raises(net.MailError):
        send.reply(original, "Schleife?")


# --- API, Rechte, Unternehmen -------------------------------------------------------------------


def test_ohne_recht_nichts(client, db):
    make_mailbox(groups=["*"])
    team_user(client, rights=())
    assert client.get("/api/mail/threads").status_code == 403
    assert client.get("/api/mail/mailboxes").status_code == 403


def test_gruppen_des_postfachs(client, db):
    box = make_mailbox(groups=["vertrieb"])
    store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Geheim", "x", AT))
    team_user(client)
    assert client.get("/api/mail/threads").json()["threads"] == []
    Mailbox.objects.filter(pk=box.pk).update(groups=["team"])
    threads = client.get("/api/mail/threads").json()["threads"]
    assert [t["subject"] for t in threads] == ["Geheim"]
    # Konten ohne Adminrecht sehen weder Zugang noch Gruppen des Postfachs.
    assert set(client.get("/api/mail/mailboxes").json()["mailboxes"][0]) == {"id", "label", "active"}


def test_unternehmen_getrennt(client, db):
    other = Company.objects.create(name="Andere", short="AN", groups=[])
    box = make_mailbox(company=other, groups=["*"])
    message = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Fremd", "x", AT))
    team_user(client)
    assert client.get("/api/mail/threads").json()["threads"] == []
    assert client.get(f"/api/mail/threads/{message.id}").status_code == 404
    Mailbox.objects.filter(pk=box.pk).update(all_companies=True)
    assert client.get(f"/api/mail/threads/{message.id}").status_code == 200


def test_thread_und_anhang_ausliefern(client, db):
    box = make_mailbox(groups=["*"])
    raw = (b"From: a@x.example\r\nMessage-ID: <1@x>\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n--x\r\n"
           b"Content-Type: text/plain\r\n\r\nT\r\n--x\r\nContent-Type: text/html\r\nContent-Disposition: attachment; "
           b"filename=\"seite.html\"\r\n\r\n<script>alert(1)</script>\r\n--x--\r\n")
    message = store.ingest(box, raw)
    team_user(client)
    thread = client.get(f"/api/mail/threads/{message.id}").json()
    url = thread["messages"][0]["attachments"][0]["url"]
    response = client.get(url)
    assert response.status_code == 200 and response["Content-Type"] == "application/octet-stream"
    assert response["Content-Security-Policy"] == "sandbox" and response["X-Content-Type-Options"] == "nosniff"
    assert response["Content-Disposition"].startswith("attachment;")


def _mail_mit_pdf(box):
    raw = (b"From: a@x.example\r\nMessage-ID: <pdf@x>\r\nSubject: Rechnung\r\n"
           b"Content-Type: multipart/mixed; boundary=x\r\n\r\n--x\r\n"
           b"Content-Type: text/plain\r\n\r\nAnbei\r\n--x\r\nContent-Type: application/pdf\r\n"
           b"Content-Disposition: attachment; filename=\"rechnung.pdf\"\r\n\r\n%PDF-1.4 inhalt\r\n--x--\r\n")
    message = store.ingest(box, raw)
    return message, Attachment.objects.get(message=message)


def test_anhang_nur_wer_die_mail_sieht(client, db):
    box = make_mailbox(groups=["vertrieb"])
    message, attachment = _mail_mit_pdf(box)
    path = f"/api/mail/attachments/{attachment.id}"
    # Ohne das Recht „Mails lesen“: gar nicht.
    team_user(client, rights=())
    assert client.get(path).status_code == 403
    # Mit dem Recht, aber nicht in der Gruppe des Postfachs: als gäbe es den Anhang nicht.
    write_rights(__import__("django.conf").conf.settings.DATA_DIR,
                 {"groups": {"team": ["mail.read"]}, "users": {}})
    assert client.get(path).status_code == 404
    # Postfach eines anderen Unternehmens: ebenso nicht, auch mit passender Gruppe.
    other = Company.objects.create(name="Andere", short="AN", groups=[])
    Mailbox.objects.filter(pk=box.pk).update(groups=["team"], company=other)
    assert client.get(path).status_code == 404
    # Eine Kennung, die es nicht gibt, sieht genauso aus.
    assert client.get("/api/mail/attachments/00000000-0000-0000-0000-000000000000").status_code == 404
    Mailbox.objects.filter(pk=box.pk).update(all_companies=True)
    response = client.get(path)
    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"%PDF-1.4 inhalt"


def test_anhang_als_download_nie_als_seite(client, db):
    box = make_mailbox(groups=["*"])
    _, attachment = _mail_mit_pdf(box)
    team_user(client)
    path = f"/api/mail/attachments/{attachment.id}"
    # Ein PDF darf der Browser zeigen - aber abgeschottet und ohne Raten des Typs.
    shown = client.get(path)
    assert shown["Content-Type"] == "application/pdf" and shown["Content-Disposition"].startswith("inline;")
    assert shown["Content-Security-Policy"] == "sandbox" and shown["X-Content-Type-Options"] == "nosniff"
    assert "rechnung.pdf" in shown["Content-Disposition"]
    # Mit `download` immer als Datei.
    loaded = client.get(path + "?download=true")
    assert loaded["Content-Disposition"].startswith("attachment;")
    assert loaded["Content-Security-Policy"] == "sandbox"


def test_einstellungen_nur_admin(client, db):
    team_user(client, rights=("mail.read", "mail.send"))
    assert client.get("/api/mail/settings").status_code == 403
    response = client.put("/api/mail/settings", data=json.dumps({"interval_minutes": 1}),
                          content_type="application/json")
    assert response.status_code == 403
    from .models import MailSettings

    assert MailSettings.current().interval_minutes == 5


def test_einstellungen_abstand_des_abrufs(client, chefin):
    from core.backend.registry import SCHEDULES

    from .models import MailSettings

    def put(body):
        return client.put("/api/mail/settings", data=json.dumps(body), content_type="application/json")

    assert client.get("/api/mail/settings").json() == {"interval_minutes": 5}
    assert put({"interval_minutes": 15}).json() == {"interval_minutes": 15}
    assert client.get("/api/mail/settings").json() == {"interval_minutes": 15}
    # Falsche Werte ändern nichts.
    for wrong in ({"interval_minutes": 1441}, {"interval_minutes": -1}, {"interval_minutes": "oft"}, {}):
        assert put(wrong).status_code == 400, wrong
    assert MailSettings.current().interval_minutes == 15
    # Der Zeitplan richtet sich danach - sobald ein Postfach abruft.
    make_mailbox()
    job = SCHEDULES["mail.fetch"]
    assert job.interval_minutes() == 15
    assert put({"interval_minutes": 0}).json() == {"interval_minutes": 0}
    assert job.interval_minutes() == 0


def test_antworten_braucht_recht_senden(client, db, smtp):
    box = make_mailbox(groups=["*"])
    message = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Frage", "x", AT))
    team_user(client)
    assert post(client, f"/api/mail/messages/{message.id}/reply", {"body": "Hallo"}).status_code == 403
    write_rights(__import__("django.conf").conf.settings.DATA_DIR,
                 {"groups": {"team": ["mail.read", "mail.send"]}, "users": {}})
    response = post(client, f"/api/mail/messages/{message.id}/reply", {"body": "Hallo"})
    assert response.status_code == 200, response.content
    assert smtp.sent and Message.objects.filter(direction="out").count() == 1


def test_postfach_anlegen_nur_admin_frisch(client, chefin):
    connection = make_connection()
    body = {"label": "Info", "connection_id": str(connection.id), "groups": ["*"]}
    created = post(client, "/api/mail/mailboxes", body)
    assert created.status_code == 200, created.content
    assert created.json()["address"] == "support@example.org"
    session = client.session
    session[SESSION_KEY] = 0
    session.save()
    response = post(client, "/api/mail/mailboxes", body)
    assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    response = client.delete(f"/api/mail/mailboxes/{created.json()['id']}")
    assert response.status_code == 403


def test_postfach_anlegen_nicht_fuer_team(client, db):
    team_user(client, rights=("mail.read", "mail.send"))
    connection = make_connection()
    assert post(client, "/api/mail/mailboxes", {"connection_id": str(connection.id)}).status_code == 403


def test_jetzt_abrufen(client, chefin, imap):
    box = make_mailbox()
    imap.mails = {1: raw_mail("kim@kunde.example", "Kim", "Neu", "x", AT)}
    assert post(client, f"/api/mail/mailboxes/{box.id}/fetch", {}).json() == {"ok": True, "new": 1, "detail": ""}


def test_abgeschaltet_antwortet_die_tuer(client, chefin, settings):
    write_state(settings.DATA_DIR, ModuleState(("mail",), frozenset({"mail"})))
    assert client.get("/api/mail/threads").status_code == 404


def test_schluessel_kommt_nicht_an_die_mails():
    from core.backend.platform.access import session_only_paths

    assert any(p.startswith("/api/mail") for p in session_only_paths())


# --- Ziele (von Erweiterungen) ------------------------------------------------------------------


@pytest.fixture
def ziel(monkeypatch):
    monkeypatch.setitem(TARGETS, "test.ziel", None)
    del TARGETS["test.ziel"]
    register_link_target("test.ziel", label="test.ziel", module="mail",
                         search=lambda user, text, limit: [{"id": "z1", "label": "Ziel 1"}],
                         describe=lambda pk: {"label": f"Ziel {pk}", "href": f"/ziel/{pk}"} if pk != "weg" else None,
                         allowed=lambda user, pk: pk != "verboten")
    yield
    TARGETS.pop("test.ziel", None)


def test_zuordnen_von_hand(client, db, ziel):
    box = make_mailbox(groups=["*"])
    message = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Frage", "x", AT))
    team_user(client)
    groups = {g["target"]: g for g in client.get("/api/mail/targets?q=Ziel").json()["groups"]}
    assert groups["test.ziel"]["results"][0]["id"] == "z1"
    assert post(client, f"/api/mail/messages/{message.id}/links", {"target": "test.ziel", "target_id": "verboten"}).status_code == 404
    link = post(client, f"/api/mail/messages/{message.id}/links", {"target": "test.ziel", "target_id": "z1"}).json()
    assert link["href"] == "/ziel/z1" and link["auto"] is False
    assert client.get("/api/mail/threads?filter=unassigned").json()["threads"] == []  # die Unterhaltung ist zugeordnet
    assert client.delete(f"/api/mail/messages/{message.id}/links/{link['id']}").status_code == 200
    assert not Link.objects.exists()


def test_ziel_einer_abgeschalteten_erweiterung_verschwindet(client, db, ziel, settings):
    box = make_mailbox(groups=["*"])
    message = store.ingest(box, raw_mail("kim@kunde.example", "Kim", "Frage", "x", AT))
    Link.objects.create(message=message, target="test.ziel", target_id="z1")
    TARGETS["test.ziel"] = TARGETS["test.ziel"].__class__(**{**TARGETS["test.ziel"].__dict__, "module": "crm.aus"})
    write_state(settings.DATA_DIR, ModuleState(("mail", "crm"), frozenset({"crm.aus"})))
    team_user(client)
    assert client.get(f"/api/mail/threads/{message.id}").json()["messages"][0]["links"] == []
    assert "test.ziel" not in [g["target"] for g in client.get("/api/mail/targets").json()["groups"]]


def test_signal_nach_dem_speichern(db, django_capture_on_commit_callbacks):
    from .events import mail_received

    got = []

    def empfang(sender, message, **kwargs):
        got.append(message)

    mail_received.connect(empfang, dispatch_uid="test_mail_empfang")
    try:
        with django_capture_on_commit_callbacks(execute=True):
            store.ingest(make_mailbox(), raw_mail("kim@kunde.example", "Kim", "Hallo", "x", AT))
    finally:
        mail_received.disconnect(dispatch_uid="test_mail_empfang")
    assert got and got[0]["from_addr"] == "kim@kunde.example" and got[0]["direction"] == "in"


def test_demo_daten(db):
    from types import SimpleNamespace

    from core.backend.database.companies import first_company

    from .demo import create

    user = get_user_model().objects.create_user("team")
    result = create(SimpleNamespace(company=first_company(), now=datetime.now(timezone.utc) - timedelta(days=0),
                                    team=user))
    assert Message.objects.filter(mailbox_id=result["mailbox_id"]).count() == 4
    assert Message.objects.filter(automatic=True).count() == 2


def test_masse_im_leistungstest(db, monkeypatch):
    """Faktor ueber 1 (`npm run leistung`): Mails in Unterhaltungen, ohne Abruf - der Eingang fasst sie zusammen."""
    import random
    from types import SimpleNamespace

    from core.backend.database.companies import first_company
    from core.backend.registry import LOAD_CHECKS

    from . import demo

    monkeypatch.setattr(demo, "BULK_MAILS", 40)
    monkeypatch.setattr(demo, "BATCH", 7)
    user = get_user_model().objects.create_user("team")
    result = demo.create(SimpleNamespace(company=first_company(), now=datetime.now(timezone.utc), team=user, scale=2,
                                         random=lambda name: random.Random(name)))
    bulk = Message.objects.filter(mailbox_id=result["mailbox_id"], thread_key__startswith="<lt-")
    assert bulk.count() == 40 and 10 <= bulk.values("thread_key").distinct().count() <= 40
    assert {c.name for c in LOAD_CHECKS if c.module == "mail"} >= {"mail.eingang", "mail.suche", "mail.unterhaltung"}


def test_kaputte_kennung_des_postfachs_ist_404(client, db):
    make_mailbox(groups=["*"])
    team_user(client)
    assert client.get("/api/mail/threads?mailbox=kein-uuid").status_code == 404


def test_suche_in_der_kopfzeile(client, db):
    """Mail 0.2: `/api/search` findet Unterhaltungen nach Betreff und Absender - nur mit `mail.read`, je Unternehmen."""
    box = make_mailbox(groups=["*"])
    first = store.ingest(box, raw_mail("kim@kunde.example", "Kim Kunde", "Drucker defekt", "x", AT))
    store.ingest(box, raw_mail("kim@kunde.example", "Kim Kunde", "Re: Drucker defekt", "y", AT + timedelta(hours=1),
                               reply_to=first.message_id))
    other = Company.objects.create(name="Andere", short="AN", groups=[])
    store.ingest(make_mailbox(company=other, groups=["*"]), raw_mail("x@fremd.example", "Fremd", "Drucker fremd", "z", AT))
    team_user(client)

    def hits(q):
        groups = client.get("/api/search", {"q": q}).json()["groups"]
        return [h for g in groups if g["module"] == "mail" for h in g["hits"]]

    found = hits("Drucker")
    assert len(found) == 1 and found[0]["title"] == "Re: Drucker defekt"  # eine je Unterhaltung, fremdes Unternehmen nicht
    assert found[0]["href"].startswith("/mail/thread/") and "Kim Kunde" in found[0]["detail"]
    assert len(hits("kim@kunde")) == 1
    # Ohne das Recht „Mails lesen“ nichts.
    client.logout()
    team_user(client, name="bert", rights=())
    assert hits("Drucker") == []
