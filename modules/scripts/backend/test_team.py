"""
Lernstand des Teams (Recht `scripts.team`) und Platz der Aufnahmen (1.0) - `api.py`.
"""

import json
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile
from django.utils import timezone

from core.backend.platform.models import ModuleSettings, Share
from core.backend.registry.rights import read_rights, with_entry, write_rights

from .api import scheduled_cleanup
from .models import LearningProgress, Recording, Script, ScriptRun, ScriptSection


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def team(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    User = get_user_model()
    vertrieb = Group.objects.create(name="Vertrieb")
    lead = User.objects.create_user("lea", password="geheim123")
    anna = User.objects.create_user("anna", password="geheim123")
    ben = User.objects.create_user("ben", password="geheim123")
    for user in (lead, anna, ben):
        user.groups.add(vertrieb)
    return lead, anna, ben


def grant_team(username):
    from django.conf import settings

    write_rights(settings.DATA_DIR, with_entry(read_rights(settings.DATA_DIR), "users", username, ["scripts.team"]))


def login(client, name):
    client.logout()
    assert client.login(username=name, password="geheim123")


def shared_script(owner):
    script = Script.objects.create(user=owner, title="Kaltakquise")
    a = ScriptSection.objects.create(user=owner, script=script, section_order=1)
    b = ScriptSection.objects.create(user=owner, script=script, section_order=2)
    Share.objects.create(table="scripts", row_id=script.pk, group="Vertrieb", level="read")
    return script, a, b


def test_team_progress_needs_the_right(client, team):
    lead, _, _ = team
    shared_script(lead)
    login(client, "anna")
    assert client.get("/api/scripts/team").status_code == 403


def test_team_progress_shows_each_member_without_their_texts(client, team):
    lead, anna, ben = team
    script, a, b = shared_script(lead)
    future = timezone.now() + timedelta(days=3)
    LearningProgress.objects.create(user=anna, section=a, reliability_score=15, speech_score=15, due_at=future,
                                    last_practiced=timezone.now())
    LearningProgress.objects.create(user=anna, section=b, reliability_score=15, speech_score=15, due_at=future)
    LearningProgress.objects.create(user=ben, section=a, reliability_score=6)
    ScriptRun.objects.create(user=anna, script=script, channel="typed")
    # Ein Skript ohne Freigabe erscheint nicht.
    Script.objects.create(user=lead, title="Privat")
    grant_team("lea")
    login(client, "lea")

    body = client.get("/api/scripts/team").json()
    assert [s["title"] for s in body["scripts"]] == ["Kaltakquise"]
    members = {m["username"]: m for m in body["scripts"][0]["members"]}
    assert set(members) == {"lea", "anna", "ben"}
    assert members["anna"]["percent"] == 100 and members["anna"]["mastered"] == 2
    assert members["anna"]["due"] == 0 and members["anna"]["runs"] == 1
    assert members["ben"]["started"] == 1 and members["ben"]["due"] == 2
    assert members["lea"]["percent"] == 0
    assert "typed_text" not in json.dumps(body)


def test_team_progress_never_shows_a_script_the_lead_does_not_see(client, team):
    lead, anna, _ = team
    outsider = get_user_model().objects.create_user("otto", password="geheim123")
    script = Script.objects.create(user=outsider, title="Fremd")
    Share.objects.create(table="scripts", row_id=script.pk, group="Technik", level="read")
    grant_team("lea")
    login(client, "lea")
    assert client.get("/api/scripts/team").json() == {"scripts": []}


def test_team_progress_only_the_leads_groups_and_companies(client, team):
    from core.backend.database.companies import first_company
    from core.backend.platform.models import Company, CompanyMember

    lead, anna, ben = team
    script, _, _ = shared_script(lead)
    otto = get_user_model().objects.create_user("otto", password="geheim123")
    otto.groups.add(Group.objects.create(name="Technik"))
    Share.objects.create(table="scripts", row_id=script.pk, group="Technik", level="read")
    grant_team("lea")
    login(client, "lea")
    body = client.get("/api/scripts/team").json()["scripts"][0]
    assert body["groups"] == ["Vertrieb"]
    assert {m["username"] for m in body["members"]} == {"lea", "anna", "ben"}

    # Zwei Unternehmen: Konten, die keines mit dem Leitenden teilen, fehlen.
    erste = first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", color="series-3", position=1)
    CompanyMember.objects.create(user=lead, company=erste)
    CompanyMember.objects.create(user=anna, company=erste)
    CompanyMember.objects.create(user=ben, company=zweite)
    body = client.get("/api/scripts/team").json()["scripts"][0]
    assert {m["username"] for m in body["members"]} == {"lea", "anna"}

    # Administratoren sehen alle Gruppen (auch die, in denen sie nicht sind).
    chefin = get_user_model().objects.create_user("chefin", password="geheim123", is_staff=True)
    chefin.groups.add(Group.objects.get(name="Technik"))  # sieht das Skript ueber die Freigabe
    grant_team("chefin")
    login(client, "chefin")
    body = client.get("/api/scripts/team").json()["scripts"][0]
    assert body["groups"] == ["Technik", "Vertrieb"]
    assert {m["username"] for m in body["members"]} == {"lea", "anna", "ben", "otto", "chefin"}


def recording(user, section, days_old, size=10):
    take = Recording.objects.create(user=user, section=section, kind="audio", file_size=size)
    take.file.save(f"take-{take.pk}.webm", ContentFile(b"x" * size), save=True)
    Recording.objects.filter(pk=take.pk).update(created_at=timezone.now() - timedelta(days=days_old))
    return take


def test_storage_counts_only_own_recordings(client, team, media):
    lead, anna, _ = team
    script, a, _ = shared_script(lead)
    recording(anna, a, 1, size=100)
    recording(lead, a, 1, size=7)
    login(client, "anna")
    body = client.get("/api/scripts/storage").json()
    assert body["bytes"] == 100 and body["count"] == 1
    assert body["scripts"][0]["title"] == "Kaltakquise"


def test_cleanup_deletes_only_old_own_recordings(client, team, media):
    lead, anna, _ = team
    script, a, _ = shared_script(lead)
    old = recording(anna, a, 40)
    fresh = recording(anna, a, 2)
    foreign = recording(lead, a, 40)
    login(client, "anna")
    assert client.post("/api/scripts/storage/cleanup", data=json.dumps({"days": 30}),
                       content_type="application/json").json()["deleted"] == 1
    assert not Recording.objects.filter(pk=old.pk).exists()
    assert Recording.objects.filter(pk__in=[fresh.pk, foreign.pk]).count() == 2
    assert client.post("/api/scripts/storage/cleanup", data=json.dumps({"days": "x"}),
                       content_type="application/json").status_code == 400


def test_the_schedule_follows_each_accounts_setting(team, media):
    lead, anna, ben = team
    script, a, _ = shared_script(lead)
    recording(anna, a, 40)
    kept = recording(ben, a, 40)
    ModuleSettings.objects.create(user=anna, module="scripts", values={"recordings_keep_days": 30})
    scheduled_cleanup()
    assert list(Recording.objects.values_list("pk", flat=True)) == [kept.pk]


def test_overview_counts_own_progress_on_visible_scripts(client, team):
    lead, anna, _ = team
    script, a, b = shared_script(lead)
    LearningProgress.objects.create(user=anna, section=a, reliability_score=9, speech_score=4,
                                    due_at=timezone.now() + timedelta(days=1))
    LearningProgress.objects.create(user=lead, section=b, reliability_score=15)
    hidden = Script.objects.create(user=get_user_model().objects.create_user("otto"), title="Fremd")
    ScriptSection.objects.create(user=hidden.user, script=hidden, section_order=1)
    login(client, "anna")
    body = client.get("/api/scripts/overview").json()["scripts"]
    assert list(body) == [str(script.pk)]
    assert sorted(body[str(script.pk)]["scores"]) == [[0, 0], [9, 4]]
    assert body[str(script.pk)]["due"] == 1


def test_overview_counts_due_and_skips_handover_sections(client, team):
    """Faellig: nie geuebt, ohne Termin oder Termin vorbei; Abschnitte, die weiterleiten, zaehlen nicht."""
    lead, _, _ = team
    script, a, b = shared_script(lead)
    other = Script.objects.create(user=lead, title="Rueckruf")
    c = ScriptSection.objects.create(user=lead, script=script, section_order=3)
    ScriptSection.objects.create(user=lead, script=script, section_order=4, links_to_script=other)
    LearningProgress.objects.create(user=lead, section=a, reliability_score=15, speech_score=15,
                                    due_at=timezone.now() + timedelta(days=3))
    LearningProgress.objects.create(user=lead, section=b, reliability_score=5, speech_score=2,
                                    due_at=timezone.now() - timedelta(hours=1))
    LearningProgress.objects.create(user=lead, section=c, reliability_score=1)
    login(client, "lea")
    body = client.get("/api/scripts/overview").json()["scripts"]
    assert sorted(body[str(script.pk)]["scores"]) == [[1, 0], [5, 2], [15, 15]]
    assert body[str(script.pk)]["due"] == 2
    # Ein Skript ohne Abschnitte fehlt, wie bisher.
    assert str(other.pk) not in body


def test_the_reminder_comes_once_a_day_and_can_be_switched_off(team):
    from core.backend.platform.models import Notification

    from .api import send_reminders

    lead, anna, ben = team
    script, a, b = shared_script(lead)
    LearningProgress.objects.create(user=anna, section=a, due_at=timezone.now() + timedelta(days=2))
    LearningProgress.objects.create(user=ben, section=a)
    ModuleSettings.objects.create(user=ben, module="scripts", values={"due_reminder": False})
    noon = timezone.make_aware(timezone.datetime(2026, 10, 28, 12, 0))
    send_reminders(noon)
    send_reminders(noon + timedelta(hours=1))
    row = Notification.objects.get()
    assert row.user == anna and row.params == {"count": 1} and row.href == "/scripts/practice"
    # Lea hat nie geuebt - keine Erinnerung.
    assert not Notification.objects.filter(user=lead).exists()


def test_no_reminder_at_night(team):
    from core.backend.platform.models import Notification

    from .api import send_reminders

    lead, anna, _ = team
    _, a, _ = shared_script(lead)
    LearningProgress.objects.create(user=anna, section=a)
    send_reminders(timezone.make_aware(timezone.datetime(2026, 10, 28, 3, 0)))
    assert not Notification.objects.exists()


def test_header_search_finds_own_and_shared_but_never_foreign(client, team):
    lead, anna, _ = team
    script, a, _ = shared_script(lead)
    ScriptSection.objects.filter(pk=a.pk).update(section_text="Wann passt Ihnen der Rückruf?")
    other = get_user_model().objects.create_user("otto", password="geheim123")
    foreign = Script.objects.create(user=other, title="Rückruf fremd")
    ScriptSection.objects.create(user=other, script=foreign, section_order=1, section_text="Rückruf")
    login(client, "anna")
    groups = client.get("/api/search", {"q": "rückruf"}).json()["groups"]
    hits = [h for g in groups if g["module"] == "scripts" for h in g["hits"]]
    assert [h["href"] for h in hits] == [f"/scripts/{script.pk}"]
    assert hits[0]["kind"] == "scripts.search.section"


def test_the_list_stays_fast_with_a_large_customer(client, team, django_assert_max_num_queries):
    """500 Skripte zu je 20 Abschnitten (1.0, Leistung): die Liste mit wenigen Anfragen, unter 2 s."""
    import time

    lead, anna, _ = team
    scripts = Script.objects.bulk_create([Script(user=anna, title=f"Skript {i}") for i in range(500)])
    ScriptSection.objects.bulk_create([
        ScriptSection(user=anna, script=s, section_order=n, section_text="Hallo") for s in scripts for n in range(20)
    ])
    login(client, "anna")
    started = time.perf_counter()
    with django_assert_max_num_queries(15):
        body = client.get("/api/scripts/overview").json()["scripts"]
    assert time.perf_counter() - started < 2
    assert len(body) == 500 and all(len(e["scores"]) == 20 for e in body.values())
    with django_assert_max_num_queries(15):
        assert len(client.get("/api/db/scripts").json()) == 500
