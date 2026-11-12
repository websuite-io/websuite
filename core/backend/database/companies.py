"""
Mehrere Unternehmen (Core 1.3.5, Stufe 1) - wer zu welchem gehoert und welches gerade gilt.

**Zugehoerigkeit.** Ein Konto gehoert zu einem Unternehmen, wenn es dort Mitglied ist
(`CompanyMember`) oder in einer seiner Gruppen (`Company.groups`, `*` alle Konten des Teams).
Administratoren (`is_staff`) gehoeren allen, auch abgeschalteten. Portal-Konten (Kunden) gehoeren
genau zu dem Unternehmen ihres Zugangs (`PortalAccount.company`, Stufe 4) - nie ueber Gruppen,
Mitgliedschaft oder `*` (das meint das Team).

**Was gilt.** Je Anfrage eine Wahl: der Kopf `X-Company` (Programme, MCP - geprueft gegen die
Mitgliedschaft, fremd heisst 403) oder die Wahl der Sitzung (`/api/companies/active`, der Umschalter
in der Kopfzeile). `visible_ids(user)` ist, was ein Konto dann sieht: das gewaehlte Unternehmen oder,
bei „Alle“ und ohne Wahl, alle eigenen. Ohne Anfrage (Befehle, Zeitplaene) gelten alle eigenen.
Die Wahl liegt in einer `ContextVar`, gesetzt von `CompanyMiddleware` - so filtert `base_queryset`
auf jedem Weg gleich (`/api/db`, MCP, Sicherung, Zusatzfelder, Rueckverweise), ohne dass jeder
Aufrufer den Request durchreicht.

**Anlegen.** Eine neue Zeile bekommt das gewaehlte Unternehmen; unter „Alle“ das, das das Formular
nennt (`company_id`), sonst das Haupt-Unternehmen des Kontos: das zuletzt einzeln gewaehlte, sonst
das erste. Ein fremdes Unternehmen gibt es fuer das Konto nicht (404).
"""

from __future__ import annotations

import re
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from email.utils import parseaddr

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.http import JsonResponse
from ninja.errors import HttpError

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

#: Was die Sitzung sich merkt: `"all"` oder die Kennung eines Unternehmens.
SESSION_KEY = "modulstack_company"
#: Das zuletzt einzeln gewaehlte - die Vorgabe beim Anlegen unter „Alle“.
SESSION_HOME = "modulstack_company_home"
HEADER = "X-Company"
ALL = "all"

SHORT = re.compile(r"^[A-Z0-9]{2,6}\Z")
COLOR = re.compile(r"^(?:series-[1-8]|#[0-9a-fA-F]{6})\Z")
#: Ein Hostname ohne Schema, Port und Pfad: Bezeichner aus a-z, 0-9 und `-`, durch Punkte getrennt.
HOST_LABEL = re.compile(r"^(?!-)[a-z0-9-]{1,63}(?<!-)\Z")
EVERYONE = "*"
LIMITS = {"companies": 50, "name": 80, "groups": 50, "group": 150}


class CompanyRefused(HttpError):
    """`X-Company` nennt ein Unternehmen, zu dem das Konto nicht gehoert."""

    def __init__(self):
        super().__init__(403, tr("Zu diesem Unternehmen gehört dein Konto nicht."))


#: `(wahl, aus_dem_kopf)` dieser Anfrage - `None` ausserhalb einer Anfrage.
_selection: ContextVar = ContextVar("modulstack_company", default=None)
#: Das zuletzt einzeln gewaehlte Unternehmen dieser Sitzung - gesetzt von der Middleware.
_home: ContextVar = ContextVar("modulstack_company_home", default=None)


@contextmanager
def selecting(choice: str | None, *, strict: bool = False, home: str | None = None):
    """Fuer die Dauer des Blocks gilt diese Wahl - die Middleware, Tests, ein Befehl."""
    token = _selection.set((choice, strict) if choice else None)
    home_token = _home.set(home) if home is not None else None
    try:
        yield
    finally:
        if home_token is not None:
            _home.reset(home_token)
        _selection.reset(token)


# --- Unternehmen und Zugehoerigkeit -------------------------------------------------------------


def first_company():
    """
    Das erste Unternehmen - und wenn es keines gibt (eine frische Datenbank in Tests), eines mit dem
    Namen des Produkts. Die Migration legt es sonst an.
    """
    from core.backend.platform.models import Company

    found = Company.objects.order_by("position", "created_at").first()
    if found is not None:
        return found
    name, short = product_company()
    return Company.objects.create(name=name, short=short, groups=[EVERYONE])


def named_company(wanted):
    """
    Ein Unternehmen nach Kurzzeichen, Name oder Kennung - fuer Befehle (`--unternehmen OM`). `None`, wenn
    es keines gibt. Ohne Angabe: das erste.
    """
    from django.db.models import Q

    from core.backend.platform.models import Company

    if not wanted:
        return first_company()
    condition = Q(short__iexact=wanted) | Q(name__iexact=wanted)
    try:
        condition |= Q(pk=uuid.UUID(str(wanted)))
    except ValueError:
        pass
    return Company.objects.filter(condition).first()


def product_company() -> tuple[str, str]:
    """Name und Kurzzeichen des ersten Unternehmens - aus dem Produkt (`WebSuite` -> `WS`)."""
    from django.conf import settings

    product = getattr(settings, "PRODUCT", None)
    name = (getattr(product, "label", "") or getattr(product, "name", "") or "WebSuite").strip()[:80] or "WebSuite"
    return name, short_of(name)


def short_of(name: str) -> str:
    """Ein Kurzzeichen aus einem Namen: die Grossbuchstaben (`OpenMoto` -> `OM`), sonst der Anfang."""
    letters = re.sub(r"[^A-Za-z0-9]", "", name.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue"))
    capitals = "".join(c for c in letters if c.isupper() or c.isdigit())
    short = capitals if 2 <= len(capitals) <= 6 else letters[:3].upper()
    return short if SHORT.match(short) else "CO"


def _is_portal(user) -> bool:
    cached = getattr(user, "_company_portal", None)
    if cached is None:
        from core.backend.platform.portal import is_portal

        cached = is_portal(user)
        try:
            user._company_portal = cached
        except AttributeError:
            pass
    return cached


def _is_service(user) -> bool:
    from core.backend.platform.models import is_service_account

    return is_service_account(user)


def member_ids(user) -> list[str]:
    """
    Die Unternehmen dieses Kontos, als Text, in ihrer Reihenfolge. Administratoren: alle. Gemerkt am
    Konto-Objekt fuer die Dauer der Anfrage.
    """
    if user is None or not getattr(user, "is_authenticated", False):
        return []
    cached = getattr(user, "_company_ids", None)
    if cached is not None:
        return cached
    from django.db.models import Q

    from core.backend.platform.models import Company

    if _is_portal(user):
        # Stufe 4: ein Portal-Konto gehoert genau dem Unternehmen seines Zugangs.
        from core.backend.platform.portal import portal_account

        account = portal_account(user)
        ids = [str(account.company_id)] if account is not None and account.company_id else []
    elif getattr(user, "is_staff", False) or _is_service(user):
        # Dienstkonten: alle Unternehmen - eingeschraenkt wird ueber Gruppen und Rechte (Core 1.3.8).
        ids = [str(pk) for pk in Company.objects.values_list("pk", flat=True)]
        if not ids:
            ids = [str(first_company().pk)]
    else:
        condition = Q(members__user=user)
        groups = set(user.groups.values_list("name", flat=True))
        # Die Gruppen stehen als JSON-Liste am Unternehmen - wenige Zeilen, also hier geprueft.
        by_group = [c.pk for c in Company.objects.filter(active=True).only("pk", "groups")
                    if EVERYONE in (c.groups or []) or (groups & set(c.groups or []))]
        ids = [str(pk) for pk in Company.objects.filter(condition | Q(pk__in=by_group), active=True)
               .distinct().order_by("position", "name").values_list("pk", flat=True)]
    try:
        user._company_ids = ids
    except AttributeError:
        pass
    return ids


def team_members(company_ids):
    """
    Die Konten des Teams, die zu einem dieser Unternehmen gehoeren - aktiv, **nie Portal-Konten**
    (Kunden): Mitglieder, Gruppen des Unternehmens (`*` alle des Teams), Administratoren immer. Fuer
    alles, was einem Menschen des Teams etwas zuteilt (Zustaendige, Wiedervorlagen).
    """
    from django.contrib.auth import get_user_model
    from django.db.models import Q

    from core.backend.platform.models import Company

    ids = [str(c) for c in (company_ids or ()) if c]
    condition = Q(is_staff=True)
    if ids:
        found = list(Company.objects.filter(pk__in=ids, active=True).only("pk", "groups"))
        if any(EVERYONE in (c.groups or []) for c in found):
            condition = Q()
        else:
            condition |= Q(company_memberships__company_id__in=[c.pk for c in found])
            groups = {g for c in found for g in (c.groups or [])}
            if groups:
                condition |= Q(groups__name__in=groups)
    # Dienstkonten (Core 1.3.8) sind keine Menschen - ihnen teilt niemand etwas zu.
    return (get_user_model().objects.filter(is_active=True).filter(condition)
            .exclude(portal_account__isnull=False).exclude(service_account__isnull=False).distinct())


def team_members_for(user):
    """Die Konten des Teams aus den Unternehmen dieses Kontos (`member_ids`) - ohne Portal-Konten."""
    return team_members(member_ids(user))


def is_team_member(user_pk, company_ids) -> bool:
    """Gehoert dieses Konto zum Team eines dieser Unternehmen?"""
    return user_pk is not None and team_members(company_ids).filter(pk=user_pk).exists()


def forget(user) -> None:
    """Nach einer Aenderung der Mitgliedschaft: neu nachsehen."""
    for attribute in ("_company_ids", "_company_portal"):
        try:
            delattr(user, attribute)
        except AttributeError:
            pass


def choice_of(user) -> str:
    """`"all"` oder die Kennung des gewaehlten Unternehmens - fuer den Umschalter."""
    mine = member_ids(user)
    selection = _selection.get()
    wanted = selection[0] if selection else None
    if wanted and wanted != ALL and wanted in mine:
        return wanted
    if wanted and wanted != ALL and selection[1]:
        raise CompanyRefused()
    if len(mine) == 1:
        return mine[0]
    return ALL


def visible_ids(user) -> list[str]:
    """Was dieses Konto gerade sieht: das gewaehlte Unternehmen oder alle eigenen (`"all"`, ohne Wahl)."""
    choice = choice_of(user)
    return member_ids(user) if choice == ALL else [choice]


def home_id(user) -> str | None:
    """Das Haupt-Unternehmen: das zuletzt einzeln gewaehlte (Sitzung), sonst das erste eigene."""
    mine = member_ids(user)
    home = _home.get()
    if home in mine:
        return home
    return mine[0] if mine else None



def creation_company(user, wanted=None):
    """
    Das Unternehmen fuer eine neue Zeile: `wanted`, wenn das Konto es gerade sieht (sonst 404), das
    gewaehlte, unter „Alle“ das Haupt-Unternehmen. Ohne Konto (Befehl, Zeitplan) das erste.
    """
    from core.backend.platform.models import Company

    if user is None or not getattr(user, "is_authenticated", False):
        return first_company()
    visible = visible_ids(user)
    if wanted not in (None, ""):
        pk = str(wanted)
        if pk not in visible:
            raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
        return Company.objects.get(pk=pk)
    if len(visible) == 1:
        return Company.objects.get(pk=visible[0])
    home = home_id(user)
    if home is not None and home in visible:
        return Company.objects.get(pk=home)
    if visible:
        return Company.objects.get(pk=visible[0])
    # Ein Konto ohne Unternehmen legt nichts an, was einem gehoeren muss.
    raise HttpError(403, tr("Dein Konto gehört zu keinem Unternehmen."))


def check_company(user, value) -> str:
    """`company_id` aus einer Anfrage: ein Unternehmen, das das Konto gerade sieht - sonst 404."""
    try:
        pk = str(uuid.UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    if pk not in visible_ids(user):
        raise HttpError(404, tr("Dieses Unternehmen gibt es nicht."))
    return pk


def number_prefix(company_id) -> str:
    """
    Was vor neue Nummern eines Unternehmens kommt (Stufe 6): `OM-`, wenn es „Kurzzeichen vor die
    Nummer“ eingestellt hat (`Company.number_prefix`), sonst nichts. Bestehende Nummern aendert das nie.
    """
    if not company_id:
        return ""
    from core.backend.platform.models import Company

    row = Company.objects.filter(pk=company_id).values_list("short", "number_prefix").first()
    return f"{row[0]}-" if row and row[1] else ""


def numbered_companies() -> list[str]:
    """Die Unternehmen mit eigenem Kurzzeichen vor den Nummern - die zaehlen in eigenen Kreisen."""
    from core.backend.platform.models import Company

    return [str(pk) for pk in Company.objects.filter(number_prefix=True).values_list("pk", flat=True)]


def belongs_to_all(user) -> bool:
    """Gehoert das Konto zu allen (eingeschalteten) Unternehmen? Dann darf es gemeinsame Einstellungen aendern."""
    from core.backend.platform.models import Company

    everyone = {str(pk) for pk in Company.objects.filter(active=True).values_list("pk", flat=True)}
    return everyone <= set(member_ids(user))


def settings_company(user, value, *, write: bool = False) -> str | None:
    """
    Fuer Einstellungen je Unternehmen (`database/models.CompanySettings`, Stufe 6): welche Zeile eine
    Anfrage meint. Leer oder `"all"`: die gemeinsame (`None`) - aendern nur, wer zu allen Unternehmen
    gehoert (sonst 403: sie gilt auch fuer Unternehmen, die das Konto nicht sieht). Sonst ein
    Unternehmen, das das Konto gerade sieht - ein fremdes gibt es nicht (404, `check_company`).
    """
    if value in (None, "", ALL):
        if write and not belongs_to_all(user):
            raise HttpError(403, tr("Was für alle Unternehmen gilt, ändert nur, wer zu allen gehört."))
        return None
    return check_company(user, value)


def scope(queryset, user, table=None):
    """
    Eine Abfrage einer Tabelle mit `company_scoped` auf die Unternehmen, die das Konto sieht - nach
    `Table.company_filter`, wenn die Tabelle einen hat (Stufe 2: die gemeinsame Kundenkartei).
    """
    if table is not None:
        return table.limit_companies(queryset, visible_ids(user))
    return queryset.filter(company_id__in=visible_ids(user))


def restore_company(user, value) -> str | None:
    """
    Das Unternehmen einer Zeile aus einer Sicherung: das genannte, wenn das Konto dazugehoert, sonst das,
    in dem es gerade anlegt. `None`, wenn das Konto zu keinem gehoert.
    """
    if value not in (None, "") and str(value) in member_ids(user):
        return str(value)
    try:
        return str(creation_company(user).pk)
    except HttpError:
        return None


# --- Anfrage ------------------------------------------------------------------------------------


class CompanyMiddleware:
    """
    Die Wahl dieser Anfrage: `X-Company` (Programme) vor der Sitzung (Umschalter). Ein angemeldetes
    Konto mit fremdem `X-Company` bekommt 403; bei einem Schluessel prueft `ApiKeyAuth` bzw. der
    MCP-Endpunkt, sobald das Konto feststeht. `request.companies` und `request.company` werden erst
    beim Lesen ausgerechnet - dann steht auch das Konto eines Schluessels fest.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        from django.utils.functional import SimpleLazyObject

        header = (request.headers.get(HEADER) or "").strip()
        session = getattr(request, "session", None)
        if header:
            choice, strict = header, True
        else:
            choice, strict = (session.get(SESSION_KEY) if session is not None else None), False
        token = _selection.set((choice, strict) if choice else None)
        home = _home.set(session.get(SESSION_HOME) if session is not None else None)
        try:
            user = getattr(request, "user", None)
            if strict and user is not None and getattr(user, "is_authenticated", False) \
                    and request.path.startswith(("/api/", "/mcp")):
                try:
                    choice_of(user)
                except CompanyRefused as exc:
                    return JsonResponse({"detail": exc.message}, status=403)
            request.companies = SimpleLazyObject(lambda: visible_ids(request.user))
            request.company = SimpleLazyObject(lambda: creation_company(request.user))
            return self.get_response(request)
        finally:
            _home.reset(home)
            _selection.reset(token)


def check_header(user) -> None:
    """Fuer Wege mit Schluessel: ein fremdes `X-Company` endet hier mit 403 (`CompanyRefused`)."""
    choice_of(user)


# --- Pruefen ------------------------------------------------------------------------------------


def _text(spec: dict, key: str, *, required=False, limit=LIMITS["name"]) -> str:
    value = spec.get(key, "")
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise DataRuleError(tr("{key} muss Text sein.", key=key))
    value = value.strip()
    if required and not value:
        raise DataRuleError(tr("{key} fehlt.", key=key))
    if len(value) > limit:
        raise DataRuleError(tr("{key} ist zu lang (höchstens {max} Zeichen).", key=key, max=limit))
    if any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise DataRuleError(tr("{key} enthält Steuerzeichen.", key=key))
    return value


def clean_short(value) -> str:
    short = value.strip().upper() if isinstance(value, str) else ""
    if not SHORT.match(short):
        raise DataRuleError(tr("Das Kurzzeichen hat 2 bis 6 Zeichen: Großbuchstaben und Ziffern."))
    return short


def clean_color(value) -> str:
    if value in (None, ""):
        return "series-1"
    if not isinstance(value, str) or not COLOR.match(value):
        raise DataRuleError(tr("Die Farbe ist eine Farbe der Oberfläche (series-1 bis series-8) oder #rrggbb."))
    return value.lower() if value.startswith("#") else value


def clean_host(value) -> str:
    """Ein Hostname wie `portal.openmoto.de` - ohne Schema, Port, Pfad; klein geschrieben."""
    if value in (None, ""):
        return ""
    if not isinstance(value, str):
        raise DataRuleError(tr("Die Portal-Adresse ist ein Hostname wie portal.example.de."))
    host = value.strip().lower().rstrip(".")
    labels = host.split(".")
    if not host or len(host) > 253 or len(labels) < 2 or not all(HOST_LABEL.match(label) for label in labels) \
            or labels[-1].isdigit():
        raise DataRuleError(tr("Die Portal-Adresse ist ein Hostname wie portal.example.de."))
    return host


def clean_mail(value) -> str:
    """Eine Adresse, wahlweise mit Namen (`OpenMoto <info@openmoto.de>`) - ohne Zeilenumbrueche."""
    if value in (None, ""):
        return ""
    if not isinstance(value, str) or len(value) > 254 or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise DataRuleError(tr("Der Absender ist eine Mail-Adresse, wahlweise mit Namen."))
    name, address = parseaddr(value.strip())
    try:
        validate_email(address)
    except ValidationError:
        raise DataRuleError(tr("Der Absender ist eine Mail-Adresse, wahlweise mit Namen."))
    if any(c in name for c in '<>"'):
        raise DataRuleError(tr("Der Absender ist eine Mail-Adresse, wahlweise mit Namen."))
    return f"{name} <{address}>" if name else address


def clean_groups(raw) -> list[str]:
    if raw in (None, ""):
        return []
    if not isinstance(raw, list) or len(raw) > LIMITS["groups"]:
        raise DataRuleError(tr("{key} ist eine Liste von Gruppen.", key="groups"))
    out = []
    for item in raw:
        if not isinstance(item, str) or not item.strip() or len(item) > LIMITS["group"] \
                or any(ord(c) < 32 for c in item):
            raise DataRuleError(tr("{key} enthält eine ungültige Gruppe.", key="groups"))
        if item.strip() not in out:
            out.append(item.strip())
    return [EVERYONE] if EVERYONE in out else sorted(out)


def clean_definition(spec, *, existing=None) -> dict:
    """Ein Unternehmen pruefen - aus den Einstellungen. Beim Aendern gilt, was fehlt, wie bisher."""
    from core.backend.platform.models import Company

    if not isinstance(spec, dict):
        raise DataRuleError(tr("Ein Unternehmen ist ein Objekt."))

    def given(key):
        return existing is None or key in spec

    out: dict = {}
    if given("name"):
        out["name"] = _text(spec, "name", required=True)
    if given("short"):
        out["short"] = clean_short(spec.get("short"))
        others = Company.objects.filter(short=out["short"])
        if existing is not None:
            others = others.exclude(pk=existing.pk)
        if others.exists():
            raise DataRuleError(tr("Das Kurzzeichen {short} hat schon ein anderes Unternehmen.", short=out["short"]))
    if given("color"):
        out["color"] = clean_color(spec.get("color"))
    if given("portal_host"):
        out["portal_host"] = clean_host(spec.get("portal_host"))
        if out["portal_host"]:
            others = Company.objects.filter(portal_host=out["portal_host"])
            if existing is not None:
                others = others.exclude(pk=existing.pk)
            if others.exists():
                raise DataRuleError(tr("Diese Portal-Adresse hat schon ein anderes Unternehmen."))
    if given("mail_from"):
        out["mail_from"] = clean_mail(spec.get("mail_from"))
    if given("groups"):
        out["groups"] = clean_groups(spec.get("groups"))
    if "active" in spec:
        if not isinstance(spec["active"], bool):
            raise DataRuleError(tr("{key} ist ja oder nein.", key="active"))
        out["active"] = spec["active"]
    if "number_prefix" in spec:
        if not isinstance(spec["number_prefix"], bool):
            raise DataRuleError(tr("{key} ist ja oder nein.", key="number_prefix"))
        out["number_prefix"] = spec["number_prefix"]
    if "portal_code_login" in spec:
        if not isinstance(spec["portal_code_login"], bool):
            raise DataRuleError(tr("{key} ist ja oder nein.", key="portal_code_login"))
        out["portal_code_login"] = spec["portal_code_login"]
    if "portal_two_factor" in spec:
        if not isinstance(spec["portal_two_factor"], bool):
            raise DataRuleError(tr("{key} ist ja oder nein.", key="portal_two_factor"))
        out["portal_two_factor"] = spec["portal_two_factor"]
    return out


def host_allowed(host: str) -> bool:
    """Nimmt Django Anfragen an diese Adresse an (`ALLOWED_HOSTS`, `MODULSTACK_ALLOWED_HOSTS`)?"""
    from django.conf import settings
    from django.http.request import validate_host

    return bool(host) and validate_host(host, settings.ALLOWED_HOSTS)


def describe(company, *, admin: bool = False) -> dict:
    """Ein Unternehmen fuer die Oberflaeche - Mitglieder, Gruppen, Portal und Absender nur fuer Admins."""
    out = {
        "id": str(company.pk),
        "name": company.name,
        "short": company.short,
        "color": company.color,
        "position": company.position,
        "active": company.active,
    }
    if admin:
        from core.backend.platform.portal_brand import logo_url

        out.update({
            "logo": logo_url(company),
            "portal_host": company.portal_host,
            # Steht die Portal-Adresse in `ALLOWED_HOSTS`? Sonst antwortet der Server dort mit 400.
            "portal_host_allowed": host_allowed(company.portal_host),
            "mail_from": company.mail_from,
            # Anmeldung im Portal per Code (Kunden-Portal 0.5) - aus: jeder Zugang braucht ein Passwort.
            "portal_code_login": company.portal_code_login,
            # Zweiter Faktor fuer jeden Portal-Zugang (Core 1.3.8).
            "portal_two_factor": company.portal_two_factor,
            # Kurzzeichen vor neue Nummern (Stufe 6).
            "number_prefix": company.number_prefix,
            "groups": list(company.groups or []),
            "members": [str(pk) for pk in company.members.values_list("user_id", flat=True)],
        })
    return out
