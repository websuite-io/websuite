"""
CRM 0.9: das Lead-Modell geht (`docs/module/crm/roadmap/v0-7/organisationen.md`, Stufe 2).

Vorher wird aufgefuellt, damit nichts verloren geht - auch auf einer Datenbank, die die Migrationen
`0010`-`0018` erst in diesem Lauf bekommt (die Beta):

- **`LeadAlias`**: jede Lead-Kennung mit ihrer (heutigen) Organisation - alte Links, Webhook-Empfaenger
  und Verweise anderer Module loesen weiter auf.
- **NocoDB-Zeilen** (`Organization.external_data`): neu aus den Leads (`rollup.org_external_data`) - sie
  kommen nur von dort.
- **Merkmale anderer Module**: was ein Lead hat und die Organisation nicht, kommt dazu; abweichende Werte
  unter `merged` (`rollup.deviating`).
- **Stand anderer Unternehmen**: Leads eines anderen Unternehmens als des Eigentuemers ohne Zeile in
  `OrganizationState` bekommen eine, nach der Regel (`rollup.org_values`).
- **Notizen und Titel der Leads** (`rollup.lead_note`): an den Kontakt des Leads - er ist die Person, eine
  NocoDB-Zeile je Person -, ohne Kontakt an die Organisation. Angehaengt, jede einmal.

Die Chronik haengt schon an der Organisation; `Activity.lead` entfaellt ohne Ersatz. Die Spalten anderer
Module, die auf den Lead zeigten (Kampagnen, Umami, NocoDB, Frappe CRM), entfernen deren eigene
Migrationen vorher (`run_before`).
"""

from collections import defaultdict

from django.db import migrations

from modules.crm.backend.rollup import (
    MERGED, append_notes, deviating, lead_note, org_external_data, org_values,
)

BATCH = 500


def aliases(Lead, LeadAlias) -> None:
    known = dict(LeadAlias.objects.values_list("lead_id", "organization_id"))
    leads = list(Lead.objects.values_list("pk", "organization_id"))
    LeadAlias.objects.bulk_create([LeadAlias(lead_id=pk, organization_id=org) for pk, org in leads if pk not in known],
                                  batch_size=BATCH)
    moved = [LeadAlias(lead_id=pk, organization_id=org) for pk, org in leads if pk in known and known[pk] != org]
    LeadAlias.objects.bulk_update(moved, ["organization"], batch_size=BATCH)


def by_organization(Lead, *fields, exclude=None):
    grouped = defaultdict(list)
    query = Lead.objects.all()
    if exclude:
        query = query.exclude(**exclude)
    for row in query.values("organization_id", *fields).iterator():
        grouped[row["organization_id"]].append(row)
    return grouped


def external_data(Organization, Lead) -> None:
    grouped = by_organization(Lead, "status", "updated_at", "external_data", exclude={"external_data": {}})
    current = dict(Organization.objects.filter(pk__in=list(grouped)).values_list("pk", "external_data"))
    changed = []
    for org, leads in grouped.items():
        data = org_external_data(leads)
        if data and data != current.get(org):
            changed.append(Organization(pk=org, external_data=data))
    Organization.objects.bulk_update(changed, ["external_data"], batch_size=BATCH)


def attributes(Organization, Lead) -> None:
    grouped = by_organization(Lead, "status", "updated_at", "attributes", exclude={"attributes": {}})
    current = dict(Organization.objects.filter(pk__in=list(grouped)).values_list("pk", "attributes"))
    changed = []
    for org, leads in grouped.items():
        before = dict(current.get(org) or {})
        after = dict(before)
        for lead in leads:
            for key, value in (lead["attributes"] or {}).items():
                if key != MERGED and value not in (None, ""):
                    after.setdefault(key, str(value))
        other = dict(after.get(MERGED) or {})
        for key, values in deviating(leads, after).items():
            known = other.setdefault(key, [])
            known.extend(v for v in values if v not in known)
        if other:
            after[MERGED] = other
        if after != before:
            changed.append(Organization(pk=org, attributes=after))
    Organization.objects.bulk_update(changed, ["attributes"], batch_size=BATCH)


def states(Organization, Lead, OrganizationState, Contact) -> None:
    owners = dict(Organization.objects.values_list("pk", "company_id"))
    known = set(OrganizationState.objects.values_list("organization_id", "company_id"))
    grouped = defaultdict(list)
    for row in Lead.objects.values("organization_id", "company_id", "status", "contact_id", "source",
                                   "assigned_to_id", "last_contacted_at", "updated_at").iterator():
        key = (row["organization_id"], row["company_id"])
        if row["company_id"] is not None and row["company_id"] != owners.get(row["organization_id"]) \
                and key not in known:
            grouped[key].append(row)
    contacts = dict(Contact.objects.values_list("pk", "organization_id"))
    new = []
    for (org, company), leads in grouped.items():
        values = org_values(leads)
        if values is None:
            continue
        contact = values["contact_id"] if contacts.get(values["contact_id"]) == org else None
        new.append(OrganizationState(organization_id=org, company_id=company, status=values["status"],
                                     source=values["source"], assigned_to_id=values["assigned_to_id"],
                                     contact_id=contact, last_contacted_at=values["last_contacted_at"]))
    OrganizationState.objects.bulk_create(new, batch_size=BATCH)


def notes(Organization, Lead, Contact) -> None:
    contacts = dict(Contact.objects.values_list("pk", "organization_id"))
    to_contact, to_org = defaultdict(list), defaultdict(list)
    for row in Lead.objects.order_by("created_at").values("organization_id", "contact_id", "title", "notes").iterator():
        text = lead_note(row["title"], row["notes"])
        if not text:
            continue
        if row["contact_id"] and contacts.get(row["contact_id"]) == row["organization_id"]:
            to_contact[row["contact_id"]].append(text)
        else:
            to_org[row["organization_id"]].append(text)
    for model, wanted in ((Contact, to_contact), (Organization, to_org)):
        current = dict(model.objects.filter(pk__in=list(wanted)).values_list("pk", "notes"))
        changed = []
        for pk, additions in wanted.items():
            text = append_notes(current.get(pk, ""), additions)
            if text != (current.get(pk) or "").strip():
                changed.append(model(pk=pk, notes=text))
        model.objects.bulk_update(changed, ["notes"], batch_size=BATCH)


def forwards(apps, schema_editor):
    get = apps.get_model
    Organization, Lead, Contact = get("crm", "Organization"), get("crm", "Lead"), get("crm", "Contact")
    aliases(Lead, get("crm", "LeadAlias"))
    external_data(Organization, Lead)
    attributes(Organization, Lead)
    states(Organization, Lead, get("crm", "OrganizationState"), Contact)
    notes(Organization, Lead, Contact)


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0018_kontakt_sprache'),
    ]

    operations = [
        # Rueckwaerts nur das Schema: die Leads selbst kommen nicht wieder (eine Sicherung von vorher schon).
        migrations.RunPython(forwards, migrations.RunPython.noop),
        migrations.RemoveField(model_name='activity', name='lead'),
        migrations.DeleteModel(name='Lead'),
    ]
