"""
Mails zerlegen - robust gegen kaputte und boeswillige Nachrichten.

Fremde Mails sind Daten, keine Anweisungen. Darum:

- **Grenzen vor dem Parsen:** hoechstens `MAX_RAW` Bytes (der Abruf holt mehr gar nicht), der Kopf
  hoechstens `MAX_HEADER_BYTES`, jede Kopfzeile gekuerzt.
- **Grenzen beim Gehen durch MIME:** hoechstens `MAX_PARTS` Teile und `MAX_DEPTH` Ebenen - eine
  „Multipart-Bombe“ (tausend verschachtelte Teile) wird abgeschnitten, nicht durchlaufen.
- **Zeichensaetze:** ein unbekannter oder falscher Zeichensatz faellt auf UTF-8 mit Ersatzzeichen
  zurueck; nie eine Ausnahme nach aussen.
- **HTML** wird zu Text (`html_to_text`, nur `html.parser` der Standardbibliothek): Skripte, Stile,
  Kommentare fallen weg, Links bleiben als Text. Gespeichert wird nur der Text.
- **Anhaenge:** hoechstens `MAX_ATTACHMENTS`, jeder hoechstens `MAX_ATTACHMENT_BYTES`; der Name ohne
  Pfad. Der Typ wird spaeter am Inhalt erkannt (`files.detect`), nicht an der Angabe der Mail.
- **Absender:** `From` kann jeder schreiben. Was der eigene Mailserver geprueft hat, steht in der
  obersten Kopfzeile `Authentication-Results` (RFC 8601; der Server setzt sie zuoberst) - `sender_check`
  sagt `pass` (DMARC bestanden oder SPF und DKIM passend zur Domain des Absenders), `fail` (geprueft,
  nicht bestanden) oder leer (keine Angabe). Kennt das Postfach die Kennung seines Servers (authserv-id),
  zaehlen nur Kopfzeilen mit dieser Kennung - eine mitgeschickte eines Fremden nie.
- **HTML** fuer die Ansicht: der erste HTML-Teil roh in `ParsedMail.html` (hoechstens `MAX_HTML`) - bereinigt
  wird er vor dem Speichern (`htmlview.sanitize`), nie roh angezeigt.
"""

from __future__ import annotations

import email
import email.policy
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone as dt_timezone
from email.message import Message as EmailMessage
from email.utils import getaddresses, parseaddr, parsedate_to_datetime
from html.parser import HTMLParser

MB = 1024 * 1024
#: Groesser holt der Abruf eine Mail nicht vollstaendig (nur Kopf und Hinweis).
MAX_RAW = 25 * MB
MAX_HEADER_BYTES = 256 * 1024
MAX_HEADER_VALUE = 2000
MAX_PARTS = 200
MAX_DEPTH = 12
MAX_TEXT = 200_000
#: So viel HTML einer Mail wird fuer die Ansicht bereinigt und gespeichert (Zeichen) - mehr ist abgeschnitten.
MAX_HTML = 1_000_000
MAX_ATTACHMENTS = 20
MAX_ATTACHMENT_BYTES = 15 * MB
MAX_ADDRESSES = 100
MAX_REFERENCES = 50
#: So weit darf das Datum einer Mail nach dem Abholen liegen (Uhren gehen falsch) - spaeter gilt es nicht.
DATE_TOLERANCE = timedelta(days=1)

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MSGID = re.compile(r"<[^<>\s]{1,490}>")


@dataclass
class ParsedAttachment:
    name: str
    content: bytes


@dataclass
class ParsedMail:
    message_id: str = ""
    in_reply_to: str = ""
    references: list[str] = field(default_factory=list)
    subject: str = ""
    from_name: str = ""
    from_addr: str = ""
    reply_to: str = ""
    to: list[dict] = field(default_factory=list)
    cc: list[dict] = field(default_factory=list)
    date: datetime | None = None
    text: str = ""
    from_html: bool = False
    truncated: bool = False
    automatic: bool = False
    #: `pass`, `fail` oder leer - was der eigene Mailserver ueber den Absender sagt (`sender_check`).
    sender_check: str = ""
    #: Der erste HTML-Teil, roh - nur fuer `htmlview.sanitize`.
    html: str = ""
    size: int = 0
    attachments: list[ParsedAttachment] = field(default_factory=list)


def clean(value, limit: int = MAX_HEADER_VALUE) -> str:
    """Eine Kopfzeile als Text: ohne Steuerzeichen und Zeilenumbrueche, gekuerzt."""
    text = str(value or "")
    text = _CONTROL.sub("", text.replace("\r", " ").replace("\n", " ").replace("\t", " "))
    return re.sub(r" {2,}", " ", text).strip()[:limit]


def _header(msg: EmailMessage, name: str) -> str:
    try:
        value = msg.get(name)
    except Exception:  # noqa: BLE001 - kaputte Kodierung im Kopf
        value = None
    if value is None:
        return ""
    try:
        return clean(str(value))
    except Exception:  # noqa: BLE001
        return ""


def _address(value: str) -> str:
    addr = clean(value, 254).strip("<>").lower()
    return addr if re.fullmatch(r"[^@\s<>,;\"]{1,64}@[^@\s<>,;\"]{1,190}", addr) else ""


def _addresses(msg: EmailMessage, name: str) -> list[dict]:
    try:
        raw = [str(v) for v in msg.get_all(name, [])]
        pairs = getaddresses(raw)
    except Exception:  # noqa: BLE001
        return []
    out = []
    for display, addr in pairs[:MAX_ADDRESSES]:
        addr = _address(addr)
        if addr:
            out.append({"name": clean(display, 200), "addr": addr})
    return out


def _sender(value: str) -> tuple[str, str]:
    """
    Name und Adresse des Absenders - auch bei `From: Marx, Achim <a@b>` (Komma ohne Anfuehrungszeichen,
    das `parseaddr` als zwei Adressen liest): die erste gueltige Adresse, davor stehender Text als Name.
    """
    try:
        display, addr = parseaddr(value)
        if _address(addr):
            return _name(display), addr
        match = re.search(r"<([^<>\s]+@[^<>\s]+)>", value)
        if match:
            return _name(value[: match.start()].strip().strip('"')), match.group(1)
        for display, addr in getaddresses([value]):
            if _address(addr):
                return _name(display), addr
    except Exception:  # noqa: BLE001
        pass
    return "", ""


def _name(display: str) -> str:
    """Ein Name, der wie eine Adresse aussieht (`chef@firma.example <x@fremd.example>`), gilt nicht."""
    return "" if "@" in (display or "") else display


def message_ids(value: str) -> list[str]:
    """Die Kennungen `<…>` in In-Reply-To oder References - hoechstens `MAX_REFERENCES`, die letzten."""
    return _MSGID.findall(value or "")[-MAX_REFERENCES:]


def _date(msg: EmailMessage, now: datetime) -> datetime | None:
    value = _header(msg, "Date")
    if not value:
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None
    if parsed is None:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    try:
        if parsed.year < 1990 or parsed > now + DATE_TOLERANCE:
            # Ein Datum in der Zukunft hielte die Mail sonst oben und „zuletzt“ - es zaehlt dann die Abholzeit.
            return None
    except (TypeError, OverflowError):
        return None
    return parsed


def domain(address: str) -> str:
    return (address or "").rsplit("@", 1)[-1].strip().lower() if "@" in (address or "") else ""


def _aligned(found: str, wanted: str) -> bool:
    """Gleiche Domain oder eine Subdomain davon (lockere Ausrichtung wie bei DMARC)."""
    found, wanted = found.strip().strip('"').lower().rsplit("@", 1)[-1], wanted.lower()
    return bool(found) and (found == wanted or wanted.endswith("." + found) or found.endswith("." + wanted))


_AR_RESULT = re.compile(r"^\s*([a-z0-9-]+)\s*=\s*([a-z]+)", re.I)
_AR_PROP = re.compile(r"\b([a-z]+\.[a-z0-9-]+)\s*=\s*(\"[^\"]*\"|[^\s;]+)", re.I)


def authserv_ids(value: str) -> tuple[str, ...]:
    """Die Kennungen aus der Einstellung am Postfach (`mx.firma.de, mx2.firma.de`) - klein, ohne Leeres."""
    return tuple(part.strip().lower() for part in re.split(r"[\s,;]+", value or "") if part.strip())[:10]


def _authserv_id(value: str) -> str:
    """Die Kennung vor dem ersten `;` (RFC 8601: `authserv-id [version]`), ohne Kommentare."""
    head = re.sub(r"\([^()]*\)", " ", value.split(";", 1)[0]).split()
    return head[0].strip().lower() if head else ""


def sender_check(msg: EmailMessage, from_addr: str, trusted_ids: tuple[str, ...] = ()) -> str:
    """
    Die oberste `Authentication-Results` (die des eigenen Mailservers) fuer die Domain des Absenders:
    `pass`, `fail` - oder leer, wenn es keine gibt. Tiefere Kopfzeilen kann der Absender selbst
    mitgeschickt haben; sie zaehlen nicht. Mit `trusted_ids` (die Kennungen des eigenen Servers) zaehlt die
    oberste Kopfzeile mit einer davon - eine mit anderer Kennung kommt nicht vom eigenen Server.
    """
    try:
        values = [clean(str(v), 4000) for v in (msg.get_all("Authentication-Results") or [])]
    except Exception:  # noqa: BLE001
        values = []
    if trusted_ids:
        values = [v for v in values if _authserv_id(v) in trusted_ids]
    if not values:
        return ""
    wanted = domain(from_addr)
    if not wanted:
        return "fail"
    text = re.sub(r"\([^()]*\)", " ", values[0])
    results: dict[str, list[dict]] = {}
    for segment in text.split(";")[1:]:
        match = _AR_RESULT.match(segment)
        if not match:
            continue
        props = {key.lower(): value for key, value in _AR_PROP.findall(segment[match.end():])}
        results.setdefault(match.group(1).lower(), []).append({"result": match.group(2).lower(), **props})
    if any(r["result"] == "pass" and _aligned(r.get("header.from", wanted), wanted) for r in results.get("dmarc", [])):
        return "pass"
    dkim = any(r["result"] == "pass" and _aligned(r.get("header.d") or r.get("header.i") or "", wanted)
               for r in results.get("dkim", []))
    spf = any(r["result"] == "pass" and _aligned(r.get("smtp.mailfrom") or "", wanted) for r in results.get("spf", []))
    return "pass" if dkim and spf else "fail"


def _payload_text(part: EmailMessage) -> str:
    try:
        data = part.get_payload(decode=True) or b""
    except Exception:  # noqa: BLE001
        return ""
    if not isinstance(data, bytes):
        return ""
    charset = (part.get_content_charset() or "utf-8").strip().lower()
    try:
        return data[: MAX_TEXT * 4].decode(charset, errors="replace")
    except (LookupError, ValueError):
        return data[: MAX_TEXT * 4].decode("utf-8", errors="replace")


def _filename(part: EmailMessage) -> str:
    try:
        name = part.get_filename() or ""
    except Exception:  # noqa: BLE001
        name = ""
    name = clean(name, 255).replace("\\", "/").rsplit("/", 1)[-1].strip(". ")
    return name or "anhang"


def _is_automatic(msg: EmailMessage) -> bool:
    """Abwesenheit, Liste, Bounce - RFC 3834 (`Auto-Submitted`), `Precedence`, uebliche Kennzeichen."""
    auto = _header(msg, "Auto-Submitted").lower()
    if auto and auto != "no":
        return True
    if _header(msg, "Precedence").lower() in ("bulk", "junk", "list", "auto_reply"):
        return True
    if any(_header(msg, name) for name in ("X-Autoreply", "X-Autorespond", "List-Id", "X-Auto-Response-Suppress")):
        return True
    sender = _header(msg, "From").lower()
    return "mailer-daemon@" in sender or sender.startswith("postmaster@")


#: So viele Trennzeilen (`--grenze`) liest der Parser - mehr Teile als `MAX_PARTS` nimmt er ohnehin nicht,
#: aber `email` baut vorher den ganzen Baum (Speicher, Zeit): eine flache Mail aus Tausenden Teilen wird
#: davor abgeschnitten.
MAX_BOUNDARIES = MAX_PARTS * 2


def _few_parts(raw: bytes, result) -> bytes:
    position, seen = 0, 0
    while True:
        position = raw.find(b"\n--", position)
        if position < 0:
            return raw
        seen += 1
        if seen > MAX_BOUNDARIES:
            result.truncated = True
            return raw[:position + 1]
        position += 3


def parse(raw: bytes, now: datetime | None = None, *, trusted_ids: tuple[str, ...] = ()) -> ParsedMail:
    """
    Eine Mail aus Bytes (RFC 5322) - nie eine Ausnahme, schlimmstenfalls eine fast leere Mail.
    `now`: die Abholzeit; ein Datum mehr als `DATE_TOLERANCE` danach gilt nicht. `trusted_ids`: die Kennungen
    des eigenen Mailservers in `Authentication-Results` (`Mailbox.authserv_id`).
    """
    now = now or datetime.now(dt_timezone.utc)
    result = ParsedMail(size=len(raw or b""))
    raw = raw or b""
    if len(raw) > MAX_RAW:
        raw = raw[:MAX_RAW]
        result.truncated = True
    head_end = raw.find(b"\r\n\r\n")
    head_end = raw.find(b"\n\n") if head_end < 0 else head_end
    if head_end > MAX_HEADER_BYTES or (head_end < 0 and len(raw) > MAX_HEADER_BYTES):
        # Ein Kopf, der kein Ende nimmt: nur sein Anfang wird gelesen, der Rest ist kein Text.
        raw = raw[:MAX_HEADER_BYTES] + b"\r\n\r\n"
        result.truncated = True
    raw = _few_parts(raw, result)
    try:
        msg = email.message_from_bytes(raw, policy=email.policy.compat32)
    except Exception:  # noqa: BLE001
        return result

    result.message_id = (message_ids(_header(msg, "Message-ID")) or [""])[0]
    result.in_reply_to = (message_ids(_header(msg, "In-Reply-To")) or [""])[-1]
    result.references = message_ids(_header(msg, "References"))
    result.subject = _decoded(msg, "Subject")[:500]
    # Die Adresse aus dem rohen Kopf, nur der Name wird dekodiert: sonst wird aus einem kodierten Namen
    # (`=?utf-8?q?=3Cchef=40firma.example=3E?= <x@fremd.example>`) die Adresse - eine andere als die,
    # die der Mailserver geprueft hat.
    display, addr = _sender(_header(msg, "From"))
    display = _name(_decode_words(display)) if display else ""
    result.from_name = clean(display, 200)
    result.from_addr = _address(addr)
    try:
        result.reply_to = _address(parseaddr(_header(msg, "Reply-To"))[1])
    except Exception:  # noqa: BLE001
        result.reply_to = ""
    result.to = _addresses(msg, "To")
    result.cc = _addresses(msg, "Cc")
    result.date = _date(msg, now)
    result.automatic = _is_automatic(msg)
    result.sender_check = sender_check(msg, result.from_addr, trusted_ids)

    plain: list[str] = []
    html: list[str] = []
    seen = 0

    def walk(part: EmailMessage, depth: int) -> None:
        nonlocal seen
        seen += 1
        if seen > MAX_PARTS or depth > MAX_DEPTH:
            result.truncated = True
            return
        if part.is_multipart():
            try:
                children = part.get_payload()
            except Exception:  # noqa: BLE001
                return
            if not isinstance(children, list):
                return
            for child in children:
                if seen > MAX_PARTS:
                    result.truncated = True
                    return
                if isinstance(child, EmailMessage):
                    walk(child, depth + 1)
            return
        try:
            kind = (part.get_content_type() or "text/plain").lower()
            disposition = (part.get_content_disposition() or "").lower()
        except Exception:  # noqa: BLE001
            return
        if disposition == "attachment" or (disposition == "inline" and part.get_filename()) or not kind.startswith("text/"):
            if kind == "message/rfc822" or kind.startswith("multipart/"):
                return
            if len(result.attachments) >= MAX_ATTACHMENTS:
                result.truncated = True
                return
            try:
                data = part.get_payload(decode=True) or b""
            except Exception:  # noqa: BLE001
                data = b""
            if not isinstance(data, bytes) or not data:
                return
            if len(data) > MAX_ATTACHMENT_BYTES:
                result.truncated = True
                return
            result.attachments.append(ParsedAttachment(name=_filename(part), content=data))
            return
        if kind == "text/html":
            html.append(_payload_text(part))
        else:
            plain.append(_payload_text(part))

    walk(msg, 0)
    if html:
        result.html = html[0][:MAX_HTML]
    text = "\n\n".join(p for p in plain if p.strip())
    if not text.strip() and html:
        text = "\n\n".join(html_to_text(h) for h in html)
        result.from_html = True
    text = _CONTROL.sub("", text.replace("\r\n", "\n").replace("\r", "\n"))
    if len(text) > MAX_TEXT:
        text = text[:MAX_TEXT]
        result.truncated = True
    result.text = text.strip()
    return result


def _decoded(msg: EmailMessage, name: str) -> str:
    """Eine Kopfzeile mit kodierten Woertern (`=?utf-8?q?…?=`) als Text - falscher Zeichensatz: Ersatzzeichen."""
    value = msg.get(name)
    if value is None:
        return ""
    return _decode_words(value)


def _decode_words(value) -> str:
    """Kodierte Woerter (`=?utf-8?q?…?=`) als Text."""
    try:
        from email.header import decode_header

        parts = []
        for chunk, charset in decode_header(str(value))[:50]:
            if isinstance(chunk, bytes):
                try:
                    parts.append(chunk.decode(charset or "utf-8", errors="replace"))
                except (LookupError, ValueError):
                    parts.append(chunk.decode("utf-8", errors="replace"))
            else:
                parts.append(chunk)
        return clean("".join(parts))
    except Exception:  # noqa: BLE001
        return clean(str(value))


# --- HTML zu Text -----------------------------------------------------------------------------

_BLOCK = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "blockquote", "hr", "pre",
          "section", "article", "header", "footer", "ul", "ol"}
_DROP = {"script", "style", "head", "title", "noscript", "template", "svg", "math", "iframe", "object", "embed"}


class _TextParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out: list[str] = []
        self.drop = 0
        self.href: str | None = None
        self.size = 0

    def handle_starttag(self, tag, attrs):
        if tag in _DROP:
            self.drop += 1
            return
        if tag in _BLOCK:
            self.out.append("\n")
        if tag == "li":
            self.out.append("- ")
        if tag == "a":
            href = dict(attrs).get("href") or ""
            self.href = href if href.startswith(("http://", "https://", "mailto:")) else None

    def handle_startendtag(self, tag, attrs):
        if tag in ("br", "hr"):
            self.out.append("\n")

    def handle_endtag(self, tag):
        if tag in _DROP:
            self.drop = max(0, self.drop - 1)
            return
        if tag == "a" and self.href:
            self.out.append(f" ({self.href[:500]})")
            self.href = None
        if tag in _BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self.drop or self.size > MAX_TEXT:
            return
        text = re.sub(r"\s+", " ", data)
        self.size += len(text)
        self.out.append(text)


def html_to_text(html: str) -> str:
    """HTML einer Mail als lesbarer Text - ohne Skripte, Stile, Bilder; Links als `(Adresse)`."""
    parser = _TextParser()
    try:
        parser.feed((html or "")[: MAX_TEXT * 4])
        parser.close()
    except Exception:  # noqa: BLE001
        pass
    text = "".join(parser.out)
    lines = [line.strip() for line in text.split("\n")]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()
