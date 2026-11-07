"""Der Spiegel fuer die Uebernahmen der anderen Module (`crm/public` `mirrored_records`) - und aus heisst aus."""

import pytest

from modules.crm.public import Organization, mirrored_records

from .models import ExternalLink, ExternalRecord


@pytest.mark.django_db
def test_spiegel_mit_organisationen_und_aus(settings):
    from core.backend.registry.state import ModuleState, write_state

    ads = Organization.objects.create(name="ADS-Dorland")
    record = ExternalRecord.objects.create(table="Sales", external_id="4", title="49",
                                           data={"Id": 4, "CreatedAt": "2026-03-07 23:53:08+00:00"})
    ExternalLink.objects.create(record=record, organization=ads)
    ExternalRecord.objects.create(table="Sales", external_id="10", title="19", data={"Id": 10})
    rows = mirrored_records("Sales")
    assert [(r["id"], r["organization_ids"], r["created_at"]) for r in rows] == [
        ("4", [str(ads.pk)], "2026-03-07 23:53:08+00:00"), ("10", [], "")]
    assert mirrored_records("Gibt es nicht") == []

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"crm.nocodb"})))
    assert mirrored_records("Sales") is None
