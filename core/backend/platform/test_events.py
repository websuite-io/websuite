"""Ereignisse der Module: Namen, erst nach dem Speichern, Empfaenger im Prozess (`platform/events.py`)."""

import pytest

from core.backend import registry
from core.backend.platform import events
from core.backend.registry import Event, RegistryError, register_event


@pytest.fixture
def angemeldet(monkeypatch):
    known = {"probe.lead.created": Event("probe.lead.created", "x.created", "core", {"id": "1"})}
    monkeypatch.setattr(registry, "EVENTS", known)
    monkeypatch.setattr(events, "EVENTS", known)
    return known


# --- Registry ---------------------------------------------------------------------


def test_name_gehoert_dem_modul(monkeypatch):
    monkeypatch.setattr(registry, "EVENTS", {})
    register_event("crm.lead.created", label="x", module="crm")
    register_event("crm.lead.synced", label="x", module="crm.frappe_crm")  # Erweiterung: Name des Moduls
    with pytest.raises(RegistryError):
        register_event("tickets.ticket.created", label="x", module="crm")
    with pytest.raises(RegistryError):
        register_event("crm.lead", label="x", module="crm")
    with pytest.raises(RegistryError):
        register_event("crm.Lead.created", label="x", module="crm")
    with pytest.raises(RegistryError):
        register_event("crm.lead.created", label="x", module="crm")


def test_unbekanntes_ereignis_ist_ein_fehler(angemeldet):
    with pytest.raises(RegistryError):
        events.emit("probe.lead.gone", {})


# --- Empfaenger im Prozess -------------------------------------------------------------


def test_empfaenger_im_prozess(db, angemeldet, monkeypatch, django_capture_on_commit_callbacks):
    got, off = [], []
    monkeypatch.setattr(events, "EVENT_HANDLERS", [
        registry.EventHandler(handler=got.append, module="core"),
        registry.EventHandler(handler=off.append, module="aus"),
        registry.EventHandler(handler=lambda body: 1 / 0, module="core"),  # stoert die anderen nicht
    ])
    monkeypatch.setattr(events, "is_enabled", lambda module: module != "aus")
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        events.emit("probe.lead.created", {"id": "7"})
    assert got == []  # erst nach dem Commit
    for callback in callbacks:
        callback()
    assert [b["data"] for b in got] == [{"id": "7"}] and off == []
