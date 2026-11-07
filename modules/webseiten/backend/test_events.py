"""Wechsel der Erreichbarkeit im Ereignisspeicher - Ausfall und Wiederkehr, nicht jede Messung."""

import pytest
from django.utils import timezone

from core.backend.platform.models import EventRecord

from .checks import Reachability, apply_reachability
from .models import Website


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def test_ausfall_und_wiederkehr(db, django_capture_on_commit_callbacks):
    site = Website.objects.create(name="Shop", url="https://shop.example")
    ok = Reachability(Website.OK, 200, 120, "", None, "")
    down = Reachability(Website.DOWN, None, None, "Zeitüberschreitung", None, "")
    with django_capture_on_commit_callbacks(execute=True):
        for result in (ok, ok, down, down, ok):
            apply_reachability(site, result, timezone.now())
    rows = list(EventRecord.objects.order_by("id").values_list("properties", flat=True))
    assert [(r["from"], r["to"]) for r in rows] == [("ok", "down"), ("down", "ok")]
    assert EventRecord.objects.first().subject_id == str(site.pk)
