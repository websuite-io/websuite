"""
Was das CRM zur Sicherung beitraegt - und was es bewusst nicht tut.

**Exportiert wird alles.** Die Tabellen sind gemeinsam; jedes Konto darf sie
lesen, also traegt auch seine Sicherung sie ganz (`export_tables` richtet sich
nach `Table.scope`). Eine Sicherung nur der selbst angelegten Zeilen waere eine
Chronik mit Loechern.

**Eingelesen wird nur, was fehlt.** Eine Zeile, deren id es schon gibt, bleibt
unberuehrt und wird gezaehlt: die Kollegen haben sie vielleicht seitdem
geaendert, und eine alte Datei darf das nicht still zuruecksetzen.

**„Alles ersetzen" loescht nichts.** `clear()` ist leer: ersetzt werden die
Daten **eines Kontos**, und das CRM gehoert allen. Wer es wirklich leeren will,
tut das im Admin.

Eingelesen wird mit `bulk_create` - ohne `save()` und ohne Signale. Die
Kennungen (`display_id`) und die Chronik kommen so aus der Datei, statt dass
der Import fuer jede Zeile neue Nummern zieht und „angelegt" in die Chronik schreibt.

**Status der Organisation (CRM 0.7).** Status, Quelle, zustaendig, zuletzt kontaktiert und
Ansprechpartner kommen mit. Der Ansprechpartner wird erst gesetzt, wenn die Kontakte stehen. Die
Merkmale anderer Module (`attributes`, Stufe 2) und die NocoDB-Zeilen (`external_data`) kommen mit,
wenn die Datei sie hat.

**Alte Sicherungen mit Leads (CRM 0.9).** Es gibt kein Lead-Modell mehr; `crm_leads` aus einer alten
Datei geht in die Organisationen auf, wie es die Migrationen `0010`, `0012` und `0019` taten: jede
Lead-Kennung in `LeadAlias`; eine Organisation ohne Status in der Datei (vor CRM 0.7) rechnet ihren
Stand aus ihren Leads (`rollup.org_values`), ebenso fehlende Merkmale und NocoDB-Zeilen; Leads eines
anderen Unternehmens geben ihm einen Stand (`OrganizationState`); Notiz und Titel eines Leads kommen an
seinen Kontakt, ohne Kontakt an die Organisation. Nur fuer Organisationen, die dieser Lauf neu einliest
- eine, die es schon gab, bleibt unberuehrt (wie jede Zeile).

**Unternehmen (CRM 0.8).** Exportiert wird, was die Unternehmen des Kontos sehen (der Core grenzt
nach `company_filter` ein), dazu der Stand anderer Unternehmen (`crm_organization_states`). Beim
Einlesen traegt jede Zeile ein Unternehmen des Kontos - der Core setzt `company_id` (aus der Datei,
wenn das Konto dazugehoert, sonst das, in dem es anlegt). Kontakte bekommen das ihrer Organisation;
ein Stand fuer den Eigentuemer selbst steht an der Organisation und wird uebersprungen.
"""

from django.contrib.auth import get_user_model
from django.db.models import Max

from core.backend.platform.backup import as_int, as_time, as_uuid

from core.backend.database.companies import first_company

from collections import defaultdict

from .models import STATUSES, Activity, Contact, FollowUp, LeadAlias, Organization, OrganizationState
from .rollup import MERGED, append_notes, external_rows, lead_note, org_attributes, org_external_data, org_values

ORDER = (
    ("crm_organizations", Organization, "Organisationen"),
    ("crm_contacts", Contact, "Kontakte"),
    ("crm_activities", Activity, "Chronik-Einträge"),
    ("crm_organization_states", OrganizationState, "Stand je Unternehmen"),
    # CRM 0.8: Wiedervorlagen - erledigte ohne neuen Eintrag in der Chronik (der kommt aus der Datei).
    ("crm_followups", FollowUp, "Wiedervorlagen"),
)

TEXT = {
    Organization: ("name", "kind", "industry", "street", "postal_code", "city", "country", "website", "email", "notes",
                   "phone_country", "phone_area", "phone_number", "phone_extension", "display_id", "source"),
    Contact: ("first_name", "last_name", "role", "email", "linkedin_url", "notes", "language",
              "phone_country", "phone_area", "phone_number", "phone_extension", "display_id"),
    Activity: ("kind", "script_title", "status_from", "status_to", "summary", "notes", "display_id",
               "call_type_name", "not_reached_reason"),
    OrganizationState: ("source",),
    FollowUp: ("title", "notes"),
}


class CrmBackup:
    module = "crm"
    order = 30

    def tables(self):
        # `crm_leads` steht nicht mehr darin: es kommt nur noch aus alten Sicherungen (vor CRM 0.9) und
        # geht beim Einlesen in die Organisationen auf (`restore` liest die ganze Datei).
        return tuple(name for name, _, _ in ORDER)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        # Seit CRM 0.8 ohne Fremdschluessel und ohne `depends_on`: das Skript-Modell aus Djangos
        # App-Liste, wenn das Modul Skript installiert ist - sonst kommt keine Skript-Kennung mit.
        from django.apps import apps

        try:
            Script = apps.get_model("scripts", "Script")
        except LookupError:
            Script = None
        User = get_user_model()
        users = set(User.objects.values_list("pk", flat=True))
        own_scripts = set(Script.objects.filter(user=user).values_list("pk", flat=True)) if Script else set()
        known = {model: set(model.objects.values_list("pk", flat=True)) for _, model, _ in ORDER}
        # Worauf eine Zeile verweisen darf: nur, was das Konto aendern duerfte - wie `check_reference` in `/api/db`
        # (getrennte Kartei: keine Organisation eines fremden Unternehmens), dazu was diese Sicherung anlegt.
        # `known` bleibt fuer „gibt es schon“.
        from core.backend.database.db_api import base_queryset
        from core.backend.registry import TABLES

        targets = {model: set(known[model]) for model in known}
        for model, table in ((Organization, "crm_organizations"), (Contact, "crm_contacts")):
            targets[model] = set(base_queryset(TABLES[table], user, write=True).values_list("pk", flat=True))
        #: Organisation -> ihr Unternehmen (Eigentuemer), fuer Kontakte und den Stand je Unternehmen.
        owners = {pk: str(company) for pk, company in Organization.objects.values_list("pk", "company_id")}
        states = set(OrganizationState.objects.values_list("organization_id", "company_id"))
        fallback = str(first_company().pk)
        written = {}
        skipped = 0
        #: Neue Organisationen: id -> Ansprechpartner aus der Datei, und welche ohne Status kamen.
        contact_of, without_status = {}, []
        #: Alte Leads aus der Datei (vor CRM 0.9): Lead-Kennung -> Organisation, und die Leads selbst.
        lead_rows: list[dict] = []
        created_orgs: set = set()

        def person(value):
            # Nur ein Administrator spielt Zeilen unter fremdem Namen ein (Sicherheits-Review 21.10.2026).
            pk = as_int(value, None)
            if not user.is_staff:
                return user.pk if pk is not None else None
            return pk if pk in users else None

        for name, model, label in ORDER:
            if model is Activity:
                # Vor der Chronik: ihre alten Verweise auf Leads zeigen dann auf die Organisation.
                lead_rows = self._leads(data.get("crm_leads") or [], targets, person, user)
            new = []
            for row in data.get(name) or []:
                pk = as_uuid(row.get("id"))
                if pk is None or pk in known[model]:
                    skipped += pk is not None
                    continue
                fields = {key: row.get(key) or "" for key in TEXT[model]}
                fields.update(id=pk, company_id=str(row.get("company_id") or "") or fallback)
                if model is not OrganizationState:
                    fields.update(
                        user_id=person(row.get("user_id")) or user.pk,
                        external_id=row.get("external_id") or "",
                        synced_at=as_time(row.get("synced_at")),
                    )
                if not self._link(model, row, fields, targets, person, own_scripts):
                    skipped += 1
                    continue
                if model is Organization:
                    owners[pk] = fields["company_id"]
                    created_orgs.add(pk)
                elif model is Contact:
                    # Kontakte gehen mit ihrer Organisation.
                    fields["company_id"] = owners.get(fields["organization_id"], fallback)
                    # Unbestaetigt bleibt unbestaetigt (Kunden-Portal 1.0) - nur `true` zaehlt.
                    fields["email_unconfirmed"] = row.get("email_unconfirmed") is True
                elif model is OrganizationState:
                    key = (fields["organization_id"], as_uuid(fields["company_id"]))
                    if fields["company_id"] == owners.get(fields["organization_id"]) or key in states:
                        # Der Stand des Eigentuemers steht an der Organisation; einer je Unternehmen.
                        skipped += 1
                        continue
                    states.add(key)
                if model is Organization:
                    if "status" not in row:
                        without_status.append(pk)
                    fields["external_data"] = _external(row.get("external_data"))
                    if as_uuid(row.get("contact_id")):
                        contact_of[pk] = as_uuid(row.get("contact_id"))
                new.append(model(**fields))
                known[model].add(pk)
                targets[model].add(pk)
            model.objects.bulk_create(new)
            written[label] = len(new)

        # Der Ansprechpartner erst jetzt: die Kontakte kommen nach den Organisationen. Nur einer
        # derselben Organisation - `bulk_create` laeuft an `Organization.save()` vorbei.
        for org_pk, contact_pk in contact_of.items():
            if Contact.objects.filter(pk=contact_pk, organization_id=org_pk).exists():
                Organization.objects.filter(pk=org_pk).update(contact_id=contact_pk)
        if lead_rows:
            written["Leads (in Organisationen übernommen)"] = self._fold_leads(
                [lead for lead in lead_rows if lead["organization_id"] in created_orgs], without_status, owners)

        # Die Zaehler der Organisationen nachziehen, damit die naechste Nummer
        # nicht mit einer eingelesenen zusammenstoesst.
        self._counters()
        if skipped:
            written["CRM: schon vorhanden oder ohne Bezug"] = skipped
        return written

    @staticmethod
    def _link(model, row, fields, known, person, own_scripts) -> bool:
        """Die Verweise setzen. `False`, wenn die Zeile ohne ihr Ziel nicht bestehen kann."""
        def ref(key, target):
            pk = as_uuid(row.get(key))
            return pk if pk in known[target] else None

        if model is OrganizationState:
            fields["organization_id"] = ref("organization_id", Organization)
            if fields["organization_id"] is None:
                return False
            status = row.get("status")
            fields["status"] = status if status in dict(STATUSES) else "lead"
            fields["assigned_to_id"] = person(row.get("assigned_to_id"))
            fields["last_contacted_at"] = as_time(row.get("last_contacted_at"))
            contact = ref("contact_id", Contact)
            fields["contact_id"] = contact if contact is not None and Contact.objects.filter(
                pk=contact, organization_id=fields["organization_id"]).exists() else None
            return True
        if model is Organization:
            display = fields["display_id"]
            fields["number"] = as_int(display[1:], None) if display.startswith("O") else None
            status = row.get("status")
            fields["status"] = status if status in dict(STATUSES) else "lead"
            fields["assigned_to_id"] = person(row.get("assigned_to_id"))
            fields["last_contacted_at"] = as_time(row.get("last_contacted_at"))
            fields["attributes"] = _attributes(row.get("attributes"))
            return True
        fields["organization_id"] = ref("organization_id", Organization)
        if fields["organization_id"] is None:
            return False
        if model is FollowUp:
            fields["contact_id"] = ref("contact_id", Contact)
            fields["kind"] = row.get("kind") if row.get("kind") in dict(FollowUp.KINDS) else FollowUp.CALL
            fields["due_at"] = as_time(row.get("due_at"))
            if fields["due_at"] is None or not fields["title"]:
                return False
            fields["done_at"] = as_time(row.get("done_at"))
            fields["assigned_to_id"] = person(row.get("assigned_to_id"))
            fields["done_by_id"] = person(row.get("done_by_id")) if fields["done_at"] else None
            return True
        if model is Activity:
            fields["contact_id"] = ref("contact_id", Contact)
            fields["occurred_at"] = as_time(row.get("occurred_at")) or as_time(row.get("created_at"))
            fields["reached"] = row.get("reached")
            fields["appointment"] = row.get("appointment")
            duration = row.get("duration_seconds")
            fields["duration_seconds"] = as_int(duration) if duration is not None else None
            script = as_uuid(row.get("script_id"))
            fields["script_id"] = script if script in own_scripts else None
            fields["path"] = row.get("path") or []
            fields["answers"] = row.get("answers") or []
            # Der Typ selbst kommt nicht mit (er gehoert zu den Einstellungen); sein Name schon.
            fields["outcomes"] = row.get("outcomes") or []
            fields["changes"] = row.get("changes") or {}
            if fields["occurred_at"] is None:
                fields.pop("occurred_at")
        return True

    @staticmethod
    def _leads(rows, known, person, user) -> list[dict]:
        """
        Die Leads einer alten Sicherung (vor CRM 0.9), soweit ihre Organisation neu eingelesen wird - als
        `dict` fuer die Regel (`rollup`). Ein Lead einer Organisation, die es schon gab, aendert nichts an
        ihr; seine Kennung kommt trotzdem in `LeadAlias`, damit alte Verweise weiter auflösen.
        """
        from core.backend.database.companies import restore_company

        out = []
        aliases = set(LeadAlias.objects.values_list("lead_id", flat=True))
        companies: dict = {}
        new_aliases = []
        for row in rows:
            pk, org = as_uuid(row.get("id")), as_uuid(row.get("organization_id"))
            if pk is None or org not in known[Organization]:
                continue
            if pk not in aliases:
                aliases.add(pk)
                new_aliases.append(LeadAlias(lead_id=pk, organization_id=org))
            status = row.get("status")
            contact = as_uuid(row.get("contact_id"))
            # Wie der Core es fuer jede Tabelle mit Unternehmen tut (`backup.with_companies`): nur eines des
            # Kontos. Merkmale und NocoDB-Zeilen waren am Lead nur lesbar - nur ein Administrator bringt sie mit.
            wanted = str(row.get("company_id") or "")
            if wanted not in companies:
                companies[wanted] = restore_company(user, wanted) or ""
            out.append({
                "id": pk, "organization_id": org, "company_id": companies[wanted],
                "status": status if status in dict(STATUSES) else "lead",
                "contact_id": contact if contact in known[Contact] else None,
                "source": str(row.get("source") or "")[:100], "assigned_to_id": person(row.get("assigned_to_id")),
                "last_contacted_at": as_time(row.get("last_contacted_at")), "updated_at": as_time(row.get("updated_at")),
                "attributes": _attributes(row.get("attributes")) if user.is_staff else {},
                "external_data": row.get("external_data") if user.is_staff and isinstance(row.get("external_data"), dict) else {},
                "note": lead_note(str(row.get("title") or ""), str(row.get("notes") or "")),
            })
        LeadAlias.objects.bulk_create(new_aliases, batch_size=500, ignore_conflicts=True)
        return out

    @staticmethod
    def _fold_leads(leads, without_status, owners) -> int:
        """Die Leads einer alten Sicherung in ihre (neu eingelesenen) Organisationen - die Regel der Migration."""
        new_orgs = Organization.objects.in_bulk({lead["organization_id"] for lead in leads})
        fresh = set(without_status)
        by_org = defaultdict(list)
        for lead in leads:
            by_org[lead["organization_id"]].append(lead)
        states = set(OrganizationState.objects.values_list("organization_id", "company_id"))
        contacts = dict(Contact.objects.filter(organization_id__in=list(by_org)).values_list("pk", "organization_id"))
        folded = 0
        for org_pk, rows in by_org.items():
            org = new_orgs.get(org_pk)
            if org is None:
                continue
            owner = owners.get(org_pk) or str(org.company_id)
            own = [r for r in rows if not r["company_id"] or r["company_id"] == owner]
            update = {}
            values = org_values(own) if org_pk in fresh else None
            if values:
                update.update({name: values[name] for name in ("status", "source", "assigned_to_id",
                                                               "last_contacted_at") if values[name]})
                if values["contact_id"] and contacts.get(values["contact_id"]) == org_pk and not org.contact_id:
                    update["contact_id"] = values["contact_id"]
            if not org.attributes and any(r["attributes"] for r in rows):
                update["attributes"] = _attributes(org_attributes(rows))
            if not external_rows(org.external_data) and any(r["external_data"] for r in rows):
                update["external_data"] = _external(org_external_data(rows))
            notes = [r["note"] for r in rows if r["note"] and not (r["contact_id"] and contacts.get(r["contact_id"]) == org_pk)]
            if notes:
                update["notes"] = append_notes(org.notes, notes)
            if update:
                Organization.objects.filter(pk=org_pk).update(**update)
            # Leads eines anderen Unternehmens: sein Stand an dieser Organisation, wenn es noch keinen hat.
            others = defaultdict(list)
            for r in rows:
                if r["company_id"] and r["company_id"] != owner:
                    others[r["company_id"]].append(r)
            for company, group in others.items():
                key = (org_pk, as_uuid(company))
                state = org_values(group)
                if key in states or state is None:
                    continue
                states.add(key)
                OrganizationState.objects.create(
                    organization_id=org_pk, company_id=company, status=state["status"], source=state["source"],
                    assigned_to_id=state["assigned_to_id"], last_contacted_at=state["last_contacted_at"],
                    contact_id=state["contact_id"] if contacts.get(state["contact_id"]) == org_pk else None)
            folded += len(rows)
        # Notizen an die Kontakte - die Person des Leads.
        to_contact = defaultdict(list)
        for lead in leads:
            if lead["note"] and lead["contact_id"] and contacts.get(lead["contact_id"]) == lead["organization_id"] \
                    and lead["organization_id"] in new_orgs:
                to_contact[lead["contact_id"]].append(lead["note"])
        for pk, current in Contact.objects.filter(pk__in=list(to_contact)).values_list("pk", "notes"):
            Contact.objects.filter(pk=pk).update(notes=append_notes(current, to_contact[pk]))
        return folded

    @staticmethod
    def _counters():
        for org in Organization.objects.all():
            contacts = Contact.objects.filter(organization=org).values_list("display_id", flat=True)
            history = Activity.objects.filter(organization=org).values_list("display_id", flat=True)
            org.next_contact_no = max([_tail(d, "M") for d in contacts] + [org.next_contact_no - 1]) + 1
            org.next_history_no = max([_tail(d, "KH") for d in history] + [org.next_history_no - 1]) + 1
            Organization.objects.filter(pk=org.pk).update(
                next_contact_no=org.next_contact_no, next_history_no=org.next_history_no
            )
        highest = Organization.objects.aggregate(m=Max("number"))["m"]
        return highest


def _attributes(value) -> dict:
    """Die Merkmale anderer Module (Stufe 2) - nur Text unter Text, wie `public/` sie schreibt; dazu
    die abweichenden Werte der Leads unter `merged` als `{schluessel: [text, …]}`."""
    if not isinstance(value, dict):
        return {}
    out = {k[:200]: str(v)[:300] for k, v in value.items()
           if isinstance(k, str) and k != MERGED and isinstance(v, (str, int, float)) and v != ""}
    merged = value.get(MERGED)
    if isinstance(merged, dict):
        other = {k[:200]: [str(v)[:300] for v in values if isinstance(v, (str, int, float)) and v != ""][:50]
                 for k, values in merged.items() if isinstance(k, str) and isinstance(values, list)}
        other = {k: values for k, values in other.items() if values}
        if other:
            out[MERGED] = other
    return out


def _tail(display_id: str, marker: str) -> int:
    """`O12M3` -> 3 fuer `M`, `O12KH4` -> 4 fuer `KH`."""
    head, _, tail = (display_id or "").rpartition(marker)
    return int(tail) if head and tail.isdigit() else 0


def _external(value) -> dict:
    """Die NocoDB-Zeilen einer Organisation (`{"rows": [...]}`) - nur Zeilen als Objekte, sonst nichts."""
    rows = external_rows(value)
    return {"rows": rows[:200]} if rows else {}
