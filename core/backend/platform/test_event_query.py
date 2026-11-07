"""Fragen an den Ereignisspeicher: Zeitreihe, Trichter, Liegezeit, Haeufigkeit, Liste - und Personen nur mit Recht."""

from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.platform import event_query as q
from core.backend.platform.models import EventRecord

JETZT = timezone.now()


def ereignis(art, tage_her=0, stunden=0, subject="", actor=None, **props):
    return EventRecord.objects.create(
        at=JETZT - timedelta(days=tage_her) + timedelta(hours=stunden), source=art.split(".")[0], kind=art,
        subject_type=art.rsplit(".", 1)[0], subject_id=subject, actor=actor, properties=props,
    )


@pytest.fixture
def vertrieb(db):
    anna = get_user_model().objects.create_user("anna")
    # Drei Leads; Lead 1 bekommt einen Anruf und wird Kunde, Lead 2 nur einen Anruf.
    for lead, tage in (("1", 5), ("2", 4), ("3", 3)):
        ereignis("crm.lead.created", tage, subject=lead, actor=anna, status="lead")
    ereignis("crm.activity.created", 4, subject="a1", actor=anna, kind="call", lead_id="1", dauer=120)
    ereignis("crm.activity.created", 3, subject="a2", actor=anna, kind="call", lead_id="2", dauer=60)
    ereignis("crm.activity.created", 3, subject="a3", actor=anna, kind="note", lead_id="2")
    ereignis("crm.lead.status_changed", 2, subject="1", status_to="kunde")
    return anna


def test_zeitreihe_zaehlt_je_tag_und_gruppe(vertrieb):
    out = q.run({"type": "timeseries", "kinds": ["crm.activity.created"], "days": 7, "interval": "day",
                 "group_by": "prop:kind"})
    gruppen = {s["group"]: sum(s["values"]) for s in out["series"]}
    assert gruppen == {"call": 2, "note": 1}
    assert len(out["buckets"]) in (7, 8)


def test_zeitreihe_summe_eines_feldes_mit_filter(vertrieb):
    out = q.run({"type": "timeseries", "kinds": ["crm.activity.created"], "days": 7, "metric": "sum",
                 "field": "prop:dauer", "filters": [{"key": "prop:kind", "op": "eq", "value": "call"}]})
    assert sum(v for v in out["series"][0]["values"] if v) == 180


def test_trichter_ueber_bezug_und_feld(vertrieb):
    out = q.run({"type": "funnel", "days": 30, "steps": [
        {"kind": "crm.lead.created", "label": "Lead"},
        {"kind": "crm.activity.created", "case": "prop:lead_id",
         "filters": [{"key": "prop:kind", "op": "eq", "value": "call"}], "label": "Angerufen"},
        {"kind": "crm.lead.status_changed", "filters": [{"key": "prop:status_to", "op": "eq", "value": "kunde"}],
         "label": "Kunde"},
    ]})
    assert [s["count"] for s in out["steps"]] == [3, 2, 1]
    assert out["steps"][2]["of_previous"] == 0.5 and out["steps"][2]["of_first"] == round(1 / 3, 4)


def test_liegezeit_von_lead_bis_kunde(vertrieb):
    out = q.run({"type": "duration", "days": 30, "from": {"kind": "crm.lead.created"},
                 "to": {"kind": "crm.lead.status_changed"}})
    assert out["count"] == 1 and out["open"] == 2
    assert round(out["avg_s"]) == 3 * 86400 and out["longest"][0]["case"] == "1"


def test_haeufigkeit_je_vorgang(vertrieb):
    out = q.run({"type": "frequency", "days": 30, "kinds": ["crm.activity.created"], "case": "prop:lead_id"})
    assert (out["cases"], out["total"]) == (2, 3)
    assert out["distribution"] == [{"times": 1, "cases": 1}, {"times": 2, "cases": 1}]


def test_liste_ohne_personen(vertrieb):
    out = q.run({"type": "rows", "days": 30, "kinds": ["crm.lead.created"]})
    assert out["total"] == 3 and all(r["actor_id"] is None for r in out["rows"])
    mit = q.run({"type": "rows", "days": 30, "kinds": ["crm.lead.created"]}, people=True)
    assert all(r["actor_id"] == vertrieb.pk for r in mit["rows"])


def test_personen_nur_mit_recht(vertrieb):
    spec = {"type": "timeseries", "kinds": ["crm.lead.created"], "group_by": "actor"}
    with pytest.raises(q.QueryError, match="Personen"):
        q.run(spec)
    assert q.run(spec, people=True)["series"][0]["group"] == str(vertrieb.pk)
    with pytest.raises(q.QueryError):
        q.run({"type": "rows", "kinds": ["crm.lead.created"], "filters": [{"key": "actor", "value": "1"}]})


def test_unsinn_wird_ein_satz(db):
    for spec in ({"type": "x"}, {"type": "timeseries"}, {"type": "timeseries", "kinds": ["a.b.c"], "interval": "jahr"},
                 {"type": "funnel", "steps": [{"kind": "a.b.c"}]}, {"type": "rows", "kinds": ["a.b.c"], "days": "viele"}):
        with pytest.raises(q.QueryError):
            q.run(spec)


def test_arten_mit_feldern(vertrieb):
    arten = {k["kind"]: k for k in q.kinds()}
    assert arten["crm.activity.created"]["count"] == 3
    assert {"kind", "lead_id", "dauer"} <= set(arten["crm.activity.created"]["fields"])
