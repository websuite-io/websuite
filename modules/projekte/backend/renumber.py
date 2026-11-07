"""
Eine Organisation hat eine neue Nummer (`crm/public`, `organization_renumbered`, einmal beim
Umstellen auf die KontaktID): die Projekte, deren Nummer mit ihr beginnt, ziehen mit
(`O5PR2` -> `O10012PR2`). `number` bleibt.
"""

from modules.crm.public import replace_number_prefix

from .models import Project


def on_organization_renumbered(sender, organization_id, old, new, **kwargs) -> dict:
    if not old:
        return {}
    changed = []
    # `contains`: auch mit dem Kurzzeichen eines Unternehmens davor (`OM-O5PR2`, Stufe 6).
    for project in Project.all_objects.filter(display_id__contains=old).only("pk", "display_id"):
        display = replace_number_prefix(project.display_id, old, new)
        if display != project.display_id:
            project.display_id = display
            changed.append(project)
    # `bulk_update` laesst `updated_at` stehen - geaendert hat sich nur die Nummer.
    Project.all_objects.bulk_update(changed, ["display_id"], batch_size=500)
    return {"projects": len(changed)} if changed else {}
