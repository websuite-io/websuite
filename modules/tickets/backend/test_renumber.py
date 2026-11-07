"""Eine Organisation bekommt einmal eine neue Nummer (CRM, `organization_renumbered`): die Tickets ziehen mit."""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from modules.crm.public import renumber_organizations

from .models import Ticket


@pytest.fixture(autouse=True)
def ohne_projekte(settings):
    """
    Die Tickets fuer sich, wie ohne die Erweiterung `projekte.tickets`: die Nummer haengt an der
    Organisation (`O1T1`). Mit ihr kommt jedes Ticket an ein Projekt - das pruefen die Tests der
    Erweiterung (`modules/projekte/extensions/tickets/`).
    """
    from core.backend.registry.state import ModuleState, write_state

    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"projekte.tickets"})))


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


def test_tickets_ziehen_mit(anna):
    Organization = apps.get_model("crm", "Organization")
    a, b = (Organization.objects.create(user=anna, name=n) for n in ("A", "B"))  # O1, O2
    elf = Organization.objects.create(user=anna, name="Elf", number=11)
    t1 = Ticket.objects.create(user=anna, title="Drucker", organization=a)
    imprj = Ticket(user=anna, title="Im Projekt", organization=a)
    imprj.parent_hint = "O1PR1"
    imprj.save()
    t_b = Ticket.objects.create(user=anna, title="Bei B", organization=b)
    t_elf = Ticket.objects.create(user=anna, title="Bei Elf", organization=elf)
    vorher = Ticket.objects.get(pk=t1.pk).updated_at

    result = renumber_organizations({a.pk: 2, b.pk: 10012, elf.pk: 11})

    t1.refresh_from_db(), imprj.refresh_from_db(), t_b.refresh_from_db(), t_elf.refresh_from_db()
    assert (t1.parent, t1.display_id, t1.number) == ("O2", "O2T1", 1)
    assert (imprj.parent, imprj.display_id) == ("O2PR1", "O2PR1T1")
    assert t_b.display_id == "O10012T1"
    assert t_elf.display_id == "O11T1"  # `O1` vorn heisst nicht O11
    assert t1.updated_at == vorher
    assert result["others"]["tickets"] == 3
    # Das naechste Ticket zaehlt unter der neuen Nummer weiter.
    assert Ticket.objects.create(user=anna, title="Neu", organization=a).display_id == "O2T2"
