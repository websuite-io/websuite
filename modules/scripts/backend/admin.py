from django.contrib import admin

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


class ScriptSectionInline(admin.StackedInline):
    """
    Passages edited inside their script, because that is the only place they
    mean anything - a passage on its own is a paragraph without a position.
    """

    model = ScriptSection
    fk_name = "script"
    extra = 0
    ordering = ["section_order"]
    fields = [
        ("section_order", "title"),
        "section_text",
        "goal",
        ("grading", "key_words"),
        "key_points",
        "note",
        "links_to_script",
    ]


class ScriptBranchInline(admin.TabularInline):
    """The answers the other side can give, as a flat list under the script."""

    model = ScriptBranch
    fk_name = "script"
    extra = 0
    ordering = ["position"]
    fields = ["position", "from_section", "label", "to_section"]
    autocomplete_fields = ["from_section", "to_section"]


class ScriptOpenAnswerInline(admin.TabularInline):
    """Answers real runs met that no branch covered - the feedback loop."""

    model = ScriptOpenAnswer
    fk_name = "script"
    extra = 0
    fields = ["from_section", "answer_text", "continued_to_section", "resolved"]
    autocomplete_fields = ["from_section", "continued_to_section"]


@admin.register(Script)
class ScriptAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "section_count", "mastery_achieved", "updated_at"]
    list_filter = ["user", "mastery_achieved"]
    search_fields = ["title", "description"]
    inlines = [ScriptSectionInline, ScriptBranchInline, ScriptOpenAnswerInline]

    @admin.display(description="Abschnitte")
    def section_count(self, script):
        return script.sections.count()


@admin.register(ScriptSection)
class ScriptSectionAdmin(admin.ModelAdmin):
    """Registered mostly so the inlines above can autocomplete against it."""

    list_display = ["__str__", "script", "section_order", "grading"]
    list_filter = ["script", "grading"]
    search_fields = ["title", "section_text", "goal"]


@admin.register(LearningProgress)
class LearningProgressAdmin(admin.ModelAdmin):
    list_display = [
        "section",
        "user",
        "reliability_score",
        "speech_score",
        "cue_level",
        "clean_streak",
        "due_at",
    ]
    list_filter = ["user", "cue_level"]
    readonly_fields = ["last_practiced"]


@admin.register(PracticeAttempt)
class PracticeAttemptAdmin(admin.ModelAdmin):
    list_display = ["section", "user", "channel", "mode", "error_count", "completed_at"]
    list_filter = ["user", "channel", "mode"]


@admin.register(Recording)
class RecordingAdmin(admin.ModelAdmin):
    list_display = ["section", "user", "kind", "duration", "file_size", "created_at"]
    list_filter = ["user", "kind"]


@admin.register(ScriptVersion)
class ScriptVersionAdmin(admin.ModelAdmin):
    list_display = ["script", "version", "user", "note", "file_name", "created_at"]
    list_filter = ["user", "script"]
    search_fields = ["version", "note"]
    readonly_fields = ["snapshot"]


@admin.register(ScriptFile)
class ScriptFileAdmin(admin.ModelAdmin):
    list_display = ["path", "user", "file_size", "mime_type", "created_at"]
    list_filter = ["user"]
    search_fields = ["path"]


@admin.register(DeliveryRun)
class DeliveryRunAdmin(admin.ModelAdmin):
    list_display = ["script", "user", "created_at"]
    list_filter = ["user"]


