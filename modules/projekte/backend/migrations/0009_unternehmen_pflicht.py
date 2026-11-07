"""Jedes Projekt traegt ein Unternehmen (Projekt 0.5) - nach 0008 gefuellt; „Support“ je Organisation und Unternehmen."""

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("projekte", "0008_unternehmen"),
    ]

    operations = [
        migrations.AlterField(
            model_name="project", name="company",
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to="core.company"),
        ),
        migrations.RemoveConstraint(model_name="project", name="projekte_support_unique"),
        migrations.AddConstraint(
            model_name="project",
            constraint=models.UniqueConstraint(condition=models.Q(("support", True)), fields=("organization", "company"),
                                               name="projekte_support_unique"),
        ),
    ]
