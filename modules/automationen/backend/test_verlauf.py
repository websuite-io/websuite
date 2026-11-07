"""Verlauf je Feld (Core 1.3.8): was eine Regel mit einem Werkzeug aendert, steht dort mit dem Weg „Automation“."""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.database.actor import acting_as
from core.backend.platform.models import FieldChange

from . import rules
from .models import Rule


@pytest.fixture
def chef(db):
    return get_user_model().objects.create_user("chef", password="geheim123", is_staff=True)


def test_werkzeug_einer_regel_schreibt_den_weg_automation(chef):
    Ticket = apps.get_model("tickets", "Ticket")
    with acting_as(chef):
        ticket = Ticket.objects.create(user=chef, title="Drucker")
    rule = Rule.objects.create(name="Dringend", action=Rule.TOOL, created_by=chef,
                               config={"tool": "tickets_update", "arguments": {"ticket_id": str(ticket.pk), "priority": "high"}})
    assert rules.execute(rule, {}).startswith("Werkzeug")
    change = FieldChange.objects.get(table="tickets_tickets", row_id=str(ticket.pk), field="priority")
    assert (change.via, change.actor_name, change.new) == ("automation", "chef", "high")
