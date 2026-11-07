"""
KPI je Unternehmen (Core 1.3.5, Stufe 6): Auswertungen rechnen nur ueber Ereignisse der Unternehmen,
die das Konto gerade sieht (Umschalter, `X-Company`) - und die ohne Unternehmen. Dieselbe gespeicherte
Auswertung zeigt jedem seine Zahlen; ein fremdes Unternehmen per Kopf gibt 403.
"""

import json

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.database import companies
from core.backend.platform.models import Company, CompanyMember, EventRecord
from core.backend.registry.access import write_access

PASSWORD = "geheim123"
ZEITREIHE = {"type": "timeseries", "kinds": ["crm.organization.created"], "days": 2, "interval": "day"}


@pytest.fixture
def welt(settings, tmp_path, db):
    settings.DATA_DIR = tmp_path
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, bert = (User.objects.create_user(n, password=PASSWORD) for n in ("anna", "bert"))
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=bert, company=erste)
    CompanyMember.objects.create(user=bert, company=zweite)
    write_access(settings.DATA_DIR, {"kpi": ("*",)})
    for company, n in ((erste, 1), (zweite, 2), (zweite, 3), (None, 4)):
        EventRecord.objects.create(at=timezone.now(), source="crm", kind="crm.organization.created", subject_type="crm.organization",
                                   subject_id=str(n), company=company,
                                   properties={"name": f"Firma {n}", "company_id": str(company.pk) if company else ""})
    return {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert}


def summe(response) -> int:
    assert response.status_code == 200, response.content
    return sum(sum(s["values"]) for s in response.json()["series"])


def query(client, spec, **headers):
    return client.post("/api/kpi/query", data=json.dumps(spec), content_type="application/json", **headers)


def test_jeder_sieht_seine_zahlen(client, welt):
    assert client.login(username="anna", password=PASSWORD)
    assert summe(query(client, ZEITREIHE)) == 2
    rows = query(client, {"type": "rows", "kinds": ["crm.organization.created"], "days": 2}).json()["rows"]
    assert sorted(r["properties"]["name"] for r in rows) == ["Firma 1", "Firma 4"]
    assert {k["kind"]: k["count"] for k in client.get("/api/kpi/kinds").json()["kinds"]} == {"crm.organization.created": 2}
    # bert unter „Alle“: alles; mit Wahl OpenMoto nur dessen und die ohne.
    client.logout()
    assert client.login(username="bert", password=PASSWORD)
    assert summe(query(client, ZEITREIHE)) == 4
    assert summe(query(client, ZEITREIHE, HTTP_X_COMPANY=str(welt["zweite"].pk))) == 3
    assert client.put("/api/companies/active", data=json.dumps({"company": str(welt["erste"].pk)}),
                      content_type="application/json").status_code == 200
    assert summe(query(client, ZEITREIHE)) == 2


def test_fremdes_unternehmen_per_kopf_gibt_es_nicht(client, welt):
    assert client.login(username="anna", password=PASSWORD)
    assert query(client, ZEITREIHE, HTTP_X_COMPANY=str(welt["zweite"].pk)).status_code == 403
    saved = client.post("/api/kpi/insights", data=json.dumps({"name": "Leads", "spec": ZEITREIHE}),
                        content_type="application/json").json()
    assert client.get(f"/api/kpi/insights/{saved['id']}", HTTP_X_COMPANY=str(welt["zweite"].pk)).status_code == 403
    assert summe_result(client.get(f"/api/kpi/insights/{saved['id']}")) == 2


def summe_result(response) -> int:
    assert response.status_code == 200, response.content
    return sum(sum(s["values"]) for s in response.json()["result"]["series"])
