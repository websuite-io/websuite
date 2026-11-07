"""
Kunden-Portal je Unternehmen (Core 1.3.5, Stufe 4).

Einladungen, Ansprechpartner (Vorgabe und je Organisation) bekommen ein Unternehmen. Vorhandene
Zeilen - und die Zugaenge selbst (`core.PortalAccount.company`, vom Core mit dem ersten Unternehmen
gefuellt) - gehoeren dem Unternehmen ihrer Organisation (in dem sie im CRM angelegt wurde), sonst dem
ersten. Solange es nur ein Unternehmen gibt, ist das dasselbe.
"""

import django.db.models.deletion
from django.db import migrations, models


def fill(apps, schema_editor):
    from core.backend.database.companies import product_company

    Company = apps.get_model("core", "Company")
    PortalAccount = apps.get_model("core", "PortalAccount")
    Organization = apps.get_model("crm", "Organization")
    Invitation = apps.get_model("kundenportal", "Invitation")
    PortalContact = apps.get_model("kundenportal", "PortalContact")
    OrganizationContact = apps.get_model("kundenportal", "OrganizationContact")

    has_rows = (PortalAccount.objects.filter(module="kundenportal").exists() or Invitation.objects.exists()
                or PortalContact.objects.exists() or OrganizationContact.objects.exists())
    if not has_rows:
        return
    first = Company.objects.order_by("position", "created_at").first()
    if first is None:
        name, short = product_company()
        first = Company.objects.create(name=name, short=short, groups=["*"], position=0)
    owners = {str(pk): company for pk, company in Organization.objects.values_list("pk", "company_id")}

    def owner(organization_id):
        return owners.get(str(organization_id)) or first.pk

    for account in PortalAccount.objects.filter(module="kundenportal"):
        wanted = owner(account.subject)
        if account.company_id != wanted:
            PortalAccount.objects.filter(pk=account.pk).update(company_id=wanted)
    for invitation in Invitation.objects.all():
        Invitation.objects.filter(pk=invitation.pk).update(company_id=owner(invitation.organization_id))
    PortalContact.objects.filter(company__isnull=True).update(company_id=first.pk)
    for contact in OrganizationContact.objects.all():
        OrganizationContact.objects.filter(pk=contact.pk).update(company_id=owner(contact.organization_id))


class Migration(migrations.Migration):

    dependencies = [
        ('kundenportal', '0004_portal_contact'),
        ('core', '0023_portal_company_required'),
        ('crm', '0014_unternehmen_pflicht'),
    ]

    operations = [
        migrations.AddField(
            model_name='invitation',
            name='company',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+',
                                    to='core.company'),
        ),
        migrations.AddField(
            model_name='portalcontact',
            name='company',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+',
                                    to='core.company'),
        ),
        migrations.AddField(
            model_name='organizationcontact',
            name='company',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+',
                                    to='core.company'),
        ),
        migrations.AlterField(
            model_name='organizationcontact',
            name='organization_id',
            field=models.CharField(max_length=64),
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
    ]
