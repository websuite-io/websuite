"""Die Demo-Skripte: einmal angelegt, allgemein gehalten."""

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command

from modules.scripts.backend.models import Script


@pytest.mark.django_db
def test_scripts_demo_legt_beide_einmal_an(capsys):
    get_user_model().objects.create_user("demo")
    call_command("scripts_demo", "--user", "demo")
    call_command("scripts_demo", "--user", "demo")
    skripte = Script.objects.filter(user__username="demo")
    assert sorted(s.kind for s in skripte) == ["phone", "video"]
    video = skripte.get(kind="video")
    texte = [s.section_text for s in video.sections.order_by("section_order")]
    assert len(texte) == 11 and video.root_section.section_order == 0
    assert texte[-1].endswith("Viele Grüße, demo")


@pytest.mark.django_db
def test_demo_daten_zeigen_das_team(settings):
    """Die Demo (Core 1.3.7): Telefonskript der Leitung geteilt, beide haben geuebt, die Team-Seite zeigt es."""
    from django.test import Client

    from core.backend.database.companies import first_company
    from core.backend.platform import demo as platform_demo
    from core.backend.platform.models import Share

    from . import demo
    from .models import LearningProgress

    User = get_user_model()
    chef = User.objects.create_user("chef", password="geheim-2026-x", is_staff=True)
    team = User.objects.create_user("team", password="geheim-2026-x")
    context = platform_demo.DemoContext(admin=chef, team=team, companies=[first_company()])
    demo.create(context)
    phone = Script.objects.get(user=chef, kind="phone")
    assert Share.objects.filter(table="scripts", row_id=phone.pk, group=demo.GROUP, level="read").exists()
    assert LearningProgress.objects.filter(user=chef).count() > LearningProgress.objects.filter(user=team).count() > 0
    client = Client()
    assert client.login(username="chef", password="geheim-2026-x")
    rows = client.get("/api/scripts/team").json()["scripts"]
    assert [r["title"] for r in rows] == [phone.title]
    assert {m["username"] for m in rows[0]["members"]} == {"chef", "team"}
    # Der Besitzer sieht an der Karte, dass sein Skript geteilt ist.
    assert client.get("/api/scripts/overview").json()["scripts"][str(phone.pk)]["shared"] == [demo.GROUP]
    # Ein zweites Mal legt nichts doppelt an.
    demo.create(context)
    assert Script.objects.filter(user=chef).count() == 2


@pytest.mark.django_db
def test_masse_im_leistungstest_verteilt_sich_auf_konten(monkeypatch):
    """
    Leistungstest (Core 1.3.8): Masse liegt bei der Leitung nur bis `MASS_PER_ACCOUNT`, der Rest bei
    stillgelegten Konten - mit Faktor 1000 hatte sonst ein Konto 99 900 Skripte, und seine Liste
    scheiterte an der Grenze von `/api/db` (400).
    """
    from django.test import Client

    from core.backend.database.companies import first_company
    from core.backend.platform import demo as platform_demo

    from . import demo

    monkeypatch.setattr(demo, "MASS_PER_ACCOUNT", 40)
    User = get_user_model()
    chef = User.objects.create_user("chef", password="geheim-2026-x", is_staff=True)
    team = User.objects.create_user("team", password="geheim-2026-x")
    context = platform_demo.DemoContext(admin=chef, team=team, companies=[first_company()], scale=2)
    demo.create(context)
    assert Script.objects.filter(title__startswith="Leistung").count() == 100
    assert Script.objects.filter(user=chef, title__startswith="Leistung").count() == 40
    others = User.objects.filter(username__startswith="leistung-skripte-")
    assert others.count() == 2 and not others.filter(is_active=True).exists()
    assert not any(user.has_usable_password() for user in others)
    client = Client()
    assert client.login(username="chef", password="geheim-2026-x")
    # Die Liste, wie die Seite sie laedt (eigene und geteilte), und der Lernstand dazu.
    assert len(client.get("/api/db/scripts?order=updated_at.desc").json()) == 42
    overview = client.get("/api/scripts/overview").json()["scripts"]
    assert len(overview) == 42
