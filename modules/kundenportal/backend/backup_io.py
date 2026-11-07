"""
Was das Kunden-Portal zur Sicherung beiträgt: die Ansprechpartner (Vorgabe und je Organisation).

Exportiert wird alles (sie gehören dem Team, wie das CRM). Eingelesen wird nur, was fehlt: die
Vorgabe nur, solange sie keinen Namen hat; je Organisation nur, wenn es die Organisation gibt und sie
noch keinen eigenen hat. Jede Zeile läuft durch dieselbe Prüfung wie im Formular (`contact.clean`) -
was dort abgelehnt würde, fällt weg; ein Foto nur von einem Konto des Teams, das es gibt.
Je Unternehmen (Core 1.3.5, Stufe 4): eine Zeile geht an das Unternehmen, das sie nennt, wenn es das
Konto dort gibt - sonst an das, in dem es gerade arbeitet (`restore_company`). „Alles ersetzen“ löscht nichts. Die Tabellen sind nur lesbar - ohne Adminrecht spielt der Core sie
gar nicht erst ein (`platform/backup.restorable`).
"""

from core.backend.database.companies import restore_company
from core.backend.platform.backup import as_int
from core.backend.platform.models import Company
from modules.crm.public import organization_summary

from .contact import ContactError, apply, clean
from .models import OrganizationContact, PortalContact


def _values(row: dict) -> dict | None:
    photo = as_int(row.get("photo_user_id"), None)
    try:
        return clean({**{k: row.get(k) for k in ("name", "role", "phone", "whatsapp", "whatsapp_text", "email")},
                      "photo_user_id": photo})
    except ContactError:
        try:
            # Das Konto hinter dem Foto gibt es hier nicht - der Rest zählt trotzdem.
            return clean({**{k: row.get(k) for k in ("name", "role", "phone", "whatsapp", "whatsapp_text", "email")}})
        except ContactError:
            return None


class KundenportalBackup:
    module = "kundenportal"
    #: Nach dem CRM (Organisationen) und den Tickets.
    order = 45

    def tables(self):
        return ("kundenportal_contact", "kundenportal_organization_contacts")

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        written = {"kundenportal_contact": 0, "kundenportal_organization_contacts": 0}

        def company_of(row):
            pk = restore_company(user, row.get("company_id"))
            return Company.objects.filter(pk=pk).first() if pk else None

        for row in (data.get("kundenportal_contact") or [])[:50]:
            if not isinstance(row, dict):
                continue
            company = company_of(row)
            if company is None:
                continue
            current = PortalContact.load(company)
            values = _values(row)
            if current.name or values is None or not values["name"]:
                continue
            apply(current, values, user)
            current.active = row.get("active") is True
            current.save()
            written["kundenportal_contact"] += 1
        taken = {(o, str(c)) for o, c in OrganizationContact.objects.values_list("organization_id", "company_id")}
        for row in data.get("kundenportal_organization_contacts") or []:
            if not isinstance(row, dict):
                continue
            organization = organization_summary(str(row.get("organization_id") or ""))
            company = company_of(row)
            if organization is None or company is None or (organization["id"], str(company.pk)) in taken:
                continue
            values = _values(row)
            if values is None or not values["name"]:
                continue
            contact = OrganizationContact(organization_id=organization["id"], company=company)
            apply(contact, values, user)
            contact.save()
            taken.add((organization["id"], str(company.pk)))
            written["kundenportal_organization_contacts"] += 1
        return written
