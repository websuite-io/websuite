"""
`/api/bugreports` - „Fehler melden“ (Core 1.1).

- Melden darf jedes angemeldete Konto (`POST`, auch mit Bildschirmfoto).
- Lesen und erledigen nur Admins - jedes Konto sieht nur seine eigenen (`mine`).
- Wohin zusätzlich: eine E-Mail-Adresse, eingestellt von einem Admin
  (`DATA_DIR/bugreports.json`); verschickt nur, wenn ein SMTP-Server eingestellt ist
  (`MODULSTACK_SMTP_*`). Ohne Adresse bleibt die Meldung hier - das reicht, damit nichts
  verloren geht.

Sicherheitslücken gehören nicht hierher; der Dialog verweist auf den Meldeweg.
"""

import json
import logging
import os
from pathlib import Path

from django.conf import settings
from django.core.mail import EmailMessage
from ninja import Body, File, Form, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from core.backend.platform.uploads import upload_limit

from .brand_api import detect
from .models import BugReport
from core.backend.i18n import tr

logger = logging.getLogger(__name__)

router = Router()

MAX_SCREENSHOT = 5 * 1024 * 1024
#: Was die App anhängen darf - alles andere fällt heraus, egal was der Browser schickt.
CONTEXT_KEYS = ("page", "versions", "browser", "language", "screen", "errors", "time")


def settings_path() -> Path:
    return Path(settings.DATA_DIR) / "bugreports.json"


def read_settings() -> dict:
    try:
        data = json.loads(settings_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    return {"email": str(data.get("email") or "")}


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Fehlermeldungen sehen nur Administratoren."))


def info(report: BugReport) -> dict:
    return {
        "id": str(report.id),
        "user": report.user.username if report.user else "",
        "created_at": report.created_at.isoformat(),
        "what": report.what,
        "expected": report.expected,
        "page": report.page,
        "context": report.context,
        "screenshot": f"/api/bugreports/{report.id}/screenshot" if report.screenshot else None,
        "state": report.state,
        "delivered": report.delivered,
    }


def mail_ready() -> bool:
    return bool(getattr(settings, "MAIL_CONFIGURED", False))


def deliver(report: BugReport) -> str:
    """Per E-Mail, wenn eine Adresse eingestellt ist und ein SMTP-Server da ist."""
    address = read_settings()["email"]
    if not address:
        return ""
    if not mail_ready():
        return "mail: kein SMTP-Server eingestellt"
    body = "\n".join([
        f"Von: {report.user.username if report.user else '?'}",
        f"Seite: {report.page}",
        "",
        "Was ist passiert?",
        report.what,
        "",
        "Was wurde erwartet?",
        report.expected or "-",
        "",
        "Angaben der App:",
        json.dumps(report.context, ensure_ascii=False, indent=2),
    ])
    message = EmailMessage(f"Fehlermeldung: {report.what[:60]}", body, to=[address])
    if report.screenshot:
        report.screenshot.open("rb")
        message.attach(os.path.basename(report.screenshot.name), report.screenshot.read())
        report.screenshot.close()
    try:
        message.send()
    except Exception as error:  # eine kaputte Mail darf die Meldung nicht verlieren
        logger.warning("Fehlermeldung nicht verschickt: %s", error)
        return f"mail: {error}"[:200]
    return "mail: ok"


@router.post("")
@upload_limit(MAX_SCREENSHOT)
def create(request, what: str = Form(...), expected: str = Form(""), context: str = Form("{}"),
           screenshot: UploadedFile | None = File(None)):
    what = what.strip()
    if not what:
        raise HttpError(400, tr("Bitte beschreiben, was passiert ist."))
    try:
        raw = json.loads(context or "{}")
    except ValueError as error:
        raise HttpError(400, tr("Die Angaben der App sind kaputt.")) from error
    clean = {key: raw[key] for key in CONTEXT_KEYS if isinstance(raw, dict) and key in raw}
    if len(json.dumps(clean)) > 32 * 1024:
        raise HttpError(400, tr("Die Angaben der App sind zu gross."))
    report = BugReport(user=request.user, what=what[:5000], expected=expected.strip()[:5000],
                       page=str(clean.get("page") or "")[:500], context=clean)
    if screenshot is not None:
        data = screenshot.read(MAX_SCREENSHOT + 1)
        if len(data) > MAX_SCREENSHOT:
            raise HttpError(400, tr("Das Bildschirmfoto ist größer als 5 MB."))
        kind = detect(data[:16])
        if kind is None:
            raise HttpError(400, tr("Das Bildschirmfoto muss PNG, JPEG oder WebP sein."))
        from django.core.files.base import ContentFile

        report.screenshot.save(f"{report.id}.{kind[0]}", ContentFile(data), save=False)
    report.save()
    report.delivered = deliver(report)
    BugReport.objects.filter(pk=report.pk).update(delivered=report.delivered)
    return {"id": str(report.id), "delivered": report.delivered}


@router.get("")
def list_reports(request, state: str = ""):
    require_admin(request)
    query = BugReport.objects.select_related("user")
    if state:
        query = query.filter(state=state)
    return {"reports": [info(r) for r in query[:500]], "settings": read_settings(), "mail_ready": mail_ready()}


@router.get("/mine")
def mine(request):
    return {"reports": [info(r) for r in BugReport.objects.filter(user=request.user)[:100]]}


@router.put("/settings")
def put_settings(request, body: dict = Body(...)):
    require_admin(request)
    email = str(body.get("email") or "").strip()
    if email and "@" not in email:
        raise HttpError(400, tr("Das ist keine E-Mail-Adresse."))
    path = settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps({"email": email}) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return {"settings": read_settings(), "mail_ready": mail_ready()}


@router.put("/{report_id}")
def update(request, report_id: str, body: dict = Body(...)):
    require_admin(request)
    report = BugReport.objects.filter(pk=report_id).first()
    if report is None:
        raise HttpError(404, tr("Diese Meldung gibt es nicht."))
    if body.get("state") in dict(BugReport.STATES):
        report.state = body["state"]
        report.save(update_fields=["state"])
    return info(report)


@router.get("/{report_id}/screenshot")
def screenshot_file(request, report_id: str):
    """Nur für Admins und für den, der gemeldet hat."""
    from django.http import FileResponse, Http404

    report = BugReport.objects.filter(pk=report_id).first()
    if report is None or not report.screenshot or not (request.user.is_staff or report.user_id == request.user.pk):
        raise Http404
    response = FileResponse(report.screenshot.open("rb"))
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    return response
