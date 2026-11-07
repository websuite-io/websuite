"""
Vorlagen fuer die Notizen eines Gespraechs - und ihre Platzhalter.

**Platzhalter** wie bei den Regeln der Automationen: `{name}` aus Kleinbuchstaben, Ziffern und `_`,
ersetzt per regulaerem Ausdruck (`PLACEHOLDER`), nie mit `format` oder `eval`. Unbekannte werden leer,
damit kein `{…}` im Text stehen bleibt. Bekannt sind `PLACEHOLDERS`.

**Wer sieht was.** Eine Vorlage fuer alle (`company` leer) sieht jedes Konto mit Zugang zum CRM,
eine eines Unternehmens nur, wer es gerade sieht. Verwalten nur Administratoren, die fuer alle nur,
wer zu allen Unternehmen gehoert (`companies.settings_company`).
"""

from __future__ import annotations

import re

from django.db.models import Q

from core.backend.database import companies

from .models import ConversationTemplate

PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
#: Was eine Vorlage einsetzen kann - Name -> Beschreibung (fuer den Tooltip in den Einstellungen).
PLACEHOLDERS = ("organisation", "ansprechpartner", "kontakte", "datum", "uhrzeit", "art", "ich", "teilnehmer")
MAX_BODY = 20_000


def render(body: str, values: dict) -> str:
    """Den Text mit eingesetzten Platzhaltern - ein Platzhalter wird nie selbst wieder ersetzt."""
    return PLACEHOLDER.sub(lambda m: str(values.get(m.group(1), "")), str(body or ""))


def visible(user):
    """Die Vorlagen, die dieses Konto waehlen kann - fuer alle und die seiner sichtbaren Unternehmen."""
    return ConversationTemplate.objects.filter(Q(company__isnull=True) | Q(company_id__in=companies.visible_ids(user)))


def company_filter(queryset, ids):
    """`Table.company_filter`: die fuer alle und die der Unternehmen `ids`."""
    return queryset.filter(Q(company__isnull=True) | Q(company_id__in=ids))


def out(template: ConversationTemplate) -> dict:
    return {"id": str(template.id), "kind": template.kind, "name": template.name, "body": template.body,
            "position": template.position, "is_default": template.is_default,
            "company_id": str(template.company_id) if template.company_id else None}


def make_default(template: ConversationTemplate) -> None:
    """Die Voreinstellung ihrer Art (im selben Geltungsbereich) - die bisherige ist es danach nicht mehr."""
    ConversationTemplate.objects.filter(kind=template.kind, company_id=template.company_id, is_default=True) \
        .exclude(pk=template.pk).update(is_default=False)

