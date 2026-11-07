"""
Die Kundenkartei je Unternehmen (CRM 0.8, Core 1.3.5 Stufe 2) - gemeinsam oder getrennt.

**Datenmodell.** Jede Organisation gehoert dem Unternehmen, in dem sie angelegt wurde
(`Organization.company`, ihr *Eigentuemer*). Ihr Stand - Status, Quelle, zustaendig, Ansprechpartner,
zuletzt kontaktiert - steht fuer den Eigentuemer an ihr selbst, fuer jedes andere Unternehmen in
`OrganizationState` (eine Zeile je Organisation und Unternehmen, erst wenn es mit ihr zu tun hat).
Kontakte gehen mit ihrer Organisation; die Chronik gehoert dem Unternehmen, in dem sie
entstand. Beide Formen sind so **immer** gepflegt - der Schalter (`CrmSettings.customer_file`)
aendert nur, was man sieht, nie Daten:

- **getrennt:** jedes Unternehmen sieht nur seine Organisationen (samt Kontakten und Chronik);
  der Stand ist der des Eigentuemers. Zustaende anderer Unternehmen bleiben liegen.
- **gemeinsam:** jedes Unternehmen sieht alle Organisationen und Kontakte; die Chronik weiter
  nur die eigenen. Der Stand ist der des Unternehmens, in dem man arbeitet (`viewing_company`): das
  gewaehlte, unter „Alle“ das Haupt-Unternehmen - die Organisationsseite zeigt dort jedes einzeln.
  Ohne Zeile hat eine Organisation in einem Unternehmen keinen Status (`""`); ihren Ansprechpartner
  zeigt die Liste trotzdem - der des Eigentuemers, solange das Unternehmen keinen eigenen waehlt.

Zurueck zu „getrennt“ ist darum verlustfrei, und wieder „gemeinsam“ findet jeden Stand, wie er war.

**Wege.** `/api/db` liest, filtert und sortiert den Stand ueber berechnete Spalten (`compute`,
`Table.computed` im Core) und schreibt ueber `on_update` -> `write`. MCP, Anrufe, `public/` und der
Abgleich mit NocoDB gehen ueber dieselben Funktionen.
"""

from __future__ import annotations

import time

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import (
    Case, CharField, DateTimeField, Exists, F, IntegerField, OuterRef, Subquery, UUIDField, Value, When,
)
from django.db.models.functions import Coalesce
from ninja.errors import HttpError

from core.backend.database import companies
from core.backend.database.actor import current_actor
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

from .models import STATUSES, Activity, Contact, CrmSettings, Organization, OrganizationState

#: Der Stand einer Organisation je Unternehmen - an ihr (Eigentuemer) und in `OrganizationState`.
FIELDS = ("status", "source", "assigned_to_id", "contact_id", "last_contacted_at")
#: Ohne Zeile: kein Status - die Organisation ist in diesem Unternehmen nicht in der Pipeline.
EMPTY = {"status": "", "source": "", "assigned_to_id": None, "contact_id": None, "last_contacted_at": None}

SHARED, SEPARATE = CrmSettings.SHARED, CrmSettings.SEPARATE

# --- Der Schalter -------------------------------------------------------------------------------

#: `(wert, bis)` - eine Sekunde gemerkt: der Schalter wird bei jeder Abfrage gelesen.
_cached: tuple[str, float] | None = None


def mode() -> str:
    """`"shared"` (Vorgabe) oder `"separate"`."""
    global _cached
    now = time.monotonic()
    if _cached is not None and _cached[1] > now:
        return _cached[0]
    found = CrmSettings.objects.filter(pk=1).values_list("customer_file", flat=True).first() or SHARED
    _cached = (found, now + 1.0)
    return found


def forget() -> None:
    global _cached
    _cached = None


def shared() -> bool:
    return mode() == SHARED


def set_mode(value: str) -> str:
    if value not in (SHARED, SEPARATE):
        raise DataRuleError(tr("Die Kundenkartei ist gemeinsam (shared) oder getrennt (separate)."))
    settings = CrmSettings.load()
    settings.customer_file = value
    settings.save()
    forget()
    return value


# --- Wer welchen Stand sieht --------------------------------------------------------------------


def _signed_in(user) -> bool:
    return user is not None and getattr(user, "is_authenticated", False)


def viewing_company(user=None) -> str | None:
    """
    Das Unternehmen, dessen Stand dieses Konto sieht und schreibt - bei gemeinsamer Kartei das
    gewaehlte, unter „Alle“ das Haupt-Unternehmen. `None` bei getrennter Kartei und ohne Konto:
    dann gilt an jeder Organisation der Stand ihres Eigentuemers.
    """
    if not shared():
        return None
    user = user if user is not None else current_actor()
    if not _signed_in(user):
        return None
    try:
        visible = companies.visible_ids(user)
    except companies.CompanyRefused:
        return None
    if len(visible) == 1:
        return visible[0]
    home = companies.home_id(user)
    if home in visible:
        return home
    return visible[0] if visible else None


def target_company(owner_id, user=None) -> str:
    """Wessen Stand an einer Organisation (Eigentuemer `owner_id`) gelesen und geschrieben wird."""
    return viewing_company(user) or str(owner_id)


def company_for(organization_id, wanted=None) -> str | None:
    """
    Das Unternehmen eines Chronik-Eintrags (oder einer Wiedervorlage) an dieser Organisation: getrennt immer ihres;
    gemeinsam das genannte, sonst das, in dem geschrieben wird.
    """
    if organization_id is None:
        return wanted
    owner = Organization.objects.values_list("company_id", flat=True).filter(pk=organization_id).first()
    if owner is None:
        return wanted
    if not shared():
        return owner
    return wanted or target_company(owner)


# --- Eingrenzen (Core: `Table.company_filter`) ---------------------------------------------------


def organizations_filter(queryset, ids):
    """Gemeinsam: alle. Getrennt: die der Unternehmen `ids`."""
    return queryset if shared() else queryset.filter(company_id__in=ids)


def own_filter(queryset, ids):
    """Chronik, Wiedervorlagen, Zustaende: immer nur die eigenen - getrennt nur an eigenen Organisationen."""
    # Eine Organisation im Papierkorb (Core 1.3.8) nimmt Chronik und Wiedervorlagen aus der Sicht.
    queryset = queryset.filter(company_id__in=ids, organization__deleted_at__isnull=True)
    return queryset if shared() else queryset.filter(organization__company_id__in=ids)


# --- Lesen --------------------------------------------------------------------------------------


def state_of(org: Organization, company_id) -> dict:
    """Der Stand der Organisation in diesem Unternehmen - `EMPTY` ohne Zeile."""
    if str(company_id) == str(org.company_id):
        return {name: getattr(org, name) for name in FIELDS}
    found = OrganizationState.objects.filter(organization_id=org.pk, company_id=company_id).values(*FIELDS).first()
    return found or dict(EMPTY)


def states_of(org: Organization, company_ids) -> dict[str, dict]:
    """Je Unternehmen der Stand - in einer Abfrage."""
    rows = {str(r["company_id"]): r for r in OrganizationState.objects.filter(
        organization_id=org.pk, company_id__in=list(company_ids)).values("company_id", *FIELDS)}
    out = {}
    for company_id in company_ids:
        key = str(company_id)
        if key == str(org.company_id):
            out[key] = {name: getattr(org, name) for name in FIELDS}
        else:
            found = rows.get(key)
            out[key] = {name: found[name] for name in FIELDS} if found else dict(EMPTY)
    return out


def _user_pk_field():
    field = get_user_model()._meta.pk
    return UUIDField() if isinstance(field, UUIDField) else IntegerField()


def compute(user) -> dict:
    """
    Die berechneten Spalten von `crm_organizations` (`Table.computed`): der Stand im Unternehmen,
    in dem das Konto arbeitet. Getrennt (oder ohne Konto) schlicht die Felder des Eigentuemers.
    """
    company = viewing_company(user)
    contact = ("first_name", "last_name", "email", "role", "phone_country", "phone_area", "phone_number",
               "phone_extension")
    if company is None:
        out = {name: F(name) for name in FIELDS}
        out["assigned_to_username"] = Coalesce(F("assigned_to__username"), Value(""))
        for name in contact:
            out[f"contact_{name}"] = Coalesce(F(f"contact__{name}"), Value(""))
        return out

    state = OrganizationState.objects.filter(organization=OuterRef("pk"), company_id=company)

    def pick(own: str, other: str, output, default=None):
        expression = Case(When(company_id=company, then=F(own)), default=Subquery(state.values(other)[:1]),
                          output_field=output)
        return Coalesce(expression, Value(default), output_field=output) if default is not None else expression

    out = {
        "status": pick("status", "status", CharField(), ""),
        "source": pick("source", "source", CharField(), ""),
        "assigned_to_id": pick("assigned_to_id", "assigned_to_id", _user_pk_field()),
        "contact_id": pick("contact_id", "contact_id", UUIDField()),
        "last_contacted_at": pick("last_contacted_at", "last_contacted_at", DateTimeField()),
        "assigned_to_username": pick("assigned_to__username", "assigned_to__username", CharField(), ""),
    }
    # Ohne Zeile in diesem Unternehmen hat die Organisation keinen Stand - die Person aber bleibt dieselbe:
    # der Ansprechpartner faellt auf den des Eigentuemers zurueck, statt in der Liste leer zu sein.
    has_state = Exists(state)

    def person(own: str, output, default=None):
        expression = Case(When(company_id=company, then=F(own)),
                          When(has_state, then=Subquery(state.values(own)[:1])),
                          default=F(own), output_field=output)
        return Coalesce(expression, Value(default), output_field=output) if default is not None else expression

    out["contact_id"] = person("contact_id", UUIDField())
    for name in contact:
        out[f"contact_{name}"] = person(f"contact__{name}", CharField(), "")
    return out


# --- Schreiben ----------------------------------------------------------------------------------


def check_assignee(user_pk, company_id) -> None:
    """Zustaendig ist nur ein Konto des Teams dieses Unternehmens - nie ein Portal-Konto (Kunde)."""
    if user_pk is None:
        return
    if not companies.is_team_member(user_pk, [company_id]):
        raise DataRuleError(tr("Zuständig kann nur jemand aus dem Team des Unternehmens sein."))


def clean(org: Organization, values: dict, company_id=None) -> dict:
    """Die Werte eines Stands pruefen - wie das Modell es an der Organisation tut."""
    out = {}
    for name, value in values.items():
        if name not in FIELDS:
            continue
        if name == "status":
            if value not in dict(STATUSES):
                raise DataRuleError(tr("Unbekannter Status {status}.", status=repr(value)))
        elif name == "source":
            value = str(value or "").strip()[:100]
        elif name == "contact_id":
            value = value or None
            if value is not None and not Contact.objects.filter(pk=value, organization_id=org.pk).exists():
                raise DataRuleError(tr("Der Ansprechpartner gehört zu einer anderen Organisation."))
        elif name == "assigned_to_id":
            value = value or None
            if value is not None and not get_user_model().objects.filter(pk=value).exists():
                raise DataRuleError(tr("Dieses Konto gibt es nicht."))
            check_assignee(value, company_id or org.company_id)
        out[name] = value
    return out


def _value(value) -> str:
    return "" if value is None else str(value)


def write(org: Organization, company_id, values: dict, *, author=None) -> dict:
    """
    Den Stand der Organisation in einem Unternehmen setzen - auf jedem Weg gleich: Chronik, Signal
    `organization_status_changed`, Webhook. Fuer den Eigentuemer ueber `Organization.save()` (wie bisher);
    sonst in `OrganizationState`. Gibt zurueck, was sich geaendert hat (`{feld: [vorher, nachher]}`).
    """
    values = clean(org, values, company_id)
    if not values:
        return {}
    company_id = str(company_id)
    if company_id == str(org.company_id):
        changes = {name: [_value(getattr(org, name)), _value(value)] for name, value in values.items()
                   if _value(getattr(org, name)) != _value(value)}
        if changes:
            for name, value in values.items():
                setattr(org, name, value)
            # Nur diese Felder: „zuletzt kontaktiert“ setzt ein Anruf daneben mit `update()`.
            org.save(update_fields=[*values, "updated_at"])
        return changes

    from . import signals

    with transaction.atomic():
        state = OrganizationState.objects.select_for_update().filter(organization_id=org.pk,
                                                                      company_id=company_id).first()
        before = {name: getattr(state, name) for name in FIELDS} if state else dict(EMPTY)
        changes = {name: [_value(before[name]), _value(value)] for name, value in values.items()
                   if _value(before[name]) != _value(value)}
        if not changes:
            return {}
        if state is None:
            state = OrganizationState(organization_id=org.pk, company_id=company_id)
        for name, value in values.items():
            setattr(state, name, value)
        state.save()
        author = author if _signed_in(author) else current_actor()
        author = author if _signed_in(author) else None
        if not signals._importing.get():
            status = changes.get("status")
            if status:
                labels = dict(STATUSES)
                Activity.objects.create(
                    user=author, organization=org, company_id=company_id, kind=Activity.STATUS_CHANGE,
                    status_from=status[0], status_to=status[1],
                    summary=f"Status: {labels.get(status[0], status[0] or '–')} → {labels.get(status[1], status[1])}",
                )
                signals.status_changed(org.pk, company_id, status[0], status[1])
            other = {name: change for name, change in changes.items() if name not in ("status", "last_contacted_at")}
            if other:
                Activity.objects.create(user=author, organization=org, company_id=company_id, kind=Activity.CHANGE,
                                        changes=other, summary="Organisation geändert")
    return changes


def ensure(org_id, company_id) -> OrganizationState | None:
    """Die Zeile eines anderen Unternehmens anlegen, wenn es keine hat - `None` fuer den Eigentuemer."""
    owner = Organization.objects.values_list("company_id", flat=True).filter(pk=org_id).first()
    if owner is None or str(owner) == str(company_id):
        return None
    return OrganizationState.objects.get_or_create(organization_id=org_id, company_id=company_id)[0]


def on_update(org: Organization, values: dict, user) -> dict:
    """
    `Table.on_update` fuer `crm_organizations` (PATCH ueber `/api/db`): der Stand geht an das
    Unternehmen, in dem das Konto arbeitet - ist es nicht der Eigentuemer, in `OrganizationState`.
    Das Unternehmen einer Organisation wechselt nicht.
    """
    if "company_id" in values:
        if str(values.pop("company_id")) != str(org.company_id):
            raise HttpError(400, tr("Eine Organisation bleibt in dem Unternehmen, in dem sie angelegt wurde."))
    target = target_company(org.company_id, user)
    if target == str(org.company_id):
        if values.get("assigned_to_id"):
            try:
                check_assignee(values["assigned_to_id"], target)
            except DataRuleError as error:
                raise HttpError(400, str(error)) from error
        return values
    state = {name: values.pop(name) for name in FIELDS if name in values}
    if state:
        try:
            write(org, target, state, author=user)
        except DataRuleError as error:
            raise HttpError(400, str(error)) from error
    return values


def describe(org: Organization, user) -> dict:
    """Der Stand je Unternehmen, das das Konto sieht - fuer die Organisationsseite."""
    from core.backend.platform.models import Company

    if shared():
        ids = companies.visible_ids(user)
    else:
        ids = [str(org.company_id)]
    found = {str(c.pk): c for c in Company.objects.filter(pk__in=ids)}
    ids = [pk for pk in ids if pk in found]
    states = states_of(org, ids)
    users = dict(get_user_model().objects.filter(
        pk__in=[s["assigned_to_id"] for s in states.values() if s["assigned_to_id"]]).values_list("pk", "username"))
    out = []
    for pk in ids:
        state = states[pk]
        company = found[pk]
        out.append({
            "company_id": pk, "company_name": company.name, "company_short": company.short,
            "company_color": company.color, "owner": pk == str(org.company_id),
            "status": state["status"], "source": state["source"],
            "assigned_to_id": state["assigned_to_id"], "assigned_to_username": users.get(state["assigned_to_id"], ""),
            "contact_id": str(state["contact_id"]) if state["contact_id"] else None,
            "last_contacted_at": state["last_contacted_at"].isoformat() if state["last_contacted_at"] else None,
        })
    return {"customer_file": mode(), "viewing": viewing_company(user), "states": out}
