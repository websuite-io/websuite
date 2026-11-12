"""
Die Edition dieser Installation: Community oder Business - `DATA_DIR/edition.json`.

Ohne Schluessel laeuft jede Installation als **Community**. Ein **Business-Schluessel** (zwei
Lizenzen: `updates` und `support`) macht sie zu **Business**: Updates zuerst, Support, der
Testserver (Plan `docs/roadmap/v1-3/editionen.md`).

**Der Schluessel ist ein signiertes Token** (Ed25519): `wsb1.<Nutzdaten>.<Signatur>`, die Nutzdaten
sind JSON in base64url. Die Signatur prueft der Server ohne Netz gegen den oeffentlichen Schluessel
des Herstellers (`EDITION_PUBLIC_KEY`); der private liegt nur beim Hersteller. Ein ungueltiger oder
abgelaufener Schluessel macht die Installation zu Community - sie wird nie gesperrt, und es geht
nichts verloren.

**Der Schluessel ist ein Geheimnis:** Er liegt nur in `edition.json` (Modus 0600), nie in der
Datenbank, nie im Protokoll, nie in einer Antwort oder Fehlermeldung. Die Oberflaeche sieht nur die
letzten vier Zeichen. Eintragen und Entfernen ist heikel: Administrator, frische Anmeldung, nur mit
Sitzung (`SESSION_ONLY`).

**Der Lizenzserver** (`MODULSTACK_LICENSE_URL`, Vertrag in `docs/roadmap/v1-3/editionen.md`) wird beim
Eintragen und jede Nacht gefragt (`check_online`): gesperrt, abgelaufen oder ein Server zu viel heisst sofort
Community; ist er nicht erreichbar, gilt der letzte gute Stand 30 Tage lang (Kulanz), dann
Community. Ohne Adresse prueft der Server nur offline (Signatur, Ablauf). Gesendet werden nur Schluessel,
`server_id`, Rolle, Version und Kanal - keine Benutzer, Adressen oder Inhalte.
"""

from __future__ import annotations

import base64
import binascii
import json
import math
import os
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from django.conf import settings
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from core.backend.platform import channels
from core.backend.platform.update_state import leave_test_channel, preferences, running_version

EDITION_FILE = "edition.json"

#: Kennung und Fassung des Token-Formats. Ein anderes Praefix ist kein Schluessel dieser Fassung.
TOKEN_PREFIX = "wsb1"

#: Die zwei Business-Lizenzen: nur Updates, oder Updates mit Support-Tickets.
PLANS = ("updates", "support")

#: Produktions- oder Testserver (ein Schluessel gilt fuer beide, Test laeuft auf dem Stand von dev).
ROLES = ("production", "test")

#: Laenger ist kein Schluessel - schuetzt vor riesigen Eingaben.
MAX_KEY_LENGTH = 4096
#: So lange gilt der letzte gute Stand, wenn der Lizenzserver nicht erreichbar ist.
GRACE_DAYS = 30
#: So viel spaeter kommt jeder Stand zu Community (docs/roadmap/v1-3/kanaele.md).
COMMUNITY_DELAY_DAYS = 14
#: Was der Lizenzserver sagen kann, wenn ein Schluessel nicht (mehr) gilt - jedes heisst Community.
ONLINE_REASONS = ("unknown", "revoked", "expired", "servers_max")

#: Der oeffentliche Schluessel des Herstellers, base64url, 32 Byte (Ed25519). Leer, solange der
#: Hersteller keinen eingetragen hat: dann ist jeder Schluessel ungueltig (`no_verifier`), und
#: jede Installation ist Community. Ueberschreibbar mit `MODULSTACK_EDITION_PUBLIC_KEY`.
DEFAULT_PUBLIC_KEY = ""


class EditionError(Exception):
    """Warum ein Schluessel nicht gilt: `invalid`, `expired` oder `no_verifier`."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _b64decode(text: str) -> bytes:
    padded = text + "=" * (-len(text) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii"))
    except (binascii.Error, UnicodeEncodeError, ValueError) as error:
        raise EditionError("invalid") from error


def public_key() -> str:
    return (getattr(settings, "EDITION_PUBLIC_KEY", "") or DEFAULT_PUBLIC_KEY).strip()


def verify(token: str, *, today: date | None = None) -> dict:
    """
    Die Nutzdaten eines gueltigen Schluessels - sonst `EditionError`.

    Geprueft wird zuerst die Signatur, erst dann wird etwas aus den Nutzdaten gelesen oder
    verglichen. Ein Datum ohne Ablauf gilt als nie ablaufend.
    """
    key = public_key()
    if not key:
        raise EditionError("no_verifier")
    parts = (token or "").strip().split(".")
    if len(parts) != 3 or parts[0] != TOKEN_PREFIX:
        raise EditionError("invalid")
    payload_b64, signature_b64 = parts[1], parts[2]
    try:
        verifier = Ed25519PublicKey.from_public_bytes(_b64decode(key))
        verifier.verify(_b64decode(signature_b64), f"{TOKEN_PREFIX}.{payload_b64}".encode("ascii"))
    except InvalidSignature as error:
        raise EditionError("invalid") from error
    except ValueError as error:
        raise EditionError("invalid") from error
    try:
        payload = json.loads(_b64decode(payload_b64))
    except ValueError as error:
        raise EditionError("invalid") from error
    if not isinstance(payload, dict) or payload.get("edition") != "business" or payload.get("plan") not in PLANS:
        raise EditionError("invalid")
    expires = payload.get("expires")
    if expires:
        try:
            until = date.fromisoformat(str(expires)[:10])
        except ValueError as error:
            raise EditionError("invalid") from error
        if until < (today or datetime.now(timezone.utc).date()):
            raise EditionError("expired")
    return payload


def edition_path(data_dir: Path) -> Path:
    return Path(data_dir) / EDITION_FILE


def read_record(data_dir: Path) -> dict:
    """Was in `edition.json` steht - leer, wenn es sie nicht gibt oder sie kaputt ist."""
    try:
        data = json.loads(edition_path(data_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_record(data_dir: Path, record: dict) -> None:
    """Atomar und nur fuer den Dienst-Benutzer lesbar (0600): der Schluessel ist ein Geheimnis."""
    path = edition_path(data_dir)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def current_key(data_dir: Path) -> tuple[str, str | None]:
    """Der Schluessel und woher er kommt: `file` (eingetragen) oder `env` (Installation)."""
    stored = str(read_record(data_dir).get("key") or "")
    if stored:
        return stored, "file"
    from_env = (getattr(settings, "LICENSE_KEY", "") or "").strip()
    # Ein Schluessel aus der Installation, mit dem dieser Server abgemeldet wurde, gilt hier nicht mehr.
    if from_env and read_record(data_dir).get("released_env") == hint(from_env):
        return "", None
    return (from_env, "env") if from_env else ("", None)


def hint(token: str) -> str:
    """Nur die letzten vier Zeichen - mehr zeigt keine Oberflaeche."""
    return token[-4:] if token else ""


def license_url() -> str:
    """Die Adresse des Lizenzservers (`…/api/lizenzen`) - leer: nur offline pruefen."""
    return (getattr(settings, "LICENSE_URL", "") or "").strip().rstrip("/")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(when: datetime) -> str:
    return when.isoformat(timespec="seconds")


def check_online(data_dir: Path, *, now: datetime | None = None) -> dict | None:
    """
    Den Lizenzserver fragen und die Antwort in `edition.json` merken (`online`). `None`, wenn es nichts zu
    fragen gibt (keine Adresse, kein Schluessel, Schluessel schon offline ungueltig).

    `state`: `ok`, `unknown` (401), `revoked`/`expired`/`servers_max` (403) oder `unreachable` (Netz, 429,
    5xx - das ist kein Urteil ueber den Schluessel, darum Kulanz).
    """
    from core.backend.outbound import OutboundError, request
    from core.backend.registry.activation import core_version

    url, (token, _source) = license_url(), current_key(data_dir)
    if not url or not token:
        return None
    try:
        verify(token)
    except EditionError:
        return None
    now = now or _now()
    record = read_record(data_dir)
    record.setdefault("server_id", str(uuid.uuid4()))
    # Die laufende Version mit Stufe (`1.3.2-beta.3`) - daran erkennt der Produktivserver, was der Testserver hat.
    running = (running_version() or "").removeprefix("v")
    body = {"key": token, "server_id": record["server_id"],
            "role": record.get("role") if record.get("role") in ROLES else "production",
            "version": (running if channels.parse(f"v{running}") else core_version())[:50],
            "channel": preferences()["channel"]}
    state = "unreachable"
    try:
        response = request("POST", f"{url}/v1/check", purpose="edition", json=body, raise_for_status=False,
                           timeout=15.0, retry=False)
    except OutboundError:
        response = None
    if response is not None:
        try:
            answer = response.json()
        except ValueError:
            answer = {}
        answer = answer if isinstance(answer, dict) else {}
        if response.status_code == 200 and answer.get("valid") is True:
            state = "ok"
            record["test_server"] = _test_server(answer.get("test_server"))
        elif response.status_code == 401:
            state = "unknown"
        elif response.status_code == 403:
            state = answer.get("reason") if answer.get("reason") in ONLINE_REASONS else "revoked"
    online = record.get("online") if isinstance(record.get("online"), dict) else {}
    # Die Antwort gilt nur fuer diesen Schluessel - ein neuer faengt von vorn an.
    if online.get("key_hint") != hint(token):
        online = {"key_hint": hint(token), "first_at": _iso(now)}
    online.update(state=state, checked_at=_iso(now))
    if state == "ok":
        online["ok_at"] = _iso(now)
    record["online"] = online
    write_record(data_dir, record)
    return online


def _test_server(value) -> dict | None:
    """Was der Lizenzserver ueber den Testserver dieses Schluessels sagt - nur Version, Kanal, Zeitpunkt, geprueft."""
    if not isinstance(value, dict):
        return None
    version, channel = str(value.get("version") or ""), channels.channel_name(value.get("channel"))
    if len(version) > 40 or not channels.parse(f"v{version}"):
        return None
    return {"version": version, "channel": channel, "last_seen": str(value.get("last_seen") or "")[:40]}


def fetch_business_latest(data_dir: Path, *, now: datetime | None = None) -> dict | None:
    """
    Welche Version Business hat - oeffentlich, ohne Schluessel (`/v1/channel/business/public`), fuer den
    Hinweis bei Community (Einstellungen → Updates). Gemerkt in `edition.json` (`business_latest`). Ohne
    Lizenzserver oder bei einem Fehler bleibt der letzte Stand.
    """
    from core.backend.outbound import OutboundError, request
    from core.backend.platform.channels import parse

    url = license_url()
    if not url:
        return None
    try:
        response = request("GET", f"{url}/v1/channel/business/public", purpose="edition", raise_for_status=False,
                           timeout=15.0)
        answer = response.json() if response.status_code == 200 else {}
    except (OutboundError, ValueError):
        return None
    version = str(answer.get("version") or "") if isinstance(answer, dict) else ""
    if parse(f"v{version}") is None:
        return None
    try:
        released = datetime.fromisoformat(str(answer.get("released") or "").replace("Z", "+00:00"))
    except ValueError:
        return None
    latest = {"version": version, "released": _iso(released), "security": answer.get("security") is True,
              "checked_at": _iso(now or _now())}
    record = read_record(data_dir)
    record["business_latest"] = latest
    write_record(data_dir, record)
    return latest


def business_ahead(data_dir: Path, *, now: datetime | None = None) -> dict | None:
    """
    Fuer Community: hat Business eine neuere Version als diese Installation, und ab wann kommt sie hierher
    (14 Tage nach Business)? `None`, wenn nicht.
    """
    from core.backend.platform.channels import newer
    from core.backend.registry.activation import core_version

    latest = read_record(data_dir).get("business_latest")
    if not isinstance(latest, dict) or not newer(f"v{latest.get('version', '')}", f"v{core_version()}"):
        return None
    try:
        released = datetime.fromisoformat(str(latest.get("released")))
    except ValueError:
        return None
    community_at = released + timedelta(days=COMMUNITY_DELAY_DAYS)
    now = now or _now()
    return {"version": latest["version"], "security": bool(latest.get("security")),
            "business_since_days": max(0, (now - released).days),
            # Angefangene Tage zaehlen voll: „in 1 Tag“, solange es nicht heute ist.
            "community_in_days": max(0, math.ceil((community_at - now).total_seconds() / 86400)),
            "community_at": _iso(community_at)}


def scheduled_check() -> str:
    """Nachts: den Lizenzserver fragen (Zeitplan `core.edition.check`) - den Schluessel, und fuer den Hinweis bei
    Community die neueste Business-Version."""
    online = check_online(settings.DATA_DIR)
    fetch_business_latest(settings.DATA_DIR)
    return "" if online is None else online["state"]


def _online_reason(online: dict, token: str, now: datetime) -> str | None:
    """Warum der Lizenzserver den Schluessel nicht (mehr) gelten laesst - oder `None`."""
    if not online or online.get("key_hint") != hint(token):
        return None
    state = online.get("state")
    if state in ONLINE_REASONS:
        return state
    if state == "unreachable":
        base = online.get("ok_at") or online.get("first_at")
        try:
            since = datetime.fromisoformat(str(base))
        except ValueError:
            return None
        if now - since > timedelta(days=GRACE_DAYS):
            return "grace_over"
    return None


def edition_status(data_dir: Path) -> dict:
    """
    Was die Oberflaeche ueber die Edition wissen darf - nie den Schluessel selbst.

    `edition` ist `community` oder `business`. Gibt es einen Schluessel, der nicht gilt, steht
    `reason` dabei (`invalid`, `expired`, `no_verifier`; vom Lizenzserver `unknown`, `revoked`,
    `servers_max`, nach der Kulanz `grace_over`), und die Edition ist Community.
    """
    record = read_record(data_dir)
    role = record.get("role") if record.get("role") in ROLES else "production"
    token, source = current_key(data_dir)
    status = {
        "edition": "community",
        "plan": None,
        "customer": None,
        "expires": None,
        "support": None,
        "role": role,
        "source": source,
        "key_hint": hint(token),
        "reason": None,
        "server_id": record.get("server_id"),
        "online": None,
        "business_ahead": None,
    }
    if not token:
        status["business_ahead"] = business_ahead(data_dir)
        return status
    try:
        payload = verify(token)
    except EditionError as error:
        status["reason"] = error.reason
        status["business_ahead"] = business_ahead(data_dir)
        return status
    online = record.get("online") if isinstance(record.get("online"), dict) else {}
    if license_url() and online.get("key_hint") == hint(token):
        status["online"] = {"state": online.get("state"), "checked_at": online.get("checked_at")}
    reason = _online_reason(online, token, _now())
    if reason:
        status["reason"] = reason
        status["business_ahead"] = business_ahead(data_dir)
        return status
    support = payload.get("support") if isinstance(payload.get("support"), dict) else None
    status.update(
        edition="business",
        plan=payload["plan"],
        customer=str(payload.get("customer") or "") or None,
        expires=str(payload.get("expires") or "") or None,
        # Kontakt und Antwortzeit fuer die Support-Karte - nur bei der Lizenz Support.
        support=support if payload["plan"] == "support" else None,
    )
    return status


router = Router(auth=django_auth)


def _require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Die Edition ändert ein Administrator."))


@router.get("")
def status(request):
    """Edition, Lizenz, Rolle - fuer Kopfzeile und Einstellungen. Nie der Schluessel."""
    return edition_status(settings.DATA_DIR)


@router.put("")
def save(request, body: dict = Body(...)):
    """
    Schluessel eintragen und/oder die Rolle (`production`, `test`) setzen.

    Ein Schluessel wird vor dem Speichern geprueft; ein ungueltiger wird nicht gespeichert, und
    die Antwort nennt nur den Grund, nie den Schluessel.
    """
    _require_admin(request)
    require_recent_login(request)
    record = read_record(settings.DATA_DIR)

    key = body.get("key")
    if key is not None:
        key = str(key).strip()
        if not key or len(key) > MAX_KEY_LENGTH:
            raise HttpError(400, tr("Der Schlüssel ist nicht gültig."))
        try:
            verify(key)
        except EditionError as error:
            messages = {
                "expired": tr("Der Schlüssel ist abgelaufen."),
                "no_verifier": tr("Dieser Server kann Schlüssel noch nicht prüfen."),
            }
            raise HttpError(400, messages.get(error.reason, tr("Der Schlüssel ist nicht gültig."))) from None
        record["key"] = key

    role = body.get("role")
    if role is not None:
        if role not in ROLES:
            raise HttpError(400, tr("Unbekannte Rolle."))
        if not (record.get("key") or current_key(settings.DATA_DIR)[0]):
            raise HttpError(400, tr("Die Rolle gibt es nur mit einem Schlüssel."))
        record["role"] = role

    if key is None and role is None:
        raise HttpError(400, tr("Nichts zu speichern."))

    # Eine zufaellige Kennung dieses Servers, einmal erzeugt - der Lizenzserver zaehlt damit.
    record.setdefault("server_id", str(uuid.uuid4()))
    record["saved_by"] = request.user.get_username()
    record["saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_record(settings.DATA_DIR, record)
    # Gleich beim Lizenzserver nachfragen - ist er nicht erreichbar, gilt die Kulanz.
    check_online(settings.DATA_DIR)
    status = edition_status(settings.DATA_DIR)
    if status["edition"] != "business":
        leave_test_channel(status["edition"])
    return status


@router.post("/check")
def check_now(request):
    """„Jetzt pruefen“ - den Lizenzserver fragen, ohne etwas zu aendern."""
    _require_admin(request)
    check_online(settings.DATA_DIR)
    fetch_business_latest(settings.DATA_DIR)
    return edition_status(settings.DATA_DIR)


@router.post("/release")
def release(request):
    """
    Diesen Server beim Lizenzserver abmelden (Umzug) und den Schluessel hier entfernen - danach Community, und
    die Rolle ist frei fuer den neuen Server. Ist der Lizenzserver nicht erreichbar, aendert sich nichts.
    """
    from core.backend.outbound import OutboundError, request as outbound

    _require_admin(request)
    require_recent_login(request)
    url, (token, _source) = license_url(), current_key(settings.DATA_DIR)
    if not url:
        raise HttpError(400, tr("Es ist kein Lizenzserver eingerichtet."))
    if not token:
        raise HttpError(400, tr("Es ist kein Schlüssel eingetragen."))
    record = read_record(settings.DATA_DIR)
    server_id = str(record.get("server_id") or "")
    if server_id:
        try:
            answer = outbound("POST", f"{url}/v1/release", purpose="edition", raise_for_status=False, timeout=15.0,
                              retry=False, json={"key": token, "server_id": server_id})
        except OutboundError:
            raise HttpError(502, tr("Der Lizenzserver ist nicht erreichbar - nichts geändert.")) from None
        # 401: der Lizenzserver kennt den Schluessel nicht - dann gibt es dort auch nichts abzumelden.
        if answer.status_code not in (200, 401):
            raise HttpError(502, tr("Der Lizenzserver hat nicht abgemeldet - nichts geändert."))
    if _source == "env":
        record["released_env"] = hint(token)
    record.pop("key", None)
    record.pop("online", None)
    record["role"] = "production"
    record["saved_by"] = request.user.get_username()
    record["saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_record(settings.DATA_DIR, record)
    leave_test_channel("community")
    return edition_status(settings.DATA_DIR)


@router.delete("")
def remove(request):
    """Schluessel entfernen: der Server ist danach Community. Die Kennung des Servers bleibt."""
    _require_admin(request)
    require_recent_login(request)
    record = read_record(settings.DATA_DIR)
    record.pop("key", None)
    record.pop("online", None)
    record["role"] = "production"
    record["saved_by"] = request.user.get_username()
    record["saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_record(settings.DATA_DIR, record)
    leave_test_channel("community")
    return edition_status(settings.DATA_DIR)
