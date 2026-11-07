"""
Zum Mailserver: IMAP und SMTP mit der Standardbibliothek - Ziel geprueft, TLS geprueft, mit Fristen.

- **Nur, was der Admin eintraegt:** Server und Port kommen aus der Verbindung (Art `mail`). Ein Name,
  der ins eigene Netz zeigt (`127.0.0.1`, `192.168.…`, `10.…`, `169.254.…`), wird abgelehnt - ausser
  der Admin schaltet „Im eigenen Netz“ ein (wie bei MCP-Servern). Geprueft mit `check_public` des
  Core; verbunden wird zur gepruefen Adresse, der Name bleibt fuer SNI und das Zertifikat (kein
  DNS-Rebinding zwischen Pruefen und Verbinden).
- **TLS immer, Zertifikat immer geprueft:** `ssl` (Port 993/465) oder `starttls` (143/587) - ohne
  Verschluesselung gibt es keinen Weg. Vertraut wird den Zertifikaten des Systems (`system_trust`).
- **Fristen:** `TIMEOUT` Sekunden je Verbindung und je Antwort - und eine fuer den ganzen Vorgang
  (`Deadline`): ein Server, der Byte fuer Byte tropft, haelt den Abruf nicht laenger als die Frist fest.
- **Demo:** auf einer Demo-Instanz geht nichts nach aussen (`demo_check` des Core).

Fuer Tests: `connect_imap`/`connect_smtp` lassen sich ersetzen (`monkeypatch`); kein Test spricht
mit einem echten Server - ausser `test_mailserver.py` in `tickets.mail` mit `--mailserver` (GreenMail im Container).
"""

from __future__ import annotations

import contextvars
import imaplib
import smtplib
import socket
import ssl
import threading
import time
from dataclasses import dataclass

from core.backend.i18n import tr
from core.backend.outbound import client as outbound

KIND = "mail"
TIMEOUT = 20
SECURITY = ("ssl", "starttls")
DEFAULT_PORTS = {("imap", "ssl"): 993, ("imap", "starttls"): 143, ("smtp", "ssl"): 465, ("smtp", "starttls"): 587}

FIELDS = (
    {"name": "imap_host", "label": "mail.connection.imapHost", "type": "text"},
    {"name": "imap_port", "label": "mail.connection.imapPort", "type": "text", "hint": "mail.connection.port.hint"},
    {"name": "imap_security", "label": "mail.connection.imapSecurity", "type": "select", "choices": [
        {"value": "ssl", "label": "mail.connection.security.ssl"},
        {"value": "starttls", "label": "mail.connection.security.starttls"},
    ]},
    {"name": "smtp_host", "label": "mail.connection.smtpHost", "type": "text", "hint": "mail.connection.smtpHost.hint"},
    {"name": "smtp_port", "label": "mail.connection.smtpPort", "type": "text", "hint": "mail.connection.port.hint"},
    {"name": "smtp_security", "label": "mail.connection.smtpSecurity", "type": "select", "choices": [
        {"value": "starttls", "label": "mail.connection.security.starttls"},
        {"value": "ssl", "label": "mail.connection.security.ssl"},
    ]},
    {"name": "user", "label": "mail.connection.user", "type": "text"},
    {"name": "secret", "label": "mail.connection.password", "type": "secret", "hint": "mail.connection.password.hint"},
    {"name": "address", "label": "mail.connection.address", "type": "text", "hint": "mail.connection.address.hint"},
    {"name": "sender_name", "label": "mail.connection.senderName", "type": "text"},
    {"name": "allow_private", "label": "mail.connection.allowPrivate", "type": "toggle",
     "hint": "mail.connection.allowPrivate.hint"},
)


class MailError(Exception):
    """Ein Satz fuer Menschen - nie Zugangsdaten, nie Antworten des Servers im Wortlaut."""


@dataclass(frozen=True)
class Server:
    host: str
    port: int
    security: str


@dataclass(frozen=True)
class Account:
    imap: Server
    smtp: Server | None
    user: str
    password: str
    address: str
    sender_name: str
    allow_private: bool


def _host(value) -> str:
    host = str(value or "").strip().lower().rstrip(".")
    if not host or len(host) > 253 or any(c in host for c in " /\\@:?#[]") or host.startswith("-"):
        return ""
    return host


def _port(value, kind: str, security: str) -> int:
    text = str(value or "").strip()
    if not text:
        return DEFAULT_PORTS[(kind, security)]
    if not text.isdigit() or not (1 <= int(text) <= 65535):
        raise ValueError(tr("Der Port ist eine Zahl von 1 bis 65535."))
    return int(text)


def clean(connection) -> None:
    """Vor dem Speichern (`ConnectionKind.clean`): Server, Ports, Verschluesselung, Absender."""
    opts = dict(connection.options or {})
    imap_host = _host(opts.get("imap_host"))
    if not imap_host:
        raise ValueError(tr("Der IMAP-Server fehlt (nur der Name, etwa imap.firma.de)."))
    imap_security = opts.get("imap_security") or "ssl"
    smtp_security = opts.get("smtp_security") or "starttls"
    if imap_security not in SECURITY or smtp_security not in SECURITY:
        raise ValueError(tr("Diese Verschlüsselung gibt es nicht."))
    smtp_host = _host(opts.get("smtp_host")) if str(opts.get("smtp_host") or "").strip() else ""
    if str(opts.get("smtp_host") or "").strip() and not smtp_host:
        raise ValueError(tr("Der SMTP-Server ist kein gültiger Name."))
    user = str(opts.get("user") or "").strip()
    if not user or len(user) > 254 or any(c in user for c in "\r\n"):
        raise ValueError(tr("Der Benutzername fehlt."))
    if not connection.secret:
        raise ValueError(tr("Das Passwort fehlt."))
    address = str(opts.get("address") or "").strip().lower() or (user.lower() if "@" in user else "")
    from .parse import _address

    if not _address(address):
        raise ValueError(tr("Die Absenderadresse fehlt oder ist keine E-Mail-Adresse."))
    sender_name = " ".join(str(opts.get("sender_name") or "").split())[:100]
    connection.options = {
        **{k: v for k, v in opts.items() if str(k).startswith("_")},
        "imap_host": imap_host, "imap_port": str(_port(opts.get("imap_port"), "imap", imap_security)),
        "imap_security": imap_security, "smtp_host": smtp_host,
        "smtp_port": str(_port(opts.get("smtp_port"), "smtp", smtp_security)) if smtp_host else "",
        "smtp_security": smtp_security, "user": user, "address": address, "sender_name": sender_name,
        "allow_private": opts.get("allow_private") is True,
    }


def account(connection) -> Account:
    """Der Zugang einer Verbindung - das Passwort nur hier, nie in einer Antwort."""
    if connection is None or connection.kind != KIND:
        raise MailError(tr("Die Verbindung des Postfachs fehlt."))
    opts = connection.options or {}
    imap = Server(opts.get("imap_host") or "", int(opts.get("imap_port") or 993), opts.get("imap_security") or "ssl")
    smtp = None
    if opts.get("smtp_host"):
        smtp = Server(opts["smtp_host"], int(opts.get("smtp_port") or 587), opts.get("smtp_security") or "starttls")
    return Account(imap=imap, smtp=smtp, user=opts.get("user") or "", password=connection.secret or "",
                   address=opts.get("address") or "", sender_name=opts.get("sender_name") or "",
                   allow_private=opts.get("allow_private") is True)


def tls_context() -> ssl.SSLContext:
    """Zertifikat und Name werden geprueft - mit den Zertifikaten des Systems."""
    trust = outbound.system_trust()
    context = trust if isinstance(trust, ssl.SSLContext) else ssl.create_default_context()
    context.check_hostname = True
    context.verify_mode = ssl.CERT_REQUIRED
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def resolve(server: Server, allow_private: bool, purpose: str) -> str | None:
    """Demo-Sperre und Ziel pruefen; die gepruefte Adresse (oder `None`: verbinden ueber den Namen)."""
    outbound.demo_check(f"https://{server.host}:{server.port}", purpose)
    if allow_private:
        return None
    try:
        return outbound.check_public(f"https://{server.host}:{server.port}")
    except outbound.PrivateTarget as error:
        raise MailError(tr("{host} zeigt ins eigene Netz - dafür „Im eigenen Netz“ an der Verbindung einschalten.",
                           host=server.host)) from error
    except outbound.OutboundError as error:
        raise MailError(tr("{host} ist nicht erreichbar (Name unbekannt).", host=server.host)) from error


class Deadline:
    """
    Eine Frist fuer einen ganzen Vorgang (Abruf, Senden) - nicht nur je Antwort. Laeuft sie ab, schliesst ein
    Zeitgeber jeden Socket, der in ihr geoeffnet wurde (`attach`, von selbst ueber `_socket`): ein Lesen, das
    gerade wartet, endet mit einem Fehler. `expired` sagt es danach.

        with Deadline(90) as deadline:
            ...  # Verbindungen ueber connect_imap/connect_smtp
    """

    def __init__(self, seconds: float):
        self.seconds = seconds
        self.until = time.monotonic() + seconds
        self.expired = False
        self._sockets: list[socket.socket] = []
        self._lock = threading.Lock()
        self._timer = threading.Timer(seconds, self._expire)
        self._timer.daemon = True
        self._token = None

    def __enter__(self) -> "Deadline":
        self._token = _DEADLINE.set(self)
        self._timer.start()
        return self

    def __exit__(self, *exc) -> None:
        self._timer.cancel()
        _DEADLINE.reset(self._token)

    def remaining(self) -> float:
        return max(0.0, self.until - time.monotonic())

    def attach(self, sock) -> None:
        with self._lock:
            self._sockets.append(sock)
            expired = self.expired
        if expired:
            _shutdown(sock)

    def _expire(self) -> None:
        with self._lock:
            self.expired = True
            sockets = list(self._sockets)
        for sock in sockets:
            _shutdown(sock)


def _shutdown(sock) -> None:
    """Beendet die Verbindung unter einem Socket (auch TLS) - ein wartendes `recv` kehrt zurueck."""
    try:
        socket.socket.shutdown(sock, socket.SHUT_RDWR)
    except (OSError, ValueError, TypeError):
        pass


_DEADLINE: contextvars.ContextVar[Deadline | None] = contextvars.ContextVar("mail_deadline", default=None)


def _attach(sock):
    deadline = _DEADLINE.get()
    if deadline is not None and sock is not None:
        deadline.attach(sock)
    return sock


def _socket(address: str | None, host: str, port: int, timeout: float) -> socket.socket:
    deadline = _DEADLINE.get()
    if deadline is not None:
        if deadline.expired:
            raise TimeoutError("deadline")
        timeout = min(timeout, max(deadline.remaining(), 0.1))
    return _attach(socket.create_connection((address or host, port), timeout))


class _IMAP(imaplib.IMAP4):
    def __init__(self, server: Server, address: str | None):
        self._address = address
        super().__init__(server.host, server.port, timeout=TIMEOUT)

    def _create_socket(self, timeout):
        return _socket(self._address, self.host, self.port, timeout or TIMEOUT)


class _IMAPS(imaplib.IMAP4_SSL):
    def __init__(self, server: Server, address: str | None):
        self._address = address
        super().__init__(server.host, server.port, ssl_context=tls_context(), timeout=TIMEOUT)

    def _create_socket(self, timeout):
        sock = _socket(self._address, self.host, self.port, timeout or TIMEOUT)
        return _attach(self.ssl_context.wrap_socket(sock, server_hostname=self.host))


class _SMTP(smtplib.SMTP):
    def __init__(self, server: Server, address: str | None):
        self._address = address
        super().__init__(server.host, server.port, timeout=TIMEOUT)

    def _get_socket(self, host, port, timeout):
        return _socket(self._address, host, port, timeout or TIMEOUT)


class _SMTPS(smtplib.SMTP_SSL):
    def __init__(self, server: Server, address: str | None):
        self._address = address
        super().__init__(server.host, server.port, timeout=TIMEOUT, context=tls_context())

    def _get_socket(self, host, port, timeout):
        sock = _socket(self._address, host, port, timeout or TIMEOUT)
        return _attach(self.context.wrap_socket(sock, server_hostname=self._host))


def _imap_error(error: Exception) -> MailError:
    if isinstance(error, ssl.SSLCertVerificationError):
        return MailError(tr("Das Zertifikat des Mailservers ist nicht vertrauenswürdig."))
    if isinstance(error, imaplib.IMAP4.error):
        return MailError(tr("Der Mailserver hat die Anmeldung oder den Ordner abgelehnt."))
    if isinstance(error, (TimeoutError, socket.timeout)):
        return MailError(tr("Der Mailserver antwortet nicht (Zeitlimit)."))
    return MailError(tr("Der Mailserver ist nicht erreichbar ({name}).", name=error.__class__.__name__))


def connect_imap(acc: Account):
    """Angemeldet am IMAP-Server - der Aufrufer meldet ab (`logout`)."""
    address = resolve(acc.imap, acc.allow_private, "mail.imap")
    try:
        if acc.imap.security == "ssl":
            conn = _IMAPS(acc.imap, address)
        else:
            conn = _IMAP(acc.imap, address)
            conn.starttls(ssl_context=tls_context())
            _attach(conn.sock)
        conn.login(acc.user, acc.password)
        return conn
    except MailError:
        raise
    except Exception as error:  # noqa: BLE001 - jeder Fehler wird zu einem Satz
        raise _imap_error(error) from error


def connect_smtp(acc: Account):
    """Angemeldet am SMTP-Server - der Aufrufer beendet (`quit`)."""
    if acc.smtp is None:
        raise MailError(tr("Für dieses Postfach ist kein SMTP-Server eingetragen."))
    address = resolve(acc.smtp, acc.allow_private, "mail.smtp")
    try:
        if acc.smtp.security == "ssl":
            conn = _SMTPS(acc.smtp, address)
        else:
            conn = _SMTP(acc.smtp, address)
            conn.starttls(context=tls_context())
            _attach(conn.sock)
        conn.login(acc.user, acc.password)
        return conn
    except MailError:
        raise
    except smtplib.SMTPAuthenticationError as error:
        raise MailError(tr("Der SMTP-Server hat die Anmeldung abgelehnt.")) from error
    except smtplib.SMTPNotSupportedError as error:
        raise MailError(tr("Der SMTP-Server kann keine verschlüsselte Verbindung (STARTTLS).")) from error
    except Exception as error:  # noqa: BLE001
        raise _imap_error(error) from error


def test_connection(connection) -> dict:
    """Prüfen-Knopf: IMAP anmelden und Ordner öffnen, SMTP anmelden - nichts wird gesendet."""
    try:
        acc = account(connection)
        conn = connect_imap(acc)
        try:
            status, data = conn.select("INBOX", readonly=True)
            if status != "OK":
                raise MailError(tr("Den Posteingang gibt es nicht."))
            count = int((data or [b"0"])[0] or 0)
        finally:
            _quietly(conn.logout)
        detail = tr("IMAP: angemeldet, {count} Mails im Eingang.", count=count)
        if acc.smtp is not None:
            smtp = connect_smtp(acc)
            _quietly(smtp.quit)
            detail += " " + tr("SMTP: angemeldet.")
        return {"ok": True, "detail": detail}
    except (MailError, outbound.OutboundError) as error:
        return {"ok": False, "detail": str(error)}
    except (imaplib.IMAP4.error, OSError) as error:
        # Etwa `select` abgelehnt: der Wortlaut des Servers kommt nie in den Stand der Verbindung.
        return {"ok": False, "detail": str(_imap_error(error))}
    except (ValueError, TypeError):
        return {"ok": False, "detail": tr("Die Verbindung ist unvollständig.")}


def _quietly(call) -> None:
    try:
        call()
    except Exception:  # noqa: BLE001
        pass

