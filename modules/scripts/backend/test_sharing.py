"""
Skripte im Team teilen (1.0, Core 1.3.8 „Teilen mit Gruppen“).

Was hier gelten muss: niemand sieht ein fremdes Skript ohne Freigabe; mit Freigabe sieht die Gruppe das
Skript samt Abschnitten, Zweigen und Fassungen, lernt es aber jedes Konto selbst - Lernstand, Versuche,
Durchgaenge und Aufnahmen bleiben je Konto. Bearbeiten nur mit `write`, loeschen und teilen nur der
Besitzer.
"""

import io
import json
import zipfile

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile

from core.backend.platform.exports import grant_export
from core.backend.platform.models import Share

from .models import LearningProgress, PracticeAttempt, Recording, Script, ScriptRun, ScriptSection, ScriptVersion


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def team(db):
    User = get_user_model()
    vertrieb = Group.objects.create(name="Vertrieb")
    anna = User.objects.create_user("anna", password="geheim123")
    ben = User.objects.create_user("ben", password="geheim123")
    cleo = User.objects.create_user("cleo", password="geheim123")
    anna.groups.add(vertrieb)
    ben.groups.add(vertrieb)
    return anna, ben, cleo


def login(client, name):
    client.logout()
    assert client.login(username=name, password="geheim123")


def post(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


def patch(client, path, body):
    return client.patch(path, data=json.dumps(body), content_type="application/json")


def furnish(owner):
    script = Script.objects.create(user=owner, title="Kaltakquise")
    section = ScriptSection.objects.create(user=owner, script=script, section_order=1, section_text="Hallo.")
    ScriptVersion.objects.create(user=owner, script=script, version="1.0")
    return script, section


def share(script, level="read"):
    Share.objects.create(table="scripts", row_id=script.pk, group="Vertrieb", level=level)


def test_without_a_share_nobody_sees_a_foreign_script(client, team):
    anna, _, _ = team
    script, section = furnish(anna)
    login(client, "ben")
    assert client.get("/api/db/scripts").json() == []
    assert client.get(f"/api/db/script_sections?script_id=eq.{script.pk}").json() == []
    assert client.get(f"/api/db/script_versions?script_id=eq.{script.pk}").json() == []
    # Auch kein Lernstand an einem fremden Abschnitt.
    response = post(client, "/api/db/learning_progress", {"section_id": str(section.pk)})
    assert response.status_code == 400


def test_the_group_sees_the_script_and_its_parts_but_not_outside_it(client, team):
    anna, _, _ = team
    script, section = furnish(anna)
    share(script)

    login(client, "ben")
    rows = client.get("/api/db/scripts").json()
    assert [(r["title"], r["share_level"], r["owner_name"]) for r in rows] == [("Kaltakquise", "read", "anna")]
    assert len(client.get(f"/api/db/script_sections?script_id=eq.{script.pk}").json()) == 1
    assert len(client.get(f"/api/db/script_versions?script_id=eq.{script.pk}").json()) == 1

    login(client, "cleo")
    assert client.get("/api/db/scripts").json() == []
    assert client.get(f"/api/db/script_sections?script_id=eq.{script.pk}").json() == []


def test_read_only_members_cannot_change_or_add_passages(client, team):
    anna, _, _ = team
    script, section = furnish(anna)
    share(script)
    login(client, "ben")
    assert patch(client, f"/api/db/scripts?id=eq.{script.pk}", {"title": "Meins"}).json() == []
    assert patch(client, f"/api/db/script_sections?id=eq.{section.pk}", {"section_text": "x"}).json() == []
    response = post(client, "/api/db/script_sections", {"script_id": str(script.pk), "section_order": 2})
    assert response.status_code == 400
    assert client.delete(f"/api/db/script_sections?id=eq.{section.pk}").json() == {"deleted": 0}
    section.refresh_from_db()
    assert section.section_text == "Hallo."


def test_editors_change_passages_and_what_they_add_belongs_to_the_owner(client, team):
    anna, ben, _ = team
    script, section = furnish(anna)
    share(script, "write")
    login(client, "ben")

    assert patch(client, f"/api/db/script_sections?id=eq.{section.pk}", {"section_text": "Neu."}).json()
    created = post(client, "/api/db/script_sections", {"script_id": str(script.pk), "section_order": 2}).json()
    new = ScriptSection.objects.get(pk=created[0]["id"])
    assert new.user == anna  # sonst fehlte der Abschnitt in Annas Sicherung

    # Das Skript selbst loescht nur Anna.
    assert client.delete(f"/api/db/scripts?id=eq.{script.pk}").json() == {"deleted": 0}
    assert Script.objects.filter(pk=script.pk).exists()


def test_progress_stays_per_account(client, team):
    anna, ben, _ = team
    script, section = furnish(anna)
    share(script)
    LearningProgress.objects.create(user=anna, section=section, reliability_score=15)

    login(client, "ben")
    # Ben sieht Annas Lernstand nicht ...
    assert client.get("/api/db/learning_progress").json() == []
    # ... und legt seinen eigenen an demselben Abschnitt an.
    response = post(client, "/api/db/learning_progress", {"section_id": str(section.pk), "reliability_score": 3})
    assert response.status_code == 200, response.content
    post(client, "/api/db/practice_attempts", {"section_id": str(section.pk), "mode": 1})
    post(client, "/api/db/script_runs", {"script_id": str(script.pk), "channel": "typed"})
    assert LearningProgress.objects.filter(section=section).count() == 2
    assert [r["reliability_score"] for r in client.get("/api/db/learning_progress").json()] == [3]

    login(client, "anna")
    assert [r["reliability_score"] for r in client.get("/api/db/learning_progress").json()] == [15]
    assert client.get("/api/db/practice_attempts").json() == []
    assert client.get("/api/db/script_runs").json() == []


def test_recordings_stay_with_whoever_made_them(client, team, media):
    anna, ben, _ = team
    script, section = furnish(anna)
    share(script)
    login(client, "ben")
    response = client.post("/api/media/upload", data={
        "file": ContentFile(b"take", name="take.webm"), "path": f"ben/{section.pk}/take.webm",
        "section_id": str(section.pk), "kind": "audio",
    })
    assert response.status_code == 200, response.content
    path = response.json()["path"]
    assert Recording.objects.get().user == ben

    login(client, "anna")
    assert client.get("/api/db/audio_recordings").json() == []
    assert client.get("/api/media/file", {"path": path}).status_code == 404


def test_cleo_cannot_record_on_a_script_she_does_not_see(client, team, media):
    anna, _, _ = team
    script, section = furnish(anna)
    share(script)
    login(client, "cleo")
    response = client.post("/api/media/upload", data={
        "file": ContentFile(b"take", name="take.webm"), "path": "cleo/take.webm",
        "section_id": str(section.pk), "kind": "audio",
    })
    assert response.status_code == 404


def test_ending_the_share_hides_the_script_again(client, team):
    anna, _, _ = team
    script, _ = furnish(anna)
    share(script)
    Share.objects.all().delete()
    login(client, "ben")
    assert client.get("/api/db/scripts").json() == []


def test_deleting_the_script_takes_shares_and_members_progress(client, team):
    anna, ben, _ = team
    script, section = furnish(anna)
    share(script)
    LearningProgress.objects.create(user=ben, section=section)
    login(client, "anna")
    assert client.delete(f"/api/db/scripts?id=eq.{script.pk}").json()["deleted"] >= 1
    assert not Share.objects.exists()
    assert not LearningProgress.objects.exists()


def test_a_members_backup_brings_back_his_progress_on_a_shared_script(client, team, media):
    anna, ben, _ = team
    script, section = furnish(anna)
    share(script)
    LearningProgress.objects.create(user=ben, section=section, reliability_score=7)
    PracticeAttempt.objects.create(user=ben, section=section, mode=2)
    ScriptRun.objects.create(user=ben, script=script, channel=ScriptRun.TYPED)
    grant_export("ben")
    login(client, "ben")

    response = client.get("/api/account/export?format=json")
    assert response.status_code == 200
    backup = json.loads(b"".join(response.streaming_content) if hasattr(response, "streaming_content")
                        else response.content)
    # Das Skript steht in Annas Sicherung, nicht in Bens.
    assert backup["data"]["scripts"] == []

    LearningProgress.objects.filter(user=ben).delete()
    PracticeAttempt.objects.filter(user=ben).delete()
    ScriptRun.objects.filter(user=ben).delete()
    response = client.post("/api/account/import", data={
        "file": ContentFile(json.dumps(backup).encode(), name="ben.json"),
    })
    assert response.status_code == 200, response.content
    assert LearningProgress.objects.get(user=ben).reliability_score == 7
    assert PracticeAttempt.objects.filter(user=ben).count() == 1
    assert ScriptRun.objects.filter(user=ben).count() == 1
    # Annas Skript ist unberuehrt.
    assert Script.objects.get().user == anna


def test_sharing_through_the_api(client, team):
    anna, _, _ = team
    script, _ = furnish(anna)
    login(client, "anna")
    response = client.put(f"/api/shares/scripts/{script.pk}",
                          data=json.dumps({"shares": [{"group": "Vertrieb", "level": "read"}]}),
                          content_type="application/json")
    assert response.status_code == 200, response.content
    login(client, "ben")
    assert [r["title"] for r in client.get("/api/db/scripts").json()] == ["Kaltakquise"]


def test_the_state_of_the_whole_script_is_per_account(client, team):
    from .models import ScriptLearning

    anna, ben, _ = team
    script, _ = furnish(anna)
    share(script)
    login(client, "ben")
    response = post(client, "/api/db/script_learning",
                    {"script_id": str(script.pk), "chain_progress": 3, "master_practice_completed": True})
    assert response.status_code == 200, response.content
    login(client, "anna")
    assert client.get("/api/db/script_learning").json() == []
    assert ScriptLearning.objects.get().user == ben
    script.refresh_from_db()
    assert script.master_practice_completed is False


def test_an_old_backup_carries_the_state_on_the_script(client, team, media):
    from .models import ScriptLearning

    anna, _, _ = team
    grant_export("anna")
    login(client, "anna")
    backup = {"format": "modulstack-backup", "version": 1, "data": {"scripts": [{
        "id": "6b0b7f5e-4a59-4a8e-9a43-3c3b1f0b0001", "title": "Alt", "chain_progress": 4,
        "master_practice_completed": True}]}}
    response = client.post("/api/account/import", data={
        "file": ContentFile(json.dumps(backup).encode(), name="alt.json"),
    })
    assert response.status_code == 200, response.content
    row = ScriptLearning.objects.get(user=anna)
    assert row.chain_progress == 4 and row.master_practice_completed


def test_own_content_cannot_hang_on_passages_of_a_read_only_script(client, team):
    anna, ben, _ = team
    script, section = furnish(anna)
    share(script)
    mine = Script.objects.create(user=ben, title="Meins")
    own = ScriptSection.objects.create(user=ben, script=mine, section_order=1)
    login(client, "ben")
    response = post(client, "/api/db/script_branches", {
        "script_id": str(mine.pk), "from_section_id": str(own.pk), "to_section_id": str(section.pk), "label": "x"})
    assert response.status_code == 400
    # Auf das geteilte Skript selbst verweisen (Übergabe) darf er - es ist lesbar.
    response = patch(client, f"/api/db/script_sections?id=eq.{own.pk}", {"links_to_script_id": str(script.pk)})
    assert response.status_code == 200 and response.json()


def test_only_the_owner_sees_with_whom_the_card_is_shared(client, team):
    """Die Karte des Besitzers sagt „Geteilt mit …“ (1.0); ein Mitglied erfaehrt die Gruppen nicht."""
    anna, _, _ = team
    script, _section = furnish(anna)
    login(client, "anna")
    assert "shared" not in client.get("/api/scripts/overview").json()["scripts"][str(script.pk)]
    share(script)
    assert client.get("/api/scripts/overview").json()["scripts"][str(script.pk)]["shared"] == ["Vertrieb"]
    login(client, "ben")
    assert "shared" not in client.get("/api/scripts/overview").json()["scripts"][str(script.pk)]
    login(client, "cleo")
    assert str(script.pk) not in client.get("/api/scripts/overview").json()["scripts"]
