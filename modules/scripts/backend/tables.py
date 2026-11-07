"""
Die Tabellen dieses Moduls, so wie das Frontend sie kennt.

The browser talks to storage through one query builder that mirrors a slice
of the PostgREST dialect - `?id=eq.x`, `?order=section_order.asc`. Rebuilding
that dialect here means the eighteen files that use it stay untouched, which
is the whole reason this migration is affordable.

What is deliberately *not* trusted: the `user_id` the client sends. Every
query starts from `for_user(request.user)` regardless, so a forged filter
buys nothing.

`TABLES` ist hier nur noch die Liste **dieses** Moduls. Bekannt gemacht wird sie
in `apps.py` ueber `core.registry.register_tables()` - so muss ein zweites Modul
nicht in diese Datei schreiben, sondern bringt seine eigene mit.
"""

from core.backend.database.tables import Table

from .models import (
    DeliveryRun,
    LearningProgress,
    PracticeAttempt,
    Recording,
    Script,
    ScriptBranch,
    ScriptOpenAnswer,
    ScriptSection,
    ScriptRun,
    ScriptLearning,
    ScriptVersion,
)


SCRIPT_COLUMNS = (
    "id", "user_id", "created_at", "updated_at", "title", "description",
    "mastery_achieved", "master_practice_completed", "tags", "root_section_id",
    "default_grading", "chain_progress", "current_version", "notes_enabled", "kind",
    "archived", "is_template",
)

SECTION_COLUMNS = (
    "id", "user_id", "created_at", "script_id", "section_text", "section_order",
    "title", "goal", "grading", "key_words", "key_points", "note",
    "links_to_script_id", "pos_x", "pos_y", "outcome",
)

TABLES = {
    # Teilen mit Gruppen (1.0, Core 1.3.8): ein Skript gibt sein Besitzer fuer Gruppen frei; Abschnitte,
    # Zweige und Fassungen folgen ihm (`shared_with`). Lernstand, Versuche, Durchgaenge und Aufnahmen
    # bleiben je Konto - sie duerfen auf geteilte Abschnitte zeigen, sehen aber nur die eigenen.
    "scripts": Table(
        Script, SCRIPT_COLUMNS, readonly=("id", "user_id", "created_at", "updated_at"),
        sharable=True, search=("title", "description"), label="scripts.backup.scripts",
    ),
    "script_sections": Table(
        ScriptSection, SECTION_COLUMNS, shared_with="script", search=("title", "section_text", "goal"),
    ),
    "script_branches": Table(
        ScriptBranch,
        ("id", "user_id", "created_at", "script_id", "from_section_id", "to_section_id",
         "label", "position", "from_handle", "to_handle", "outcome"),
        shared_with="script",
    ),
    "script_versions": Table(
        ScriptVersion,
        ("id", "user_id", "created_at", "script_id", "version", "note",
         "file_path", "file_name", "snapshot"),
        shared_with="script",
    ),
    "script_open_answers": Table(
        ScriptOpenAnswer,
        ("id", "user_id", "created_at", "script_id", "from_section_id", "answer_text",
         "continued_to_section_id", "resolved"),
    ),
    "learning_progress": Table(
        LearningProgress,
        ("id", "user_id", "created_at", "section_id", "reliability_score", "speech_score",
         "clean_streak", "cue_level", "last_practiced", "due_at", "interval_min", "lapses"),
    ),
    "practice_attempts": Table(
        PracticeAttempt,
        ("id", "user_id", "created_at", "section_id", "mode", "channel", "error_count",
         "typed_text", "completed_at", "script_version"),
        readonly=("id", "user_id", "created_at", "completed_at"),
        restore_checked=("completed_at",),
    ),
    # Ein Durchgang durch das ganze Skript - der Zaehler „x von 100" zaehlt diese Zeilen.
    "script_runs": Table(
        ScriptRun,
        ("id", "user_id", "created_at", "script_id", "channel", "script_version", "variant",
         "completed_at"),
        readonly=("id", "user_id", "created_at", "completed_at"),
        restore_checked=("completed_at",),
    ),
    # Der Stand eines Kontos am ganzen Skript (1.0) - je Konto, auch an geteilten Skripten.
    "script_learning": Table(
        ScriptLearning,
        ("id", "user_id", "created_at", "updated_at", "script_id", "chain_progress", "mastery_achieved",
         "master_practice_completed"),
        readonly=("id", "user_id", "created_at", "updated_at"),
    ),
    "delivery_runs": Table(
        DeliveryRun, ("id", "user_id", "created_at", "script_id", "metrics", "script_version")
    ),
    # `user_settings` steht nicht mehr hier: die Zeile gehoert der Plattform
    # (`core/backend/platform/platform_tables.py`). Was dieses Modul an Einstellungen hat, liegt
    # in `core.ModuleSettings` unter dem Schluessel "scripts" und ist ueber
    # `/api/db/module_settings?module=eq.scripts` erreichbar.
    # `ai_provider_settings` stand hier und gab damit `api_key` im Klartext an
    # jeden Browser, der danach fragt - genau das, was der Docstring des Modells
    # ausschliesst („The keys live here and never leave the server"). Das war
    # kein Schönheitsfehler, sondern ein Sicherheitsmangel. Modell, Admin und
    # der Backup-Import bleiben; über diese API ist die Tabelle nicht mehr
    # erreichbar.
    #
    # Audio and video were two identical tables in the browser and are one
    # model here. The two names survive as views over it, so the pages that
    # read them keep working; the `kind` is implied by the name.
    #
    # `column_source` und `upsert_on` sagen dem generischen Layer, was er vorher
    # als `isinstance(row, Recording)` selbst wissen musste: die Spalte
    # `storage_path` heisst am Modell `file.name`, und ueber sie findet der
    # zweite Schritt des Uploads die Zeile wieder, die der erste angelegt hat.
    "audio_recordings": Table(
        Recording,
        ("id", "user_id", "created_at", "section_id", "practice_attempt_id",
         "storage_path", "duration", "file_size", "mime_type"),
        fixed={"kind": Recording.AUDIO},
        column_source={"storage_path": "file.name"},
        upsert_on="storage_path",
    ),
    "video_recordings": Table(
        Recording,
        ("id", "user_id", "created_at", "section_id", "practice_attempt_id",
         "storage_path", "duration", "file_size", "mime_type"),
        fixed={"kind": Recording.VIDEO},
        column_source={"storage_path": "file.name"},
        upsert_on="storage_path",
    ),
}
