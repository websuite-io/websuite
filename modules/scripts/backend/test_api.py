"""
The API the browser's query builder talks to.

The point of every test here is the same: the eighteen untouched frontend
files send exactly these requests, and a forged `user_id` must buy nothing.
"""

import json

import pytest
from django.contrib.auth import get_user_model

from .models import LearningProgress, Script, ScriptSection, ScriptVersion


@pytest.fixture
def users(db):
    User = get_user_model()
    mine = User.objects.create_user("dustin", password="geheim123")
    theirs = User.objects.create_user("fremd", password="geheim123")
    return mine, theirs


@pytest.fixture
def signed_in(client, users):
    mine, _ = users
    assert client.login(username="dustin", password="geheim123")
    return mine


def make_script(user, title="Kaltakquise"):
    script = Script.objects.create(user=user, title=title)
    section = ScriptSection.objects.create(
        user=user, script=script, section_order=1, section_text="Hallo."
    )
    return script, section


def test_an_anonymous_request_gets_nothing(client, users):
    assert client.get("/api/db/scripts").status_code == 401


def test_listing_returns_only_your_own(client, signed_in, users):
    _, theirs = users
    make_script(signed_in)
    make_script(theirs, "Fremdes Skript")

    rows = client.get("/api/db/scripts").json()

    assert [row["title"] for row in rows] == ["Kaltakquise"]


def test_a_forged_user_id_filter_buys_nothing(client, signed_in, users):
    _, theirs = users
    make_script(theirs, "Fremdes Skript")

    # The frontend always sends this; the server scopes from the session and
    # ignores it. Asking for someone else's rows must still return none.
    rows = client.get(f"/api/db/scripts?user_id=eq.{theirs.pk}").json()

    assert rows == []


def test_filtering_and_ordering_work_as_the_client_sends_them(client, signed_in):
    script, first = make_script(signed_in)
    ScriptSection.objects.create(
        user=signed_in, script=script, section_order=2, section_text="Zweitens."
    )

    rows = client.get(
        f"/api/db/script_sections?script_id=eq.{script.id}&order=section_order.desc"
    ).json()

    assert [row["section_order"] for row in rows] == [2, 1]
    assert rows[0]["script_id"] == str(script.id)


def test_an_unknown_column_is_refused_rather_than_ignored(client, signed_in):
    # A silently dropped filter would widen the result set, which here means
    # handing back rows the caller did not ask for.
    assert client.get("/api/db/scripts?geheim=eq.1").status_code == 400


def test_an_unknown_table_is_a_404(client, signed_in):
    assert client.get("/api/db/django_session").status_code == 404


def test_creating_a_row_stamps_the_owner(client, signed_in):
    response = client.post(
        "/api/db/scripts",
        data=json.dumps({"title": "Neu", "description": "x"}),
        content_type="application/json",
    )

    assert response.status_code == 200
    created = response.json()[0]
    assert created["title"] == "Neu"
    assert Script.objects.get(id=created["id"]).user_id == signed_in.pk


def test_the_client_may_keep_its_own_id(client, signed_in):
    given = "44444444-4444-4444-8444-444444444444"
    response = client.post(
        "/api/db/scripts",
        data=json.dumps({"id": given, "title": "Mit eigener ID"}),
        content_type="application/json",
    )
    assert response.json()[0]["id"] == given


def test_a_row_cannot_be_given_to_someone_else(client, signed_in, users):
    _, theirs = users
    response = client.post(
        "/api/db/scripts",
        data=json.dumps({"title": "Neu", "user_id": theirs.pk}),
        content_type="application/json",
    )
    created = response.json()[0]
    assert Script.objects.get(id=created["id"]).user_id == signed_in.pk


def test_patching_touches_only_your_own_rows(client, signed_in, users):
    _, theirs = users
    mine, _ = make_script(signed_in)
    foreign, _ = make_script(theirs, "Fremdes Skript")

    client.patch(
        f"/api/db/scripts?id=eq.{foreign.id}",
        data=json.dumps({"title": "Gekapert"}),
        content_type="application/json",
    )

    foreign.refresh_from_db()
    assert foreign.title == "Fremdes Skript"


def test_patching_your_own_row_works(client, signed_in):
    script, _ = make_script(signed_in)

    response = client.patch(
        f"/api/db/scripts?id=eq.{script.id}",
        data=json.dumps({"title": "Umbenannt"}),
        content_type="application/json",
    )

    assert response.json()[0]["title"] == "Umbenannt"
    script.refresh_from_db()
    assert script.title == "Umbenannt"


def test_deleting_someone_elses_row_deletes_nothing(client, signed_in, users):
    _, theirs = users
    foreign, _ = make_script(theirs, "Fremdes Skript")

    response = client.delete(f"/api/db/scripts?id=eq.{foreign.id}")

    assert response.json()["deleted"] == 0
    assert Script.objects.filter(id=foreign.id).exists()


def test_the_in_filter_the_dashboard_uses(client, signed_in):
    script, first = make_script(signed_in)
    second = ScriptSection.objects.create(
        user=signed_in, script=script, section_order=2, section_text="Zweitens."
    )
    LearningProgress.objects.create(user=signed_in, section=first, reliability_score=7)
    LearningProgress.objects.create(user=signed_in, section=second, reliability_score=3)

    rows = client.get(
        f"/api/db/learning_progress?section_id=in.({first.id},{second.id})"
    ).json()

    assert sorted(row["reliability_score"] for row in rows) == [3.0, 7.0]


def test_the_two_recording_names_stay_apart(client, signed_in):
    from .models import Recording

    _, section = make_script(signed_in)
    Recording.objects.create(
        user=signed_in, section=section, kind=Recording.AUDIO, file="a.webm"
    )
    Recording.objects.create(
        user=signed_in, section=section, kind=Recording.VIDEO, file="v.webm"
    )

    audio = client.get("/api/db/audio_recordings").json()
    video = client.get("/api/db/video_recordings").json()

    # One model, two names - the pages that read them stay unchanged.
    assert len(audio) == 1 and audio[0]["storage_path"] == "a.webm"
    assert len(video) == 1 and video[0]["storage_path"] == "v.webm"


def test_an_optional_field_may_arrive_as_null(client, signed_in):
    """
    The create page sends `description: description.trim() || null`. Against
    IndexedDB that was fine - nothing had a NOT NULL. Here it has to become
    the empty string, or creating a script fails for everyone who left the
    description blank.
    """
    import json

    response = client.post(
        "/api/db/scripts",
        data=json.dumps(
            {"title": "September-Local-Ads", "description": None, "tags": ["Local-Ads"]}
        ),
        content_type="application/json",
    )

    assert response.status_code == 200
    created = response.json()[0]
    assert created["description"] == ""
    assert created["tags"] == ["Local-Ads"]


def test_the_other_optional_fields_take_null_too(client, signed_in):
    """The same shape, everywhere the pages use it."""
    import json

    script = Script.objects.create(user=signed_in, title="Kaltakquise")

    response = client.post(
        "/api/db/script_sections",
        data=json.dumps(
            {
                "script_id": str(script.id),
                "section_order": 1,
                "section_text": "Hallo.",
                # All of these the editor sends as null when left empty.
                "title": None,
                "goal": None,
                "links_to_script_id": None,
                "pos_x": None,
                "pos_y": None,
                "key_words": None,
                "key_points": None,
                "note": None,
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 200
    row = response.json()[0]
    assert row["title"] == ""
    assert row["goal"] == ""
    assert row["note"] == ""
    # Genuinely nullable ones keep their null.
    assert row["links_to_script_id"] is None
    assert row["pos_x"] is None
    # A dropped null falls back to the model default.
    assert row["key_words"] == []
    assert row["key_points"] == []


def test_a_real_constraint_breach_reads_as_a_message(client, signed_in):
    """Not a five-hundred with a stack trace the page cannot show."""
    import json

    script = Script.objects.create(user=signed_in, title="Kaltakquise")
    section = ScriptSection.objects.create(
        user=signed_in, script=script, section_order=1, section_text="Hallo."
    )
    body = json.dumps({"section_id": str(section.id), "reliability_score": 3})

    client.post("/api/db/learning_progress", data=body, content_type="application/json")
    second = client.post("/api/db/learning_progress", data=body, content_type="application/json")

    assert second.status_code == 400
    assert "Datenmodell" in second.json()["detail"]


def test_a_version_row_carries_its_snapshot(client, signed_in):
    """
    Der Schnappschuss ist der eigentliche Inhalt einer Version. Käme er als
    leeres Objekt an, wäre die Liste der Runden eine Liste von Nummern.
    """
    script, section = make_script(signed_in)
    snapshot = {
        "sections": [{"key": "k1", "title": "1. Script", "text": "Hallo."}],
        "branches": [],
        "description": "Langsam reden",
    }

    response = client.post(
        "/api/db/script_versions",
        data=json.dumps(
            {
                "user_id": "egal",
                "script_id": str(script.id),
                "version": "1.2-beta",
                "note": None,
                "file_path": None,
                "snapshot": snapshot,
            }
        ),
        content_type="application/json",
    )

    assert response.status_code == 200
    row = ScriptVersion.objects.get()
    assert row.user == signed_in
    assert row.snapshot == snapshot
    # Der Browser schickt für "keine Notiz" null; NOT NULL darf daran nicht
    # zerbrechen.
    assert row.note == ""
    assert row.file_path == ""

    listed = client.get(f"/api/db/script_versions?script_id=eq.{script.id}").json()
    assert listed[0]["snapshot"]["sections"][0]["title"] == "1. Script"


def test_the_same_version_twice_reads_as_a_message(client, signed_in):
    script, _ = make_script(signed_in)
    body = {"script_id": str(script.id), "version": "1.3", "snapshot": {}}

    first = client.post(
        "/api/db/script_versions", data=json.dumps(body), content_type="application/json"
    )
    second = client.post(
        "/api/db/script_versions", data=json.dumps(body), content_type="application/json"
    )

    assert first.status_code == 200
    assert second.status_code == 400
    assert "Datenmodell" in second.json()["detail"]


def test_the_current_version_can_be_patched(client, signed_in):
    script, _ = make_script(signed_in)

    response = client.patch(
        f"/api/db/scripts?id=eq.{script.id}",
        data=json.dumps({"current_version": "1.3"}),
        content_type="application/json",
    )

    assert response.status_code == 200
    script.refresh_from_db()
    assert script.current_version == "1.3"


def test_the_api_key_table_is_not_reachable_any_more(client, signed_in):
    """
    `ai_provider_settings` stand in der Whitelist und gab damit `api_key` im
    Klartext an jeden Browser, der danach fragte. Das war kein
    Schönheitsfehler, sondern ein Sicherheitsmangel.
    """
    response = client.get("/api/db/ai_provider_settings")

    assert response.status_code == 404


def test_an_attempt_carries_the_version_it_was_practised_against(client, signed_in):
    """`current_version` wandert weiter - der Versuch behaelt seine Fassung."""
    from .models import PracticeAttempt

    script, section = make_script(signed_in)
    script.current_version = "1.2"
    script.save()

    response = client.post(
        "/api/db/practice_attempts",
        data=json.dumps({"section_id": str(section.id), "mode": 2, "script_version": "1.2"}),
        content_type="application/json",
    )
    assert response.status_code == 200, response.content

    script.current_version = "1.3"
    script.save()

    attempt = PracticeAttempt.objects.get()
    assert attempt.script_version == "1.2"
    body = client.get("/api/db/practice_attempts").json()
    assert body[0]["script_version"] == "1.2"


# --- Durchgaenge: der Zaehler „x von 100" -----------------------------------


def _durchgang(client, script, channel="typed", version="1.0"):
    return client.post(
        "/api/db/script_runs",
        data=json.dumps({"script_id": str(script.id), "channel": channel, "script_version": version}),
        content_type="application/json",
    )


def test_a_full_run_is_recorded_and_counted(client, signed_in):
    script, _ = make_script(signed_in)
    for channel in ("typed", "spoken", "chain"):
        assert _durchgang(client, script, channel).status_code == 200

    body = client.get(f"/api/db/script_runs?script_id=eq.{script.id}&select=id").json()
    assert len(body) == 3


def test_a_conversation_run_keeps_its_variant(client, signed_in):
    """Die Gespraechsuebung zaehlt mit und merkt sich den Weg durch den Baum."""
    script, _ = make_script(signed_in)
    _durchgang(client, script)
    response = client.post(
        "/api/db/script_runs",
        data=json.dumps(
            {"script_id": str(script.id), "channel": "talk", "script_version": "1.0", "variant": "a>b1>b3"}
        ),
        content_type="application/json",
    )
    assert response.status_code == 200

    body = client.get(
        f"/api/db/script_runs?script_id=eq.{script.id}&channel=eq.talk&select=variant,completed_at"
    ).json()
    assert [row["variant"] for row in body] == ["a>b1>b3"]
    assert len(client.get(f"/api/db/script_runs?script_id=eq.{script.id}").json()) == 2


def test_someone_elses_runs_are_not_counted(client, signed_in, users):
    from .models import ScriptRun

    _, theirs = users
    script, _ = make_script(signed_in)
    fremdes, _ = make_script(theirs, title="Fremd")
    ScriptRun.objects.create(user=theirs, script=fremdes, channel="typed")
    _durchgang(client, script)

    assert len(client.get("/api/db/script_runs").json()) == 1


def test_deleting_a_script_takes_its_runs(client, signed_in):
    from .models import ScriptRun

    script, _ = make_script(signed_in)
    _durchgang(client, script)
    client.delete(f"/api/db/scripts?id=eq.{script.id}")

    assert not ScriptRun.objects.exists()

