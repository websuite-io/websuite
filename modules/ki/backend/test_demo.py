"""Demo-Daten der KI (KI 1.0): Unterhaltungen der Demo-Konten - je Konto, in der Vergangenheit, ohne Bremse."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.database.companies import first_company
from core.backend.platform import demo as core_demo
from core.backend.registry import DEMO_DATA, LOAD_CHECKS

from . import api, demo
from .models import Conversation, Message


@pytest.fixture
def kontext(db, settings):
    settings.DEMO = True
    User = get_user_model()
    return core_demo.DemoContext(admin=User.objects.create_user("chef", is_staff=True),
                                 team=User.objects.create_user("team"), companies=[first_company()])


def test_angemeldet():
    assert DEMO_DATA["ki"].create is demo.create
    assert {c.name for c in LOAD_CHECKS if c.module == "ki"} == {"ki.unterhaltungen", "ki.unterhaltung", "ki.status"}


def test_unterhaltungen_je_konto(kontext):
    result = demo.create(kontext)
    assert Conversation.objects.filter(user=kontext.admin).count() == len(demo.DEMO["admin"])
    assert Conversation.objects.filter(user=kontext.team).count() == len(demo.DEMO["team"])
    # Jede Nachricht gehoert dem Konto ihrer Unterhaltung - so filtern /api/db und die Sicherung.
    assert not Message.objects.filter(conversation__user=kontext.admin, user=kontext.team).exists()
    assert not Message.objects.filter(conversation__user=kontext.team, user=kontext.admin).exists()
    assert str(len(demo.DEMO["admin"]) + len(demo.DEMO["team"])) in str(result["summary"])


def test_demo_bremst_niemanden(kontext):
    """Die Zeiten liegen zurueck - die Bremse zaehlt die Fragen der letzten Stunde."""
    demo.create(kontext)
    assert api._asked(kontext.admin, kontext.now - api.timedelta(hours=1)) == 0
    assert not api._over_limit(kontext.admin)


def test_masse_im_leistungstest(kontext, monkeypatch):
    monkeypatch.setattr(demo, "BULK_CONVERSATIONS", 6)
    monkeypatch.setattr(demo, "BULK_MESSAGES", 4)
    monkeypatch.setattr(demo, "LONG_MESSAGES", 10)
    kontext.scale = 2
    demo.create(kontext)
    long = Conversation.objects.get(title=demo.LONG_TITLE)
    assert long.user == kontext.admin and long.messages.count() == 10
    assert Message.objects.filter(conversation__title__startswith="Antwort an Kunden").count() == 4
    # Abwechselnd Frage und Antwort, in der Reihenfolge der Zeit.
    assert [m.role for m in long.messages.all()][:4] == ["user", "assistant", "user", "assistant"]
    assert not api._over_limit(kontext.admin)
