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

Dieser Baustein kennt nur die Seite des Kunden-Servers; der Lizenzserver des Herstellers (Sperren,
Update-Zugang, Support-Tickets) kommt spaeter dazu.
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import uuid
from datetime import date, datetime, timezone
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from django.conf import settings
from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

EDITION_FILE = "edition.json"

#: Kennung und Fassung des Token-Formats. Ein anderes Praefix ist kein Schluessel dieser Fassung.
TOKEN_PREFIX = "wsb1"

#: Die zwei Business-Lizenzen: nur Updates, oder Updates mit Support-Tickets.
PLANS = ("updates", "support")

#: Produktions- oder Testserver (ein Schluessel gilt fuer beide, Test laeuft auf dem Stand von dev).
ROLES = ("production", "test")

#: Laenger ist kein Schluessel - schuetzt vor riesigen Eingaben.
MAX_KEY_LENGTH = 4096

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
    return (from_env, "env") if from_env else ("", None)


def hint(token: str) -> str:
    """Nur die letzten vier Zeichen - mehr zeigt keine Oberflaeche."""
    return token[-4:] if token else ""


def edition_status(data_dir: Path) -> dict:
    """
    Was die Oberflaeche ueber die Edition wissen darf - nie den Schluessel selbst.

    `edition` ist `community` oder `business`. Gibt es einen Schluessel, der nicht gilt, steht
    `reason` dabei (`invalid`, `expired`, `no_verifier`), und die Edition ist Community.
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
    }
    if not token:
        return status
    try:
        payload = verify(token)
    except EditionError as error:
        status["reason"] = error.reason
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
    return edition_status(settings.DATA_DIR)


@router.delete("")
def remove(request):
    """Schluessel entfernen: der Server ist danach Community. Die Kennung des Servers bleibt."""
    _require_admin(request)
    require_recent_login(request)
    record = read_record(settings.DATA_DIR)
    record.pop("key", None)
    record["role"] = "production"
    record["saved_by"] = request.user.get_username()
    record["saved_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_record(settings.DATA_DIR, record)
    return edition_status(settings.DATA_DIR)
