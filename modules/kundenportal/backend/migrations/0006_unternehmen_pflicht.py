"""Einladungen und Ansprechpartner tragen immer ein Unternehmen (Core 1.3.5, Stufe 4) - nach 0005 gefuellt."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('kundenportal', '0005_unternehmen'),
    ]

    operations = [
        migrations.AlterField(
            model_name='invitation',
            name='company',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='core.company'),
        ),
        migrations.AlterField(
            model_name='portalcontact',
            name='company',
            field=models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='core.company'),
        ),
        migrations.AlterField(
            model_name='organizationcontact',
            name='company',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='core.company'),
        ),
        migrations.AddConstraint(
            model_name='organizationcontact',
            constraint=models.UniqueConstraint(fields=('organization_id', 'company'), name='kundenportal_orgcontact_once'),
        ),
    ]
