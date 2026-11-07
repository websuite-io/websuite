"""
Das eigene Konto im Portal (Kunden-Portal 0.6) - `/api/portal/profile`, nur mit Sitzung, nur der
Zugang selbst (nie die Kundenansicht des Teams: die ist kein Zugang).

- `GET ""`: Adresse, offene Adressänderung, Benachrichtigungen.
- `PUT /notifications`: welche Mails der Zugang bekommt (`notify.py`) - auch „nur lesen“ darf das.
- `GET /activity`, `POST /activity/others`, `DELETE /activity/{login_id}`: letzte Anmeldungen, andere
  Sitzungen beenden - beenden frisch angemeldet (`activity.py`).
- `POST /email`, `POST /email/confirm`, `DELETE /email`: Adresse ändern (`email_change.py`) - die
  Anfrage frisch angemeldet, das Einlösen als derselbe Zugang.
"""

from datetime import timedelta

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr
from core.backend.platform.event_log import record
from core.backend.platform.portal import portal_account

from . import activity, email_change, notify
from .access import MODULE, access_of
from .models import PortalLogin

router = Router(auth=django_auth)

#: Abrufe und Beenden der Anmeldungen je Zugang in `ACTIVITY_WINDOW` - jeder liest alle Sitzungen des
#: Servers (`activity.sessions_of`); ohne Bremse ließe sich der Server damit beschäftigen (Review 29.10.2026).
ACTIVITY_LIMIT, ACTIVITY_WINDOW = 30, timedelta(minutes=10)


def _activity_brake(request) -> None:
    from core.backend.accounts import throttle

    if throttle.too_often(f"kundenportal-activity:{request.user.pk}", ACTIVITY_LIMIT, ACTIVITY_WINDOW):
        raise HttpError(429, tr("Zu viele Anfragen. Bitte in einigen Minuten noch einmal."))


def own_account(request):
    """Der eigene Zugang dieses Moduls - die Kundenansicht des Teams hat keinen (403)."""
    account = portal_account(request.user)
    if account is None or account.module != MODULE:
        raise HttpError(403, tr("Nur für Zugänge zu diesem Portal."))
    return account


def _notifications(account) -> dict:
    access = access_of(account)
    return {"replies": access.notify_replies, "status": access.notify_status, "rating": access.notify_rating,
            # Die Frage nach der Zufriedenheit gibt es nur mit der Erweiterung - sonst kein Schalter.
            "rating_available": bool(notify.done_parts()),
            # Mails, die Erweiterungen anmelden (`register_mail_kind`) - je ein Schalter mit dem Namen der Erweiterung.
            "more": [{"kind": kind, "on": notify.wants(account, kind)} for kind in notify.mail_kinds()]}


@router.get("")
def profile(request):
    account = own_account(request)
    change = email_change.pending(account)
    return {"email": request.user.email, "pending_email": change.new_email if change else "",
            "notifications": _notifications(account), "mail_ready": email_change.mail_ready()}


@router.put("/notifications")
def save_notifications(request, body: dict = Body(...)):
    account = own_account(request)
    access = access_of(account)
    fields = []
    for kind in notify.KINDS:
        if kind in body:
            if not isinstance(body[kind], bool):
                raise HttpError(400, tr("„{name}“ muss wahr oder falsch sein.", name=kind))
            setattr(access, f"notify_{kind}", body[kind])
            fields.append(f"notify_{kind}")
    more = body.get("more")
    if more is not None:
        known = notify.mail_kinds()
        if not isinstance(more, dict) or not all(k in known and isinstance(v, bool) for k, v in more.items()):
            raise HttpError(400, tr("Diese Benachrichtigung gibt es nicht."))
        if more:
            access.notify_more = {**(access.notify_more or {}), **more}
            fields.append("notify_more")
    if fields:
        access.save(update_fields=[*fields, "updated_at"])
    return _notifications(account)


@router.get("/activity")
def list_activity(request):
    account = own_account(request)
    _activity_brake(request)
    return {"logins": activity.logins_out(request, account)}


@router.post("/activity/others")
def end_others(request):
    """Überall sonst abmelden - alle eigenen Sitzungen außer dieser. Frisch angemeldet."""
    account = own_account(request)
    require_recent_login(request)
    _activity_brake(request)
    count = activity.end_sessions(request.user, keep=request.session.session_key)
    record("kundenportal.sessions.ended", source=MODULE, subject_type="auth.user", subject_id=request.user.pk,
           actor=request.user, properties={"count": count}, company=str(account.company_id))
    return {"ended": count, "logins": activity.logins_out(request, account)}


@router.delete("/activity/{login_id}")
def end_one(request, login_id: int):
    """Eine eigene Sitzung beenden (nicht diese) - eine fremde gibt es nicht (404). Frisch angemeldet."""
    account = own_account(request)
    row = PortalLogin.objects.filter(pk=login_id, account=account).first()
    if row is None or not row.session_hash:
        raise HttpError(404, tr("Diese Anmeldung gibt es nicht."))
    if row.session_hash == activity.session_hash(request.session.session_key):
        raise HttpError(400, tr("Das ist dieses Gerät - zum Abmelden hier „Abmelden“ wählen."))
    require_recent_login(request)
    _activity_brake(request)
    count = activity.end_sessions(request.user, only_hash=row.session_hash)
    record("kundenportal.sessions.ended", source=MODULE, subject_type="auth.user", subject_id=request.user.pk,
           actor=request.user, properties={"count": count}, company=str(account.company_id))
    return {"ended": count, "logins": activity.logins_out(request, account)}


@router.post("/email")
def change_email(request, body: dict = Body(...)):
    """Eine neue Adresse anfordern - frisch angemeldet, gebremst; die Mail geht an die neue Adresse."""
    account = own_account(request)
    require_recent_login(request)
    change = email_change.request_change(account, body.get("email"))
    return {"pending_email": change.new_email}


@router.post("/email/confirm")
def confirm_email(request, body: dict = Body(...)):
    """Den Link aus der Mail einlösen - nur als derselbe Zugang."""
    account = own_account(request)
    return {"email": email_change.confirm(request, account, body.get("secret")), "pending_email": ""}


@router.delete("/email")
def cancel_email(request):
    email_change.cancel(own_account(request))
    return {"pending_email": ""}
