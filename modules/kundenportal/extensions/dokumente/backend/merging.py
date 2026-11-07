"""
Zusammenfuehren im CRM (0.8): die Dokumente im Portal haengen an der Organisation als Kennung in Text
(`PortalDocument.organization_id`) - sie ziehen zum Ziel mit. Die Vorschau nennt ihre Zahl; dass Kunden
des Ziels sie danach sehen, bestaetigt das Team ueber die Zugaenge (`kundenportal.merging`).
"""

from core.backend.i18n import tr

from .models import PortalDocument


def check(sender, source_ids, target_id, user, **kwargs) -> list[dict]:
    count = PortalDocument.objects.filter(organization_id__in=[str(i) for i in source_ids]).count()
    return [{"kind": "kundenportal_dokumente.portaldocument", "label": tr("Dokumente im Portal"), "count": count}] \
        if count else []


def merged(sender, source_id, target_id, user, **kwargs) -> None:
    PortalDocument.objects.filter(organization_id=str(source_id)).update(organization_id=str(target_id))
