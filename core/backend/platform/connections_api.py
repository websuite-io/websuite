"""
`/api/connections` - Einstellungen → Verbindungen.

Lesen darf jedes angemeldete Konto (eine App zeigt, welche Verbindung sie nutzt),
anlegen, aendern, pruefen und loeschen nur ein Administrator. Das Geheimnis kommt
nie zurueck - nur `has_secret`; ein leeres Geheimnis beim Aendern behaelt das alte.
"""

import logging

from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError

from core.backend.registry import CONNECTION_KINDS

from .connections import available_kinds, check_url
from .models import Connection
from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

logger = logging.getLogger(__name__)

router = Router()


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Verbindungen verwalten darf nur ein Administrator."))


def kind_info(kind) -> dict:
    return {"kind": kind.kind, "label": kind.label, "module": kind.module, "fields": list(kind.fields)}


def connection_info(connection: Connection) -> dict:
    kind = CONNECTION_KINDS.get(connection.kind)
    in_use = []
    if kind:
        try:
            in_use = kind.users(connection)
        except Exception:  # eine Art, die das nicht weiss, haelt die Liste nicht auf
            logger.exception("in_use von %s", connection.kind)
    return {
        "id": str(connection.id),
        "kind": connection.kind,
        "label": connection.label,
        "url": connection.url,
        "options": connection.options,
        "has_secret": bool(connection.secret),
        "available": any(k.kind == connection.kind for k in available_kinds()),
        "in_use": in_use,
        "last_test_ok": connection.last_test_ok,
        "last_test_at": connection.last_test_at.isoformat() if connection.last_test_at else None,
        "last_test_detail": connection.last_test_detail,
        "updated_at": connection.updated_at.isoformat(),
    }


def overview() -> dict:
    return {
        "kinds": [kind_info(k) for k in available_kinds()],
        "connections": [connection_info(c) for c in Connection.objects.all()],
    }


def find(connection_id: str) -> Connection:
    try:
        connection = Connection.objects.filter(pk=connection_id).first()
    except Exception:
        connection = None
    if connection is None:
        raise HttpError(404, tr("Diese Verbindung gibt es nicht."))
    return connection


def apply(connection: Connection, body: dict) -> None:
    """Felder aus dem Formular uebernehmen - nur, was die Art kennt."""
    kind = CONNECTION_KINDS.get(connection.kind)
    if kind is None or not any(k.kind == kind.kind for k in available_kinds()):
        raise HttpError(400, tr("Die Verbindungsart {kind} gibt es hier nicht (Modul aus?).", kind=repr(connection.kind)))
    label = str(body.get("label") or "").strip()
    if not label:
        raise HttpError(400, tr("Der Name fehlt."))
    connection.label = label[:100]
    names = {field["name"] for field in kind.fields}
    # Wohin das Geheimnis geht - vor dem Aendern gemerkt (Core 1.3.8, Review 30.10.2026).
    before = _target(connection, names) if connection.pk and connection.secret else None
    if "url" in names:
        try:
            connection.url = check_url(str(body.get("url") or ""))
        except ValueError as error:
            raise HttpError(400, str(error)) from error
    secret = str(body.get("secret") or "").strip()
    if secret:
        connection.secret = secret
    options = body.get("options") or {}
    if not isinstance(options, dict):
        raise HttpError(400, tr("'options' muss ein Objekt sein."))
    # Was der Server selbst merkt (`_…`, etwa woher ein Vorschlag kam), bleibt beim Bearbeiten stehen.
    kept = {k: v for k, v in (connection.options or {}).items() if str(k).startswith("_")}
    connection.options = {**kept, **{k: option_value(kind, k, v) for k, v in options.items()
                                     if k in names and k not in ("url", "secret")}}
    # Ein neues Ziel nur mit neu eingegebenem Geheimnis - sonst leitete, wer die Adresse aendern darf, das
    # gespeicherte Passwort an einen eigenen Server (Review 30.10.2026).
    if before is not None and not secret and _target(connection, names) != before:
        raise HttpError(400, tr("Ein neues Ziel braucht das Geheimnis noch einmal - bitte neu eingeben."))
    if kind.clean:
        try:
            kind.clean(connection)
        except ValueError as error:
            raise HttpError(400, str(error)) from error


def _target(connection: Connection, names: set) -> tuple:
    """Was bestimmt, wohin eine Verbindung spricht: Adresse, Host, Port, Verschluesselung, private Adressen."""
    options = connection.options or {}
    keys = sorted(n for n in names if n in ("allow_private",) or n.endswith(("host", "port", "security")))
    return (connection.url if "url" in names else None, tuple((k, options.get(k)) for k in keys))


def option_value(kind, name: str, value):
    """Ein Schalter ist wahr oder falsch, eine Auswahl einer ihrer Werte - alles andere, wie es kommt."""
    field = next(f for f in kind.fields if f["name"] == name)
    if field.get("type") == "toggle":
        return value is True
    if field.get("type") == "select":
        allowed = [c.get("value") for c in field.get("choices", ())]
        if value not in allowed:
            raise HttpError(400, tr("Diese Auswahl gibt es nicht."))
        return value
    return value


@router.get("")
def list_connections(request):
    """Administratoren alles; alle anderen nur Name und Art - fuer Auswahlfelder, ohne Adresse,
    Optionen (etwa Benutzernamen) und Testergebnisse (Rechte, 20.10.2026)."""
    data = overview()
    if not request.user.is_staff:
        data["connections"] = [{key: c[key] for key in ("id", "kind", "label", "available")} for c in data["connections"]]
    return data


@router.post("")
def create_connection(request, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    connection = Connection(kind=str(body.get("kind") or ""), created_by=request.user)
    apply(connection, body)
    connection.save()
    return {**overview(), "id": str(connection.id)}


@router.put("/{connection_id}")
def update_connection(request, connection_id: str, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    connection = find(connection_id)
    apply(connection, body)
    connection.save()
    return overview()


@router.delete("/{connection_id}")
def delete_connection(request, connection_id: str):
    require_admin(request)
    find(connection_id).delete()
    return overview()


@router.post("/{connection_id}/test")
def test_connection(request, connection_id: str):
    """Gegen den Dienst pruefen. Ein Fehlschlag ist eine Antwort, kein Fehlerstatus."""
    require_admin(request)
    connection = find(connection_id)
    # Bei einer Art mehrerer Module prueft das erste, das an ist.
    kind = next((k for k in available_kinds() if k.kind == connection.kind), None)
    if kind is None:
        raise HttpError(400, tr("Die Verbindungsart {kind} gibt es hier nicht (Modul aus?).", kind=repr(connection.kind)))
    try:
        result = kind.test(connection) or {}
    except Exception as error:  # die Pruefung eines Moduls darf die Seite nicht sprengen
        logger.exception("Pruefung von %s", connection.kind)
        result = {"ok": False, "detail": str(error)}
    ok = bool(result.get("ok"))
    detail = str(result.get("detail") or "")[:300]
    Connection.objects.filter(pk=connection.pk).update(
        last_test_ok=ok, last_test_at=timezone.now(), last_test_detail=detail
    )
    return {"ok": ok, "detail": detail, "extra": result.get("extra") or {}}
