"""Konto-Import: eine Webseite gehoert dem, der sie einspielt - ausser ein Admin stellt her."""

import uuid

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.backup import restore_atomically

from .models import Website


@pytest.fixture
def konten(db):
    User = get_user_model()
    return (User.objects.create_user("chefin", password="geheim123", is_staff=True),
            User.objects.create_user("anna", password="geheim123"))


def test_kein_fremder_urheber(konten):
    chefin, anna = konten
    row = {"id": str(uuid.uuid4()), "user_id": chefin.pk, "name": "Shop", "url": "https://shop.example"}
    restore_atomically(anna, {"webseiten_sites": [row]}, lambda path: None)
    assert Website.objects.get(pk=row["id"]).user_id == anna.pk

    row2 = {**row, "id": str(uuid.uuid4())}
    restore_atomically(chefin, {"webseiten_sites": [row2]}, lambda path: None)
    assert Website.objects.get(pk=row2["id"]).user_id == chefin.pk


def test_pruefungen_nur_lesbar(konten):
    _chefin, anna = konten
    written = restore_atomically(anna, {"webseiten_checks": [{"id": 1}]}, lambda path: None)
    assert written.get("Nur lesbar, nicht eingespielt") == 1
