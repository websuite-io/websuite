"""Portal-Konten tragen immer ein Unternehmen (Core 1.3.5, Stufe 4) - nach 0022 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0022_portal_company'),
    ]

    operations = [
        migrations.AlterField(
            model_name='portalaccount',
            name='company',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='portal_accounts',
                                    to='core.company'),
        ),
    ]
