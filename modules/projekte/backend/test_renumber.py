"""Eine Organisation bekommt einmal eine neue Nummer (CRM, `organization_renumbered`): die Projekte ziehen mit."""

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from modules.crm.public import renumber_organizations

from .models import Project


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


def test_projekte_ziehen_mit(anna):
    Organization = apps.get_model("crm", "Organization")
    a = Organization.objects.create(user=anna, name="A")
    elf = Organization.objects.create(user=anna, name="Elf", number=11)
    p = Project.objects.create(user=anna, name="Webseite", organization=a)
    p_elf = Project.objects.create(user=anna, name="Shop", organization=elf)

    result = renumber_organizations({a.pk: 10012, elf.pk: 11})

    p.refresh_from_db(), p_elf.refresh_from_db()
    assert (p.display_id, p.number) == ("O10012PR1", 1)
    assert p_elf.display_id == "O11PR2"
    assert result["others"] == {"projects": 1}
    # `PR{n}` zaehlt ueber alle Projekte (Nummern Stufe 2).
    assert Project.objects.create(user=anna, name="Neu", organization=a).display_id == "O10012PR3"
