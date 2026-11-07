"""
The import is the only bridge the existing data has. If it drops a row it
does so silently, so every table it touches is checked - and it is run twice,
because the first thing anyone does after an import is run it again.
"""

import base64
import json
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import CommandError

from core.backend.platform.models import ModuleSettings

from .models import (
    DeliveryRun,
    LearningProgress,
    PracticeAttempt,
    Recording,
    Script,
    ScriptBranch,
    ScriptFile,
    ScriptOpenAnswer,
    ScriptSection,
    ScriptVersion,
)

SCRIPT_ID = "11111111-1111-4111-8111-111111111111"
A_ID = "22222222-2222-4222-8222-222222222222"
B_ID = "33333333-3333-4333-8333-333333333333"
TAKE = "local-user/11111111-1111-4111-8111-111111111111/1700000000.webm"
VERSION_ID = "44444444-4444-4444-8444-444444444444"
DOCX = f"{SCRIPT_ID}/{VERSION_ID}.docx"


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("dustin", password="x")


@pytest.fixture
def backup_file(tmp_path):
    payload = {
        "format": "modulstack-backup",
        "version": 1,
        "exportedAt": "2026-09-30T10:00:00.000Z",
        "data": {
            "scripts": [
                {
                    "id": SCRIPT_ID,
                    "user_id": "local-user",
                    "title": "Kaltakquise",
                    "description": "Erstkontakt",
                    "tags": ["vertrieb"],
                    "root_section_id": A_ID,
                    "chain_progress": 1,
                    "current_version": "1.2-beta",
                }
            ],
            "script_sections": [
                {
                    "id": A_ID,
                    "script_id": SCRIPT_ID,
                    "section_order": 1,
                    "title": "Einstieg",
                    "section_text": "Hallo, hier ist Dustin.",
                    "goal": "Aufmerksamkeit gewinnen",
                    "outcome": "interested",
                },
                {
                    # An older row: none of the later fields are present.
                    "id": B_ID,
                    "script_id": SCRIPT_ID,
                    "section_order": 2,
                    "section_text": "Kennst du das?",
                },
            ],
            "script_branches": [
                {
                    "id": str(uuid.uuid4()),
                    "script_id": SCRIPT_ID,
                    "from_section_id": A_ID,
                    "to_section_id": B_ID,
                    "label": "hat Zeit",
                    "position": 1,
                    "outcome": "callback",
                },
                {
                    # Points at a passage that no longer exists.
                    "id": str(uuid.uuid4()),
                    "script_id": SCRIPT_ID,
                    "from_section_id": A_ID,
                    "to_section_id": str(uuid.uuid4()),
                    "label": "ins Leere",
                    "position": 2,
                },
            ],
            "script_open_answers": [
                {
                    "id": str(uuid.uuid4()),
                    "script_id": SCRIPT_ID,
                    "from_section_id": A_ID,
                    "answer_text": "Wir haben schon eine Agentur",
                    "resolved": False,
                }
            ],
            "learning_progress": [
                {
                    "id": str(uuid.uuid4()),
                    "section_id": A_ID,
                    "reliability_score": "12",
                    "speech_score": 4,
                    "cue_level": 4,
                    "clean_streak": 1,
                    "interval_min": 180,
                    "due_at": "2026-10-01T08:00:00.000Z",
                    "last_practiced": "2026-09-30T08:00:00.000Z",
                },
                {
                    # Old row, only the one field that always existed.
                    "id": str(uuid.uuid4()),
                    "section_id": B_ID,
                    "reliability_score": 3,
                },
            ],
            "practice_attempts": [
                {
                    "id": str(uuid.uuid4()),
                    "section_id": A_ID,
                    "mode": 3,
                    "error_count": 2,
                    "typed_text": "Hallo hier ist Justin",
                    "completed_at": "2026-09-28T09:00:00.000Z",
                }
            ],
            "audio_recordings": [
                {
                    "id": str(uuid.uuid4()),
                    "section_id": A_ID,
                    "storage_path": TAKE,
                    "duration": 12.5,
                    "file_size": 5,
                    "mime_type": "audio/webm",
                }
            ],
            "video_recordings": [],
            "script_versions": [
                {
                    "id": VERSION_ID,
                    "script_id": SCRIPT_ID,
                    "version": "1.2-beta",
                    "note": "Erste Runde aus Word",
                    "file_path": DOCX,
                    "file_name": "Entscheider-Script.docx",
                    "created_at": "2026-09-20T09:00:00.000Z",
                    "snapshot": {
                        "sections": [
                            {"key": A_ID, "title": "Einstieg", "text": "Hallo, hier ist Dustin."}
                        ],
                        "branches": [],
                    },
                }
            ],
            "delivery_runs": [
                {
                    "id": str(uuid.uuid4()),
                    "script_id": SCRIPT_ID,
                    "metrics": {"v": 1, "values": {"pace": 112}},
                    "created_at": "2026-09-29T09:00:00.000Z",
                }
            ],
            "user_settings": [{"user_id": "local-user", "success_reward": 2.0}],
            # Aus der Zeit vor 0.7, samt Schluessel - wird uebergangen.
            "ai_provider_settings": [{"provider": "openai", "api_key": "sk-alt"}],
            "users": [],
        },
        "files": [
            {
                "id": TAKE,
                "type": "audio/webm",
                "dataUrl": "data:audio/webm;base64," + base64.b64encode(b"hallo").decode(),
            },
            {
                "id": DOCX,
                "type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                "dataUrl": "data:application/octet-stream;base64,"
                + base64.b64encode(b"PK\x03\x04 erste runde").decode(),
            },
        ],
    }

    path = tmp_path / "modulstack-2026-09-30.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return str(path)


def test_it_brings_everything_across(user, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    script = Script.objects.get()
    assert script.title == "Kaltakquise"
    assert script.tags == ["vertrieb"]
    assert script.chain_progress == 1
    # The forward reference was resolved in the second pass.
    assert str(script.root_section_id) == A_ID

    assert ScriptSection.objects.count() == 2
    assert ScriptSection.objects.get(id=A_ID).goal == "Aufmerksamkeit gewinnen"
    # The older row takes the defaults rather than failing.
    older = ScriptSection.objects.get(id=B_ID)
    assert older.goal == ""
    assert older.grading == "verbatim"
    assert older.key_words == []
    assert older.key_points == []
    assert older.note == ""
    # Die Bedeutung beim Anruf (0.11) kommt mit; eine alte Zeile bedeutet nichts.
    assert ScriptSection.objects.get(id=A_ID).outcome == "interested"
    assert older.outcome == ""
    # Nothing in this backup knows about notes, and a script that does not
    # say otherwise has them on.
    assert script.notes_enabled is True

    assert ScriptOpenAnswer.objects.count() == 1
    # Die sechs Fachfelder liegen seit dem Plugin-Umbau in `core.ModuleSettings`
    # unter "scripts"; eine Sicherung von vorher traegt sie noch auf oberster
    # Ebene der `user_settings`-Zeile, und `ScriptsBackup.restore` hebt sie.
    assert ModuleSettings.objects.get(module="scripts").values["success_reward"] == 2.0
    assert DeliveryRun.objects.get().metrics["values"]["pace"] == 112
    assert script.current_version == "1.2-beta"


def test_it_brings_the_versions_and_their_word_files_across(user, backup_file, settings, tmp_path):
    """
    Die früheren Runden sind der Grund, warum es Versionen gibt. Fielen sie
    beim Umzug auf den Server weg, wäre jede alte Formulierung verloren.
    """
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    version = ScriptVersion.objects.get()
    assert version.version == "1.2-beta"
    assert version.note == "Erste Runde aus Word"
    assert version.file_name == "Entscheider-Script.docx"
    assert version.snapshot["sections"][0]["title"] == "Einstieg"
    # created_at ist auto_now_add, also muss der echte Zeitpunkt nachgetragen
    # worden sein - sonst stünde jede Runde auf heute.
    assert version.created_at.date().isoformat() == "2026-09-20"

    stored = ScriptFile.objects.get()
    assert stored.path == DOCX
    assert stored.file.read() == b"PK\x03\x04 erste runde"


def test_it_drops_a_branch_whose_target_is_gone(user, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    # Two in the file, one of them dangling - a dead button is worse than a
    # missing one.
    assert ScriptBranch.objects.count() == 1
    assert ScriptBranch.objects.get().label == "hat Zeit"
    assert ScriptBranch.objects.get().outcome == "callback"


def test_it_keeps_the_numbers_even_when_they_were_strings(user, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    progress = LearningProgress.objects.get(section_id=A_ID)
    assert progress.reliability_score == 12.0
    assert progress.speech_score == 4.0
    assert progress.cue_level == 4
    assert progress.due_at is not None

    # The row from before those fields existed still lands, with defaults.
    old = LearningProgress.objects.get(section_id=B_ID)
    assert old.reliability_score == 3.0
    assert old.speech_score == 0.0
    assert old.cue_level == 1


def test_it_keeps_when_an_attempt_happened(user, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    attempt = PracticeAttempt.objects.get()
    # auto_now_add would have stamped today and destroyed the order the
    # mistake statistics rely on.
    assert attempt.completed_at.isoformat().startswith("2026-09-28")


def test_an_old_backup_leaves_the_script_version_unknown(user, backup_file, settings, tmp_path):
    """Vor der Spalte gab es keine Fassung am Versuch - NULL, nicht geraten."""
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    assert PracticeAttempt.objects.get().script_version is None
    assert DeliveryRun.objects.get().script_version is None


def test_it_keeps_the_script_version_of_attempts_and_runs(user, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    data = json.loads(open(backup_file).read())
    data["data"]["practice_attempts"][0]["script_version"] = "1.1"
    data["data"]["delivery_runs"][0]["script_version"] = ""
    path = tmp_path / "mit-fassung.json"
    path.write_text(json.dumps(data))

    call_command("import_backup", str(path), user="dustin")

    # Die Fassung von damals, nicht die heutige des Skripts (1.2-beta).
    assert PracticeAttempt.objects.get().script_version == "1.1"
    # Leer heisst: das Skript hatte damals keine Nummer - auch das bleibt.
    assert DeliveryRun.objects.get().script_version == ""


# --- Zwei Konten ------------------------------------------------------------
#
# Die Kennungen kommen aus der Datei. Zeigt eine davon auf die Zeile eines
# anderen Kontos, darf der Import sie weder lesen noch umschreiben - bis 0.7
# wechselten dabei Inhalt *und* Eigentuemer.


@pytest.fixture
def fremd(db):
    """Ein zweites Konto, dem Skript und Abschnitt mit den Kennungen der Datei gehoeren."""
    other = get_user_model().objects.create_user("fremd", password="x")
    script = Script.objects.create(id=SCRIPT_ID, user=other, title="Fremdes Skript")
    section = ScriptSection.objects.create(
        id=A_ID, user=other, script=script, section_order=1, section_text="Fremder Text"
    )
    return other, script, section


def test_a_backup_cannot_take_over_another_accounts_rows(user, fremd, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    other, script, section = fremd

    call_command("import_backup", backup_file, user="dustin")

    script.refresh_from_db()
    section.refresh_from_db()
    # Weder Inhalt noch Eigentuemer haben sich bewegt.
    assert script.user == other and script.title == "Fremdes Skript"
    assert section.user == other and section.section_text == "Fremder Text"
    # Und das einlesende Konto hat nichts bekommen, das an dem fremden Skript haengt:
    # kein Abschnitt, kein Zweig, kein Fortschritt, kein Versuch.
    assert not Script.objects.filter(user=user).exists()
    assert not ScriptSection.objects.filter(user=user).exists()
    assert not ScriptBranch.objects.filter(user=user).exists()
    assert not LearningProgress.objects.filter(user=user).exists()
    assert not PracticeAttempt.objects.filter(user=user).exists()
    assert not DeliveryRun.objects.filter(user=user).exists()


def test_the_other_account_keeps_exactly_what_it_had(user, fremd, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    other, _, _ = fremd

    call_command("import_backup", backup_file, user="dustin")

    assert Script.objects.filter(user=other).count() == 1
    assert ScriptSection.objects.filter(user=other).count() == 1
    assert not ScriptBranch.objects.filter(user=other).exists()


def test_a_shared_backup_still_imports_what_is_not_foreign(user, backup_file, settings, tmp_path):
    """Liest ein zweites Konto dieselbe Datei ein, scheitert nichts laut - es bleibt nur fremd, was fremd ist."""
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")
    get_user_model().objects.create_user("kollege", password="x")

    call_command("import_backup", backup_file, user="kollege")

    # Alles gehoert weiter dustin; der Kollege hat nichts uebernommen.
    assert Script.objects.get().user == user
    assert all(s.user == user for s in ScriptSection.objects.all())


def test_an_old_api_key_lands_nowhere(user, backup_file, settings, tmp_path):
    """Die Tabelle ist geloescht; eine alte Datei mit Schluessel liest sich trotzdem."""
    from django.db import connection

    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    assert Script.objects.filter(user=user).exists()
    assert "scripts_aiprovidersettings" not in connection.introspection.table_names()


def test_it_writes_the_recording_bytes(user, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")

    recording = Recording.objects.get()
    assert recording.kind == Recording.AUDIO
    assert recording.duration == 12.5
    with recording.file.open("rb") as handle:
        assert handle.read() == b"hallo"


def test_running_it_twice_changes_nothing(user, backup_file, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    call_command("import_backup", backup_file, user="dustin")
    counts = (
        Script.objects.count(),
        ScriptSection.objects.count(),
        ScriptBranch.objects.count(),
        LearningProgress.objects.count(),
        PracticeAttempt.objects.count(),
        Recording.objects.count(),
    )

    call_command("import_backup", backup_file, user="dustin")

    assert counts == (
        Script.objects.count(),
        ScriptSection.objects.count(),
        ScriptBranch.objects.count(),
        LearningProgress.objects.count(),
        PracticeAttempt.objects.count(),
        Recording.objects.count(),
    )


def test_a_dry_run_writes_nothing(user, backup_file):
    call_command("import_backup", backup_file, user="dustin", dry_run=True)
    assert Script.objects.count() == 0


def test_it_refuses_a_file_that_is_not_a_backup(user, tmp_path):
    path = tmp_path / "fremd.json"
    path.write_text(json.dumps({"format": "etwas-anderes"}), encoding="utf-8")

    with pytest.raises(CommandError, match="keine modulstack.app-Sicherung"):
        call_command("import_backup", str(path), user="dustin")


def test_it_still_reads_a_backup_from_before_the_rename(user, tmp_path):
    """Der Grund fuer `READABLE_FORMATS` - und ohne diesen Test eine Behauptung.

    Jede Sicherung, die vor der Umbenennung exportiert wurde, traegt
    `format: "textflow-backup"`. Faellt die Vertraeglichkeit weg, scheitert ihr
    Import mit der Meldung, sie sei gar keine Sicherung - die Datei ist in
    Ordnung, nur der Name darin ist alt.
    """
    path = tmp_path / "alt.json"
    path.write_text(
        json.dumps(
            {
                "format": "textflow-backup",
                "version": 2,
                "data": {"scripts": [{"id": "s1", "title": "Alt", "sections": []}]},
                "files": [],
            }
        ),
        encoding="utf-8",
    )

    call_command("import_backup", str(path), user="dustin")

    assert Script.objects.filter(title="Alt").exists()


def test_it_refuses_an_unknown_user(backup_file, db):
    with pytest.raises(CommandError, match="Kein Benutzer"):
        call_command("import_backup", backup_file, user="niemand")
