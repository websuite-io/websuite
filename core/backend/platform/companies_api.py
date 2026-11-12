"""
Unternehmen - `/api/companies` (Core 1.3.5, Mehrere Unternehmen).

- `GET /api/companies`: die eigenen Unternehmen und das gewaehlte - fuer den Umschalter in der
  Kopfzeile; auch mit Schluessel (dann gilt `X-Company` oder alle eigenen).
- `GET/PUT /api/companies/active`: die Wahl der Sitzung - eines der eigenen oder `"all"` (nur bei
  mindestens zwei). Nur mit Sitzung (`SESSION_ONLY`).
- `/api/companies/admin…`: anlegen, aendern (samt Mitgliedern und Gruppen), loeschen, das Logo
  fuers Portal (Stufe 4, `portal_brand.py`) - nur Administratoren, nur mit Sitzung; Portal-Adresse,
  Absender, Mitglieder und Gruppen aendern nur frisch angemeldet (`SENSITIVE`). Ein Unternehmen mit Daten laesst sich nicht loeschen (abschalten
  geht), das letzte auch nicht.

Die Logik steht in `database/companies.py`; hier nur die Endpunkte.
"""

import uuid

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Max, ProtectedError
from ninja import Body, File, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from core.backend.platform.uploads import upload_limit

from core.backend.accounts.reauth import require_recent_login
from core.backend.database import companies
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from . import portal_brand
from .models import Company, CompanyMember

#: Lesen auch mit Schluessel (`ApiKeyAuth`, global an der API); `/active` und `/admin` stehen in
#: `SESSION_ONLY` (`access.py`) - die erreicht kein Schluessel.
router = Router()


def overview(request) -> dict:
    user = request.user
    mine = companies.member_ids(user)
    by_id = {str(c.pk): c for c in Company.objects.filter(pk__in=mine)}
    return {
        "companies": [companies.describe(by_id[pk]) for pk in mine if pk in by_id],
        "active": companies.choice_of(user),
        "home": companies.home_id(user),
    }


@router.get("")
def list_companies(request):
    """Die eigenen Unternehmen, das gewaehlte (`"all"` oder eine Kennung) und das Haupt-Unternehmen."""
    return overview(request)


@router.get("/active")
def get_active(request):
    return overview(request)


@router.put("/active")
def set_active(request, body: dict = Body(...)):
    """Waehlen: eines der eigenen oder `"all"` (nur bei mindestens zweien). Fremd heisst 404."""
    wanted = body.get("company")
    mine = companies.member_ids(request.user)
    if wanted == companies.ALL:
        if len(mine) < 2:
            raise HttpError(400, tr("„Alle“ gibt es erst ab zwei Unternehmen."))
        request.session[companies.SESSION_KEY] = companies.ALL
    else:
        try:
            pk = str(uuid.UUID(str(wanted)))
        except (ValueError, TypeError, AttributeError):
            raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
        if pk not in mine:
            raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
        request.session[companies.SESSION_KEY] = pk
        request.session[companies.SESSION_HOME] = pk
    with companies.selecting(request.session[companies.SESSION_KEY], home=request.session.get(companies.SESSION_HOME)):
        return overview(request)


# --- Verwalten ----------------------------------------------------------------------------------


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Unternehmen verwaltet nur ein Administrator."))


def company_or_404(company_id: str) -> Company:
    try:
        pk = uuid.UUID(str(company_id))
    except ValueError:
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    found = Company.objects.filter(pk=pk).first()
    if found is None:
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    return found


def clean_members(raw) -> list:
    """Konten des Teams beim Schluessel - ein Portal-Konto gehoert dem Unternehmen seines Zugangs (Stufe 4)."""
    if raw is None:
        return None
    if not isinstance(raw, list) or len(raw) > 10_000:
        raise HttpError(400, tr("{key} ist eine Liste von Konten.", key="members"))
    ids = set()
    for item in raw:
        if isinstance(item, bool) or not isinstance(item, (int, str)) or not str(item).isdigit():
            raise HttpError(400, tr("{key} ist eine Liste von Konten.", key="members"))
        ids.add(int(item))
    found = set(get_user_model().objects.filter(pk__in=ids, portal_account__isnull=True, service_account__isnull=True)
                .values_list("pk", flat=True))
    if found != ids:
        raise HttpError(400, tr("Diese Konten gibt es nicht."))
    return sorted(ids)


def admin_list() -> dict:
    """Alle Unternehmen - und zum Zuordnen die Konten des Teams (ohne Kunden) und die Gruppen."""
    from django.contrib.auth.models import Group

    # Ohne Kunden und ohne Dienstkonten - die gehoeren allen Unternehmen (Core 1.3.8).
    team = (get_user_model().objects.filter(is_active=True, portal_account__isnull=True, service_account__isnull=True)
            .order_by("username"))
    return {
        "companies": [companies.describe(c, admin=True) for c in Company.objects.prefetch_related("members")],
        "accounts": [{"id": str(u.pk), "username": u.get_username(), "is_staff": bool(u.is_staff)} for u in team],
        "groups": list(Group.objects.order_by("name").values_list("name", flat=True)),
    }


#: Was bestimmt, wer zum Unternehmen gehoert, unter welcher Adresse sein Portal laeuft und mit welchem
#: Absender Mails an Kunden gehen - aendern nur frisch angemeldet (`require_recent_login`). Dazu, ob sich
#: Kunden ohne Passwort mit einem Code per Mail anmelden (`portal_code_login`, Kunden-Portal 0.5).
#: Und ob jeder Portal-Zugang einen zweiten Faktor braucht (`portal_two_factor`, Core 1.3.8).
SENSITIVE = ("portal_host", "mail_from", "groups", "portal_code_login", "portal_two_factor")
#: Ja/nein-Felder: Neu gilt ihre Vorgabe - das ist keine Änderung.
FLAGS = ("portal_code_login", "portal_two_factor")


def touches_access(data: dict, members: list | None, existing: Company | None) -> bool:
    """Aendert dieser Aufruf Portal-Adresse, Absender, Gruppen oder Mitglieder? Gleiches zaehlt nicht."""
    if existing is None:
        # Neu gilt die Vorgabe des Feldes (`portal_code_login` an) - das ist keine Änderung.
        return (bool(members) or any(data.get(key) for key in SENSITIVE if key not in FLAGS)
                or data.get("portal_two_factor") is True)
    for key in SENSITIVE:
        if key in data:
            if key == "groups":
                old = list(existing.groups or [])
            elif key in FLAGS:
                old = getattr(existing, key)
            else:
                old = getattr(existing, key) or ""
            if data[key] != old:
                return True
    if members is not None:
        have = set(CompanyMember.objects.filter(company=existing).values_list("user_id", flat=True))
        return set(members) != have
    return False


def save(request, spec: dict, existing: Company | None = None) -> Company:
    try:
        data = companies.clean_definition(spec, existing=existing)
    except DataRuleError as exc:
        raise HttpError(400, str(exc))
    members = clean_members(spec.get("members"))
    if touches_access(data, members, existing):
        require_recent_login(request)
    with transaction.atomic():
        if existing is None:
            if Company.objects.count() >= companies.LIMITS["companies"]:
                raise HttpError(400, tr("Höchstens {max} Unternehmen.", max=companies.LIMITS["companies"]))
            last = Company.objects.aggregate(m=Max("position"))["m"]
            company = Company.objects.create(**data, position=(last + 1) if last is not None else 0)
        else:
            for key, value in data.items():
                setattr(existing, key, value)
            existing.save()
            company = existing
        if members is not None:
            CompanyMember.objects.filter(company=company).exclude(user_id__in=members).delete()
            have = set(CompanyMember.objects.filter(company=company).values_list("user_id", flat=True))
            CompanyMember.objects.bulk_create([CompanyMember(user_id=pk, company=company)
                                               for pk in members if pk not in have])
    return company


@router.get("/admin")
def list_all(request):
    """Alle Unternehmen mit Mitgliedern, Gruppen, Portal-Adresse und Absender - nur Administratoren."""
    require_admin(request)
    return admin_list()


@router.post("/admin")
def create_company(request, body: dict = Body(...)):
    require_admin(request)
    company = save(request, body)
    return companies.describe(company, admin=True)


@router.patch("/admin/{company_id}")
def update_company(request, company_id: str, body: dict = Body(...)):
    require_admin(request)
    company = save(request, body, company_or_404(company_id))
    return companies.describe(company, admin=True)


@router.post("/admin/{company_id}/logo")
@upload_limit(portal_brand.MAX_LOGO_BYTES)
def upload_logo(request, company_id: str, file: UploadedFile = File(...)):
    """Das Logo fuers Portal (Stufe 4) - PNG, JPEG oder WebP bis 2 MB, am Inhalt erkannt; kein SVG."""
    require_admin(request)
    company = company_or_404(company_id)
    if (file.size or 0) > portal_brand.MAX_LOGO_BYTES:
        raise HttpError(400, tr("Das Bild ist größer als {mb} MB.", mb=portal_brand.MAX_LOGO_BYTES // (1024 * 1024)))
    try:
        portal_brand.save_logo(company, file.read(portal_brand.MAX_LOGO_BYTES + 1))
    except portal_brand.LogoError as error:
        raise HttpError(400, str(error)) from error
    return companies.describe(company, admin=True)


@router.delete("/admin/{company_id}/logo")
def delete_logo(request, company_id: str):
    require_admin(request)
    company = company_or_404(company_id)
    portal_brand.remove_logo(company)
    return companies.describe(company, admin=True)


@router.delete("/admin/{company_id}")
def delete_company(request, company_id: str):
    """Loeschen nur ohne Daten und nicht das letzte - sonst abschalten (`active: false`)."""
    require_admin(request)
    company = company_or_404(company_id)
    if Company.objects.count() <= 1:
        raise HttpError(400, tr("Das letzte Unternehmen lässt sich nicht löschen."))
    try:
        with transaction.atomic():
            company.delete()
    except ProtectedError:
        raise HttpError(400, tr("An diesem Unternehmen hängen Daten - abschalten statt löschen."))
    return {"deleted": True}
