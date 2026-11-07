"""
Organisationen und Kontakte aus CSV, Excel oder vCard (CRM 0.8) - ueber den Import des Core
(`register_import`, `core/backend/platform/imports.py`).

Eine Zeile ist eine Organisation, auf Wunsch mit einem Ansprechpartner (Vor-, Nachname, E-Mail,
Telefon, Rolle) - so sehen Excel-Listen und Adressbuecher aus. Ohne Firmenname wird die Person selbst
die Organisation (wie „Lead als Person anlegen“).

- **Dubletten** wie in der Liste der Dubletten (`duplicates.py`): E-Mail, Name ohne Rechtsform, Domain,
  Telefon - unter dem, was das Konto sieht, und unter den Zeilen derselben Datei, die schon angelegt
  sind. Ab 40 Punkten gilt eine Zeile als Dublette.
- **Ergaenzen** (`update`) fuellt an der gefundenen Organisation nur leere Felder und legt den Kontakt
  an, wenn es ihn dort (E-Mail oder Name) noch nicht gibt; Status und Zustaendige bleiben.
- **Pruefungen** wie die API: Telefonnummern ueber `split_phone` (sonst Fehler der Zeile), Status nur
  bekannte (Schluessel oder Name), Zustaendige nur vorhandene Konten (Name oder E-Mail), Laengen wie
  am Modell; das Modell selbst wirft `DataRuleError`. Zusatzfelder prueft der Core.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

from django.db.models import Q

from core.backend.database import companies
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from core.backend.registry import ImportField, ImportTarget

from . import duplicates, states
from .models import STATUSES, Contact, Organization
from .phone import split_phone

ORG_TEXT = {"name": 200, "kind": 60, "industry": 100, "street": 200, "postal_code": 20, "city": 100,
            "country": 60, "website": 300}
CONTACT_TEXT = {"first_name": 100, "last_name": 100, "role": 100, "linkedin_url": 300}

FIELDS = (
    ImportField("name", "crm.field.name", aliases=("firma", "organisation", "organization", "company", "unternehmen",
                                                   "firmenname", "kunde", "account", "name")),
    ImportField("kind", "crm.field.kind", aliases=("art", "type", "typ", "rechtsform")),
    ImportField("industry", "crm.field.industry", aliases=("branche", "industry", "sektor")),
    ImportField("street", "crm.field.street", aliases=("strasse", "straße", "street", "adresse", "address",
                                                       "anschrift", "strasseundhausnummer")),
    ImportField("postal_code", "crm.field.postalCode", aliases=("plz", "postleitzahl", "zip", "zipcode",
                                                                "postalcode", "postcode")),
    ImportField("city", "crm.field.city", aliases=("ort", "stadt", "city", "town", "wohnort")),
    ImportField("country", "crm.field.country", aliases=("land", "country", "staat")),
    ImportField("website", "crm.field.website", aliases=("website", "webseite", "homepage", "url", "web", "internet")),
    ImportField("org_email", "crm.import.field.orgEmail", aliases=("emailfirma", "firmenemail", "companyemail",
                                                                    "emailorganisation", "emailzentrale")),
    ImportField("org_phone", "crm.import.field.orgPhone", aliases=("telefonfirma", "firmentelefon", "zentrale",
                                                                    "companyphone", "phonecompany")),
    ImportField("status", "crm.field.status", aliases=("status", "phase", "stage", "leadstatus")),
    ImportField("source", "crm.field.source", aliases=("quelle", "source", "herkunft", "leadquelle")),
    ImportField("assigned_to", "crm.field.assignedTo", aliases=("zustaendig", "zuständig", "zugeteiltan",
                                                                "owner", "betreuer", "assignedto", "vertrieb")),
    ImportField("notes", "crm.field.notes", aliases=("notiz", "notizen", "notes", "bemerkung", "kommentar",
                                                     "comment", "beschreibung")),
    ImportField("first_name", "crm.field.firstName", aliases=("vorname", "firstname", "givenname")),
    ImportField("last_name", "crm.field.lastName", aliases=("nachname", "lastname", "surname", "familienname",
                                                            "familyname")),
    ImportField("role", "crm.field.role", aliases=("rolle", "position", "funktion", "jobtitle", "titel", "title",
                                                   "role")),
    ImportField("email", "crm.field.email", aliases=("mail", "emailadresse", "emailaddress")),
    ImportField("phone", "crm.field.phone", aliases=("telefon", "tel", "mobil", "mobile", "handy", "telefonnummer",
                                                     "phonenumber")),
    ImportField("linkedin_url", "crm.field.linkedin", aliases=("linkedin", "linkedinurl", "linkedinprofil")),
)

#: Das Verzeichnis eines Laufs: Schluessel -> (Organisation, Name), einmal geladen (`session`).
_index: ContextVar[dict | None] = ContextVar("crm_import_index", default=None)


#: Englische Namen der Status, wie sie in Listen aus anderen Werkzeugen stehen.
ENGLISH = {"customer": "kunde", "client": "kunde", "won": "kunde", "partner": "partner", "supplier": "partner",
           "unqualified": "unqualifiziert", "lost": "unqualifiziert", "churned": "gekuendigt",
           "cancelled": "gekuendigt", "duplicate": "doppelt", "invalid": "defekt", "new": "lead", "open": "lead"}


def _status(raw: str) -> str:
    text = raw.strip().lower()
    for key, label in STATUSES:
        if text in (key, label.lower()):
            return key
    if text in ENGLISH:
        return ENGLISH[text]
    raise DataRuleError(tr("Unbekannter Status {status}.", status=repr(raw)))


def _person(raw: str, user):
    """Ein Konto des Teams aus den Unternehmen des Importierenden - nie ein Portal-Konto (Kunde)."""
    found = companies.team_members_for(user).filter(Q(username__iexact=raw) | Q(email__iexact=raw)).first()
    if found is None:
        raise DataRuleError(tr("Kein Konto namens {username}.", username=raw))
    return found.pk


def _phone(raw: str, label: str) -> dict:
    if not raw:
        return {}
    parts = split_phone(raw)
    if parts is None:
        raise DataRuleError(tr("{label}: Telefonnummer nicht lesbar - bitte mit Vorwahl, z. B. +49 30 1234567.",
                               label=label))
    return parts


def prepare(values: dict, user) -> dict:
    org = {name: values.get(name, "").strip()[:limit] for name, limit in ORG_TEXT.items()}
    contact = {name: values.get(name, "").strip()[:limit] for name, limit in CONTACT_TEXT.items()}
    org["email"] = values.get("org_email", "").strip()[:254]
    contact["contact_email"] = values.get("email", "").strip()[:254]
    org_phone, person_phone = values.get("org_phone", ""), values.get("phone", "")
    if not (contact["first_name"] or contact["last_name"]):
        # Eine Liste von Firmen ohne Personen: E-Mail und Telefon gehoeren der Organisation.
        org["email"] = org["email"] or contact["contact_email"]
        contact["contact_email"] = "" if org["email"] == contact["contact_email"] else contact["contact_email"]
        org_phone, person_phone = org_phone or person_phone, "" if not org_phone else person_phone
    if not org["name"]:
        org["name"] = " ".join(p for p in (contact["first_name"], contact["last_name"]) if p)[:200]
    if not org["name"]:
        raise DataRuleError(tr("Name der Organisation oder der Person fehlt."))
    for value in (org["email"], contact["contact_email"]):
        if value and "@" not in value:
            raise DataRuleError(tr("E-Mail-Adresse ungültig: {value}", value=value))
    return {
        "org": org, "org_phone": _phone(org_phone, tr("Telefon der Organisation")),
        "contact": contact, "contact_phone": _phone(person_phone, tr("Telefon")),
        "status": _status(values["status"]) if values.get("status") else "",
        "source": values.get("source", "").strip()[:100],
        "assigned_to_id": _person(values["assigned_to"].strip(), user) if values.get("assigned_to") else None,
        "notes": values.get("notes", "").strip(),
    }


def _keys(prepared: dict) -> dict[str, set[str]]:
    org = {**prepared["org"], **prepared["org_phone"]}
    contact = {"email": prepared["contact"]["contact_email"], **prepared["contact_phone"]}
    return duplicates.keys_of(org, [contact])


def _remember(index: dict, keys: dict, pk: str, label: str) -> None:
    for kind, values in keys.items():
        for value in values:
            index.setdefault((kind, value), (pk, label))


@contextmanager
def session(user):
    """
    Das Verzeichnis der sichtbaren Organisationen einmal laden - nicht je Zeile. Der Lauf steht in
    `signals.importing()` (wie der Import aus NocoDB): keine Webhooks „angelegt“ und kein Eintrag
    „angelegt“ je Zeile - der Lauf selbst steht einmal im Ereignisspeicher (`core.import`).
    """
    from .signals import importing

    orgs, contacts = duplicates._index(user)
    index: dict = {}
    for pk, row in orgs.items():
        _remember(index, duplicates.stored_keys(row, contacts.get(pk, [])), pk, f"{row['display_id']} {row['name']}")
    token = _index.set(index)
    try:
        with importing():
            yield
    finally:
        _index.reset(token)


def find(prepared: dict, user):
    index = _index.get()
    if index is None:
        with session(user):
            return find(prepared, user)
    scores: dict[str, int] = {}
    labels: dict[str, str] = {}
    for kind, values in _keys(prepared).items():
        hits = {index[(kind, v)] for v in values if (kind, v) in index}
        for pk, label in hits:
            scores[pk] = scores.get(pk, 0) + duplicates.POINTS[kind]
            labels[pk] = label
    best = max(scores, key=scores.get, default=None)
    if best is None or scores[best] < duplicates.THRESHOLD:
        return None
    return {"id": best, "label": labels[best], "score": min(100, scores[best])}


def _contact_fields(prepared: dict) -> dict:
    c = prepared["contact"]
    return {"first_name": c["first_name"], "last_name": c["last_name"], "role": c["role"], "email": c["contact_email"],
            "linkedin_url": c["linkedin_url"], **prepared["contact_phone"]}


def _has_contact(prepared: dict) -> bool:
    c = prepared["contact"]
    return bool(c["first_name"] or c["last_name"] or c["contact_email"])


def write(prepared: dict, user, existing):
    index = _index.get()
    if existing is not None:
        from core.backend.database.db_api import base_queryset
        from core.backend.registry import TABLES

        org = base_queryset(TABLES["crm_organizations"], user, write=True).filter(pk=existing).first()
        if org is None:
            raise DataRuleError(tr("Diese Organisation gibt es nicht."))
        changed = False
        for name, value in {**prepared["org"], **prepared["org_phone"]}.items():
            if value and not getattr(org, name) and not (name == "phone_country" and org.phone_number):
                setattr(org, name, value)
                changed = True
        if prepared["notes"] and prepared["notes"] not in (org.notes or ""):
            org.notes = f"{org.notes}\n\n{prepared['notes']}".strip()
            changed = True
        if prepared["source"] and not org.source and str(org.company_id) == states.viewing_company(user):
            org.source = prepared["source"]
            changed = True
        if changed:
            org.save()
        if _has_contact(prepared):
            c = prepared["contact"]
            known = Contact.objects.filter(organization=org)
            if c["contact_email"]:
                known = known.filter(email__iexact=c["contact_email"])
            else:
                known = known.filter(first_name__iexact=c["first_name"], last_name__iexact=c["last_name"])
            if not known.exists():
                Contact.objects.create(organization=org, user=user, **_contact_fields(prepared))
        if index is not None:
            _remember(index, _keys(prepared), str(org.pk), f"{org.display_id} {org.name}")
        return {"id": str(org.pk), "label": f"{org.display_id} {org.name}", "action": "updated"}

    owner = companies.creation_company(user)
    org = Organization.objects.create(
        user=user, company=owner, **prepared["org"], **prepared["org_phone"], notes=prepared["notes"],
        status=prepared["status"] or "lead", source=prepared["source"], assigned_to_id=prepared["assigned_to_id"],
    )
    if _has_contact(prepared):
        contact = Contact.objects.create(organization=org, user=user, **_contact_fields(prepared))
        org.contact = contact
        org.save(update_fields=["contact", "updated_at"])
    if index is not None:
        _remember(index, _keys(prepared), str(org.pk), f"{org.display_id} {org.name}")
    return {"id": str(org.pk), "label": f"{org.display_id} {org.name}", "action": "created"}


TARGET = ImportTarget(
    name="crm.organizations", module="crm", label="crm.import.title", table="crm_organizations",
    fields=FIELDS, prepare=prepare, find=find, write=write, session=session,
    duplicate_key="crm.import.duplicateKey",
)
