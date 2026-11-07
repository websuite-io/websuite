"""Die Datensaetze eigener Tabellen tragen immer ein Unternehmen (Core 1.3.5) - nach 0020 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0020_companies'),
    ]

    operations = [
        migrations.AlterField(
            model_name='customrecord',
            name='company',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='+', to='core.company'),
        ),
    ]
