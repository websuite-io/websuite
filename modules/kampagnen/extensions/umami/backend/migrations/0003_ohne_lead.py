"""CRM 0.9: die Spalte `lead` (seit 0002 leer) geht - vor dem Entfernen der Leads (`run_before`)."""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("kampagnen_umami", "0002_weg_je_organisation"),
        ("crm", "0018_kontakt_sprache"),
    ]
    run_before = [
        ("crm", "0019_lead_entfernen"),
    ]

    operations = [
        migrations.RemoveField(model_name="leadjourney", name="lead"),
    ]
