"""Neustart nach dem Installieren eines Moduls - auf dem Server ohne sudo, ueber eine Datei."""

from core.backend.installer import django_context


def test_neustart_ueber_datei_statt_befehl(tmp_path, monkeypatch):
    auftrag = tmp_path / "restart-request"
    monkeypatch.setenv("MODULSTACK_RESTART_FILE", str(auftrag))
    monkeypatch.setenv("MODULSTACK_RESTART_CMD", "sudo /usr/bin/systemctl restart modulstack.service")
    gestartet = []
    monkeypatch.setattr(django_context.subprocess, "Popen", lambda *a, **k: gestartet.append(a))
    django_context.request_restart()
    assert auftrag.read_text().strip() and not gestartet
