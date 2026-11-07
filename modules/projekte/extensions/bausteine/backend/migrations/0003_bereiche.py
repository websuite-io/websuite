# Bereiche der Bausteinarten - die Fragen vorhandener Arten kommen in einen Bereich ohne Namen.

from django.db import migrations, models

DEFAULT_SECTION = "allgemein"


def fill_sections(apps, schema_editor):
    """Fragen ohne Bereich in `allgemein` - wie `questions.clean_type` es beim Speichern taete."""
    AssetType = apps.get_model("projekte_bausteine", "AssetType")
    for kind in AssetType.objects.all().only("pk", "questions", "sections").iterator():
        if not kind.questions or kind.sections:
            continue
        questions = [{**q, "section": DEFAULT_SECTION} if isinstance(q, dict) else q for q in kind.questions]
        AssetType.objects.filter(pk=kind.pk).update(
            questions=questions, sections=[{"id": DEFAULT_SECTION, "label": "", "help": ""}])


class Migration(migrations.Migration):

    dependencies = [
        ('projekte_bausteine', '0002_suchtext'),
    ]

    operations = [
        migrations.AddField(
            model_name='assettype',
            name='sections',
            field=models.JSONField(blank=True, default=list),
        ),
        migrations.RunPython(fill_sections, migrations.RunPython.noop),
    ]
