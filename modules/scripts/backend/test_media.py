"""
Recordings are the one place where a permission mistake leaks something you
can actually watch, so the read path is tested from the other person's side
as well as from the owner's.
"""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from .models import Recording, Script, ScriptFile, ScriptSection


@pytest.fixture
def users(db):
    User = get_user_model()
    return (
        User.objects.create_user("dustin", password="geheim123"),
        User.objects.create_user("fremd", password="geheim123"),
    )


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings


def section_for(user):
    script = Script.objects.create(user=user, title="Kaltakquise")
    return ScriptSection.objects.create(
        user=user, script=script, section_order=1, section_text="Hallo."
    )


def upload(client, section, name="take.webm", content=b"audio"):
    """Genau die Felder, die `restClient.ts` beim Hochladen sendet.

    Dieser Satz ist **nicht** frei gewaehlt: er muss dem Formular in
    `files.from(bucket).upload` entsprechen, sonst prueft der Test einen Weg,
    den die Anwendung nie geht. Genau daran lag es, dass niemand bemerkte, dass
    der Client lange kein `section_id` mitschickte - der Helfer hier tat es von
    Hand, die Anwendung nicht. `recordingStorage.test.ts` haelt die andere Seite
    derselben Naht fest.
    """
    return client.post(
        "/api/media/upload",
        {
            "file": SimpleUploadedFile(name, content, content_type="audio/webm"),
            "path": name,
            "bucket": "audio-recordings",
            "content_type": "audio/webm",
            "section_id": str(section.id),
            "kind": "audio",
            "duration": "12.5",
        },
    )


def test_an_upload_without_a_section_does_not_crash(client, users, media):
    """Der Weg, den die Anwendung tatsaechlich geht - und der lange brach lag.

    `upload()` oben schickt `section_id` von Hand mit; der Client tat das bis
    vor kurzem **nicht**. Weil `Recording.section` nicht nullable war, endete
    damit jedes Speichern einer Aufnahme in einem IntegrityError, und der
    Benutzer sah nur „Fehler beim Hochladen der Aufnahme".

    Die Spalte ist jetzt nullable. Dieser Test haelt fest, dass der Server den
    Fall vertraegt - nicht, dass er erwuenscht ist: siehe den Test darunter.
    """
    mine, _ = users
    client.login(username="dustin", password="geheim123")

    response = client.post(
        "/api/media/upload",
        {
            "file": SimpleUploadedFile("take.webm", b"audio", content_type="audio/webm"),
            "path": "take.webm",
            "bucket": "audio-recordings",
            "content_type": "audio/webm",
        },
    )

    assert response.status_code == 200
    recording = Recording.objects.get()
    assert recording.section is None
    assert recording.user == mine


def test_uploading_stores_the_take(client, users, media):
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)

    response = upload(client, section)

    assert response.status_code == 200
    recording = Recording.objects.get()
    assert recording.user == mine
    assert recording.duration == 12.5
    assert recording.kind == Recording.AUDIO
    assert recording.file_size == len(b"audio")


def test_the_owner_can_play_it_back(client, users, media):
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    path = upload(client, section).json()["path"]

    response = client.get(f"/api/media/file?path={path}")

    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"audio"


def test_someone_else_gets_nothing(client, users, media):
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    path = upload(client, section).json()["path"]
    client.logout()

    client.login(username="fremd", password="geheim123")
    response = client.get(f"/api/media/file?path={path}")

    # Not 403: whether that recording exists at all is none of their business.
    assert response.status_code == 404


def test_an_anonymous_visitor_gets_nothing(client, users, media):
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    path = upload(client, section).json()["path"]
    client.logout()

    assert client.get(f"/api/media/file?path={path}").status_code == 401


def test_an_oversized_take_is_refused(client, users, media, settings):
    settings.MAX_RECORDING_BYTES = 10
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)

    response = upload(client, section, content=b"x" * 50)

    assert response.status_code == 413
    assert Recording.objects.count() == 0


def test_removing_takes_the_file_with_it(client, users, media, django_capture_on_commit_callbacks):
    import json
    from pathlib import Path

    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    path = upload(client, section).json()["path"]
    on_disk = Path(media.MEDIA_ROOT) / path
    assert on_disk.exists()

    # Die Datei geht nach dem Commit (`signals.py`) - im Test gibt es keinen,
    # also wird er hier ausgefuehrt.
    with django_capture_on_commit_callbacks(execute=True):
        response = client.post(
            "/api/media/remove",
            data=json.dumps({"paths": [path]}),
            content_type="application/json",
        )

    assert response.json()["removed"] == 1
    assert Recording.objects.count() == 0
    assert not on_disk.exists()


def test_removing_someone_elses_take_does_nothing(client, users, media):
    import json

    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    path = upload(client, section).json()["path"]
    client.logout()

    client.login(username="fremd", password="geheim123")
    response = client.post(
        "/api/media/remove",
        data=json.dumps({"paths": [path]}),
        content_type="application/json",
    )

    assert response.json()["removed"] == 0
    assert Recording.objects.count() == 1


def test_the_three_step_upload_leaves_exactly_one_recording(client, users, media):
    """
    The sequence `recordingStorage.ts` actually performs: upload the blob,
    write a practice attempt, then write the metadata row. Against the old
    storage those were three separate things; here the first and the third
    describe the same row, and the API has to notice.
    """
    import json

    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)

    path = upload(client, section).json()["path"]

    attempt = client.post(
        "/api/db/practice_attempts",
        data=json.dumps({"section_id": str(section.id), "mode": 4, "error_count": 0}),
        content_type="application/json",
    ).json()[0]

    metadata = client.post(
        "/api/db/audio_recordings",
        data=json.dumps(
            {
                "section_id": str(section.id),
                "practice_attempt_id": attempt["id"],
                "storage_path": path,
                "duration": 12.5,
                "file_size": 5,
                "mime_type": "audio/webm",
            }
        ),
        content_type="application/json",
    )

    assert metadata.status_code == 200
    assert Recording.objects.count() == 1, "der Upload und die Metadaten sind eine Zeile"

    recording = Recording.objects.get()
    assert str(recording.practice_attempt_id) == attempt["id"]
    assert recording.duration == 12.5


def upload_script_file(client, path, content=b"PK\x03\x04 word", name="Script.docx"):
    return client.post(
        "/api/media/upload",
        {
            "file": SimpleUploadedFile(
                name,
                content,
                content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            ),
            "path": path,
            "bucket": "script-files",
            "content_type": (
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            ),
        },
    )


def test_a_word_original_is_stored_without_a_passage(client, users, media):
    """
    Die .docx gehört zum ganzen Skript, nicht zu einem Abschnitt - genau
    deshalb liegt sie in einer eigenen Tabelle und nicht bei den Aufnahmen.
    """
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    script = Script.objects.create(user=mine, title="Entscheider-Script")
    path = f"{script.id}/v1.docx"

    response = upload_script_file(client, path)

    assert response.status_code == 200
    assert response.json() == {"path": path}
    stored = ScriptFile.objects.get()
    assert stored.user == mine
    assert stored.path == path
    assert Recording.objects.count() == 0


def test_the_owner_can_download_the_word_original(client, users, media):
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    script = Script.objects.create(user=mine, title="Entscheider-Script")
    path = f"{script.id}/v1.docx"
    upload_script_file(client, path, content=b"erste runde")

    response = client.get("/api/media/file", {"path": path})

    assert response.status_code == 200
    assert b"".join(response.streaming_content) == b"erste runde"


def test_someone_else_cannot_download_the_word_original(client, users, media):
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    script = Script.objects.create(user=mine, title="Entscheider-Script")
    path = f"{script.id}/v1.docx"
    upload_script_file(client, path)

    client.logout()
    client.login(username="fremd", password="geheim123")
    response = client.get("/api/media/file", {"path": path})

    assert response.status_code == 404


def test_uploading_the_same_version_twice_replaces_the_file(client, users, media):
    """Dieselbe Version neu einlesen ist eine Korrektur, keine Historie."""
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    script = Script.objects.create(user=mine, title="Entscheider-Script")
    path = f"{script.id}/v1.docx"

    upload_script_file(client, path, content=b"alt")
    upload_script_file(client, path, content=b"neu")

    assert ScriptFile.objects.count() == 1
    response = client.get("/api/media/file", {"path": path})
    assert b"".join(response.streaming_content) == b"neu"


def test_an_oversized_word_file_is_refused(client, users, media):
    mine, _ = users
    client.login(username="dustin", password="geheim123")
    script = Script.objects.create(user=mine, title="Entscheider-Script")

    response = upload_script_file(client, f"{script.id}/v1.docx", content=b"x" * (6 * 1024 * 1024))

    assert response.status_code == 413
    assert ScriptFile.objects.count() == 0


# --- Loeschen raeumt die Platte -----------------------------------------------
#
# Bis 0.7 nahm nur das Loeschen einer einzelnen Aufnahme ihre Datei mit. Ein
# Skript oder einen Abschnitt zu loeschen liess die Mitschnitte und die
# Word-Vorlagen liegen - waehrend die Oberflaeche „dauerhaft entfernt" sagte.


def _word_original(client, script):
    """Eine Fassung mit Word-Vorlage, so wie der Import sie anlegt."""
    from .models import ScriptVersion

    path = f"{script.id}/v1.docx"
    response = client.post(
        "/api/media/upload",
        {
            "file": SimpleUploadedFile("v1.docx", b"word", content_type="application/octet-stream"),
            "path": path,
            "bucket": "script-files",
            "content_type": "application/octet-stream",
        },
    )
    assert response.status_code == 200, response.content
    ScriptVersion.objects.create(user=script.user, script=script, version="1.0", file_path=path)
    return ScriptFile.objects.get(path=path)


def test_deleting_a_script_removes_its_takes_and_word_files(client, users, media, django_capture_on_commit_callbacks):
    import json
    from pathlib import Path

    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    take = Path(media.MEDIA_ROOT) / upload(client, section).json()["path"]
    word = Path(media.MEDIA_ROOT) / _word_original(client, section.script).file.name
    assert take.exists() and word.exists()

    with django_capture_on_commit_callbacks(execute=True):
        response = client.delete(f"/api/db/scripts?id=eq.{section.script.id}")
    assert response.status_code == 200, response.content

    assert not Recording.objects.exists()
    assert not ScriptFile.objects.exists()
    assert not take.exists()
    assert not word.exists()


def test_deleting_a_section_removes_its_takes(client, users, media, django_capture_on_commit_callbacks):
    from pathlib import Path

    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    take = Path(media.MEDIA_ROOT) / upload(client, section).json()["path"]

    with django_capture_on_commit_callbacks(execute=True):
        client.delete(f"/api/db/script_sections?id=eq.{section.id}")

    assert not take.exists()


def test_a_word_file_stays_while_another_version_points_at_it(client, users, media, django_capture_on_commit_callbacks):
    from pathlib import Path

    from .models import ScriptVersion

    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    stored = _word_original(client, section.script)
    ScriptVersion.objects.create(user=mine, script=section.script, version="1.1", file_path=stored.path)
    word = Path(media.MEDIA_ROOT) / stored.file.name

    with django_capture_on_commit_callbacks(execute=True):
        ScriptVersion.objects.filter(version="1.0").delete()

    assert word.exists()
    assert ScriptFile.objects.filter(path=stored.path).exists()


def test_a_rolled_back_delete_keeps_the_file(client, users, media, django_capture_on_commit_callbacks):
    """Ein „Alles ersetzen", das scheitert, stellt die Zeilen wieder her - die Dateien muessen bleiben."""
    from pathlib import Path

    from django.db import transaction

    mine, _ = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    take = Path(media.MEDIA_ROOT) / upload(client, section).json()["path"]

    with django_capture_on_commit_callbacks(execute=True):
        try:
            with transaction.atomic():
                Recording.objects.all().delete()
                raise RuntimeError("Import gescheitert")
        except RuntimeError:
            pass

    assert Recording.objects.exists()
    assert take.exists()


def test_cleanup_media_lists_orphans_and_deletes_them_only_when_asked(users, media):
    from io import StringIO
    from pathlib import Path

    from django.core.management import call_command

    waise = Path(media.MEDIA_ROOT) / "recordings" / "2026" / "10" / "alt.webm"
    waise.parent.mkdir(parents=True)
    waise.write_bytes(b"x" * 10)

    out = StringIO()
    call_command("cleanup_media", stdout=out)
    assert "recordings/2026/10/alt.webm" in out.getvalue()
    assert waise.exists()

    call_command("cleanup_media", "--delete", stdout=StringIO())
    assert not waise.exists()



def test_a_video_under_someone_elses_path_does_not_take_over_their_recording(client, users, media):
    """
    `scripts.video` (0.13) laedt Videos ueber denselben Weg hoch. Der Pfad kommt vom Browser - wer den
    Pfad einer fremden Aufnahme nennt, bekommt trotzdem nur eine eigene Zeile und sieht die fremde nicht.
    """
    import json

    mine, other = users
    client.login(username="dustin", password="geheim123")
    section = section_for(mine)
    path = upload(client, section, name="take.webm").json()["path"]
    client.logout()

    client.login(username="fremd", password="geheim123")
    own = section_for(other)
    response = client.post("/api/media/upload", {
        "file": SimpleUploadedFile("take.webm", b"video", content_type="video/webm"), "path": path,
        "bucket": "video-recordings", "content_type": "video/webm", "section_id": str(own.id), "kind": "video",
    })
    assert response.status_code == 200
    # Die Zeile des Fremden zeigt nicht auf die Datei von dustin, und dessen Zeile bleibt seine.
    theirs = Recording.objects.get(user=other)
    assert theirs.file.name != path
    assert Recording.objects.get(user=mine).file.name == path
    client.post("/api/db/video_recordings", data=json.dumps({
        "section_id": str(own.id), "storage_path": path, "duration": 1, "file_size": 5, "mime_type": "video/webm",
    }), content_type="application/json")
    assert Recording.objects.get(user=mine).section_id == section.id
    assert client.get("/api/media/file", {"path": path}).status_code == 404
    assert path not in [r["storage_path"] for r in client.get("/api/db/audio_recordings").json()]
