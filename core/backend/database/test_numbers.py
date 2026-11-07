"""Nummern lesbar: Anzeige mit Strichen wie `design/numbers.ts`, die Suche nimmt die Striche heraus."""

import pytest
from django.contrib.auth import get_user_model

from core.backend.database.numbers import compact_number, format_number, number_condition
from core.backend.platform.models import ModuleSettings


@pytest.mark.parametrize("code, lesbar", [
    ("O3305PR1T1", "O3305-PR1-T1"),
    ("O13398P1002PR8T3", "O13398-P1002-PR8-T3"),
    ("O13418", "O13418"),
    ("OM-O3305PR1T1", "OM-O3305-PR1-T1"),
    ("ACC-SINV-2026-0001", "ACC-SINV-2026-0001"),
    ("KD-12", "KD-12"),
    ("", ""),
    (None, ""),
])
def test_format_number(code, lesbar):
    assert format_number(code) == lesbar


@pytest.mark.parametrize("text, kompakt", [
    ("O3305-PR1-T1", "O3305PR1T1"),
    ("o3305-pr1", "o3305pr1"),
    ("OM-O3305-PR1-T1", "OM-O3305PR1T1"),
    ("om-O3305-PR1", "OM-O3305PR1"),
    ("O3305PR1T1", None),
    ("KD-12", None),
    ("Bäckerei-Sonnenschein", None),
    ("3305-1-1", None),
])
def test_compact_number(text, kompakt):
    assert compact_number(text) == kompakt


@pytest.mark.django_db
def test_form_mit_strichen_findet_die_nummer():
    user = get_user_model().objects.create_user("dustin", password="geheim123")
    for code in ("O3305PR1T1", "O3305PR1T12", "OM-O3305PR1T1", "O3305PR1"):
        ModuleSettings.objects.create(user=user, module=code, values={})

    def found(text, **kwargs):
        return sorted(ModuleSettings.objects.filter(number_condition("module", text, **kwargs))
                      .values_list("module", flat=True))

    assert found("O3305-PR1-T1") == ["O3305PR1T1"]
    assert found("om-o3305-pr1-t1") == ["OM-O3305PR1T1"]
    assert found("O3305-PR1-T1", lookup="icontains") == ["O3305PR1T1", "O3305PR1T12", "OM-O3305PR1T1"]
    assert number_condition("module", "O3305") is None
