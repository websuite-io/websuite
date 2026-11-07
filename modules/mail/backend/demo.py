"""
Demo-Daten von Mail (Core 1.3.7): ein Postfach „Support“ mit einer Verbindung, die nie abgerufen wird
(auf einer Demo geht ohnehin nichts nach aussen), und ein paar Mails ohne Zuordnung - eine Anfrage
mit Antwort, eine Abwesenheitsnotiz, ein Newsletter (auch als HTML, mit einem Bild von aussen). Mails von Kunden legt die Erweiterung `crm.mail`
dazu an (mit den Adressen der Kontakte), damit sie an den Organisationen erscheinen.
"""

from __future__ import annotations

from datetime import timedelta
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid

from core.backend.i18n import tr_later

from .models import Mailbox, Message
from .store import ingest

DOMAIN = "websuite-demo.example.org"

#: Der Newsletter als HTML (Mail 0.2): Ueberschrift, Tabelle, Link und ein Bild von aussen, das die Ansicht blockiert.
NEWSLETTER_HTML = """<html><body style="font-family:Georgia,serif">
<h1 style="color:#1d4ed8;font-size:22px">Neue Förderprogramme</h1>
<p><img src="https://fachverband.example.org/bilder/banner.png" alt="Banner" width="560" height="120"></p>
<p>Die Förderprogramme für Digitalisierung im Mittelstand starten im <b>November</b>.</p>
<table style="border-collapse:collapse" border="1" cellpadding="6">
<tr><th>Programm</th><th>Zuschuss</th></tr><tr><td>Digital jetzt</td><td>bis 50 %</td></tr>
<tr><td>go-digital</td><td>bis 16 500 €</td></tr></table>
<p><a href="https://fachverband.example.org/foerderung">Alle Programme ansehen</a></p>
</body></html>"""

#: (Absender, Name, Betreff, Text, Tage zurueck, Kopfzeilen)
MAILS = [
    ("anfrage@neukunde.example.org", "Jana Neumann", "Anfrage: Wartungsvertrag für 12 Arbeitsplätze",
     "Guten Tag,\n\nwir suchen einen Partner für die Betreuung unserer 12 Arbeitsplätze und des Servers.\n"
     "Können Sie uns ein Angebot schicken? Mehr über uns: https://neukunde.example.org/ueber-uns\n\n"
     "Viele Grüße\nJana Neumann", 3, {}),
    ("m.berger@lieferant.example.org", "Martin Berger", "Abwesend: Ihre Nachricht",
     "Ich bin bis 4. November nicht im Büro. In dringenden Fällen: zentrale@lieferant.example.org", 2,
     {"Auto-Submitted": "auto-replied"}),
    ("news@fachverband.example.org", "Fachverband IT", "Newsletter Oktober: Neue Förderprogramme",
     "Die Förderprogramme für Digitalisierung im Mittelstand starten im November.", 6,
     {"List-Id": "<news.fachverband.example.org>"}),
]


def raw_mail(sender: str, name: str, subject: str, text: str, at, *, to: str = f"support@{DOMAIN}",
             headers: dict | None = None, reply_to: str = "", references: str = "", html: str = "") -> bytes:
    """Eine Mail als Bytes - wie sie ein Server liefern wuerde (fuer Demo und Tests)."""
    message = EmailMessage()
    message["From"] = f"{name} <{sender}>"
    message["To"] = to
    message["Subject"] = subject
    message["Date"] = format_datetime(at)
    message["Message-ID"] = make_msgid(domain=sender.rsplit("@", 1)[-1])
    if reply_to:
        message["In-Reply-To"] = reply_to
        message["References"] = (references + " " + reply_to).strip()
    for key, value in (headers or {}).items():
        message[key] = value
    message.set_content(text)
    if html:
        message.add_alternative(html, subtype="html")
    return message.as_bytes()


def demo_mailbox(context) -> Mailbox:
    from core.backend.platform.models import Connection

    connection = Connection.objects.create(
        kind="mail", label="Support", secret="demo",
        options={"imap_host": f"imap.{DOMAIN}", "imap_port": "993", "imap_security": "ssl",
                 "smtp_host": f"smtp.{DOMAIN}", "smtp_port": "587", "smtp_security": "starttls",
                 "user": f"support@{DOMAIN}", "address": f"support@{DOMAIN}", "sender_name": "Support",
                 "allow_private": False})
    return Mailbox.objects.create(label="Support", connection_id=str(connection.id), company=context.company,
                                  all_companies=True, groups=["*"], active=False)


def create(context) -> dict:
    mailbox = demo_mailbox(context)
    now = context.now
    count = 0
    for sender, name, subject, text, days, headers in MAILS:
        html = NEWSLETTER_HTML if subject.startswith("Newsletter") else ""
        if ingest(mailbox, raw_mail(sender, name, subject, text, now - timedelta(days=days), headers=headers,
                                    html=html)):
            count += 1
    first = Message.objects.filter(mailbox=mailbox, subject__startswith="Anfrage").first()
    if first is not None:
        Message.objects.create(
            mailbox=mailbox, company_id=mailbox.company_id, direction=Message.OUTBOUND,
            message_id=make_msgid(domain=DOMAIN), in_reply_to=first.message_id, references=first.message_id,
            thread_key=first.thread_key, subject=f"Re: {first.subject}", from_name="Support",
            from_addr=f"support@{DOMAIN}", to=[{"name": first.from_name, "addr": first.from_addr}],
            date=now - timedelta(days=2, hours=20), sent_by=context.team,
            text="Guten Tag Frau Neumann,\n\ngern - wir melden uns bis Freitag mit einem Angebot.\n\nViele Grüße",
        )
        count += 1
    if getattr(context, "scale", 1) > 1:
        count += bulk(context, mailbox)
    return {"summary": tr_later("{count} Mails im Postfach Support", count=count), "mailbox_id": str(mailbox.id),
            "domain": DOMAIN}


#: Leistungstest (Mail 0.2, Core 1.3.8): so viele Mails bekommt das Postfach „Support“ dazu - etwa drei Jahre
#: eines Support-Postfachs, in Unterhaltungen mit einer bis vier Mails.
BULK_MAILS = 20000
BATCH = 1000


def bulk(context, mailbox) -> int:
    """20 000 Mails mit `bulk_create` - nur im Leistungstest (`npm run leistung`, Faktor über 1)."""
    rng = context.random("mail.bulk")
    now = context.now
    subjects = ("Drucker druckt nicht", "Frage zur Rechnung", "Passwort vergessen", "Angebot Wartung",
                "VPN bricht ab", "Lizenz verlängern", "Termin nächste Woche", "Backup fehlgeschlagen")
    rows, thread, left = [], "", 0
    for index in range(BULK_MAILS):
        if left == 0:
            thread, left = f"<lt-{index}@{DOMAIN}>", rng.randint(1, 4)
            subject = f"{subjects[index % len(subjects)]} ({index + 1})"
            sender = f"kunde{rng.randint(1, 3000)}@kunden.example.org"
        left -= 1
        rows.append(Message(
            mailbox=mailbox, company_id=mailbox.company_id, direction=Message.INBOUND,
            message_id=f"<lt-{index}-m@{DOMAIN}>", thread_key=thread, subject=subject, from_name="",
            from_addr=sender, to=[{"name": "", "addr": f"support@{DOMAIN}"}],
            date=now - timedelta(days=rng.randint(0, 1100), minutes=rng.randint(0, 1439)),
            text="Guten Tag,\n\nbitte um Rückmeldung zu meinem Anliegen.\n\nViele Grüße\n" * 3, size=900))
        if len(rows) >= BATCH:
            Message.objects.bulk_create(rows)
            rows = []
    Message.objects.bulk_create(rows)
    return BULK_MAILS


def clear(context) -> None:
    from core.backend.platform.models import Connection

    ids = list(Mailbox.objects.values_list("connection_id", flat=True))
    Mailbox.objects.all().delete()
    Connection.objects.filter(kind="mail", pk__in=ids, label="Support").delete()
