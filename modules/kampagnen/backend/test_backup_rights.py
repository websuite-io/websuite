"""Konto-Import: die Herkunft einer Organisation schreibt nur ein Administrator (nur lesbar in `/api/db`)."""

import uuid

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.platform.backup import restore_atomically

from .models import Attribution


@pytest.fixture
def welt(db):
    User = get_user_model()
    chefin = User.objects.create_user("chefin", password="geheim123", is_staff=True)
    anna = User.objects.create_user("anna", password="geheim123")
    org = apps.get_model("crm", "Organization").objects.create(user=chefin, name="Acme")
    return chefin, anna, org


def test_herkunft_nur_vom_admin(welt):
    chefin, anna, org = welt
    row = {"id": str(uuid.uuid4()), "organization_id": str(org.pk), "form_name": "Kontakt", "utm_source": "erfunden"}
    written = restore_atomically(anna, {"kampagnen_attributions": [row]}, lambda path: None)
    assert not Attribution.objects.filter(pk=row["id"]).exists()
    assert written.get("Nur lesbar, nicht eingespielt") == 1

    restore_atomically(chefin, {"kampagnen_attributions": [row]}, lambda path: None)
    assert Attribution.objects.filter(pk=row["id"]).exists()
