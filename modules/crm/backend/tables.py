"""
Die Tabellen des CRM - alle **gemeinsam** (`scope="shared"`) und je Unternehmen (`company_scoped`,
CRM 0.8): welche Zeilen ein Unternehmen sieht, sagt `states.py` (`company_filter`) - die Kundenkartei
kann gemeinsam oder getrennt sein. Den Stand einer Organisation (Status, Quelle, zustaendig,
Ansprechpartner, zuletzt kontaktiert) rechnet `/api/db` je Anfrage fuer das Unternehmen aus, in dem das
Konto arbeitet (`computed`), und schreibt ihn dorthin (`on_update`).

Jedes angemeldete Konto sieht und bearbeitet alle Zeilen; `user_id` ist hier
„angelegt von" und laesst sich filtern statt dass es filtert. Was der Server
vergibt (`display_id`, Zeiten), ist nur lesbar.

Listen zeigen Organisation und Kontakt mit an. Damit dafuer nicht je
Zeile eine zweite Abfrage noetig ist, reichen abgeleitete Spalten
(`column_source`) Name und Nummer gleich mit - sie sind nie schreibbar.
"""

from core.backend.database.tables import Table

from . import states
from .models import Activity, Contact, FollowUp, Organization, OrganizationState

PHONE = ("phone_country", "phone_area", "phone_number", "phone_extension")
SYNC = ("external_id", "synced_at")
SERVER = ("id", "user_id", "created_at", "updated_at", "display_id")

ORGANIZATION_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "display_id",
    "name", "kind", "industry", "street", "postal_code", "city", "country", "website", "email", "notes",
    *PHONE, *SYNC,
    # Seit CRM 0.7 fuehrt die Organisation den Status, seit 0.9 ohne Leads daneben.
    "status", "source", "assigned_to_id", "last_contacted_at", "contact_id",
    # Merkmale anderer Module (Stufe 2) - nur lesbar, gesetzt ueber `public/`; die NocoDB-Zeilen
    # (`{"rows": [...]}`, eine je Person) - nur lesbar, gepflegt vom Abgleich.
    "attributes", "external_data",
    # Abgeleitet - Ansprechpartner und zustaendig fuer die Liste, ohne zweite Abfrage.
    "assigned_to_username",
    "contact_first_name", "contact_last_name", "contact_email", "contact_role",
    "contact_phone_country", "contact_phone_area", "contact_phone_number", "contact_phone_extension",
)

CONTACT_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "display_id", "organization_id",
    "first_name", "last_name", "role", "email", "linkedin_url", "notes",
    # Ticket 0.7: Sprache der Mails an den Kontakt (leer, `de`, `en`).
    "language",
    # Kunden-Portal 1.0: Adresse aus dem Portal, noch nicht bestaetigt - das Team setzt es zurueck.
    "email_unconfirmed",
    *PHONE, *SYNC,
    "organization_name",
)

ACTIVITY_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "display_id",
    "organization_id", "contact_id", "kind", "occurred_at",
    "reached", "appointment", "duration_seconds", "script_id", "script_title", "path", "answers",
    "call_type_id", "call_type_name", "not_reached_reason", "outcomes",
    "status_from", "status_to", "changes", "summary", "notes",
    *SYNC,
    "contact_first_name", "contact_last_name",
)

#: Der Stand je Unternehmen (`states.compute`) - und was davon abgeleitet ist (nur lesbar).
STATE_COLUMNS = ("status", "source", "assigned_to_id", "last_contacted_at", "contact_id")
DERIVED_STATE = (
    "assigned_to_username",
    "contact_first_name", "contact_last_name", "contact_email", "contact_role",
    "contact_phone_country", "contact_phone_area", "contact_phone_number", "contact_phone_extension",
)

#: Wiedervorlagen (CRM 0.8) - mit Name und Kennung der Organisation fuer die Liste „Meine Wiedervorlagen“.
FOLLOWUP_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "organization_id", "contact_id", "kind", "title", "notes",
    "due_at", "assigned_to_id", "done_at", "done_by_id",
    "organization_name", "organization_display_id", "contact_first_name", "contact_last_name",
)

STATE_TABLE_COLUMNS = (
    "id", "organization_id", "status", "source", "assigned_to_id", "contact_id", "last_contacted_at",
    "created_at", "updated_at",
)

TABLES = {
    "crm_organizations": Table(
        Organization,
        ORGANIZATION_COLUMNS,
        readonly=(*SERVER, "attributes", "external_data", *DERIVED_STATE),
        # Die Kennung prueft `backup_io.py`; `attributes` setzen nur die Module (`public/`).
        restore_checked=("display_id",),
        scope="shared",
        # Filter und Sortierung nach Merkmalen anderer Module: `attributes.kampagnen.utm_campaign=ilike.x`.
        json_filter=("attributes",),
        # Je Unternehmen (CRM 0.8): gemeinsame oder getrennte Kartei, der Stand des eigenen Unternehmens.
        company_scoped=True,
        company_filter=states.organizations_filter,
        computed=(*STATE_COLUMNS, *DERIVED_STATE),
        compute=states.compute,
        on_update=states.on_update,
        search=("name", "city", "industry", "email", "display_id", "phone_number", "source",
                "contact__first_name", "contact__last_name", "contact__email", "contact__phone_number"),
        # Zusatzfelder des Core (Einstellungen → Zusatzfelder, Core 1.3.4).
        customizable=True,
        # Verlauf je Feld und Papierkorb (Core 1.3.8). Der Stand je Unternehmen (berechnet) steht in der Chronik.
        history=True,
        trash=True,
        label="crm.organizations.title",
        label_columns=("name",),
        row_href="/crm/organisation/{id}",
        # Regeln ohne Code (Core 1.3.4): „Pflicht wenn Status = Kunde“.
        rule_columns={"status": {"label": "crm.field.status", "choices": {
            "lead": "crm.status.lead", "quali_call": "crm.status.qualiCall",
            "quali_call_followup": "crm.status.qualiCallFollowup", "mehrwert_call": "crm.status.valueCall",
            "mehrwert_call_followup": "crm.status.valueCallFollowup", "closing_call": "crm.status.closingCall",
            "closing_call_followup": "crm.status.closingCallFollowup", "kunde": "crm.status.customer",
            "unqualifiziert": "crm.status.unqualified", "gekuendigt": "crm.status.cancelled",
            "doppelt": "crm.status.duplicate", "defekt": "crm.status.invalid", "partner": "crm.status.partner"}}},
    ),
    "crm_contacts": Table(
        Contact,
        CONTACT_COLUMNS,
        readonly=SERVER,
        restore_checked=("display_id",),
        scope="shared",
        column_source={"organization_name": "organization.name"},
        search=("first_name", "last_name", "email", "role", "display_id", "phone_number", "organization__name"),
        # Kontakte gehen mit ihrer Organisation (`Contact.save`).
        company_scoped=True,
        company_filter=states.organizations_filter,
        customizable=True,
        history=True,
        trash=True,
        label="crm.contacts.title",
        label_columns=("first_name", "last_name"),
        row_href="/crm/kontakt/{id}",
    ),
    "crm_activities": Table(
        Activity,
        ACTIVITY_COLUMNS,
        # `script_id` ist seit CRM 0.8 kein Fremdschluessel mehr, den `/api/db` pruefen koennte - gesetzt
        # nur von `crm.anrufe` (nur ein Skript, das das Konto sieht) und von der Sicherung.
        readonly=(*SERVER, "script_id"),
        restore_checked=("display_id",),
        scope="shared",
        # Die Chronik je Unternehmen - auch an einer gemeinsamen Organisation.
        company_scoped=True,
        company_filter=states.own_filter,
        column_source={
            "contact_first_name": "contact.first_name",
            "contact_last_name": "contact.last_name",
        },
        search=("summary", "notes", "script_title"),
    ),
    # Wiedervorlagen (CRM 0.8): je Unternehmen wie die Chronik; erledigt schreibt `signals.py` in die Chronik.
    "crm_followups": Table(
        FollowUp,
        FOLLOWUP_COLUMNS,
        readonly=("id", "user_id", "created_at", "updated_at", "done_by_id"),
        scope="shared",
        company_scoped=True,
        company_filter=states.own_filter,
        column_source={
            "organization_name": "organization.name",
            "organization_display_id": "organization.display_id",
            "contact_first_name": "contact.first_name",
            "contact_last_name": "contact.last_name",
        },
        search=("title", "notes", "organization__name", "organization__display_id"),
        label="crm.followups.title",
        label_columns=("title",),
    ),
    # Der Stand anderer Unternehmen als des Eigentuemers (CRM 0.8) - nur lesen; geschrieben ueber
    # `crm_organizations` bzw. `/api/crm/organizations/{id}/states`. Fuer Sicherung und Programme.
    "crm_organization_states": Table(
        OrganizationState,
        STATE_TABLE_COLUMNS,
        readonly=STATE_TABLE_COLUMNS,
        # Was `backup_io.py` selbst prueft (Organisation, Status, Ansprechpartner, Konto).
        restore_checked=STATE_TABLE_COLUMNS[1:7],
        scope="shared",
        read_only=True,
        company_scoped=True,
        company_filter=states.own_filter,
    ),
}
