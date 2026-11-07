"""
Messpunkte des CRM fuer den Leistungstest (Core 1.3.8, `register_load_check`) - die Liste, wie sie
die Seite Organisationen laedt, Filter, Suche, Dubletten einer Organisation, Export und Detailseite.
Grenzen aus dem Plan fuer 1.0: unter einer Sekunde bei 50 000 Organisationen.
"""


def _one_organization(context):
    """Eine Organisation aus der Masse - die mit den meisten Namensvettern hat am meisten Dubletten."""
    from .models import Organization

    org = Organization.objects.exclude(name_key="").order_by("number").values_list("pk", flat=True).last()
    return org


def _duplicates(context):
    org = _one_organization(context)
    return f"/api/crm/duplicates?organization_id={org}" if org else None


def _history(context):
    org = _one_organization(context)
    return f"/api/db/crm_activities?organization_id=eq.{org}&order=occurred_at.desc&limit=50" if org else None


def _contacts(context):
    org = _one_organization(context)
    return f"/api/db/crm_contacts?organization_id=eq.{org}" if org else None


CHECKS = [
    {"name": "crm.organizations.list", "label": "CRM: Organisationen (Liste, 500)",
     "path": "/api/db/crm_organizations?select=*&order=name&limit=500", "max_ms": 1000, "max_queries": 15},
    {"name": "crm.organizations.page", "label": "CRM: Organisationen, Seite mit Zahl",
     "path": "/api/db/crm_organizations?order=name&limit=50&offset=10000&count=exact", "max_ms": 1000, "max_queries": 15},
    {"name": "crm.organizations.filter", "label": "CRM: Filter Status und Ort",
     "path": "/api/db/crm_organizations?status=eq.kunde&city=eq.Berlin&order=name&limit=50&count=exact",
     "max_ms": 1000, "max_queries": 15},
    {"name": "crm.organizations.search", "label": "CRM: Suche in der Liste",
     "path": "/api/db/crm_organizations?q=Technik&order=name&limit=50&count=exact", "max_ms": 1000, "max_queries": 15},
    {"name": "crm.contacts.list", "label": "CRM: Kontakte (Liste, 500)",
     "path": "/api/db/crm_contacts?order=last_name&limit=500", "max_ms": 1000, "max_queries": 15},
    {"name": "crm.organization.contacts", "label": "CRM: Kontakte einer Organisation", "path": _contacts,
     "max_ms": 300, "max_queries": 15},
    {"name": "crm.organization.history", "label": "CRM: Chronik einer Organisation", "path": _history,
     "max_ms": 300, "max_queries": 15},
    {"name": "crm.duplicates.one", "label": "CRM: Dubletten einer Organisation", "path": _duplicates,
     "max_ms": 1000, "max_queries": 20},
    {"name": "crm.duplicates.all", "label": "CRM: alle Dubletten", "path": "/api/crm/duplicates",
     "max_ms": 5000, "max_queries": 20},
    {"name": "crm.export", "label": "CRM: Export Organisationen in Berlin (CSV)",
     "path": "/api/export/crm_organizations?format=csv&city=eq.Berlin", "max_ms": 10000, "max_queries": 30},
]
