"""Zustand der Apps beobachten: Wechsel landen im Ereignisspeicher, der erste Blick nicht - auch mit alter Erweiterung."""

import pytest

from core.backend.platform.models import EventRecord

from . import client, health


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path


def test_wechsel_und_unerreichbare_erweiterung(db, monkeypatch, django_capture_on_commit_callbacks):
    antworten = [
        {"apps": {"nextcloud": {"health": "running"}, "jitsi": {"health": "running"}}},
        {"apps": {"nextcloud": {"health": "failed"}, "jitsi": {"health": "running"}}},
        client.ExtensionError("weg"),
        {"apps": {"nextcloud": {"health": "running"}, "jitsi": {"health": "running"}}},
    ]

    def get(path, **params):
        if path == "health/overview/":  # eine Erweiterung von vor Server 0.1.3
            raise client.ExtensionError("unbekannt", 404)
        antwort = antworten.pop(0)
        if isinstance(antwort, Exception):
            raise antwort
        return antwort

    monkeypatch.setattr(client, "get", get)
    with django_capture_on_commit_callbacks(execute=True):
        for _ in range(4):
            health.watch()
    wechsel = EventRecord.objects.filter(kind="libreworkspace.app.health_changed").order_by("id")
    rows = [(r.subject_id, r.properties["from"], r.properties["to"]) for r in wechsel]
    assert rows == [
        ("nextcloud", "running", "failed"),
        ("_extension", "running", "failed"),
        ("nextcloud", "failed", "running"),
        ("_extension", "failed", "running"),
    ]
