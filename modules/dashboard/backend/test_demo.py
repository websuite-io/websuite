"""Demo-Daten des Dashboards: Anordnung der Demo-Konten und Vorlagen (0.4), eine davon Vorgabe der Gruppe."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group

from core.backend.database.companies import first_company
from core.backend.platform import demo as core_demo
from core.backend.platform.models import ModuleSettings, Share
from core.backend.registry import DEMO_DATA

from . import demo
from .models import BoardTemplate


@pytest.fixture
def kontext(db, settings):
    settings.DEMO = True
    User = get_user_model()
    team = User.objects.create_user("team")
    team.groups.add(Group.objects.create(name="Vertrieb"))
    return core_demo.DemoContext(admin=User.objects.create_user("chef", is_staff=True), team=team,
                                 companies=[first_company()])


def test_angemeldet():
    assert DEMO_DATA["dashboard"].create is demo.create and DEMO_DATA["dashboard"].clear is demo.clear


def test_anordnung_und_vorlagen(kontext):
    demo.create(kontext)
    demo.create(kontext)  # zweimal: nichts doppelt
    assert ModuleSettings.objects.get(user=kontext.team, module="dashboard").values["boards"][0]["name"] == "Dashboard"
    templates = BoardTemplate.objects.filter(user=kontext.admin)
    assert sorted(templates.values_list("name", flat=True)) == ["Technik", "Vertrieb"]
    assert [t.name for t in templates if t.default_since] == ["Vertrieb"]
    assert Share.objects.filter(table="dashboard_templates", group="Vertrieb").count() == 2
    demo.clear(kontext)
    assert not BoardTemplate.objects.exists() and not Share.objects.filter(table="dashboard_templates").exists()
