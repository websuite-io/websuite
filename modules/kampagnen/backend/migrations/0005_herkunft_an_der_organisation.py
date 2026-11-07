"""
Die Herkunft haengt an der Organisation (CRM 0.7, vor dem Entfernen der Leads) - Schritt 1: das Feld
`organization`, noch leer erlaubt. Drei Migrationen, weil PostgreSQL ein Feld nicht aendert, solange
in derselben Transaktion Zeilen mit Fremdschluesseln geschrieben wurden („pending trigger events“).
"""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("kampagnen", "0004_leadjourney_zur_erweiterung"),
        ("crm", "0012_vor_dem_entfernen"),
    ]

    operations = [
        migrations.AddField(
            model_name="attribution",
            name="organization",
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name="+",
                                    to="crm.organization"),
        ),
    ]
