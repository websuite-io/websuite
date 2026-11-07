"""Der Datenkatalog: was ein Modul liefert - aus der Registry, mit Zahlen aus dem Ereignisspeicher."""

import json

import pytest
from django.contrib.auth import get_user_model


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def test_nur_administratoren(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/modules/crm/data").status_code == 403
