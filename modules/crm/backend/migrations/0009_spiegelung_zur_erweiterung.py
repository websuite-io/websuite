"""
Die gespiegelten NocoDB-Tabellen gehoeren seit dem 21.10.2026 der Erweiterung `crm.nocodb` - hier
verlassen die Modelle nur den Zustand von Django. Die Tabellen `crm_externalrecord`,
`crm_externallink` und `crm_externaltable` bleiben mit allen Zeilen; `crm_nocodb.0001` uebernimmt sie.
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('crm', '0008_alter_activity_external_id_and_more'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.RemoveConstraint(
                    model_name='externallink',
                    name='crm_external_link_unique',
                ),
                migrations.RemoveConstraint(
                    model_name='externalrecord',
                    name='crm_external_record_unique',
                ),
                migrations.RemoveField(
                    model_name='externallink',
                    name='lead',
                ),
                migrations.RemoveField(
                    model_name='externallink',
                    name='record',
                ),
                migrations.RemoveField(
                    model_name='externallink',
                    name='user',
                ),
                migrations.RemoveField(
                    model_name='externalrecord',
                    name='user',
                ),
                migrations.DeleteModel(
                    name='ExternalTable',
                ),
                migrations.DeleteModel(
                    name='ExternalLink',
                ),
                migrations.DeleteModel(
                    name='ExternalRecord',
                ),
            ],
            database_operations=[],
        ),
    ]
