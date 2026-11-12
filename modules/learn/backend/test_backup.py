"""Learn 0.1 Schritt 4: Sicherung hin und zurueck."""

from core.backend.database.trash import deleting_for_real
from core.backend.platform.backup import row_to_dict
from core.backend.platform.models import Share

from .backup_io import LearnBackup
from .models import LearnAcademy, LearnCourse, LearnLesson, LearnModule, LearnProgress
from .test_access import (  # noqa: F401 - Fixtures
    als, autorin, fremd, kurs, lerner, mitschreiber, rechte, teilen,
)
from .test_content import doc, absatz, speichern


def alles_weg():
    """Wirklich loeschen, nicht in den Papierkorb - als waere die Datenbank leer."""
    with deleting_for_real():
        LearnCourse.all_objects.all().delete()
    LearnAcademy.objects.all().delete()


def sicherung(user):
    return {name: [row_to_dict(row, table) for row in queryset] for name, table, queryset in LearnBackup().export(user)}


def test_hin_und_zurueck(kurs, autorin):
    speichern(als(autorin), kurs["offen"], doc(absatz("Hallo")), 1)
    LearnProgress.objects.create(user=autorin, lesson_id=kurs["offen"])
    daten = sicherung(autorin)
    assert [len(daten[n]) for n in ("learn_academy", "learn_course", "learn_module", "learn_lesson", "learn_progress")] == [1, 1, 2, 3, 1]

    alles_weg()
    geschrieben = LearnBackup().restore(autorin, daten, lambda path: None, [])
    assert geschrieben == {"learn_academy": 1, "learn_course": 1, "learn_module": 2, "learn_lesson": 3, "learn_progress": 1}
    lesson = LearnLesson.objects.get(pk=kurs["offen"])
    assert lesson.content["content"][0]["text"] == [{"text": "Hallo"}] and lesson.revision == 1
    assert lesson.status == "published" and lesson.user == autorin
    # Noch einmal: nichts doppelt.
    assert LearnBackup().restore(autorin, daten, lambda path: None, []) == {}


def test_ohne_autorenrecht_nur_fortschritt(kurs, autorin, lerner):
    teilen(kurs["kurs"], "vertrieb")
    LearnProgress.objects.create(user=lerner, lesson_id=kurs["offen"])
    daten = sicherung(lerner)
    assert daten["learn_course"] == [] and len(daten["learn_progress"]) == 1
    LearnProgress.objects.all().delete()
    fremde = sicherung(autorin)
    alles_weg()
    assert LearnBackup().restore(lerner, {**fremde, **daten}, lambda path: None, []) == {}
    assert not LearnCourse.all_objects.exists()


def test_schreibt_nie_in_einen_fremden_kurs(kurs, autorin, mitschreiber, settings):
    from core.backend.registry.rights import write_rights

    write_rights(settings.DATA_DIR, {"groups": {"autoren": ["learn.author"], "redaktion": ["learn.author"]}, "users": {}})
    teilen(kurs["kurs"], "redaktion", Share.WRITE)
    boese = {"learn_module": [{"id": "11111111-1111-1111-1111-111111111111", "course_id": kurs["kurs"], "title": "Untergeschoben"}],
             "learn_lesson": [{"id": "22222222-2222-2222-2222-222222222222", "module_id": kurs["eins"], "title": "Auch"}]}
    assert LearnBackup().restore(mitschreiber, boese, lambda path: None, []) == {}
    assert not LearnModule.objects.filter(title="Untergeschoben").exists()


def test_boeser_inhalt_wird_leer(kurs, autorin):
    daten = sicherung(autorin)
    for row in daten["learn_lesson"]:
        row["content"] = {"schemaVersion": 1, "content": [{"id": "k", "type": "button", "attrs": {"href": "javascript:x"}, "text": "Los"}]}
    alles_weg()
    LearnBackup().restore(autorin, daten, lambda path: None, [])
    assert all(lesson.content["content"] == [] for lesson in LearnLesson.objects.all())
