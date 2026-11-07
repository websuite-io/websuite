"""
Die öffentliche Schnittstelle des CRM für Python - und **nur** das.

Wer hier importiert, braucht `crm` in `depends_on` seiner `module.json`. Herausgegeben
werden Werte, keine Modelle: ein anderes Modul soll das CRM nicht an ihm vorbei ändern.
"""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Case, F, OuterRef, QuerySet, Subquery, Value, When
from django.db.models.functions import Coalesce

from core.backend.database.actor import acting_as
from modules.crm.backend.events import (
    organization_merge_check, organization_merged, organization_status_changed, record_changed,
)
from modules.crm.backend.mirror import mirror_module, mirrored_records, register_mirror
from modules.crm.backend.folders import organization_folder, register_folder_provider
from modules.crm.backend.takeover import (
    TakeoverError, TakeoverReport, UserFinder, as_date, as_int, as_moment, takeover_records, text as takeover_text,
    write_takeover_report,
)
from modules.crm.backend.models import (
    STATUSES, Activity, CallType, Contact, LeadAlias, Organization, OrganizationState,
)
from modules.crm.backend.numbers import (
    Plan as RenumberPlan,
    RenumberError,
    number_free,
    organization_renumbered,
    plan as plan_organization_numbers,
    renumber as renumber_organizations,
    renumbered_at as organizations_renumbered_at,
    replace_prefix as replace_number_prefix,
)
from modules.crm.backend.phone import split_phone
from modules.crm.backend.rollup import external_rows, org_values as combine_people
from modules.crm.backend.signals import importing
from modules.crm.backend import states as _states
from core.backend.i18n import tr

__all__ = [
    "CUSTOMER_STATUSES", "ORGANIZATION_STATUSES", "set_organization_status", "write_organization_state",
    "organization_summary", "set_organization_attributes", "organization_by_external_value",
    "external_value_of_organization",
    # Seit CRM 0.9 ohne Leads: die Organisation zu einer alten Lead-Kennung (`LeadAlias`), das Formular und
    # die Ergebnisse je Organisation, die NocoDB-Zeilen an der Organisation und die Regel, nach der mehrere
    # Personen (NocoDB: eine Zeile je Person) zu einer Organisation zusammengehen (`combine_people`).
    "organization_for_lead", "organization_from_form", "organization_outcomes", "external_rows", "combine_people",
    # Fuer Erweiterungen, die das CRM in ein anderes System spiegeln (CRM 0.6):
    "changed_records", "record_changed", "record_export",
    # Statuswechsel einer Organisation, etwa um ihn zurueckzuschreiben (CRM 0.9, statt `lead_status_changed`):
    "organization_status_changed",
    # Fuer Erweiterungen, die viel ins CRM schreiben (der Import aus NocoDB, `crm.nocodb`): die
    # Modelle, `importing()` (die Chronik schreibt dann kein „angelegt“) und `split_phone`.
    "Activity", "Contact", "Organization", "importing", "split_phone",
    # Fuer die Anrufe (`crm.anrufe`): die Anrufarten. Die Tabelle bleibt im Modul, weil
    # `Activity.call_type` auf sie zeigt; die Erweiterung bringt Endpunkte und Oberflaeche.
    "CallType",
    # Nummern nach dem ID-Schema (CRM 0.7): eine Nummer beim Anlegen mitgeben
    # (`organization_number_free`, dann `Organization(number=…)`), und einmal umstellen
    # (`renumber_organizations`). Wer Nummern einer Organisation gespeichert hat, hoert auf
    # `organization_renumbered` und schreibt sie mit `replace_number_prefix` um.
    "organization_number_free", "organization_renumbered", "replace_number_prefix", "plan_organization_numbers",
    "renumber_organizations", "organizations_renumbered_at", "RenumberError", "RenumberPlan",
    # Gespiegelte Tabellen (Nummern Stufe 4): `crm.nocodb` meldet ihren Spiegel an
    # (`register_mirror`), die Uebernahmen der anderen Module lesen ihn (`mirrored_records`).
    "register_mirror", "mirrored_records", "mirror_module",
    # Der Ordner einer Organisation in Nextcloud (CRM 0.7): `crm.nextcloud` meldet sich an
    # (`register_folder_provider`), die Tickets legen dort Anhaenge ab (`organization_folder`).
    "register_folder_provider", "organization_folder",
    "organization_by_number", "OrganizationFinder", "contact_by_name",
    # ... und was die Übernahmen gemeinsam haben (`takeover.py`): Bericht, Werte, Konten nach Namen.
    "TakeoverError", "TakeoverReport", "UserFinder", "as_date", "as_int", "as_moment", "takeover_records",
    "takeover_text", "write_takeover_report",
    # Fuer Erweiterungen, die eine Organisation fuer das Team zusammenfassen (die KI, `crm.ki`):
    "organization_brief",
    # Fuer das Kunden-Portal (0.5): jeder Zugang ist ein Kontakt seiner Organisation.
    "contact_for_portal",
    # Ticket 0.7: in welcher Sprache Mails an einen Kontakt gehen (`de`, `en` oder leer).
    "contact_language",
    # ... und wen eine Einladung ins Portal vorschlägt (Kunden-Portal 0.5, Stufe 2).
    "organization_addressee",
    # Mehrere Unternehmen (CRM 0.8): der Stand je Unternehmen, was ein Konto sieht, die Kartei.
    "organization_state", "state_company", "customer_file_shared", "visible_organizations",
    # ... und fuer Tickets, Projekte, Leistungen, Kampagnen (Core 1.3.5, Stufe 3): zu welchem Unternehmen
    # eine Organisation gehoert, und ob eine Zeile eines Unternehmens an ihr haengen darf.
    "organization_company", "organization_fits_company",
    # Dubletten zusammenfuehren (CRM 0.8): das Signal danach und die Organisation zu einer alten Kennung.
    # Fremdschluessel auf die Organisation schreibt das CRM selbst um - das Signal ist fuer alles andere.
    "organization_merged", "resolve_organization",
    # ... und die Frage davor (Vorschau und Lauf): was ein Modul mitzieht, was verloren ginge, was Kunden
    # im Portal danach sehen (`events.organization_merge_check`).
    "organization_merge_check",
]

#: Die Status einer Organisation - Wert und Name, in der Reihenfolge der Pipeline („lead“ zuerst).
ORGANIZATION_STATUSES = tuple(STATUSES)

#: Wer Kunde ist oder war - `gekuendigt` war einmal einer.
CUSTOMER_STATUSES = ("kunde", "gekuendigt")


def organization_summary(organization_id, company_id=None) -> dict | None:
    """
    Name, Kennung und Status einer Organisation - `None`, wenn es sie nicht gibt. Der Status ist der
    des Unternehmens `company_id`, ohne den ihres Eigentuemers (`company_id` im Ergebnis, CRM 0.8).
    """
    try:
        org = Organization.objects.filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        return None
    if org is None:
        return None
    status = _states.state_of(org, company_id)["status"] if company_id else org.status
    return {"id": str(org.id), "name": org.name, "display_id": org.display_id, "status": status,
            "company_id": str(org.company_id)}


def customer_file_shared() -> bool:
    """Fuehrt das Team die Kundenkartei gemeinsam (CRM 0.8)? Sonst sieht jedes Unternehmen nur seine."""
    return _states.shared()


def organization_company(organization_id) -> str | None:
    """Der Eigentuemer einer Organisation (CRM 0.8) - das Unternehmen, in dem sie angelegt wurde. `None`, wenn es sie nicht gibt."""
    if not organization_id:
        return None
    try:
        # `all_objects`: auch eine Organisation im Papierkorb (Core 1.3.8) hat ihr Unternehmen - ein Ticket an
        # ihr bleibt speicherbar. Neue Verweise auf sie verhindert die Pruefung der Verweise (`/api/db`).
        owner = Organization.all_objects.filter(pk=organization_id).values_list("company_id", flat=True).first()
    except (ValueError, ValidationError):
        return None
    return str(owner) if owner else None


def organization_fits_company(organization_id, company_id) -> bool:
    """
    Darf eine Zeile des Unternehmens `company_id` (Ticket, Projekt, Leistung) an dieser Organisation
    haengen (Core 1.3.5, Stufe 3)? Bei gemeinsamer Kundenkartei jede, die es gibt; bei getrennter nur
    eine des eigenen Unternehmens. Ohne Organisation ja.
    """
    if not organization_id:
        return True
    owner = organization_company(organization_id)
    if owner is None:
        return False
    return _states.shared() or owner == str(company_id)


def state_company(organization_id, user=None) -> str | None:
    """
    Wessen Stand ein Konto an dieser Organisation sieht und schreibt (CRM 0.8): bei gemeinsamer Kartei
    das Unternehmen, in dem es arbeitet, sonst der Eigentuemer. `None`, wenn es sie nicht gibt.
    """
    try:
        owner = Organization.objects.filter(pk=organization_id).values_list("company_id", flat=True).first()
    except (ValueError, ValidationError):
        return None
    return _states.target_company(owner, user) if owner else None


def organization_state(organization_id, company_id=None) -> dict | None:
    """
    Der Stand einer Organisation in einem Unternehmen (CRM 0.8): `status` (leer: dort ohne Status),
    `source`, `assigned_to_id`, `contact_id`, `last_contacted_at`, `company_id`. Ohne `company_id` der
    des Unternehmens, in dem gerade geschrieben wird. `None`, wenn es sie nicht gibt.
    """
    try:
        org = Organization.objects.filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        return None
    if org is None:
        return None
    company_id = str(company_id or _states.target_company(org.company_id))
    state = _states.state_of(org, company_id)
    return {**state, "contact_id": str(state["contact_id"]) if state["contact_id"] else None, "company_id": company_id}


def _table(name: str):
    from core.backend.registry import TABLES

    return TABLES[name]


def visible_organizations(user):
    """
    Die Organisationen, die dieses Konto sieht (CRM 0.8) - eine Abfrage, dieselbe Grenze wie `/api/db`
    (getrennte Kartei: nur die seiner Unternehmen). Fuer Erweiterungen, die nach einer Kennung suchen.
    """
    from core.backend.database.db_api import base_queryset

    return base_queryset(_table("crm_organizations"), user)


def contact_language(contact_id) -> str:
    """Die Sprache, die am Kontakt eingestellt ist (`de`, `en`) - leer ohne Angabe oder ohne Kontakt."""
    if not contact_id:
        return ""
    try:
        return Contact.objects.filter(pk=contact_id).values_list("language", flat=True).first() or ""
    except (ValueError, ValidationError):
        return ""


def contact_for_portal(organization_id, *, email: str, first_name: str = "", last_name: str = "", user=None,
                       reuse: bool = True, confirmed: bool = True) -> str | None:
    """
    Der Kontakt zu einem Portal-Zugang (Kunden-Portal 0.5): ein Kontakt **dieser** Organisation mit
    derselben E-Mail - sonst ein neuer an ihr. Kontakte anderer Organisationen bleiben unberührt, auch
    wenn sie dieselbe Adresse haben. `None`, wenn es die Organisation nicht gibt oder die Adresse fehlt.
    `user`: wer ihn anlegt (Chronik). `reuse=False`: immer ein neuer Kontakt. `confirmed=False`
    (Kunden-Portal 1.0): niemand hat die Adresse bestätigt - der neue Kontakt steht als „unbestätigt“
    (`Contact.email_unconfirmed`) und ordnet keine Mail und kein Formular zu, bis das Team sie bestätigt.
    """
    email = (email or "").strip()[:254]
    if not email or "@" not in email:
        return None
    try:
        org = Organization.objects.filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        return None
    if org is None:
        return None
    found = Contact.objects.filter(organization=org, email__iexact=email).order_by("created_at").first() if reuse else None
    if found is not None:
        return str(found.id)
    with transaction.atomic(), acting_as(user):
        contact = Contact.objects.create(organization=org, user=user, email=email, email_unconfirmed=not confirmed,
                                         first_name=(first_name or "").strip()[:100],
                                         last_name=(last_name or "").strip()[:100])
    return str(contact.id)


def organization_addressee(organization_id) -> dict | None:
    """
    Wen man an einer Organisation anschreibt (Kunden-Portal 0.5, Stufe 2: Vorschlag für den
    Einladungslink): der Ansprechpartner, wenn er eine E-Mail hat, sonst die E-Mail der Organisation.
    `{"email", "first_name", "last_name", "contact_id"}` - `None`, wenn es die Organisation nicht gibt.
    Nur zum Vorbelegen; wer das CRM nicht sieht, bekommt es nicht (prüft der Aufrufer).
    """
    try:
        org = Organization.objects.select_related("contact").filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        return None
    if org is None:
        return None
    contact = org.contact if org.contact_id and str(org.contact.organization_id) == str(org.pk) else None
    if contact is not None and contact.email:
        return {"email": contact.email, "first_name": contact.first_name, "last_name": contact.last_name,
                "contact_id": str(contact.id)}
    return {"email": org.email or "", "first_name": "", "last_name": "", "contact_id": ""}


#: Was aus der Chronik in `organization_brief` kommt - Gespraeche, keine Statuswechsel und Aenderungen.
BRIEF_KINDS = (Activity.CALL, Activity.EMAIL, Activity.NOTE)


def organization_brief(organization_id, *, activities: int = 10, notes_length: int = 1000) -> dict | None:
    """
    Eine Organisation, wie das Team sie liest - `None`, wenn es sie nicht gibt. Ob das Konto das
    CRM sehen darf, prueft der Aufrufer (`is_allowed`).

    Nur, was zum Schreiben hilft: Name, Status, Art, Branche, Ort, der Ansprechpartner und die
    Kontakte mit Rolle (ohne Telefon und E-Mail) und die letzten `activities` Gespraeche der Chronik
    (Anruf, E-Mail, Notiz; neueste zuerst, Notizen gekuerzt auf `notes_length` Zeichen).
    """
    try:
        org = Organization.objects.select_related("contact").filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        return None
    if org is None:
        return None

    def person(contact) -> dict:
        return {"name": " ".join(p for p in (contact.first_name, contact.last_name) if p), "role": contact.role}

    # Der Stand und die Gespraeche des Unternehmens, in dem gerade geschrieben wird (CRM 0.8).
    company = _states.target_company(org.company_id)
    state = _states.state_of(org, company)
    contact = Contact.objects.filter(pk=state["contact_id"]).first() if state["contact_id"] else None
    entries = org.activities.filter(kind__in=BRIEF_KINDS, company_id=company).order_by("-occurred_at")[:activities]
    return {
        "id": str(org.id), "name": org.name, "display_id": org.display_id, "status": state["status"],
        "status_label": dict(STATUSES).get(state["status"], state["status"]), "kind": org.kind,
        "industry": org.industry, "city": org.city, "contact": person(contact) if contact else None,
        "contacts": [person(c) for c in org.contacts.all()[:20]],
        "activities": [{"kind": a.kind, "kind_label": dict(Activity.KINDS).get(a.kind, a.kind),
                        "occurred_at": a.occurred_at.isoformat(), "summary": a.summary,
                        "notes": a.notes[:notes_length]} for a in entries],
    }


def organization_for_lead(lead_id) -> str | None:
    """
    Die Organisation zu einer alten Lead-Kennung (`LeadAlias`, seit CRM 0.9 gibt es keine Leads mehr) -
    fuer Links, Webhook-Empfaenger und Verweise anderer Module von frueher. Ging die Organisation
    seitdem in einer anderen auf, die, die blieb. `None`, wenn keine oder die Kennung kaputt ist.
    """
    if not lead_id:
        return None
    try:
        found = LeadAlias.objects.filter(lead_id=lead_id).values_list("organization_id", flat=True).first()
    except (ValueError, ValidationError):
        return None
    return resolve_organization(found) if found else None


def resolve_organization(organization_id) -> str | None:
    """
    Die Organisation zu einer Kennung - auch zu einer, die beim Zusammenfuehren in einer anderen
    aufging (`OrganizationAlias`, CRM 0.8). `None`, wenn es keine gibt oder die Kennung kaputt ist.
    """
    if not organization_id:
        return None
    from modules.crm.backend.merge import resolve

    try:
        return resolve(organization_id)
    except (ValueError, ValidationError):
        return None


def organization_number_free(number) -> bool:
    """Ist `O{number}` noch frei? Fuer den Import, der eine Nummer mitgeben will (die KontaktID)."""
    try:
        number = int(number)
    except (TypeError, ValueError):
        return False
    return number_free(number)


def set_organization_status(organization_id, status: str, company=None) -> bool:
    """
    Den Status einer Organisation setzen - mit einem Eintrag in ihrer Chronik, Signal
    `organization_status_changed` (NocoDB schreibt zurueck) und Webhook. `True`, wenn er sich geaendert hat.

    `company` (CRM 0.8): in welchem Unternehmen - ohne das, in dem gerade geschrieben wird (ohne
    Anfrage: ihr Eigentuemer). Bei getrennter Kartei zaehlt nur der Eigentuemer.
    """
    if status not in dict(STATUSES):
        raise ValueError(tr("Unbekannter Status {status}.", status=repr(status)))
    try:
        org = Organization.objects.filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        return False
    if org is None:
        return False
    target = str(company) if company and _states.shared() else _states.target_company(org.company_id)
    return bool(_states.write(org, target, {"status": status}))


def write_organization_state(organization_id, values: dict, company=None) -> dict:
    """
    Den Stand einer Organisation setzen - `status`, `source`, `assigned_to_id`, `contact_id`,
    `last_contacted_at` -, auf demselben Weg wie die Oberflaeche (`states.write`: Pruefung, Chronik,
    Signal, Webhook). Fuer den Abgleich mit NocoDB (CRM 0.9, statt den Lead zu speichern): in
    `importing()` ohne Signal und Webhook. `company` wie bei `set_organization_status`. Gibt zurueck,
    was sich geaendert hat (`{feld: [vorher, nachher]}`); `{}`, wenn es sie nicht gibt.
    """
    try:
        org = Organization.objects.filter(pk=organization_id).first()
    except (ValueError, ValidationError):
        return {}
    if org is None:
        return {}
    target = str(company) if company and _states.shared() else _states.target_company(org.company_id)
    return _states.write(org, target, values)


def contact_by_email(email: str) -> dict | None:
    """
    Wem eine E-Mail-Adresse gehoert: `{"organization_id", "contact_id"}` - zuerst ein Kontakt,
    sonst eine Organisation mit dieser Adresse (`contact_id` dann leer). `None`, wenn niemand - und
    ebenso, wenn die Adresse an mehr als einer Organisation steht: dann ordnet ein Mensch zu. Sonst
    entschiede die Sortierung, und wer eine fremde Adresse an seiner Organisation eintraegt (etwa ein
    Portal-Zugang), bekaeme Mails, die einer anderen gehoeren. Unbestaetigte Adressen
    (`Contact.email_unconfirmed`, aus dem Portal) zaehlen gar nicht - sonst bekaeme, wer eine fremde
    Adresse an seiner Organisation eintraegt, die Mails dieser Adresse, solange sie sonst niemand hat.
    """
    email = (email or "").strip()
    if not email or "@" not in email:
        return None
    contacts = list(Contact.objects.filter(email__iexact=email, email_unconfirmed=False).order_by("created_at")
                    .values("id", "organization_id")[:50])
    organizations = list(Organization.objects.filter(email__iexact=email).values_list("id", flat=True)[:50])
    owners = {str(c["organization_id"]) for c in contacts} | {str(pk) for pk in organizations}
    if len(owners) != 1:
        return None
    if contacts:
        return {"organization_id": str(contacts[0]["organization_id"]), "contact_id": str(contacts[0]["id"])}
    return {"organization_id": str(organizations[0]), "contact_id": ""}


def organization_from_form(*, user, first_name="", last_name="", company="", email="", phone="", role="",
                           message="", source="", note_title="Formular", company_id=None) -> dict:
    """
    Eine Anfrage aus einem Formular (Kampagnen: OpnForm) - an der **Organisation**. Gibt es einen
    Kontakt mit dieser E-Mail, gehoert die Anfrage zu seiner Organisation und bekommt eine Notiz mit
    der Nachricht. Sonst: Organisation finden (gleicher Name) oder anlegen, Kontakt anlegen; eine neue
    Organisation steht auf „Lead“, mit der Quelle und dem Kontakt als Ansprechpartner.

    `user` steht als „angelegt von“ und als Autor in der Chronik. Rueckgabe: `{"organization_id",
    "contact_id", "created"}` - `created`: die Person ist neu, nicht eine bekannte, die noch einmal
    schrieb. Seit CRM 0.9 ohne Lead (vorher `lead_id` und ein Lead je Person).

    `company_id` (CRM 0.8): das Unternehmen des Formulars - ohne das erste. Bei getrennter Kartei werden
    Kontakt und Organisation nur in ihm gesucht und angelegt; bei gemeinsamer bekommt eine Organisation
    eines anderen Unternehmens hier einen Stand („Lead“), wenn sie noch keinen hat.
    """
    from core.backend.database.companies import first_company

    first, last = first_name.strip()[:100], last_name.strip()[:100]
    email = email.strip()[:254]
    company = company.strip()[:200] or " ".join(p for p in (first, last) if p) or email
    source = source.strip()[:100]
    if not (first or last or email):
        raise ValueError(tr("Weder Name noch E-Mail im Formular."))
    owner = str(company_id or first_company().pk)
    contacts, organizations = Contact.objects.all(), Organization.objects.all()
    if not _states.shared():
        contacts, organizations = contacts.filter(company_id=owner), organizations.filter(company_id=owner)
    with transaction.atomic(), acting_as(user):
        # Eine unbestaetigte Adresse (aus dem Portal) ordnet keine Anfrage zu - wie `contact_by_email`.
        contact = (contacts.filter(email__iexact=email, email_unconfirmed=False).order_by("-created_at").first()
                   if email else None)
        created = contact is None
        if contact is None:
            org = organizations.filter(name__iexact=company).first()
            new_org = org is None
            if new_org:
                org = Organization.objects.create(name=company, user=user, company_id=owner, source=source)
            contact = Contact.objects.create(
                organization=org, user=user, first_name=first, last_name=last, role=role.strip()[:100],
                email=email, **(split_phone(phone) or {}),
            )
            if new_org:
                # Der Ansprechpartner einer eben angelegten Organisation ist keine Aenderung fuer die Chronik.
                Organization.objects.filter(pk=org.pk).update(contact=contact)
                org.contact = contact
            state = _states.state_of(org, owner)
            wanted = {}
            if not state["status"]:
                wanted["status"] = "lead"
            if source and not state["source"]:
                wanted["source"] = source
            if not state["contact_id"]:
                wanted["contact_id"] = contact.pk
            if wanted:
                _states.write(org, owner, wanted, author=user)
        org = contact.organization
        text = message.strip()
        if text or not created:
            Activity.objects.create(
                organization=org, contact=contact, user=user, kind=Activity.NOTE, company_id=owner,
                summary=note_title[:300], notes=text,
            )
    return {"organization_id": str(org.pk), "contact_id": str(contact.pk), "created": created}


def organization_outcomes(organization_ids, company_id=None) -> dict[str, dict]:
    """
    Was aus Organisationen geworden ist: `{organization_id: {"status", "appointment", "customer"}}`.
    `appointment`: ein Anruf an ihr hatte das Ergebnis „Termin“; `customer`: ihr Status ist einer
    aus `CUSTOMER_STATUSES`. Unbekannte Kennungen fehlen. `company_id` (CRM 0.8): Status und Anrufe
    dieses Unternehmens - ohne der Stand des Eigentuemers und alle Anrufe.

    `organization_ids` darf statt einer Liste eine Abfrage sein, die Kennungen liefert
    (`Attribution.objects.filter(...).values("organization_id")`) - dann bleibt sie eine Unterabfrage
    in der Datenbank (Leistungstest 30.10.2026: 50 000 Kennungen als Liste kosteten rund 850 ms, fast
    alles im Aufbereiten der Parameter). Status und Stand im Unternehmen kommen in einer
    Abfrage (`Subquery`), die Termine in einer zweiten.
    """
    if isinstance(organization_ids, QuerySet):
        ids = organization_ids
    else:
        ids = [str(i) for i in organization_ids if i]
        if not ids:
            return {}
    try:
        calls = Activity.objects.filter(organization_id__in=ids, appointment=True)
        status = F("status")
        if company_id:
            calls = calls.filter(company_id=company_id)
            other = OrganizationState.objects.filter(organization_id=OuterRef("pk"), company_id=company_id)
            status = Case(When(company_id=company_id, then=F("status")),
                          default=Coalesce(Subquery(other.values("status")[:1]), Value("")))
        rows = list(Organization.objects.filter(pk__in=ids).order_by()
                    .annotate(outcome_status=status).values_list("pk", "outcome_status"))
        with_appointment = {str(pk) for pk in calls.order_by().values_list("organization_id", flat=True).distinct()}
    except (ValueError, ValidationError):
        return {}
    return {str(pk): {"status": status, "appointment": str(pk) in with_appointment,
                      "customer": status in CUSTOMER_STATUSES} for pk, status in rows}


def _module_key(module: str) -> str:
    if not module or "." in module:
        raise ValueError(tr("Ungueltiger Modulname {module}.", module=repr(module)))
    return module


def set_organization_attributes(organization_id, module: str, values: dict) -> bool:
    """
    Merkmale eines Moduls an der Organisation setzen - als `<modul>.<name>` in
    `Organization.attributes`, damit die Liste (`crm.organizations`) sie zeigen und filtern kann.
    `None` oder leer entfernt einen Schluessel. Ohne Signale und Chronik: es ist kein Bearbeiten durch
    einen Menschen. Abweichende Werte frueherer Leads (`merged`) bleiben stehen. `False`, wenn es die
    Organisation nicht gibt.
    """
    _module_key(module)
    with transaction.atomic():
        try:
            org = Organization.objects.select_for_update().filter(pk=organization_id).only("attributes").first()
        except (ValueError, ValidationError):
            return False
        if org is None:
            return False
        attributes = dict(org.attributes or {})
        for name, value in values.items():
            key = f"{module}.{name}"
            if value in (None, ""):
                attributes.pop(key, None)
            else:
                attributes[key] = str(value)[:300]
        Organization.objects.filter(pk=org.pk).update(attributes=attributes)
    return True


def organization_by_external_value(key: str, value: str) -> str | None:
    """
    Die Organisation, in deren NocoDB-Zeilen (`Organization.external_data`) ein Feld diesen Wert hat
    (ohne Gross/Klein) - etwa `Organisations-URL` = `beispiel-gmbh-10012`. `None`, wenn keine oder
    der Wert leer ist. Gesucht wird Zeile fuer Zeile (`rows.0`, `rows.1` …), solange eine
    Organisation so viele hat.
    """
    if not key or not value or "__" in key:
        return None
    index = 0
    while Organization.objects.filter(**{f"external_data__rows__{index}__isnull": False}).exists():
        found = Organization.objects.filter(**{f"external_data__rows__{index}__{key}__iexact": value}) \
            .order_by("number").values_list("pk", flat=True).first()
        if found:
            return str(found)
        index += 1
    return None


def external_value_of_organization(organization_id, key: str) -> str:
    """Der Wert eines Felds aus NocoDB an der Organisation - der erste ihrer Zeilen, der ihn hat - oder leer."""
    if not key:
        return ""
    try:
        data = Organization.objects.filter(pk=organization_id).values_list("external_data", flat=True).first()
    except (ValueError, ValidationError):
        return ""
    for row in external_rows(data):
        value = row.get(key)
        if value:
            return str(value)
    return ""


# --- Fuer Erweiterungen, die das CRM in ein anderes System spiegeln (CRM 0.6) ---------

_MODELS = {"organization": Organization, "contact": Contact, "activity": Activity}
#: Aktivitaeten, die Menschen schreiben - nur die gibt `changed_records("activity")` heraus.
_WRITTEN = (Activity.CALL, Activity.EMAIL, Activity.NOTE)


def _phone(record) -> str:
    """Die Nummer international und ohne Leerzeichen (`+49301234567`), die Durchwahl mit `-` - leer, wenn
    die Teile nicht stimmen. Nicht der `tel:`-Link: andere Systeme wollen eine Nummer."""
    link = record.phone_dial
    if not link:
        return ""
    number, _, extension = link.removeprefix("tel:").partition(";ext=")
    return f"{number}-{extension}" if extension else number


def _export(kind: str, record) -> dict:
    base = {"id": str(record.pk), "kind": kind, "updated_at": record.updated_at.isoformat(),
            "display_id": getattr(record, "display_id", "")}
    if kind == "organization":
        # Seit CRM 0.9 mit dem Stand des Eigentuemers (statt am Lead): Status, Ansprechpartner, zustaendig.
        return {**base, "name": record.name, "website": record.website, "email": record.email,
                "industry": record.industry, "street": record.street, "postal_code": record.postal_code,
                "city": record.city, "country": record.country, "phone": _phone(record),
                "status": record.status, "source": record.source,
                "contact_id": str(record.contact_id) if record.contact_id else None,
                "assigned_to_email": record.assigned_to.email if record.assigned_to_id else ""}
    if kind == "contact":
        return {**base, "organization_id": str(record.organization_id), "first_name": record.first_name,
                "last_name": record.last_name, "role": record.role, "email": record.email, "phone": _phone(record)}
    if kind == "activity":
        author = (record.user.get_full_name() or record.user.get_username()) if record.user_id else ""
        return {**base, "organization_id": str(record.organization_id), "type": record.kind,
                "occurred_at": record.occurred_at.isoformat(), "summary": record.summary, "notes": record.notes,
                "reached": record.reached, "not_reached_reason": record.not_reached_reason,
                "call_type": record.call_type_name, "appointment": record.appointment,
                "duration_seconds": record.duration_seconds, "script": record.script_title,
                "outcomes": list(record.outcomes or []), "author": author}
    raise ValueError(kind)


def record_export(kind: str, record_id) -> dict | None:
    """Eine Organisation, ein Kontakt oder eine Aktivitaet (Anruf, E-Mail, Notiz) als `dict` - `None`, wenn
    es sie nicht gibt."""
    model = _MODELS[kind]
    try:
        query = model.objects.filter(pk=record_id)
        if kind == "activity":
            query = query.filter(kind__in=_WRITTEN).select_related("user")
        record = (query.select_related("assigned_to") if kind == "organization" else query).first()
    except (ValueError, ValidationError):
        return None
    return _export(kind, record) if record is not None else None


def changed_records(kind: str, since=None, limit: int = 200) -> list[dict]:
    """Was seit `since` (`updated_at`) geaendert wurde, aelteste zuerst - fuer einen Abgleich in Stuecken."""
    query = _MODELS[kind].objects.all()
    if kind == "organization":
        query = query.select_related("assigned_to")
    if kind == "activity":
        query = query.filter(kind__in=_WRITTEN).select_related("user")
    if since is not None:
        query = query.filter(updated_at__gt=since)
    return [_export(kind, record) for record in query.order_by("updated_at", "pk")[:limit]]


# --- Fuer Uebernahmen aus einem anderen System (Nummern Stufe 4) ------------------------


def organization_by_number(number) -> str | None:
    """Die Organisation `O{number}` (etwa die KontaktID aus NocoDB) - ihre Kennung oder `None`."""
    try:
        number = int(str(number).strip())
    except (TypeError, ValueError):
        return None
    found = Organization.objects.filter(number=number).values_list("pk", flat=True).first()
    return str(found) if found else None


def _plain(text: str) -> str:
    """Zum Vergleichen: klein, Satzzeichen als Leerzeichen (`ADS-Dorland` = `ADS Dorland`)."""
    return " ".join("".join(c if c.isalnum() else " " for c in (text or "").lower()).split())


def _person_names(name: str) -> set[str]:
    """`Wolf, Nelli` und `Nelli Wolf` - beide Schreibweisen, zum Vergleichen (`_plain`)."""
    text = " ".join((name or "").split())
    if not _plain(text):
        return set()
    names = {_plain(text)}
    if text.count(",") == 1:
        last, first = (part.strip() for part in text.split(","))
        if first and last:
            names.add(_plain(f"{first} {last}"))
    return names


class OrganizationFinder:
    """
    Organisationen nach Namen finden - fuer eine Uebernahme, die viele Zeilen nacheinander zuordnet
    (einmal gelesen, dann im Speicher). `find(name)` gibt `(kennung, wie)`: genau eine Organisation
    dieses Namens (`organization`), sonst genau eine, in der ein Kontakt so heisst (`contact`, auch
    `Nachname, Vorname`). Gross/Klein und Satzzeichen zaehlen nicht. Geraten wird nicht: zwei
    Treffer sind keiner (`ambiguous`), keiner ist `none`.
    """

    def __init__(self):
        self._orgs: dict[str, set[str]] = {}
        self._labels: dict[str, str] = {}
        for pk, name, display_id in Organization.objects.values_list("pk", "name", "display_id"):
            self._orgs.setdefault(_plain(name), set()).add(str(pk))
            self._labels[str(pk)] = f"{display_id} {name}"
        self._people: dict[str, set[str]] = {}
        for org, first, last in Contact.objects.values_list("organization_id", "first_name", "last_name"):
            key = _plain(f"{first} {last}")
            if key:
                self._people.setdefault(key, set()).add(str(org))

    def label(self, organization_id) -> str:
        """`O10017 Ludwig Energy` - fuer den Bericht."""
        return self._labels.get(str(organization_id), str(organization_id))

    def find(self, name: str) -> tuple[str | None, str]:
        names = _person_names(name)
        if not names:
            return None, "none"
        orgs = set().union(*(self._orgs.get(n, set()) for n in names))
        if len(orgs) == 1:
            return next(iter(orgs)), "organization"
        if orgs:
            return None, "ambiguous"
        people = set().union(*(self._people.get(n, set()) for n in names))
        if len(people) == 1:
            return next(iter(people)), "contact"
        return None, "ambiguous" if people else "none"


def contact_by_name(organization_id, name: str) -> str | None:
    """Der Kontakt dieser Organisation mit diesem Namen (Vor- und Nachname) - nur, wenn es genau einer ist."""
    names = _person_names(name)
    if not names or not organization_id:
        return None
    try:
        rows = Contact.objects.filter(organization_id=organization_id).values_list("pk", "first_name", "last_name")
        hits = [str(pk) for pk, f, last in rows if _plain(f"{f} {last}") in names]
    except (ValueError, ValidationError):
        return None
    return hits[0] if len(hits) == 1 else None
