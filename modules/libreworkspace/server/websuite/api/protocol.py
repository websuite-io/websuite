"""Protokoll des Servers (Server 0.1.5, Stufe 3) - wer sich angemeldet und was ausgefuehrt hat.

Eingerichtet mit ``websuite-host protokoll`` (auditd, sudo-I/O, Banner); hier wird nur gelesen:

* ``logins()`` - SSH und Cockpit aus dem Journal: wer, wann, von wo, Erfolg oder Fehlschlag.
* ``commands()`` - jeder Befehl aus dem Audit-Log (``ausearch``, Schluessel ``exec_user`` und
  ``exec_service``): Zeit, angemeldeter Benutzer, ausfuehrender Benutzer, Befehlszeile, ob er
  starten konnte. Container erkennt man am AppArmor-Profil ``docker-default``.
* ``sessions()`` / ``session()`` - aufgezeichnete sudo-Sitzungen (``sudoreplay -l``) und eine davon
  als Text (Ausgabe gekuerzt, ohne Steuerzeichen).

Ohne Shell, mit Frist, Ausgabe begrenzt (bei grossen Logs zaehlt das Ende - das Neueste); Benutzer
und Kennungen aus der Anfrage werden geprueft. Alles geschwaerzt (``redact.py``): Befehlszeilen
tragen gelegentlich Passwoerter (``mysql -pGeheim``).
"""

import datetime
import json
import os
import pwd
import re
import shutil
import subprocess
import tempfile

from . import redact

TIMEOUT = 30
MAX_OUTPUT = 4 * 1024 * 1024
MAX_ROWS = 500
MAX_SESSION_TEXT = 200 * 1024
SUDO_IO = "/var/log/sudo-io"
CONF = "/etc/websuite-protokoll.conf"
UNSET = 4294967295

USER = re.compile(r"^[A-Za-z0-9._@-]{1,64}$")
#: sudo legt Sitzungen als ``000001`` oder ``00/00/01`` an.
TSID = re.compile(r"^[A-Za-z0-9]{1,16}(?:/[A-Za-z0-9]{1,16}){0,3}$")
#: Zeitraum -> Wort, das ``ausearch --start`` kennt, und Tage fuer das Journal.
RANGES = {"today": ("today", 1), "yesterday": ("yesterday", 2), "week": ("week-ago", 7), "month": ("this-month", 31)}
KINDS = ("user", "service", "container")
_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clamp_range(value) -> str:
    return value if value in RANGES else "today"


def valid_user(value) -> str:
    value = str(value or "").strip()
    return value if USER.match(value) else ""


def _run_tail(args, timeout=TIMEOUT, env=None) -> tuple[int | None, str]:
    """(Code, die letzten ``MAX_OUTPUT`` Bytes) - grosse Ausgaben gehen in eine Datei, nie ganz in den Speicher."""
    if not shutil.which(args[0]):
        return None, ""
    with tempfile.TemporaryFile() as sink:
        try:
            done = subprocess.run(args, stdout=sink, stderr=subprocess.DEVNULL, timeout=timeout, check=False,
                                  env=env)
        except (OSError, subprocess.SubprocessError):
            return None, ""
        size = sink.tell()
        sink.seek(max(0, size - MAX_OUTPUT))
        data = sink.read()
    text = data.decode("utf-8", errors="replace")
    if size > MAX_OUTPUT:
        text = text.split("\n", 1)[-1]  # die angeschnittene erste Zeile weg
    return done.returncode, text


def _c_env():
    return {"PATH": os.environ.get("PATH", "/usr/sbin:/usr/bin:/sbin:/bin"), "LC_ALL": "C", "TZ": "UTC"}


def _iso(seconds: float) -> str:
    return datetime.datetime.fromtimestamp(seconds, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _name(uid) -> str:
    try:
        number = int(uid)
    except (TypeError, ValueError):
        return ""
    if number in (UNSET, -1):
        return ""
    try:
        return pwd.getpwuid(number).pw_name
    except KeyError:
        return str(number)


# --------------------------------------------------------------------------- #
# Anmeldungen
# --------------------------------------------------------------------------- #

_SSH_OK = re.compile(r"^Accepted (\S+) for (\S+) from (\S+) port \d+")
_SSH_FAIL = re.compile(r"^Failed (\S+) for (?:invalid user )?(\S+) from (\S+) port \d+")
_SSH_INVALID = re.compile(r"^Invalid user (\S*) from (\S+) port \d+")
_COCKPIT_OK = re.compile(r"pam_unix\(cockpit:session\): session opened for user ([^\s(]+)")
_COCKPIT_FAIL = re.compile(r"pam_unix\(cockpit:auth\): authentication failure;.*?rhost=(\S*)\s+user=(\S+)")


def parse_login(entry: dict) -> dict | None:
    message = entry.get("MESSAGE")
    if not isinstance(message, str):
        return None
    try:
        moment = int(entry.get("__REALTIME_TIMESTAMP")) / 1_000_000
    except (TypeError, ValueError):
        return None
    ident = str(entry.get("SYSLOG_IDENTIFIER") or "")
    row = None
    if ident.startswith("sshd"):
        if found := _SSH_OK.match(message):
            row = {"via": "ssh", "ok": True, "method": found.group(1), "user": found.group(2), "from": found.group(3)}
        elif found := _SSH_FAIL.match(message):
            row = {"via": "ssh", "ok": False, "method": found.group(1), "user": found.group(2), "from": found.group(3)}
        elif found := _SSH_INVALID.match(message):
            row = {"via": "ssh", "ok": False, "method": "invalid-user", "user": found.group(1), "from": found.group(2)}
    elif ident.startswith("cockpit"):
        if found := _COCKPIT_OK.search(message):
            row = {"via": "cockpit", "ok": True, "method": "password", "user": found.group(1), "from": ""}
        elif found := _COCKPIT_FAIL.search(message):
            row = {"via": "cockpit", "ok": False, "method": "password", "user": found.group(2), "from": found.group(1)}
    if row is None:
        return None
    row["user"] = redact.text(row["user"])[:64]
    row["from"] = row["from"][:64]
    row["time"] = _iso(moment)
    return row


def logins(range_name="today", user="") -> dict:
    _word, days = RANGES[clamp_range(range_name)]
    args = ["journalctl", "-o", "json", "--no-pager", "--since", f"-{days}d", "-n", "20000",
            "SYSLOG_IDENTIFIER=sshd", "+", "SYSLOG_IDENTIFIER=sshd-session", "+",
            "SYSLOG_IDENTIFIER=cockpit-session", "+", "SYSLOG_IDENTIFIER=cockpit-ws"]
    code, out = _run_tail(args)
    if code is None:
        return {"available": False, "logins": []}
    wanted = valid_user(user)
    rows = []
    for line in out.splitlines():
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and (row := parse_login(entry)) and (not wanted or row["user"] == wanted):
            rows.append(row)
    rows.reverse()
    return {"available": True, "logins": rows[:MAX_ROWS], "truncated": len(rows) > MAX_ROWS}


# --------------------------------------------------------------------------- #
# Befehle (auditd)
# --------------------------------------------------------------------------- #

_RECORD = re.compile(r"^type=(\w+) msg=audit\((\d+(?:\.\d+)?):(\d+)\):\s?(.*)$")
_FIELD = re.compile(r'(\w+(?:\[\d+\])?)=("(?:[^"]*)"|\S+)')


def _decode(value: str) -> str:
    """Audit schreibt Werte in Anfuehrungszeichen oder - mit Leerzeichen und Sonderzeichen - als Hex."""
    if value.startswith('"') and value.endswith('"'):
        return value[1:-1]
    if value == "(null)":
        return ""
    if re.fullmatch(r"(?:[0-9A-F]{2})+", value):
        try:
            return bytes.fromhex(value).decode("utf-8", errors="replace").replace("\x00", " ")
        except ValueError:
            return value
    return value


def _fields(body: str) -> dict:
    return {key: value for key, value in _FIELD.findall(body)}


def parse_audit(text: str) -> list[dict]:
    """Ereignisse (SYSCALL + EXECVE + CWD mit derselben Nummer) -> eine Zeile je Befehl."""
    events: dict[str, dict] = {}
    order = []
    for line in text.splitlines():
        found = _RECORD.match(line.strip())
        if not found:
            continue
        kind, stamp, serial, body = found.groups()
        key = f"{stamp}:{serial}"
        if key not in events:
            events[key] = {"time": float(stamp)}
            order.append(key)
        event = events[key]
        if kind == "SYSCALL":
            event["syscall"] = body
        elif kind == "EXECVE":
            event["execve"] = body
        elif kind == "CWD":
            event["cwd"] = _decode(_fields(body).get("cwd", ""))
    rows = []
    for key in order:
        event = events[key]
        if "syscall" not in event:
            continue
        sys = _fields(event["syscall"])
        if sys.get("syscall") not in (None, "59", "322", "11", "execve", "execveat"):
            continue
        args = _args(_fields(event.get("execve", "")))
        exe = _decode(sys.get("exe", ""))
        subj = sys.get("subj", "")
        label = _decode(sys.get("key", ""))
        auid = sys.get("auid", "")
        kind = "user" if label == "exec_user" else "service"
        if kind == "service" and "docker" in subj:
            kind = "container"
        command = " ".join(args) if args else exe
        rows.append({
            "time": _iso(event["time"]),
            "user": _name(auid),
            "as": _name(sys.get("uid")),
            "kind": kind,
            "command": redact.text(command)[:1000],
            "exe": exe[:200],
            "cwd": redact.text(event.get("cwd", ""))[:200],
            "tty": sys.get("tty", "")[:20] if sys.get("tty") != "(none)" else "",
            "session": sys.get("ses", "") if sys.get("ses") != str(UNSET) else "",
            "ok": sys.get("success") == "yes",
            "exit": sys.get("exit", "")[:12],
        })
    return rows


def _args(fields: dict) -> list[str]:
    try:
        count = int(fields.get("argc", "0"))
    except ValueError:
        count = 0
    out = []
    for index in range(min(count, 200)):
        if f"a{index}" in fields:
            out.append(_decode(fields[f"a{index}"]))
            continue
        # Lange Argumente kommen in Stuecken: a1_len=… a1[0]=… a1[1]=…
        pieces, part = [], 0
        while f"a{index}[{part}]" in fields and part < 1000:
            pieces.append(fields[f"a{index}[{part}]"])
            part += 1
        out.append(_decode("".join(p.strip('"') for p in pieces)) if pieces else "")
    return out


def commands(range_name="today", user="", kind="") -> dict:
    word, _days = RANGES[clamp_range(range_name)]
    wanted, kinds = valid_user(user), [kind] if kind in KINDS else list(KINDS)
    keys = []
    if "user" in kinds:
        keys.append("exec_user")
    if "service" in kinds or "container" in kinds:
        keys.append("exec_service")
    rows, seen_any = [], False
    for key in keys:
        code, out = _run_tail(["ausearch", "--input-logs", "--start", word, "-k", key], env=_c_env())
        if code is None:
            continue
        seen_any = True
        rows.extend(parse_audit(out))
    if not seen_any:
        return {"available": False, "commands": []}
    rows = [r for r in rows if r["kind"] in kinds and (not wanted or wanted in (r["user"], r["as"]))]
    rows.sort(key=lambda r: r["time"], reverse=True)
    return {"available": True, "commands": rows[:MAX_ROWS], "truncated": len(rows) > MAX_ROWS}


# --------------------------------------------------------------------------- #
# Sitzungen (sudo-I/O)
# --------------------------------------------------------------------------- #

_LIST_LINE = re.compile(r"^(\w{3} [ \d]\d \d\d:\d\d:\d\d \d{4}) : (\S+) : (.*)$")


def parse_sessions(text: str) -> list[dict]:
    rows = []
    for line in text.splitlines():
        found = _LIST_LINE.match(line.strip())
        if not found:
            continue
        stamp, user, rest = found.groups()
        try:
            moment = datetime.datetime.strptime(stamp, "%b %d %H:%M:%S %Y").replace(tzinfo=datetime.timezone.utc)
        except ValueError:
            continue
        values = {}
        head, _sep, command = rest.partition("COMMAND=")
        for part in head.split(" ; "):
            name, sep, value = part.strip().partition("=")
            if sep:
                values[name] = value.strip(" ;")
        tsid = values.get("TSID", "")
        if not TSID.match(tsid) or ".." in tsid:
            continue
        rows.append({
            "id": tsid, "time": moment.strftime("%Y-%m-%dT%H:%M:%SZ"), "user": user[:64],
            "as": values.get("USER", "")[:64], "tty": values.get("TTY", "")[:40],
            "cwd": redact.text(values.get("CWD", ""))[:200], "command": redact.text(command.strip())[:1000],
        })
    return rows


def sessions(user="") -> dict:
    if not os.path.isdir(SUDO_IO):
        return {"available": False, "sessions": []}
    code, out = _run_tail(["sudoreplay", "-d", SUDO_IO, "-l"], env=_c_env())
    if code is None:
        return {"available": False, "sessions": []}
    wanted = valid_user(user)
    rows = [r for r in parse_sessions(out) if not wanted or wanted in (r["user"], r["as"])]
    rows.sort(key=lambda r: r["time"], reverse=True)
    return {"available": True, "sessions": rows[:MAX_ROWS], "truncated": len(rows) > MAX_ROWS}


def clean_terminal(text: str) -> str:
    """Steuerzeichen des Terminals weg, Zeilenruecklauf als neue Zeile."""
    text = _ANSI.sub("", text).replace("\r\n", "\n").replace("\r", "\n")
    return _CONTROL.sub("", text)


def session(tsid: str) -> dict | None:
    if not TSID.match(tsid or "") or ".." in tsid or not os.path.isdir(SUDO_IO):
        return None
    code, out = _run_tail(["sudoreplay", "-d", SUDO_IO, "-n", "-s", "10000", "-m", "0.001", tsid],
                          timeout=20, env=_c_env())
    if code is None:
        return None
    text = clean_terminal(out)
    truncated = len(text) > MAX_SESSION_TEXT
    if truncated:
        text = text[-MAX_SESSION_TEXT:]
    return {"id": tsid, "text": redact.text(text), "truncated": truncated}


# --------------------------------------------------------------------------- #
# Zustand
# --------------------------------------------------------------------------- #


def status() -> dict:
    code, out = _run_tail(["auditctl", "-s"], timeout=10, env=_c_env())
    enabled = None
    for line in out.splitlines() if code is not None else []:
        if line.startswith("enabled "):
            enabled = line.split()[1]
    days = None
    try:
        with open(CONF, encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("TAGE="):
                    days = int(line.split("=", 1)[1].strip().strip("'\""))
    except (OSError, ValueError):
        pass
    return {
        "audit": code is not None and enabled in ("1", "2"),
        "locked": enabled == "2",
        "sudo_io": os.path.isdir(SUDO_IO),
        "days": days,
        "configured": os.path.exists(CONF),
    }
