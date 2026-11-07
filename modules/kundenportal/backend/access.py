"""
Rechte je Portal-Zugang (Kunden-Portal 0.5) - die eine Stelle, an der sie gelten.

Jeder Endpunkt des Portals und seiner Erweiterungen beginnt mit `portal_scope(request, …)` statt
`require_subject`: das liefert die Organisation **und** was dieser Zugang darf. Daraus filtern die
Endpunkte (`visible_tickets`, `allows_project`, `invoice_filter` …); was nicht erlaubt ist, gibt es
für den Zugang nicht - 404, nie 403, damit nichts erraten wird.

Die Regeln (entschieden am 26.10.2026):

- **Projekte** - alle oder eine Auswahl. Anliegen und Leistungen folgen ihnen: sichtbar ist nur,
  was zu einem erlaubten Projekt gehört. Das Projekt „Support“ ist ein Projekt wie jedes andere -
  bei einer Auswahl muss es dabei sein; „alle“ schließt es ein. Anliegen und Leistungen **ohne**
  Projekt sieht nur, wer alle Projekte sieht.
- **Rechnungen** - keine · ihrer Projekte (die an einer Leistung hängen, die der Zugang sieht) · alle.
- **Nur lesen** - kein neues Anliegen, keine Antwort, kein Erledigt/Stornieren, keine Anhänge.
- **Zugänge verwalten** - der Portal-Admin immer; sonst nur Zugänge, die nicht mehr dürfen als man
  selbst, und niemandem mehr geben, als man selbst hat.
- Der **Portal-Admin** sieht alles. Der erste Zugang einer Organisation wird es; den letzten kann
  niemand herabstufen, sperren oder löschen.
- Die **Kundenansicht** des Teams sieht wie ein Admin, aber nur lesend und ohne Zugänge.

**Unternehmen** (Core 1.3.5, Stufe 4): ein Zugang gehört einem Unternehmen (`PortalAccount.company`).
`PortalScope.company_id` begrenzt alles, was er sieht, auf dieses Unternehmen - Anliegen, Projekte,
Leistungen, Rechnungen, Ansprechpartner, KI. Eine Organisation, die Kunde bei zwei Unternehmen ist,
hat dort je eigene Zugänge, mit eigenem Portal-Admin (`_accesses` je Organisation **und** Unternehmen).
Rechnungen (Stufe 5) kommen aus der Company seines Unternehmens in ERPNext - das prüft die
Buchhaltung (`modules/erpnext/public/`, mit `company_id`), auch wenn derselbe Kunde bei zwei
Companies kauft; „alle“ heißt also alle Rechnungen der Organisation **in diesem Unternehmen**.

Welches Anliegen zu welchem Projekt gehört und welche Rechnung an welcher Leistung hängt, weiß das
Modul nicht (es hängt nur von CRM und Tickets ab): das melden die Erweiterungen
`kundenportal.projekte` (`register_project_source`) und `kundenportal.leistungen`
(`register_invoice_source`) an. Fehlt eine oder ist sie aus, gilt das Engste - wer nur eine Auswahl
von Projekten sieht, sieht dann keine Anliegen, und „Rechnungen ihrer Projekte“ heißt keine.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta
from dataclasses import dataclass, field

from django.db import transaction
from ninja.errors import HttpError

from core.backend.i18n import tr
from core.backend.platform.models import PortalAccount
from core.backend.platform.portal import portal_account, preview_subject, require_subject
from core.backend.registry.state import is_enabled

from .models import PortalAccess

MODULE = "kundenportal"

#: Rechnungen in Stufen - mehr ist mehr.
INVOICE_LEVELS = {PortalAccess.NONE: 0, PortalAccess.PROJECTS: 1, PortalAccess.ALL: 2}


# --- Was Erweiterungen beitragen ---------------------------------------------------

_SOURCES: dict[str, tuple[object, str]] = {}


def register_project_source(provider, *, module: str) -> None:
    """
    Die Projekte fürs Portal - `kundenportal.projekte`. `provider.choices(organization_id, company_id)`: die
    Projekte des Unternehmens, die man einem Zugang geben kann (`{"id", "number", "name", "support"}`);
    `provider.ticket_projects(organization_id, ticket_ids)`: `{ticket_id: project_id}`.
    Gilt nur, solange `module` eingeschaltet ist.
    """
    _SOURCES["projects"] = (provider, module)


def register_invoice_source(provider, *, module: str) -> None:
    """
    Welche Rechnungen an sichtbaren Leistungen hängen - `kundenportal.leistungen`.
    `provider.invoice_numbers(organization_id, scope)`: die Nummern an den Leistungen, die `scope` sieht.
    """
    _SOURCES["invoices"] = (provider, module)


def _source(kind: str):
    entry = _SOURCES.get(kind)
    return entry[0] if entry is not None and is_enabled(entry[1]) else None


#: Was ein Zugang in Worten sieht - fuer die KI im Portal (`kundenportal.ki`, KI 0.3).
_SUMMARIES: dict[str, tuple[object, str]] = {}


def register_portal_summary(name: str, summary, *, module: str) -> None:
    """
    Ein Bereich des Portals in Worten, fuer die Fragen der Kunden an die KI (`kundenportal.ki`):
    `summary(scope) -> str` - nur, was dieser Zugang auch auf den Seiten des Portals saehe (dieselben
    Funktionen und Filter), leer, wenn es nichts gibt. Gilt nur, solange `module` eingeschaltet ist;
    `name` ist die Ueberschrift des Abschnitts (`Leistungen`), uebersetzt beim Aufruf.
    """
    _SUMMARIES[name] = (summary, module)


#: Wie viele Bytes ein Zugang ueber einen Bereich hochgeladen hat - fuer die Grenze je Tag (1.0).
_UPLOADS: dict[str, tuple[object, str]] = {}


def register_upload_bytes(name: str, count, *, module: str) -> None:
    """
    Ein Bereich, in den Kunden Dateien laden (`kundenportal.dokumente`): `count(user, since) -> int`, die
    Bytes, die dieses Konto seit `since` dort hochgeladen hat - auch was es inzwischen wieder geloescht
    hat (Loeschen setzt die Grenze nicht zurueck). `limit_upload_bytes` zaehlt alle Bereiche und die
    Anhaenge der Anliegen zusammen. Gilt nur, solange `module` eingeschaltet ist.
    """
    _UPLOADS[name] = (count, module)


#: Was ein Bereich zu „Eigene Daten mitnehmen“ beiträgt (Kunden-Portal 1.0, `export.py`).
_EXPORTS: dict[str, tuple[object, str]] = {}


def register_export_part(name: str, part, *, module: str) -> None:
    """
    Ein Teil des ZIP „Eigene Daten“: `part(scope, budget) -> {Pfad im ZIP: bytes | Öffner}` - Dateien
    als Funktion, die sie öffnet (`lambda: f.open("rb")`, in Stücken geschrieben), und nur, wenn
    `budget.take(size)` ja sagt (sonst `budget.skip(path)`, `export.ExportBudget`). Nur, was dieser Zugang
    auch auf den Seiten des Portals sieht oder selbst hochgeladen hat, nie Internes des Teams. Gilt nur,
    solange `module` eingeschaltet ist; `name` ist der Ordner im ZIP.
    """
    _EXPORTS[name] = (part, module)


def export_parts() -> list[tuple[str, object]]:
    return [(name, part) for name, (part, module) in _EXPORTS.items() if is_enabled(module)]


def portal_summaries(scope: "PortalScope") -> list[tuple[str, str]]:
    """`(Ueberschrift, Text)` je eingeschaltetem Bereich, in der Reihenfolge der Anmeldung - ohne leere."""
    found = []
    for name, (summary, module) in _SUMMARIES.items():
        if not is_enabled(module):
            continue
        text = (summary(scope) or "").strip()
        if text:
            found.append((name, text))
    return found


def project_choices(organization_id, company_id) -> list[dict]:
    """
    Die Projekte, die man einem Zugang dieser Organisation in diesem Unternehmen geben kann - leer ohne
    `kundenportal.projekte` (oder ohne Unternehmen).
    """
    source = _source("projects")
    if source is None or not organization_id or not company_id:
        return []
    return list(source.choices(str(organization_id), str(company_id)))


# --- Rechte ------------------------------------------------------------------------


@dataclass(frozen=True)
class Rights:
    admin: bool = False
    all_projects: bool = False
    project_ids: frozenset[str] = field(default_factory=frozenset)
    invoices: str = PortalAccess.NONE
    read_only: bool = True
    manage_accounts: bool = False

    @classmethod
    def of(cls, access: PortalAccess) -> Rights:
        if access.admin:
            return ADMIN
        return cls(
            admin=False, all_projects=access.all_projects,
            project_ids=frozenset(str(p) for p in (access.project_ids or []) if p) if not access.all_projects else frozenset(),
            invoices=access.invoices if access.invoices in INVOICE_LEVELS else PortalAccess.NONE,
            read_only=access.read_only, manage_accounts=access.manage_accounts,
        )

    @classmethod
    def from_fields(cls, fields: dict | None) -> Rights | None:
        """Aus `fields()` zurück (etwa die Rechte einer Einladung) - `None` ohne oder bei Unbekanntem."""
        if not isinstance(fields, dict):
            return None
        if fields.get("admin") is True:
            return ADMIN
        invoices = fields.get("invoices")
        all_projects = fields.get("all_projects") is True
        return cls(
            admin=False, all_projects=all_projects,
            project_ids=frozenset(str(p) for p in (fields.get("project_ids") or []) if p) if not all_projects else frozenset(),
            invoices=invoices if invoices in INVOICE_LEVELS else PortalAccess.NONE,
            read_only=fields.get("read_only") is not False, manage_accounts=fields.get("manage_accounts") is True,
        )

    @property
    def may_manage(self) -> bool:
        return self.admin or self.manage_accounts

    def covers(self, other: Rights) -> bool:
        """Darf, wer `self` hat, mindestens alles, was `other` darf? Ein Admin deckt alles, einen Admin nur ein Admin."""
        if self.admin:
            return True
        if other.admin:
            return False
        projects = self.all_projects or (not other.all_projects and other.project_ids <= self.project_ids)
        return (projects and INVOICE_LEVELS[other.invoices] <= INVOICE_LEVELS[self.invoices]
                and (other.read_only or not self.read_only)
                and (self.manage_accounts or not other.manage_accounts))

    def fields(self) -> dict:
        """Die Spalten in `PortalAccess`."""
        return {"admin": self.admin, "all_projects": self.all_projects, "project_ids": sorted(self.project_ids),
                "invoices": self.invoices, "read_only": self.read_only, "manage_accounts": self.manage_accounts}

    def out(self) -> dict:
        """So sieht die Oberfläche die Rechte - `projects` ist `"all"` oder eine Liste."""
        return {"admin": self.admin, "projects": "all" if self.all_projects else sorted(self.project_ids),
                "invoices": self.invoices, "read_only": self.read_only, "manage_accounts": self.manage_accounts}


#: Der Portal-Admin: alles, schreibend, verwaltet Zugänge.
ADMIN = Rights(admin=True, all_projects=True, invoices=PortalAccess.ALL, read_only=False, manage_accounts=True)
#: Ein Zugang ohne eigene Zeile, wenn die Organisation schon einen Admin hat: das Engste.
NARROWEST = Rights()
#: Vorgabe für einen neuen Zugang neben dem Admin: alle Projekte, keine Rechnungen, schreibend.
DEFAULT = Rights(all_projects=True, invoices=PortalAccess.NONE, read_only=False)
#: Die Kundenansicht des Teams: sieht wie ein Admin, ändert nichts.
PREVIEW = Rights(admin=False, all_projects=True, invoices=PortalAccess.ALL, read_only=True, manage_accounts=False)


def _accesses(organization_id, company_id):
    """Die Zugänge einer Organisation **in einem Unternehmen** (Stufe 4) - je Unternehmen eigene, mit eigenem Admin."""
    return PortalAccess.objects.filter(account__module=MODULE, account__subject=str(organization_id),
                                       account__company_id=company_id)


def lock_organization(organization_id, company_id) -> None:
    """
    Die Organisation fuer diese Transaktion sperren - ihre Zeile im CRM und ihre Admin-Zeilen
    (`select_for_update`). Jeder Weg, der einen Admin macht oder nimmt (Anlegen, Einladung einloesen,
    herabstufen, sperren, loeschen), ruft das zuerst: sonst sahen zwei gleichzeitige Anfragen beide
    „es gibt noch einen anderen Admin“ bzw. „es gibt noch keinen“. Nur in `transaction.atomic`.
    """
    from django.core.exceptions import ValidationError

    from modules.crm.public import Organization

    try:
        list(Organization.objects.select_for_update().filter(pk=organization_id).values_list("pk", flat=True))
    except (ValueError, ValidationError):
        pass
    list(_accesses(organization_id, company_id).select_for_update().filter(admin=True).values_list("pk", flat=True))


def has_admin(organization_id, company_id, *, besides=None) -> bool:
    """Hat die Organisation in diesem Unternehmen einen aktiven Portal-Admin - außer `besides` (ein `PortalAccount`)?"""
    query = _accesses(organization_id, company_id).filter(admin=True, account__user__is_active=True)
    if besides is not None:
        query = query.exclude(account=besides)
    return query.exists()


def access_of(account: PortalAccount) -> PortalAccess:
    """Die Rechte-Zeile eines Zugangs - fehlt sie, wird sie angelegt (Admin, wenn es noch keinen gibt)."""
    found = PortalAccess.objects.filter(account=account).first()
    if found is not None:
        return found
    with transaction.atomic():
        rights = NARROWEST if has_admin(account.subject, account.company_id) else ADMIN
        return PortalAccess.objects.get_or_create(account=account, defaults=rights.fields())[0]


def rights_of(account: PortalAccount) -> Rights:
    return Rights.of(access_of(account))


# --- Was ein Zugang sieht ------------------------------------------------------------


@dataclass(frozen=True)
class PortalScope:
    organization_id: str
    rights: Rights
    #: Das Unternehmen des Zugangs (Stufe 4) - alles, was er sieht, gehört diesem Unternehmen.
    company_id: str = ""
    #: Die Kundenansicht des Teams - nur lesen, nichts im Namen des Kunden.
    preview: bool = False
    account: PortalAccount | None = None

    @property
    def read_only(self) -> bool:
        return self.preview or self.rights.read_only

    @property
    def all_projects(self) -> bool:
        return self.rights.all_projects

    def allows_project(self, project_id) -> bool:
        return self.rights.all_projects or (bool(project_id) and str(project_id) in self.rights.project_ids)

    def require_write(self) -> None:
        """Für alles, was schreibt - die Kundenansicht hat `require_subject` schon abgewiesen."""
        if self.read_only:
            raise HttpError(403, tr("Ihr Zugang kann hier nur lesen."))

    def require_manage(self) -> None:
        if self.preview or self.account is None or not self.rights.may_manage:
            raise HttpError(403, tr("Zugänge verwaltet nur, wer es darf."))

    # Anliegen
    def ticket_projects(self, ticket_ids: Iterable[str]) -> dict[str, str]:
        source = _source("projects")
        return dict(source.ticket_projects(self.organization_id, list(ticket_ids))) if source is not None else {}

    def choices(self) -> list[dict]:
        """Die Projekte dieses Unternehmens, die man Zugängen der Organisation geben kann."""
        return project_choices(self.organization_id, self.company_id)

    def visible_tickets(self, tickets: list[dict]) -> list[dict]:
        if self.rights.all_projects:
            return tickets
        projects = self.ticket_projects(t["id"] for t in tickets)
        return [t for t in tickets if self.allows_project(projects.get(t["id"]))]

    def allows_ticket(self, ticket_id) -> bool:
        if self.rights.all_projects:
            return True
        return self.allows_project(self.ticket_projects([str(ticket_id)]).get(str(ticket_id)))

    def require_ticket(self, ticket_id) -> None:
        if not self.allows_ticket(ticket_id):
            raise HttpError(404, tr("Dieses Anliegen gibt es nicht."))

    # Leistungen
    def visible_services(self, services: list[dict]) -> list[dict]:
        if self.rights.all_projects:
            return services
        return [s for s in services if self.allows_project(s.get("project_id"))]

    # Rechnungen
    def invoice_filter(self) -> set[str] | None:
        """
        `None`: alle Rechnungen der Organisation; sonst genau diese Nummern (leer: keine).

        Seit Stufe 5 gibt die Buchhaltung ohnehin nur Rechnungen aus der Company des Unternehmens des
        Zugangs heraus (`company_id`) - „alle“ heißt alle der Organisation in diesem Unternehmen.
        """
        if self.rights.invoices == PortalAccess.NONE:
            return set()
        if self.rights.invoices == PortalAccess.ALL:
            return None
        source = _source("invoices")
        return set(source.invoice_numbers(self.organization_id, self)) if source is not None else set()

    def allows_invoice(self, number) -> bool:
        wanted = self.invoice_filter()
        return wanted is None or str(number) in wanted


def preview_company(request) -> str:
    """Die Kundenansicht des Teams zeigt das Portal des Unternehmens, in dem das Konto gerade arbeitet."""
    from core.backend.database.companies import creation_company

    return str(creation_company(request.user).pk)


#: Downloads (Dokumente und Anhänge) je Zugang und Stunde - ein Zugang, der alles zieht, soll den Server nicht auslasten.
DOWNLOADS_PER_HOUR = 300


#: Neue Anliegen, Antworten und Uploads je Zugang und Stunde (Ticket 1.0) - ein Zugang soll weder den
#: Verlauf noch die Platte fluten.
WRITES_PER_HOUR = 120
#: So viele Bytes an Dateien laedt ein Zugang an einem Tag hoch (Ticket 1.0).
UPLOAD_BYTES_PER_DAY = 500 * 1024 * 1024


def limit_writes(request) -> None:
    """Zaehlt ein Schreiben des Zugangs (Anliegen, Antwort, Upload); ueber `WRITES_PER_HOUR`: 429."""
    from core.backend.accounts import throttle

    if throttle.too_often(f"kundenportal-writes:{request.user.pk}", WRITES_PER_HOUR, timedelta(hours=1)):
        raise HttpError(429, tr("Zu viele Einträge in kurzer Zeit. Bitte später noch einmal."))


def uploaded_bytes(user, since) -> int:
    """Was dieses Konto seit `since` hochgeladen hat: Anhaenge der Anliegen und jeder angemeldete Bereich."""
    from modules.tickets.public import customer_upload_bytes

    total = customer_upload_bytes(user, since)
    for count, module in list(_UPLOADS.values()):
        if is_enabled(module):
            total += int(count(user, since) or 0)
    return total


def limit_upload_bytes(request, files) -> None:
    """
    Mehr als `UPLOAD_BYTES_PER_DAY` in 24 Stunden (mit diesen Dateien): 429 - eine Grenze fuer alle
    Dateien des Zugangs, ob an einem Anliegen oder bei den Dokumenten (`register_upload_bytes`).
    """
    from django.utils import timezone

    adding = sum(int(getattr(f, "size", 0) or 0) for f in files)
    if uploaded_bytes(request.user, timezone.now() - timedelta(days=1)) + adding > UPLOAD_BYTES_PER_DAY:
        raise HttpError(429, tr("Höchstens {mb} MB an Dateien je Tag. Bitte morgen noch einmal.",
                                mb=UPLOAD_BYTES_PER_DAY // (1024 * 1024)))


def limit_downloads(request) -> None:
    """Zählt einen Download des Zugangs; über `DOWNLOADS_PER_HOUR` je Stunde: 429 mit Meldung."""
    from core.backend.accounts import throttle

    if throttle.too_often(f"kundenportal-downloads:{request.user.pk}", DOWNLOADS_PER_HOUR, timedelta(hours=1)):
        raise HttpError(429, tr("Höchstens {limit} Downloads je Stunde. Bitte später noch einmal.", limit=DOWNLOADS_PER_HOUR))


def portal_scope(request, *, preview_modules: Iterable[str] | None = None,
                 preview_rights: Iterable[str] = ()) -> PortalScope:
    """
    Wie `require_subject` (Organisation, sonst 403; die Kundenansicht nur mit den Rechten des Teams)
    - dazu, was dieser Zugang darf.
    """
    organization_id = require_subject(request, MODULE, preview_modules=preview_modules, preview_rights=preview_rights)
    from modules.crm.public import organization_summary

    if organization_summary(organization_id) is None:
        # Die Organisation liegt im Papierkorb (Core 1.3.8) oder ist weg: das Portal zeigt nichts von ihr.
        raise HttpError(403, tr("Nur für Zugänge zu diesem Portal."))
    account = portal_account(request.user)
    if account is None and preview_subject(request, MODULE) is not None:
        company_id = preview_company(request)
        # Die Organisation muss zum Unternehmen passen, in dem das Konto gerade arbeitet - auch nach
        # einem Wechsel des Unternehmens waehrend der Vorschau (getrennte Kundenkartei, Stufe 3).
        from modules.crm.public import organization_fits_company

        if not organization_fits_company(organization_id, company_id):
            raise HttpError(403, tr("Diese Kundenansicht passt nicht zum gewählten Unternehmen."))
        return PortalScope(organization_id, PREVIEW, company_id=company_id, preview=True)
    return scope_of(account)


def scope_of(account: PortalAccount) -> PortalScope:
    """Was dieser Zugang sieht - seine Organisation, sein Unternehmen, seine Rechte."""
    return PortalScope(account.subject, rights_of(account), company_id=str(account.company_id), account=account)


def account_sees_ticket(account: PortalAccount, ticket_id) -> bool:
    """Für Mails: sieht dieser Zugang das Anliegen? (Dieselbe Regel wie im Portal.)"""
    return scope_of(account).allows_ticket(ticket_id)


# --- Rechte ändern ---------------------------------------------------------------------


class RightsError(ValueError):
    """Etwas an den neuen Rechten passt nicht - die Meldung sagt was (400)."""


def parse_rights(body: dict, organization_id, current: Rights, company_id) -> Rights:
    """
    Die Rechte aus einer Anfrage - was fehlt, bleibt wie `current`. Projekte nur aus denen, die man
    dieser Organisation in diesem Unternehmen geben kann (`project_choices`); fremde oder unbekannte
    sind ein Fehler.
    """
    def flag(name: str, old: bool) -> bool:
        if name not in body:
            return old
        if not isinstance(body[name], bool):
            raise RightsError(tr("„{name}“ muss wahr oder falsch sein.", name=name))
        return body[name]

    admin = flag("admin", current.admin)
    if admin:
        return ADMIN
    all_projects, project_ids = current.all_projects, current.project_ids
    if "projects" in body:
        value = body["projects"]
        if value == "all":
            all_projects, project_ids = True, frozenset()
        elif isinstance(value, list) and all(isinstance(p, str) for p in value):
            known = {str(c["id"]) for c in project_choices(organization_id, company_id)}
            wanted = frozenset(value)
            if not wanted <= known:
                raise RightsError(tr("Dieses Projekt gibt es nicht."))
            all_projects, project_ids = False, wanted
        else:
            raise RightsError(tr("„projects“ ist „all“ oder eine Liste von Projekten."))
    invoices = body.get("invoices", current.invoices)
    if invoices not in INVOICE_LEVELS:
        raise RightsError(tr("„invoices“ ist „none“, „projects“ oder „all“."))
    base = current if not current.admin else DEFAULT
    return Rights(admin=False, all_projects=all_projects, project_ids=project_ids, invoices=invoices,
                  read_only=flag("read_only", base.read_only), manage_accounts=flag("manage_accounts", base.manage_accounts))


def check_grant(manager: Rights, target_before: Rights | None, target_after: Rights) -> None:
    """
    Ein Zugang ohne Admin, der Zugänge verwaltet: nur solche, die nicht mehr dürfen als er, und er
    gibt niemandem mehr, als er selbst hat - auch keinen Admin. Ein Admin darf alles.
    """
    if manager.admin:
        return
    if target_before is not None and not manager.covers(target_before):
        raise HttpError(403, tr("Diesen Zugang verwaltet nur, wer mindestens dieselben Rechte hat."))
    if not manager.covers(target_after):
        raise HttpError(403, tr("Mehr Rechte, als Sie selbst haben, können Sie nicht vergeben."))


def check_last_admin(access: PortalAccess, *, losing: bool, only_account_ok: bool = False) -> None:
    """Verliert der letzte aktive Portal-Admin der Organisation seine Rolle (herabstufen, sperren, löschen)? Dann nicht."""
    if not losing or not access.admin or not access.account.user.is_active:
        return
    subject, company = access.account.subject, access.account.company_id
    if has_admin(subject, company, besides=access.account):
        return
    if only_account_ok and not _accesses(subject, company).exclude(account=access.account).exists():
        return
    raise HttpError(400, tr("Der letzte Portal-Admin bleibt - erst einen anderen Zugang zum Admin machen."))


def save_rights(access: PortalAccess, rights: Rights) -> PortalAccess:
    for name, value in rights.fields().items():
        setattr(access, name, value)
    access.save()
    return access
