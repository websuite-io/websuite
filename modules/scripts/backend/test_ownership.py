"""
The whole of the permission model, checked.

The cloud schema said this in forty-five row-level-security policies. Here it
is one queryset method, which means it can be got wrong in exactly one place -
so that place is tested for every table that has an owner.
"""

import pytest
from django.contrib.auth import get_user_model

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


@pytest.fixture
def users(db):
    User = get_user_model()
    return (
        User.objects.create_user("dustin", password="x"),
        User.objects.create_user("fremd", password="x"),
    )


def make_script(user, title="Kaltakquise"):
    script = Script.objects.create(user=user, title=title)
    section = ScriptSection.objects.create(
        user=user,
        script=script,
        section_order=1,
        title="Einstieg",
        section_text="Hallo, hier ist Dustin.",
    )
    return script, section


def test_a_script_is_visible_to_its_owner_only(users):
    mine, theirs = users
    make_script(mine)
    make_script(theirs, "Fremdes Skript")

    assert Script.objects.for_user(mine).count() == 1
    assert Script.objects.for_user(mine).get().title == "Kaltakquise"
    assert Script.objects.for_user(theirs).count() == 1


@pytest.mark.parametrize(
    "model,build",
    [
        (
            ScriptSection,
            lambda user, script, section: None,  # created by make_script
        ),
        (
            ScriptBranch,
            lambda user, script, section: ScriptBranch.objects.create(
                user=user,
                script=script,
                from_section=section,
                to_section=section,
                label="ja",
            ),
        ),
        (
            ScriptOpenAnswer,
            lambda user, script, section: ScriptOpenAnswer.objects.create(
                user=user, script=script, from_section=section, answer_text="keine Zeit"
            ),
        ),
        (
            LearningProgress,
            lambda user, script, section: LearningProgress.objects.create(
                user=user, section=section, reliability_score=3
            ),
        ),
        (
            PracticeAttempt,
            lambda user, script, section: PracticeAttempt.objects.create(
                user=user, section=section, mode=1
            ),
        ),
        (
            Recording,
            lambda user, script, section: Recording.objects.create(
                user=user, section=section, kind=Recording.AUDIO, file="x.webm"
            ),
        ),
        (
            DeliveryRun,
            lambda user, script, section: DeliveryRun.objects.create(
                user=user, script=script, metrics={"v": 1}
            ),
        ),
        (
            ScriptVersion,
            lambda user, script, section: ScriptVersion.objects.create(
                user=user, script=script, version="1.0", snapshot={"sections": []}
            ),
        ),
        (
            ScriptFile,
            lambda user, script, section: ScriptFile.objects.create(
                user=user, path=f"{script.id}/1.docx", file="x.docx"
            ),
        ),
    ],
)
def test_every_owned_table_hides_other_peoples_rows(users, model, build):
    mine, theirs = users

    my_script, my_section = make_script(mine)
    their_script, their_section = make_script(theirs, "Fremdes Skript")
    build(mine, my_script, my_section)
    build(theirs, their_script, their_section)

    assert model.objects.count() == 2, "beide Zeilen existieren"
    assert model.objects.for_user(mine).count() == 1
    assert model.objects.for_user(theirs).count() == 1

    # The decisive one: nothing of the other person leaks through.
    for row in model.objects.for_user(mine):
        assert row.user_id == mine.id


def test_a_passage_has_at_most_one_progress_row(users):
    from django.db import IntegrityError

    mine, _ = users
    _, section = make_script(mine)
    LearningProgress.objects.create(user=mine, section=section)

    with pytest.raises(IntegrityError):
        LearningProgress.objects.create(user=mine, section=section)


def test_deleting_a_script_takes_its_passages_with_it(users):
    mine, _ = users
    script, _ = make_script(mine)

    script.delete()

    assert ScriptSection.objects.count() == 0


def test_deleting_a_script_takes_its_versions_with_it(users):
    mine, _ = users
    script, _ = make_script(mine)
    ScriptVersion.objects.create(user=mine, script=script, version="1.0")

    script.delete()

    assert ScriptVersion.objects.count() == 0


def test_a_script_cannot_have_the_same_version_twice(users):
    from django.db import IntegrityError

    mine, _ = users
    script, _ = make_script(mine)
    ScriptVersion.objects.create(user=mine, script=script, version="1.2-beta")

    # Sonst stünde dieselbe Nummer zweimal in der Liste und niemand wüsste,
    # welche der beiden gerade geübt wird.
    with pytest.raises(IntegrityError):
        ScriptVersion.objects.create(user=mine, script=script, version="1.2-beta")
