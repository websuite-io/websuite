"""
Eigene Daten mitnehmen (Kunden-Portal 1.0, DSGVO Art. 15 und 20) - ein ZIP für den angemeldeten Zugang.

Darin steht, was **dieser Zugang** im Portal sieht oder selbst gegeben hat - nichts darüber hinaus:

- `profil.json` - Name, E-Mail, Benutzername, Organisation, Unternehmen, Rechte, angelegt, zuletzt
  angemeldet, ob ein zweiter Faktor eingerichtet ist (nie Geheimnisse, Hashes oder Codes);
- `anliegen/<Nummer>.json` - jedes Anliegen, das der Zugang sieht, mit dem Verlauf, den Kunden sehen
  (`modules/tickets/public/customer_ticket`: keine internen Notizen, keine Zuteilung, keine Priorität);
- `dateien/<Nummer>/<Name>` - Dateien, die der Zugang selbst an Anliegen gehängt hat;
- was Erweiterungen beitragen (`register_export_part`, etwa die Rechnungen, die er sieht, oder seine
  hochgeladenen Dokumente).

Nur frisch angemeldet (`require_recent_login` - ein offener Browser gibt nicht alles heraus), nicht in
der Kundenansicht des Teams, höchstens `LIMIT` Mal je Stunde und Zugang; jeder Export steht im
Ereignisspeicher (`log_export`, nur Zahlen). Kein Recht `core.export` nötig: es sind die eigenen Daten,
und das Recht auf Auskunft hat jeder Kunde (Eintrag in `DOWNLOADS` des Sicherheitsvertrags).
"""

from __future__ import annotations

import inspect
import json
import re
import shutil
import tempfile
import zipfile
from datetime import timedelta

from django.http import FileResponse
from django.utils import timezone
from ninja.errors import HttpError

from core.backend.i18n import tr

#: Exporte je Zugang in einer Stunde.
LIMIT = 3
#: Höchstens so viele Bytes Dateien im ZIP - darüber fehlen die übrigen Dateien (steht in `fehlt.txt`).
MAX_FILE_BYTES = 200 * 1024 * 1024
#: Bis zu dieser Größe bleibt das ZIP im Speicher, darüber geht es in eine Datei auf der Platte.
SPOOL_BYTES = 8 * 1024 * 1024


class ExportBudget:
    """
    Die Grenze für Dateien im ZIP - gemeinsam für alle Teile. Ein Teil fragt vor jeder Datei
    (`take(size)`); passt sie nicht mehr, nennt er sie mit `skip(path)` (steht dann in `fehlt.txt`).
    """

    def __init__(self, limit: int = MAX_FILE_BYTES):
        self.left = limit
        self.missing: list[str] = []

    def take(self, size: int) -> bool:
        size = max(int(size or 0), 0)
        if size > self.left:
            return False
        self.left -= size
        return True

    def skip(self, path: str) -> None:
        self.missing.append(path)


def _call_part(part, scope, budget: ExportBudget) -> dict:
    """`part(scope, budget)` - ältere Teile ohne Grenze nehmen nur `scope`."""
    try:
        takes_budget = len(inspect.signature(part).parameters) >= 2
    except (TypeError, ValueError):
        takes_budget = False
    return (part(scope, budget) if takes_budget else part(scope)) or {}


def _write(archive: zipfile.ZipFile, path: str, content) -> None:
    """Bytes direkt, eine Funktion (öffnet eine Datei) in Stücken - nie die ganze Datei im Speicher."""
    if callable(content):
        with content() as source, archive.open(path, "w", force_zip64=True) as target:
            shutil.copyfileobj(source, target, 1024 * 1024)
    else:
        archive.writestr(path, content)


def safe_name(name: str, fallback: str = "datei") -> str:
    """Ein Name für das ZIP - ohne Pfad, ohne Steuerzeichen, nie `..`."""
    text = re.sub(r"[\x00-\x1f\x7f/\\:*?\"<>|]", "_", str(name or "")).strip(" .")[:150]
    return text or fallback


def _json(data) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=2, default=str).encode()


def build(request, scope):
    """Das ZIP (eine offene Datei, am Anfang) und die Zahlen fürs Protokoll."""
    from core.backend.accounts.two_factor import enabled as two_factor_enabled
    from modules.crm.public import organization_summary
    from modules.tickets.public import customer_ticket, customer_tickets, customer_uploads

    from .access import export_parts

    user = request.user
    account = scope.account
    organization = organization_summary(scope.organization_id) or {}
    buffer = tempfile.SpooledTemporaryFile(max_size=SPOOL_BYTES)
    counts = {"tickets": 0, "files": 0}
    budget = ExportBudget(MAX_FILE_BYTES)
    missing = budget.missing
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("profil.json", _json({
            "exported_at": timezone.now().isoformat(),
            "username": user.get_username(), "email": user.email,
            "first_name": user.first_name, "last_name": user.last_name,
            "organization": organization.get("name", ""),
            "company": getattr(account.company, "name", "") if account else "",
            "created_at": account.created_at.isoformat() if account else None,
            "last_login": user.last_login.isoformat() if user.last_login else None,
            "two_factor": two_factor_enabled(user),
            "rights": scope.rights.out(),
        }))
        visible = scope.visible_tickets(customer_tickets(scope.organization_id, scope.company_id))
        allowed = {t["id"] for t in visible}
        for ticket in visible:
            full = customer_ticket(scope.organization_id, ticket["id"], scope.company_id)
            name = safe_name(full.get("number") or full["id"])
            archive.writestr(f"anliegen/{name}.json", _json(full))
            counts["tickets"] += 1
        for upload in customer_uploads(scope.organization_id, user, scope.company_id):
            if upload["ticket_id"] not in allowed:
                continue
            folder = safe_name(upload["ticket_number"] or upload["ticket_id"])
            path = f"dateien/{folder}/{upload['id'][:8]}-{safe_name(upload['name'])}"
            if not budget.take(upload["size"]):
                missing.append(path)
                continue
            try:
                archive.writestr(path, upload["read"]())
            except OSError:
                missing.append(path)
                continue
            counts["files"] += 1
        for folder, part in export_parts():
            try:
                files = _call_part(part, scope, budget)
            except Exception:  # noqa: BLE001 - ein Teil, der scheitert, nimmt den Rest nicht mit
                missing.append(f"{safe_name(folder)}/")
                continue
            for path, content in files.items():
                parts = [safe_name(p) for p in str(path).split("/") if p and p not in (".", "..")]
                target = "/".join([safe_name(folder), *parts])
                try:
                    _write(archive, target, content)
                except OSError:
                    missing.append(target)
        if missing:
            archive.writestr("fehlt.txt", "\n".join([tr("Nicht im ZIP (zu groß oder nicht lesbar):"), *missing]) + "\n")
    buffer.seek(0)
    return buffer, counts


def export_response(request, scope) -> FileResponse:
    from core.backend.accounts import throttle
    from core.backend.accounts.reauth import require_recent_login
    from core.backend.platform.exports import log_export

    if scope.preview or scope.account is None:
        raise HttpError(403, tr("In der Kundenansicht gibt es keine eigenen Daten."))
    require_recent_login(request)
    if throttle.too_often(f"kundenportal-export:{request.user.pk}", LIMIT, timedelta(hours=1)):
        raise HttpError(429, tr("Höchstens {limit} Exporte je Stunde. Bitte später noch einmal.", limit=LIMIT))
    content, counts = build(request, scope)
    log_export(request.user, "kundenportal.zip", tables={"anliegen": counts["tickets"], "dateien": counts["files"]})
    stamp = timezone.now().strftime("%Y-%m-%d")
    # In Stücken aus dem Zwischenspeicher (Speicher bis SPOOL_BYTES, sonst Platte) - FileResponse schließt ihn.
    response = FileResponse(content, content_type="application/zip", as_attachment=True,
                            filename=f"meine-daten-{stamp}.zip")
    response["X-Content-Type-Options"] = "nosniff"
    response["Content-Security-Policy"] = "sandbox"
    response["Cache-Control"] = "no-store"
    return response
