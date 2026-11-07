# Bausteine 0.3: am Meilenstein nur noch „Baustein“ - „braucht“ faellt weg, hoechstens einer je Meilenstein.
#
# - Verknuepfungen „braucht“ werden geloescht; hat ein Meilenstein mehrere, bleibt die aelteste.
# - Vorlagen: `ext["projekte.bausteine"]` von `{"delivers": [...], "needs": [...]}` zu `{"type": art}`
#   (die erste gelieferte Art); nur „braucht“ - der Teil faellt weg.

from django.db import migrations, models

KEY = "projekte.bausteine"


def links_vereinfachen(apps, schema_editor):
    MilestoneAsset = apps.get_model("projekte_bausteine", "MilestoneAsset")
    MilestoneAsset.objects.filter(role="needs").delete()
    seen = set()
    extra = []
    for pk, milestone in MilestoneAsset.objects.order_by("created_at", "pk").values_list("pk", "milestone_id"):
        if milestone in seen:
            extra.append(pk)
        seen.add(milestone)
    MilestoneAsset.objects.filter(pk__in=extra).delete()


def part_of(value):
    if not isinstance(value, dict):
        return None
    if value.get("type"):
        return {"type": value["type"]}
    delivers = value.get("delivers")
    if isinstance(delivers, list) and delivers:
        return {"type": delivers[0]}
    return None


def vorlagen_vereinfachen(apps, schema_editor):
    ProjectTemplate = apps.get_model("projekte", "ProjectTemplate")
    for template in ProjectTemplate.objects.all().only("pk", "items").iterator():
        changed = False
        items = []
        for item in template.items or []:
            ext = item.get("ext") if isinstance(item, dict) else None
            if isinstance(ext, dict) and KEY in ext:
                part = part_of(ext[KEY])
                if part != ext[KEY]:
                    changed = True
                    ext = {**ext, KEY: part} if part else {k: v for k, v in ext.items() if k != KEY}
                    item = {**item, "ext": ext} if ext else {k: v for k, v in item.items() if k != "ext"}
            items.append(item)
        if changed:
            ProjectTemplate.objects.filter(pk=template.pk).update(items=items)


class Migration(migrations.Migration):

    dependencies = [
        ('projekte_bausteine', '0003_bereiche'),
        ('projekte', '0012_anhaenge_meldungen'),
    ]

    operations = [
        migrations.RunPython(links_vereinfachen, migrations.RunPython.noop),
        migrations.RunPython(vorlagen_vereinfachen, migrations.RunPython.noop),
        migrations.RemoveConstraint(
            model_name='milestoneasset',
            name='projekte_bausteine_link_unique',
        ),
        migrations.RemoveField(
            model_name='milestoneasset',
            name='role',
        ),
        migrations.AddConstraint(
            model_name='milestoneasset',
            constraint=models.UniqueConstraint(fields=('milestone',), name='projekte_bausteine_one_per_milestone'),
        ),
    ]
