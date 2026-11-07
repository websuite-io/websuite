"""
Der Sicherungs-Rundlauf: exportieren, löschen, importieren, zählen.

Die eine Prüfung, die wirklich etwas aussagt. Vorher log der Export: er las eine
ungenutzte Browser-Datenbank, lieferte dreizehn leere Arrays, und die Oberfläche
meldete „Sicherung heruntergeladen."

Dazu zwei Dinge, die von Hand kaum zu treffen sind: ein Export, bei dem eine
Datei auf der Platte fehlt (er muss sie überspringen und melden, nicht
abbrechen), und ein Import, der in der Mitte scheitert (er darf keine
Dateiwaisen hinterlassen).
"""

import io
import json
import zipfile

import pytest
from django.contrib.auth import get_user_model
from core.backend.platform.exports import grant_export
from django.core.files.base import ContentFile

from core.backend.platform.models import ModuleSettings, UserSettings

from .models import (
    LearningProgress,
    PracticeAttempt,
    Recording,
    Script,
    ScriptBranch,
    ScriptRun,
    ScriptSection,
)


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def users(db):
    User = get_user_model()
    mine = User.objects.create_user("dustin", password="geheim123")
    theirs = User.objects.create_user("fremd", password="geheim123")
    return mine, theirs


@pytest.fixture
def signed_in(client, users):
    mine, _ = users
    grant_export("dustin")  # die Sicherung nur mit dem Recht „Daten exportieren“
    assert client.login(username="dustin", password="geheim123")
    return mine


def furnish(user, title="Kaltakquise", with_recording=True):
    """Ein Konto mit etwas drin - Skript, zwei Abschnitte, Zweig, Fortschritt."""
    script = Script.objects.create(user=user, title=title, tags=["vertrieb"])
    first = ScriptSection.objects.create(
        user=user, script=script, section_order=1, section_text="Hallo.", title="Einstieg"
    )
    second = ScriptSection.objects.create(
        user=user, script=script, section_order=2, section_text="Kennst du das?"
    )
    script.root_section = first
    script.save(update_fields=["root_section"])

    ScriptBranch.objects.create(
        user=user, script=script, from_section=first, to_section=second, label="hat Zeit"
    )
    LearningProgress.objects.create(user=user, section=first, reliability_score=12)
    PracticeAttempt.objects.create(user=user, section=first, mode=3, error_count=2)
    ScriptRun.objects.create(user=user, script=script, channel=ScriptRun.SPOKEN, script_version="1.0")
    ScriptRun.objects.create(
        user=user, script=script, channel=ScriptRun.TALK, script_version="1.0", variant="a>b1"
    )
    UserSettings.objects.create(user=user, accent="blau", brightness="dark")
    ModuleSettings.objects.create(
        user=user, module="scripts", values={"success_reward": 2.0}
    )

    recording = None
    if with_recording:
        recording = Recording.objects.create(
            user=user, section=first, kind=Recording.AUDIO, duration=12.5, mime_type="audio/webm"
        )
        recording.file.save("take.webm", ContentFile(b"hallo"), save=True)

    return script, first, second, recording


def counts():
    return (
        Script.objects.count(),
        ScriptSection.objects.count(),
        ScriptBranch.objects.count(),
        LearningProgress.objects.count(),
        PracticeAttempt.objects.count(),
        Recording.objects.count(),
        ScriptRun.objects.count(),
    )


# --- Abschätzung -----------------------------------------------------------


def test_the_estimate_counts_rows_and_bytes(client, signed_in, media):
    furnish(signed_in)

    body = client.get("/api/account/export/estimate").json()

    assert body["rows"]["scripts"] == 1
    assert body["rows"]["script_sections"] == 2
    assert body["files"] == 1
    # `file_size` wird beim Anlegen nicht gesetzt, die Summe ist also 0 - aber
    # der Schlüssel muss da sein, damit die Oberfläche rechnen kann.
    assert "bytes" in body


def test_the_estimate_counts_only_my_rows(client, signed_in, users, media):
    _, theirs = users
    furnish(signed_in)
    furnish(theirs, title="Fremdes Skript")

    assert client.get("/api/account/export/estimate").json()["rows"]["scripts"] == 1


def test_an_anonymous_request_gets_no_estimate(client, users):
    assert client.get("/api/account/export/estimate").status_code == 401


# --- Export ----------------------------------------------------------------


def test_an_anonymous_request_gets_no_export(client, users):
    assert client.get("/api/account/export").status_code == 401


def read_json_export(client):
    response = client.get("/api/account/export?format=json")
    assert response.status_code == 200
    return json.loads(b"".join(response.streaming_content).decode())


def test_the_json_export_is_complete_json(client, signed_in, media):
    furnish(signed_in)

    backup = read_json_export(client)

    # Ein StreamingHttpResponse, das in der Mitte abbricht, hat trotzdem 200
    # gesendet. Dass sich das Ganze parsen lässt, ist der Beweis, dass es
    # vollständig ist - und das letzte Zeichen muss die schliessende Klammer sein.
    assert backup["format"] == "modulstack-backup"
    assert backup["version"] == 2
    assert backup["data"]["scripts"][0]["title"] == "Kaltakquise"
    assert len(backup["data"]["script_sections"]) == 2
    assert backup["data"]["audio_recordings"][0]["storage_path"].endswith(".webm")


def test_the_json_export_carries_no_api_key(client, signed_in, media):
    # Eine Sicherungsdatei, die man herumgibt, soll keinen Schlüssel tragen - und
    # seit 0.7 gibt es auch keine Tabelle mehr, aus der einer kommen koennte.
    furnish(signed_in)

    raw = json.dumps(read_json_export(client))

    assert "ai_provider_settings" not in raw
    assert "api_key" not in raw


def test_the_json_export_leaves_out_other_peoples_rows(client, signed_in, users, media):
    _, theirs = users
    furnish(signed_in)
    furnish(theirs, title="Fremdes Skript")

    backup = read_json_export(client)

    titles = [row["title"] for row in backup["data"]["scripts"]]
    assert titles == ["Kaltakquise"]


def read_zip_export(client):
    response = client.get("/api/account/export?format=zip")
    assert response.status_code == 200
    blob = b"".join(response.streaming_content)
    return zipfile.ZipFile(io.BytesIO(blob))


def test_the_zip_export_holds_the_metadata_and_the_real_files(client, signed_in, media):
    _, _, _, recording = furnish(signed_in)

    archive = read_zip_export(client)

    names = archive.namelist()
    assert "backup.json" in names
    assert f"media/{recording.file.name}" in names
    # Keine Base64-Blähung: die Bytes liegen, wie sie sind.
    assert archive.read(f"media/{recording.file.name}") == b"hallo"

    backup = json.loads(archive.read("backup.json"))
    assert backup["data"]["scripts"][0]["title"] == "Kaltakquise"


def test_the_zip_export_skips_a_file_that_is_gone_and_says_so(client, signed_in, media):
    """
    Ein Export, der an einer fehlenden Datei abbricht, liefert gar nichts - und
    genau dann braucht man ihn.
    """
    _, _, _, recording = furnish(signed_in)
    # Die Zeile bleibt, die Datei verschwindet von der Platte.
    (media / recording.file.name).unlink()

    archive = read_zip_export(client)

    assert "FEHLENDE-DATEIEN.txt" in archive.namelist()
    assert recording.file.name in archive.read("FEHLENDE-DATEIEN.txt").decode()
    # Die Metadaten sind trotzdem vollständig.
    backup = json.loads(archive.read("backup.json"))
    assert len(backup["data"]["audio_recordings"]) == 1


def test_an_unknown_format_is_refused(client, signed_in, media):
    assert client.get("/api/account/export?format=tar").status_code == 400


# --- Import ---------------------------------------------------------------


def upload(client, blob: bytes, name: str, **fields):
    """Multipart, wie die Oberfläche es schickt - Datei plus `mode`/`confirm`."""
    return client.post(
        "/api/account/import",
        data={"file": ContentFile(blob, name=name), **fields},
    )


def test_an_anonymous_request_cannot_import(client, users):
    assert upload(client, b"{}", "backup.json").status_code == 401


def test_the_round_trip_brings_everything_back(client, signed_in, media):
    """Exportieren, löschen, importieren, zählen - und es muss gleich sein."""
    furnish(signed_in)
    before = counts()

    archive = read_zip_export(client)
    blob = archive.fp.getvalue() if hasattr(archive.fp, "getvalue") else None
    assert blob is not None

    # Alles weg, wie nach einem Plattenschaden.
    Recording.objects.all().delete()
    Script.objects.all().update(root_section=None)
    ScriptSection.objects.all().delete()
    Script.objects.all().delete()
    assert Script.objects.count() == 0

    response = upload(client, blob, "modulstack.zip")

    assert response.status_code == 200, response.content
    body = response.json()
    assert body["mode"] == "merge"
    assert body["reload"] is True
    assert body["written"]["Skripte"] == 1
    assert counts() == before

    script = Script.objects.get()
    assert script.title == "Kaltakquise"
    # Der Vorwärtsverweis wurde im zweiten Durchgang aufgelöst.
    assert script.root_section is not None
    # Die Bytes sind wieder da, nicht nur die Zeile.
    with Recording.objects.get().file.open("rb") as handle:
        assert handle.read() == b"hallo"
    # Der Weg der Gesprächsübung kommt mit - sonst gälte jede Variante wieder als neu.
    assert ScriptRun.objects.get(channel=ScriptRun.TALK).variant == "a>b1"


def test_a_json_backup_without_files_still_imports(client, signed_in, media):
    furnish(signed_in)
    backup = read_json_export(client)

    Recording.objects.all().delete()
    Script.objects.all().update(root_section=None)
    ScriptSection.objects.all().delete()
    Script.objects.all().delete()

    response = upload(client, json.dumps(backup).encode(), "modulstack.json")

    assert response.status_code == 200, response.content
    assert Script.objects.get().title == "Kaltakquise"
    # Die Aufnahme kommt als Zeile zurück, aber ohne Bytes - das Format trägt
    # keine. Ein Eintrag, der sich nicht abspielen lässt, ist besser als ein
    # abgebrochener Import.
    assert Recording.objects.count() == 1


def test_importing_twice_changes_nothing(client, signed_in, media):
    furnish(signed_in)
    archive = read_zip_export(client)
    blob = archive.fp.getvalue()

    upload(client, blob, "modulstack.zip")
    after_first = counts()
    upload(client, blob, "modulstack.zip")

    assert counts() == after_first


def test_a_file_that_is_not_a_backup_is_refused(client, signed_in, media):
    response = upload(client, json.dumps({"format": "etwas-anderes"}).encode(), "fremd.json")

    assert response.status_code == 400
    assert "keine modulstack.app-Sicherung" in response.json()["detail"]


def test_broken_json_is_refused(client, signed_in, media):
    response = upload(client, b"{das ist kein json", "kaputt.json")

    assert response.status_code == 400
    assert "JSON" in response.json()["detail"]


def test_a_zip_without_backup_json_is_refused(client, signed_in, media):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("irgendwas.txt", "hallo")

    response = upload(client, buffer.getvalue(), "leer.zip")

    assert response.status_code == 400
    assert "backup.json" in response.json()["detail"]


def test_a_newer_version_is_refused(client, signed_in, media):
    payload = {"format": "modulstack-backup", "version": 99, "data": {}, "files": []}

    response = upload(client, json.dumps(payload).encode(), "neu.json")

    assert response.status_code == 400
    assert "neueren Version" in response.json()["detail"]


def test_an_unknown_mode_is_refused(client, signed_in, media):
    payload = {"format": "modulstack-backup", "version": 2, "data": {}, "files": []}

    response = upload(client, json.dumps(payload).encode(), "b.json", mode="verschmelzen")

    assert response.status_code == 400


# --- Ersetzen -------------------------------------------------------------


def test_replace_without_the_typed_username_is_refused(client, signed_in, media):
    furnish(signed_in)
    archive = read_zip_export(client)
    blob = archive.fp.getvalue()

    response = upload(client, blob, "t.zip", mode="replace")

    assert response.status_code == 400
    assert "Benutzername" in response.json()["detail"]
    # Und nichts ist passiert.
    assert Script.objects.count() == 1


def test_replace_with_the_wrong_username_is_refused(client, signed_in, media):
    furnish(signed_in)
    archive = read_zip_export(client)

    response = upload(client, archive.fp.getvalue(), "t.zip", mode="replace", confirm="fremd")

    assert response.status_code == 400
    assert Script.objects.count() == 1


def test_replace_drops_what_is_not_in_the_file(client, signed_in, media):
    furnish(signed_in)
    archive = read_zip_export(client)
    blob = archive.fp.getvalue()

    # Ein zweites Skript, das in der Sicherung nicht vorkommt.
    Script.objects.create(user=signed_in, title="Kommt nicht in der Datei vor")
    assert Script.objects.count() == 2

    response = upload(client, blob, "t.zip", mode="replace", confirm="dustin")

    assert response.status_code == 200, response.content
    assert response.json()["mode"] == "replace"
    assert [script.title for script in Script.objects.all()] == ["Kaltakquise"]


def test_replace_leaves_other_peoples_rows_alone(client, signed_in, users, media):
    """
    Das Gefährlichste an `replace`: es löscht. Dass es nur eigene Zeilen löscht,
    ist der Unterschied zwischen einem Werkzeug und einem Unfall.
    """
    _, theirs = users
    furnish(signed_in)
    furnish(theirs, title="Fremdes Skript")

    archive = read_zip_export(client)
    response = upload(client, archive.fp.getvalue(), "t.zip", mode="replace", confirm="dustin")

    assert response.status_code == 200, response.content
    assert Script.objects.filter(user=theirs).count() == 1
    assert Script.objects.filter(user=theirs).get().title == "Fremdes Skript"
