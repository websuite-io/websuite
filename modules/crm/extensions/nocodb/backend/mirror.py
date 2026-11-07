"""
Der Spiegel fuer andere (Nummern Stufe 4): was `crm/public` `mirrored_records(table)` herausgibt.

Nur lesen - geaendert wird der Spiegel allein vom Abgleich mit NocoDB. Je Zeile die Organisationen
ihrer Verknuepfungen (`ExternalLink.organization`, seit CRM 0.7), damit die Uebernahmen nicht selbst
suchen muessen.
"""

from .models import ExternalLink, ExternalRecord


class Mirror:
    def records(self, table: str) -> list[dict]:
        rows = list(ExternalRecord.objects.filter(table=table).order_by("pk"))
        links: dict = {}
        for record_id, org in ExternalLink.objects.filter(record__in=rows, organization__isnull=False) \
                .values_list("record_id", "organization_id"):
            links.setdefault(record_id, set()).add(str(org))
        out = []
        for row in rows:
            orgs = sorted(links.get(row.pk, ()))
            data = dict(row.data or {})
            out.append({
                "id": str(row.external_id), "title": row.title, "data": data,
                "created_at": str(data.get("CreatedAt") or ""), "updated_at": str(data.get("UpdatedAt") or ""),
                "organization_ids": orgs,
            })
        out.sort(key=lambda r: (int(r["id"]) if r["id"].isdigit() else 10**12, r["id"]))
        return out
