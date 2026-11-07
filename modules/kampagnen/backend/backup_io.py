"""
Was die Kampagnen zur Sicherung beitragen: die Herkunft der Organisationen (je Einsendung).

Formulare kommen nicht mit - ihr Schluessel gehoert nicht in eine Datei, die man weitergibt;
nach dem Einlesen legt man sie neu an und traegt die Adresse in OpnForm ein. Eingelesen wird
nur, was fehlt, und nur zu Organisationen, die es gibt - aus `organization_id`, in einer Sicherung
von vor CRM 0.7 (nur `lead_id`) ueber die alte Lead-Kennung (`organization_for_lead`; das CRM liest
vorher ein und kennt sie danach). Die Person (`contact_id`) nur, wenn es den Kontakt an dieser
Organisation gibt; eine alte Sicherung kennt sie nicht.
"""

from core.backend.database.companies import first_company, restore_company
from core.backend.platform.backup import as_time, as_uuid
from modules.crm.public import Contact, organization_company, organization_for_lead

from .models import CLICK_FIELDS, UTM_FIELDS, Attribution


class KampagnenBackup:
    module = "kampagnen"
    order = 45

    def tables(self):
        return ("kampagnen_attributions",)

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - die Herkunft gehoert zur Organisation, nicht zu einem Konto."""

    def restore(self, user, data, open_file, written_paths):
        Organization = Attribution._meta.get_field("organization").related_model
        organizations = set(Organization.objects.values_list("pk", flat=True))
        people = dict(Contact.objects.values_list("pk", "organization_id"))
        existing = set(Attribution.objects.values_list("pk", flat=True))
        new, times, skipped = [], {}, 0
        for row in data.get("kampagnen_attributions") or []:
            pk, org = as_uuid(row.get("id")), as_uuid(row.get("organization_id"))
            if org not in organizations:
                org = as_uuid(organization_for_lead(row.get("lead_id")))
            contact = as_uuid(row.get("contact_id"))
            if pk is None or pk in existing or org is None:
                skipped += pk is not None
                continue
            new.append(Attribution(
                id=pk, organization_id=org, contact_id=contact if contact and people.get(contact) == org else None,
                form_name=str(row.get("form_name") or "")[:200],
                # Je Unternehmen (Core 1.3.5): `company_id` setzt der Core (`with_companies`), sonst wie dort.
                company_id=as_uuid(restore_company(user, row.get("company_id")) or organization_company(org)
                                   or first_company().pk),
                **{name: str(row.get(name) or "")[:300] for name in (*UTM_FIELDS, *CLICK_FIELDS)},
                click_ids=row.get("click_ids") if isinstance(row.get("click_ids"), dict) else {},
                visitor_id=str(row.get("visitor_id") or "")[:100], landing_page=str(row.get("landing_page") or "")[:500],
                new_lead=row.get("new_lead") is not False,
                fields=row.get("fields") if isinstance(row.get("fields"), dict) else {},
            ))
            times[pk] = as_time(row.get("created_at"))
            existing.add(pk)
        Attribution.objects.bulk_create(new)
        for pk, when in times.items():
            if when:
                Attribution.objects.filter(pk=pk).update(created_at=when)
        written = {"Herkunft der Organisationen": len(new)}
        if skipped:
            written["Herkunft: schon vorhanden oder ohne Organisation"] = skipped
        return written
