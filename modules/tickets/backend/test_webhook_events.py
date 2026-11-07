"""Die Ereignisse der Tickets folgen dem Verlauf: neu, Kommentar, Statuswechsel, erledigt."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform import events
from core.backend.platform.models import WebhookDelivery

from .models import Ticket, TicketEvent

ALL = ["tickets.ticket.created", "tickets.ticket.commented", "tickets.ticket.status_changed", "tickets.ticket.closed"]


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def names() -> list[str]:
    return list(WebhookDelivery.objects.order_by("created_at").values_list("event", flat=True))


def test_verlauf_wird_zu_ereignissen(db, django_capture_on_commit_callbacks):
    events.subscribe("https://hooks.example.org/in", ALL, label="n8n")
    anna = get_user_model().objects.create_user("anna")
    with django_capture_on_commit_callbacks(execute=True):
        ticket = Ticket.objects.create(user=anna, title="Drucker")
    with django_capture_on_commit_callbacks(execute=True):
        TicketEvent.objects.create(ticket=ticket, user=anna, kind=TicketEvent.COMMENT, body="Geht wieder", public=True)
    with django_capture_on_commit_callbacks(execute=True):
        ticket.status = Ticket.DONE
        ticket.save()

    assert names() == ["tickets.ticket.created", "tickets.ticket.commented", "tickets.ticket.status_changed",
                       "tickets.ticket.closed"]
    created = WebhookDelivery.objects.get(event="tickets.ticket.created").payload["data"]
    assert created["title"] == "Drucker" and created["number"].startswith("T")
    comment = WebhookDelivery.objects.get(event="tickets.ticket.commented").payload["data"]
    assert comment["comment"] == "Geht wieder" and comment["public"] is True
