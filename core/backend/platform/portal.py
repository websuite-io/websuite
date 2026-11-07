"""
Portal-Konten - Konten, die nur ins Portal eines Moduls dürfen (Core 1.3).

Ein Kunde meldet sich an derselben Stelle an wie das Team, erreicht aber nur, was ein
Modul ausdrücklich fürs Portal freigibt (`register_router(..., portal=True)`). Die Tür
steht in `portal_gate.py`; hier steht, was Module dafür brauchen:

- `portal_account(user)` / `is_portal(user)` - ist das ein Portal-Konto, und wessen?
- `require_subject(request, module)` - für die Endpunkte eines Portals: die Bindung des
  angemeldeten Kontos (beim Kunden-Portal die Organisation), sonst 403.
- `create_portal_user(...)` - ein Konto anlegen; nie Admin, nie in einer Gruppe. Ohne Passwort
  (`password=None`) meldet es sich über seinen Anmeldelink an. Es gehört einem Unternehmen
  (`company`, Core 1.3.5 Stufe 4) - Adresse, Aussehen und Absender des Portals kommen von dort
  (`portal_brand.py`).
- `issue_login_link(user)` / `user_for_link(secret)` - der Anmeldelink (Core 1.3.2, gewünscht am
  25.10.2026): ein langes Zufallsgeheimnis, das der Kunde nur anklickt. Gespeichert als Hash in
  `ApiKey` (Art `link`) - widerrufbar, „zuletzt benutzt“, nie als Bearer gültig. Ein neuer Link
  widerruft den alten. Das Geheimnis steht hinter `#` in der Adresse und erreicht so kein Protokoll.
- `start_preview(request, module, subject)` / `end_preview(request, module)` - die Vorschau
  (gewünscht am 25.10.2026, Kunden-Portal 0.5): ein Konto des Teams sieht das Portal so, wie der
  Kunde mit dieser Bindung es sieht, **nur lesen**. Sie steht nur in der Sitzung, nie an einem
  Schlüssel, und endet nach `PREVIEW_HOURS`. `require_subject` liefert dann die Bindung - aber nur
  für GET/HEAD/OPTIONS und nur, wenn der Endpunkt sagt, was das Team dafür braucht
  (`preview_modules`, `preview_rights`); sonst sähe man in der Vorschau, was man im Team nicht darf.
"""

from collections.abc import Iterable
from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from ninja.errors import HttpError

from django.utils import timezone

from .models import ApiKey, PortalAccount
from core.backend.i18n import tr


def portal_account(user) -> PortalAccount | None:
    if user is None or not getattr(user, "is_authenticated", False):
        return None
    try:
        return user.portal_account
    except PortalAccount.DoesNotExist:
        return None


def is_portal(user) -> bool:
    return portal_account(user) is not None


def serves_portal(module_id: str, portal_module: str) -> bool:
    """
    Gehoert ein Modul oder eine Erweiterung (`module_id`) zum Portal des Moduls `portal_module`?
    Das Modul selbst und seine Erweiterungen (`kundenportal.projekte`) - und Erweiterungen **anderer**
    Module, die das Portal-Modul in `depends_on` nennen und die Berechtigung `portal` haben (etwa
    `tickets.zufriedenheit`: die Bewertung im Portal, Core 1.3.8). Fuer die Tuer (`portal_gate`) und die
    Liste, die die Huelle eines Portal-Kontos bekommt (`/api/modules/enabled`).
    """
    if not portal_module:
        return False
    if module_id == portal_module or module_id.startswith(portal_module + "."):
        return True
    from django.conf import settings

    product = getattr(settings, "PRODUCT", None)
    spec = product.extension(module_id) if product is not None else None
    return spec is not None and "portal" in spec.permissions and portal_module in spec.depends_on


def require_subject(request, module: str, *, preview_modules: Iterable[str] | None = None,
                    preview_rights: Iterable[str] = ()) -> str:
    """
    Die Bindung des angemeldeten Portal-Kontos für dieses Modul - sonst 403.

    Für ein Konto des Teams mit laufender Vorschau dieses Moduls (`start_preview`) die Bindung der
    Vorschau - nur lesend, und nur, wenn der Endpunkt nennt, welche Module (`preview_modules`) und
    Rechte (`preview_rights`) das Team für dieselben Daten bräuchte. Ohne Angabe gibt es den
    Endpunkt in der Vorschau nicht: was keiner geprüft hat, bleibt zu.
    """
    account = portal_account(request.user)
    if account is None:
        subject = preview_subject(request, module)
        if subject is not None:
            if request.method not in SAFE_METHODS:
                raise HttpError(403, tr("In der Kundenansicht kann man nichts ändern."))
            _require_preview_access(request.user, module, preview_modules, preview_rights)
            return subject
    if account is None or account.module != module or not account.subject:
        raise HttpError(403, tr("Nur für Zugänge zu diesem Portal."))
    return account.subject


# --- Vorschau fürs Team (Kundenansicht) -----------------------------------------

#: Wo die Vorschau in der Sitzung steht: `{modul: {"subject": …, "since": iso}}`.
PREVIEW_KEY = "portal_preview"
#: So lange gilt eine Vorschau - danach muss man sie neu öffnen.
PREVIEW_HOURS = 2
SAFE_METHODS = ("GET", "HEAD", "OPTIONS")


def _session_request(request) -> bool:
    """Angemeldet über die Sitzung im Browser - nicht über einen Schlüssel (`access.ApiKeyAuth`)."""
    from .access import via_session

    return via_session(request)


def start_preview(request, module: str, subject: str) -> None:
    """
    Die Vorschau eines Portals für ein Konto des Teams öffnen - nur in der Sitzung, nie mit einem
    Schlüssel, nie für ein Portal-Konto. Eine neue Vorschau desselben Moduls ersetzt die alte.
    Wer sie öffnen darf (etwa: wer die Organisation im CRM sieht), prüft das Modul vorher.
    """
    user = getattr(request, "user", None)
    if not getattr(user, "is_authenticated", False) or portal_account(user) is not None:
        raise HttpError(403, tr("Die Kundenansicht öffnet nur das Team."))
    if not _session_request(request):
        raise HttpError(403, tr("Die Kundenansicht gibt es nur im Browser, nicht mit einem Schlüssel."))
    if not subject:
        raise HttpError(400, tr("Für wen die Kundenansicht gilt, fehlt."))
    previews = dict(request.session.get(PREVIEW_KEY) or {})
    previews[module] = {"subject": str(subject), "since": timezone.now().isoformat()}
    request.session[PREVIEW_KEY] = previews


def end_preview(request, module: str) -> bool:
    """Die Vorschau beenden - `True`, wenn eine lief."""
    if not hasattr(request, "session"):
        return False
    previews = dict(request.session.get(PREVIEW_KEY) or {})
    found = previews.pop(module, None) is not None
    if found:
        request.session[PREVIEW_KEY] = previews
    return found


def preview_subject(request, module: str) -> str | None:
    """Die Bindung der laufenden Vorschau dieses Moduls - `None` ohne, abgelaufen, mit Schlüssel oder als Portal-Konto."""
    user = getattr(request, "user", None)
    if not getattr(user, "is_authenticated", False) or portal_account(user) is not None:
        return None
    if not _session_request(request):
        return None
    entry = (request.session.get(PREVIEW_KEY) or {}).get(module)
    if not isinstance(entry, dict) or not entry.get("subject"):
        return None
    try:
        since = datetime.fromisoformat(str(entry.get("since")))
    except ValueError:
        since = None
    if since is None or timezone.now() - since > timedelta(hours=PREVIEW_HOURS):
        end_preview(request, module)
        return None
    return str(entry["subject"])


def active_previews(request) -> list[str]:
    """Die Module, deren Vorschau gerade läuft - für `/api/auth/me`."""
    previews = request.session.get(PREVIEW_KEY) if hasattr(request, "session") else None
    return sorted(module for module in (previews or {}) if preview_subject(request, module) is not None)


def _require_preview_access(user, module: str, modules: Iterable[str] | None, rights: Iterable[str]) -> None:
    """In der Vorschau sieht das Team nur, was es auch ohne sie sehen dürfte - dieselbe Prüfung wie überall."""
    from core.backend.registry.access import is_allowed
    from core.backend.registry.rights import rights_of
    from core.backend.registry.state import is_enabled

    if modules is None:
        raise HttpError(403, tr("Das zeigt die Kundenansicht nicht."))
    for name in (module, *modules):
        if not is_enabled(name) or not is_allowed(user, name):
            raise HttpError(403, tr("Das zeigt die Kundenansicht nur, wer es auch im Team sehen darf."))
    wanted = set(rights)
    if wanted and not wanted <= rights_of(user):
        raise HttpError(403, tr("Das zeigt die Kundenansicht nur, wer es auch im Team sehen darf."))


class PortalAccountError(ValueError):
    """Etwas am neuen Konto passt nicht - die Meldung sagt was."""


@transaction.atomic
def create_portal_user(*, username: str, email: str, password: str | None, module: str, subject: str,
                       first_name: str = "", last_name: str = "", created_by=None, company=None):
    User = get_user_model()
    username = (username or "").strip()
    if not username:
        raise PortalAccountError(tr("Der Benutzername fehlt."))
    if User.objects.filter(username__iexact=username).exists():
        raise PortalAccountError(tr("Den Benutzernamen „{username}“ gibt es schon.", username=username))
    user = User(username=username, email=(email or "").strip(), first_name=first_name.strip(),
                last_name=last_name.strip(), is_staff=False, is_superuser=False)
    if password is None:
        # Ohne Passwort: angemeldet wird über den Anmeldelink, ein Passwort setzt der Kunde selbst.
        user.set_unusable_password()
    else:
        try:
            validate_password(password, user)
        except Exception as error:  # ValidationError mit Djangos deutschen Sätzen
            raise PortalAccountError(" ".join(getattr(error, "messages", [str(error)]))) from error
        user.set_password(password)
    user.save()
    if company is None:
        from core.backend.database.companies import first_company

        company = first_company()
    PortalAccount.objects.create(user=user, module=module, subject=str(subject), created_by=created_by,
                                 company=company)
    return user


# --- Anmeldelink --------------------------------------------------------------


def issue_login_link(user, created_by=None) -> str:
    """Ein neuer Anmeldelink für ein Portal-Konto - das Geheimnis, nur jetzt im Klartext. Der alte gilt nicht mehr."""
    from .access import digest, new_secret

    if portal_account(user) is None:
        raise PortalAccountError(tr("Anmeldelinks gibt es nur für Portal-Zugänge."))
    now = timezone.now()
    ApiKey.objects.filter(user=user, kind=ApiKey.LINK, revoked_at__isnull=True).update(revoked_at=now)
    secret = new_secret()
    ApiKey.objects.create(user=user, name="Anmeldelink", kind=ApiKey.LINK, scope=ApiKey.READ,
                          prefix=secret[:10], key_hash=digest(secret))
    return secret


def revoke_login_links(user) -> None:
    """Anmeldelink und offene Anmeldecodes (`accounts/portal_login.py`) widerrufen - etwa mit eigenem Passwort."""
    ApiKey.objects.filter(user=user, kind__in=(ApiKey.LINK, ApiKey.CODE),
                          revoked_at__isnull=True).update(revoked_at=timezone.now())


def has_login_link(user) -> bool:
    return ApiKey.objects.filter(user=user, kind=ApiKey.LINK, revoked_at__isnull=True).exists()


def user_for_link(secret: str):
    """Das Portal-Konto zu einem Anmeldelink - oder None (unbekannt, widerrufen, abgelaufen, gesperrt)."""
    from .access import digest, touch

    if not secret or len(secret) > 200:
        return None
    key = (
        ApiKey.objects.select_related("user")
        .filter(key_hash=digest(secret), kind=ApiKey.LINK, revoked_at__isnull=True)
        .first()
    )
    if key is None or not key.user.is_active or portal_account(key.user) is None:
        return None
    if key.expires_at and key.expires_at <= timezone.now():
        return None
    touch(key)
    return key.user


def login_link_url(secret: str, request=None, *, company=None) -> str:
    """Der Anmeldelink - unter der Portal-Adresse des Unternehmens, wenn es eine hat (`portal_brand.portal_base`)."""
    from .portal_brand import portal_base

    return f"{portal_base(company, request)}/login/link#{secret}"

