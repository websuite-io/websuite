"""Test-Doppel fuer Mail: ein IMAP- und ein SMTP-Server im Speicher - kein Test spricht mit dem Netz."""

from __future__ import annotations

import re

from core.backend.platform.models import Connection

from .models import Mailbox


def make_connection(**options) -> Connection:
    opts = {"imap_host": "imap.example.org", "imap_port": "993", "imap_security": "ssl",
            "smtp_host": "smtp.example.org", "smtp_port": "587", "smtp_security": "starttls",
            "user": "support@example.org", "address": "support@example.org", "sender_name": "Support",
            "allow_private": False, **options}
    return Connection.objects.create(kind="mail", label="Support", secret="geheim", options=opts)


def make_mailbox(company=None, **fields) -> Mailbox:
    from core.backend.database.companies import first_company

    connection = fields.pop("connection", None) or make_connection()
    return Mailbox.objects.create(label=fields.pop("label", "Support"), connection_id=str(connection.id),
                                  company=company or first_company(), **fields)


class FakeIMAP:
    """Haelt `{uid: bytes}`; kann, was `store.fetch_mailbox` und `net.test_connection` brauchen."""

    def __init__(self, mails: dict[int, bytes] | None = None, uidvalidity: int = 7):
        self.mails = dict(mails or {})
        self.uidvalidity = uidvalidity
        self.calls: list[tuple] = []
        self.logged_out = False

    def select(self, folder, readonly=False):
        self.calls.append(("select", folder, readonly))
        return "OK", [str(len(self.mails)).encode()]

    def response(self, name):
        return name, [str(self.uidvalidity).encode()]

    def uid(self, command, *args):
        self.calls.append(("uid", command, *args))
        if command == "SEARCH":
            start = int(re.search(r"UID (\d+):", args[1]).group(1))
            found = [u for u in sorted(self.mails) if u >= start] or ([max(self.mails)] if self.mails else [])
            return "OK", [b" ".join(str(u).encode() for u in found)]
        if command == "FETCH":
            uid = int(args[0])
            if args[1] == "(RFC822.SIZE)":
                return "OK", [f"1 (UID {uid} RFC822.SIZE {len(self.mails[uid])})".encode()]
            return "OK", [(f"1 (UID {uid} BODY[] {{{len(self.mails[uid])}}}".encode(), self.mails[uid]), b")"]
        if command == "STORE":
            return "OK", [b""]
        return "NO", [b""]

    def logout(self):
        self.logged_out = True


class FakeSMTP:
    sent: list[tuple] = []

    def __init__(self):
        self.sent = []

    def sendmail(self, sender, recipients, data):
        self.sent.append((sender, list(recipients), data))

    def quit(self):
        pass
