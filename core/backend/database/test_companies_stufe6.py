"""
Mehrere Unternehmen, Stufe 6 (Core 1.3.5): Kurzzeichen vor Nummern, Einstellungen je Unternehmen
(wer welche Zeile meint und schreiben darf) und das Unternehmen am Ereignisspeicher samt Abfragen.

Die Bausteine an echten Tabellen pruefen die Module (Tickets: Fristen, Projekte: Nummern, KPI).
"""

import json

import pytest
from django.utils import timezone
from ninja.errors import HttpError

from core.backend.database import companies
from core.backend.platform import event_log
from core.backend.platform import event_query as q
from core.backend.platform.models import Company, EventRecord

from .test_companies import PASSWORD, call, firmen, leute, login  # noqa: F401 - Fixtures

__all__ = ["firmen", "leute"]


def test_kurzzeichen_vor_der_nummer_nur_wenn_eingeschaltet(firmen):
    erste, zweite = firmen
    assert companies.number_prefix(zweite.pk) == ""
    assert companies.number_prefix(None) == ""
    zweite.number_prefix = True
    zweite.save()
    assert companies.number_prefix(zweite.pk) == "OM-"
    assert companies.number_prefix(erste.pk) == ""
    assert companies.numbered_companies() == [str(zweite.pk)]


def test_kurzzeichen_vor_der_nummer_in_den_einstellungen(client, leute, firmen):
    _, zweite = firmen
    login(client, leute["chefin"])
    answer = call(client, "patch", f"/api/companies/admin/{zweite.pk}", {"number_prefix": True})
    assert answer.status_code == 200, answer.content
    assert answer.json()["number_prefix"] is True
    assert call(client, "patch", f"/api/companies/admin/{zweite.pk}", {"number_prefix": "ja"}).status_code == 400
    # Wer kein Admin ist, aendert es nicht.
    login(client, leute["bert"])
    assert call(client, "patch", f"/api/companies/admin/{zweite.pk}", {"number_prefix": False}).status_code == 403
    zweite.refresh_from_db()
    assert zweite.number_prefix is True


def test_einstellungen_je_unternehmen_wer_was_meint(leute, firmen):
    erste, zweite = firmen
    anna, bert, cora, chefin = leute["anna"], leute["bert"], leute["cora"], leute["chefin"]
    # Leer und „all“: die gemeinsame Zeile - lesen darf jeder.
    assert companies.settings_company(anna, "") is None
    assert companies.settings_company(anna, "all") is None
    # Schreiben nur, wer zu allen gehoert: bert (beide), die Admin - nicht anna (nur das erste).
    with pytest.raises(HttpError) as refused:
        companies.settings_company(anna, "", write=True)
    assert refused.value.status_code == 403
    assert companies.settings_company(bert, None, write=True) is None
    assert companies.settings_company(chefin, "all", write=True) is None
    # Ein Unternehmen: nur ein eigenes - ein fremdes gibt es nicht (404), Unsinn auch nicht.
    assert companies.settings_company(cora, str(zweite.pk), write=True) == str(zweite.pk)
    for user, value in ((anna, str(zweite.pk)), (cora, str(erste.pk)), (anna, "kaputt")):
        with pytest.raises(HttpError) as missing:
            companies.settings_company(user, value, write=True)
        assert missing.value.status_code == 404
    # Ein abgeschaltetes Unternehmen zaehlt bei „zu allen“ nicht.
    zweite.active = False
    zweite.save()
    companies.forget(anna)
    assert companies.belongs_to_all(anna)


def test_ereignis_bekommt_sein_unternehmen_aus_den_daten(firmen):
    _, zweite = firmen
    event_log.from_module_event({"event": "core.probe.created", "data": {"id": "1", "company_id": str(zweite.pk)}},
                                "core")
    event_log.from_module_event({"event": "core.probe.created", "data": {"id": "2", "company_id": "gibt-es-nicht"}},
                                "core")
    event_log.from_module_event({"event": "core.probe.created", "data": {"id": "3"}}, "core")
    event_log.record("core.probe.created", source="core", subject_id="4", company=str(zweite.pk))
    found = dict(EventRecord.objects.values_list("subject_id", "company_id"))
    assert found == {"1": zweite.pk, "2": None, "3": None, "4": zweite.pk}


def _ereignis(company, **props):
    return EventRecord.objects.create(at=timezone.now(), source="crm", kind="crm.lead.created",
                                      subject_type="crm.lead", subject_id=str(props.get("n", "")),
                                      properties={**props, "geheim": f"von {company.short if company else '-'}"},
                                      company=company)


def test_abfragen_lesen_nur_gesehene_unternehmen_und_die_ohne(firmen):
    erste, zweite = firmen
    _ereignis(erste, n=1)
    _ereignis(zweite, n=2)
    _ereignis(zweite, n=3)
    _ereignis(None, n=4)
    spec = {"type": "timeseries", "kinds": ["crm.lead.created"], "days": 2, "interval": "day"}
    total = lambda out: sum(sum(s["values"]) for s in out["series"])
    assert total(q.run(spec)) == 4
    assert total(q.run(spec, companies=[str(erste.pk)])) == 2
    assert total(q.run(spec, companies=[str(zweite.pk)])) == 3
    assert total(q.run(spec, companies=[])) == 1
    # Die Liste zeigt keine Eigenschaft eines fremden Unternehmens.
    rows = q.run({"type": "rows", "kinds": ["crm.lead.created"], "days": 2}, companies=[str(erste.pk)])["rows"]
    assert {r["properties"]["geheim"] for r in rows} == {f"von {erste.short}", "von -"}
    # Aufteilen nach Unternehmen.
    out = q.run({**spec, "group_by": "company"})
    assert {s["group"]: sum(s["values"]) for s in out["series"]} == {str(erste.pk): 1, str(zweite.pk): 2, "None": 1}
    # Was im Speicher steht: Anzahl nur aus gesehenen.
    counts = {k["kind"]: k["count"] for k in q.kinds(companies=[str(erste.pk)])}
    assert counts == {"crm.lead.created": 2}


def test_kpi_einer_firma_erreicht_keine_fremden_ereignisse_ueber_den_kopf(client, leute, firmen):
    """`X-Company` mit einem fremden Unternehmen endet mit 403 - auch fuer Abfragen eines Moduls."""
    _, zweite = firmen
    login(client, leute["anna"])
    answer = client.get("/api/companies", HTTP_X_COMPANY=str(zweite.pk))
    assert answer.status_code == 403
    assert json.loads(answer.content)["detail"]


def test_eigene_tabelle_zaehlt_je_unternehmen_mit_kurzzeichen(firmen):
    """Core 1.3.8: mit „Kurzzeichen vor die Nummer“ eigener Kreis (`OM-FZ1`), die anderen zaehlen gemeinsam."""
    from core.backend.database.custom_tables import update_display_ids
    from core.backend.platform.models import CustomRecord, CustomTable

    erste, zweite = firmen
    zweite.number_prefix = True
    zweite.save()
    tabelle = CustomTable.objects.create(name="t_fahrzeug", label_de="Fahrzeug", plural_de="Fahrzeuge", prefix="FZ",
                                         per_company=True)

    def neu(firma):
        return CustomRecord.objects.create(table=tabelle, company=firma).display_id

    assert [neu(zweite), neu(erste), neu(zweite), neu(erste), neu(erste)] == ["OM-FZ1", "FZ1", "OM-FZ2", "FZ2", "FZ3"]
    # Die Vorsilbe der Tabelle aendern: das Kurzzeichen bleibt stehen.
    tabelle.prefix = "KFZ"
    tabelle.save()
    update_display_ids(tabelle)
    assert sorted(CustomRecord.objects.filter(table=tabelle).values_list("display_id", flat=True)) == [
        "KFZ1", "KFZ2", "KFZ3", "OM-KFZ1", "OM-KFZ2"]
    # Eine Tabelle fuer alle Unternehmen zaehlt weiter gemeinsam, auch mit Kurzzeichen.
    gemeinsam = CustomTable.objects.create(name="t_alle", label_de="A", plural_de="As", prefix="A")
    assert [CustomRecord.objects.create(table=gemeinsam, company=f).display_id for f in (zweite, erste)] == ["A1", "A2"]


def test_sicherung_haelt_den_kreis_je_unternehmen(firmen):
    """Eine eingespielte Nummer setzt den Kreis ihres Unternehmens weiter - die naechste ist frei."""
    from django.contrib.auth import get_user_model

    from core.backend.platform.backup import CustomTablesBackup
    from core.backend.platform.models import CustomRecord, CustomTable

    erste, zweite = firmen
    zweite.number_prefix = True
    zweite.save()
    tabelle = CustomTable.objects.create(name="t_kfz", label_de="K", plural_de="Ks", prefix="FZ", per_company=True)
    chefin = get_user_model().objects.create_user("chefin", password="x", is_staff=True)
    daten = {"custom_records": [{"table": "t_kfz", "id": "11111111-1111-4111-8111-111111111111", "number": 7,
                                 "company_id": str(zweite.pk)}]}
    CustomTablesBackup().restore(chefin, daten, None, [])
    assert CustomRecord.objects.get(pk="11111111-1111-4111-8111-111111111111").display_id == "OM-FZ7"
    assert CustomRecord.objects.create(table=tabelle, company=zweite).display_id == "OM-FZ8"
    assert CustomRecord.objects.create(table=tabelle, company=erste).display_id == "FZ1"
