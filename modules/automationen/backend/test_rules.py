"""Eigene Regeln: pruefen, einreihen, ausfuehren (Mail, Webhook, Werkzeug), Zeitplan, API."""

import json
from datetime import datetime

import httpx
import pytest
from django.contrib.auth import get_user_model
from django.core import mail

from core.backend import registry
from core.backend.database.actor import current_actor
from core.backend.outbound import client as client_module
from core.backend.platform import events
from core.backend.registry import Event, McpTool, McpToolError

from . import rules
from .models import Rule, RuleRun

EXAMPLE = {"id": "56", "title": "Webseite", "status": "kunde", "contact_email": "anna@muster.de", "count": "3"}
CALLS = []


def notiz(user, arguments):
    if arguments.get("summary") == "kaputt":
        raise McpToolError("summary ist kaputt")
    CALLS.append((user.get_username(), current_actor().get_username(), arguments))
    return {"ok": True}


@pytest.fixture(autouse=True)
def welt(monkeypatch, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    known = {"probe.lead.won": Event("probe.lead.won", "x.won", "core", EXAMPLE)}
    for target in (registry, events, rules):
        monkeypatch.setattr(target, "EVENTS", known)
    tool = McpTool(name="probe_note", title="Notiz eintragen", description="", writes=True, module="core",
                   input_schema={"type": "object", "properties": {"lead_id": {"type": "string"},
                                 "summary": {"type": "string"}, "count": {"type": "integer"}},
                                 "required": ["lead_id"]}, handler=notiz)
    monkeypatch.setattr(rules, "MCP_TOOLS", {"probe_note": tool})
    CALLS.clear()


@pytest.fixture
def chef(db):
    return get_user_model().objects.create_user("chef", password="geheim123", is_staff=True, email="chef@x.de")


@pytest.fixture
def admin(client, chef):
    assert client.login(username="chef", password="geheim123")
    return client


def regel(chef, **extra) -> Rule:
    values = {"name": "Gewonnen", "trigger": "event", "event": "probe.lead.won", "action": "email",
              "config": {"to": "{contact_email}, team@x.de", "subject": "Gewonnen: {title}", "text": "Status {status}"}}
    values.update(extra)
    return Rule.objects.create(**rules.clean(values), created_by=chef)


def emit(django_capture_on_commit_callbacks, data=None):
    with django_capture_on_commit_callbacks(execute=True):
        events.emit("probe.lead.won", data or dict(EXAMPLE))


# --- Pruefen -----------------------------------------------------------------------


@pytest.mark.parametrize("body, meldung", [
    ({"name": ""}, "Namen"),
    ({"name": "x", "event": "gibt.es.nicht"}, "Ereignis"),
    ({"name": "x", "trigger": "schedule", "time": "25:00", "weekdays": [0]}, "Uhrzeit"),
    ({"name": "x", "trigger": "schedule", "time": "08:00", "weekdays": []}, "Wochentag"),
    ({"name": "x", "event": "probe.lead.won", "action": "email", "config": {"to": "a@b.de"}}, "Betreff"),
    ({"name": "x", "event": "probe.lead.won", "action": "webhook", "config": {"url": "http://x.de"}}, "https"),
    ({"name": "x", "event": "probe.lead.won", "action": "tool", "config": {"tool": "probe_note"}}, "lead_id"),
    ({"name": "x", "event": "probe.lead.won", "conditions": [{"field": "a", "op": "zwischen"}]}, "Vergleich"),
])
def test_pruefen(body, meldung):
    with pytest.raises(rules.RuleError, match=meldung):
        rules.clean(body)


def test_bedingungen():
    data = {"status": "kunde", "title": "Neue Webseite", "leer": "", "an": True}
    assert rules.matches([{"field": "status", "op": "eq", "value": "kunde"}], data)
    assert not rules.matches([{"field": "status", "op": "neq", "value": "kunde"}], data)
    assert rules.matches([{"field": "title", "op": "contains", "value": "webseite"}], data)
    assert rules.matches([{"field": "leer", "op": "empty"}, {"field": "fehlt", "op": "empty"}], data)
    assert rules.matches([{"field": "an", "op": "eq", "value": "ja"}], data)
    assert not rules.matches([{"field": "title", "op": "not_empty"}, {"field": "leer", "op": "not_empty"}], data)


# --- Einreihen und Ausfuehren ----------------------------------------------------------


def test_ereignis_wird_mail(chef, django_capture_on_commit_callbacks):
    regel(chef, conditions=[{"field": "status", "op": "eq", "value": "kunde"}])
    emit(django_capture_on_commit_callbacks, {**EXAMPLE, "status": "lead"})  # Bedingung gilt nicht
    assert not RuleRun.objects.exists()
    emit(django_capture_on_commit_callbacks)
    run = RuleRun.objects.get()
    assert run.state == RuleRun.PENDING and not mail.outbox  # erst im Zeitplan

    assert "1 von 1" in rules.run()
    [message] = mail.outbox
    assert message.to == ["anna@muster.de", "team@x.de"] and message.subject == "Gewonnen: Webseite"
    assert message.body == "Status kunde"
    run.refresh_from_db()
    assert run.state == RuleRun.DONE and run.result.startswith("Mail an")
    assert Rule.objects.get().last_ok is True


def test_werkzeug_mit_rechten_des_anlegers(chef, django_capture_on_commit_callbacks):
    regel(chef, action="tool", config={"tool": "probe_note", "arguments": {
        "lead_id": "{id}", "summary": "Gewonnen: {title}", "count": "{count}", "fremd": "weg"}})
    emit(django_capture_on_commit_callbacks)
    rules.run()
    assert CALLS == [("chef", "chef", {"lead_id": "56", "summary": "Gewonnen: Webseite", "count": 3})]


def test_werkzeug_fehler_ist_lesbar(chef, django_capture_on_commit_callbacks):
    regel(chef, action="tool", config={"tool": "probe_note", "arguments": {"lead_id": "1", "summary": "kaputt"}})
    emit(django_capture_on_commit_callbacks)
    rules.run()
    run = RuleRun.objects.get()
    assert run.state == RuleRun.FAILED and run.error == "summary ist kaputt"
    assert Rule.objects.get().last_error == "summary ist kaputt"


def test_webhook(chef, monkeypatch, django_capture_on_commit_callbacks):
    sent = []
    monkeypatch.setattr(client_module, "_transport", httpx.MockTransport(
        lambda request: sent.append(json.loads(request.content)) or httpx.Response(200)))
    regel(chef, action="webhook", config={"url": "https://hooks.example.org/in"})
    emit(django_capture_on_commit_callbacks)
    rules.run()
    assert sent[0]["event"] == "probe.lead.won" and sent[0]["data"]["title"] == "Webseite"


def test_ausgeschaltet_nichts(chef, django_capture_on_commit_callbacks):
    regel(chef, enabled=False)
    emit(django_capture_on_commit_callbacks)
    assert not RuleRun.objects.exists() and rules.interval() == 0


# --- Zeitplan ---------------------------------------------------------------------


def test_zeitplan_einmal_am_tag(chef, monkeypatch):
    rule = regel(chef, trigger="schedule", time="08:00", weekdays=[0, 1, 2, 3, 4],
                 config={"to": "team@x.de", "subject": "Wochenstart {date}", "text": ""})
    montag_7 = datetime(2026, 10, 19, 7, 0, tzinfo=rules.ZONE)
    montag_9 = datetime(2026, 10, 19, 9, 0, tzinfo=rules.ZONE)
    sonntag_9 = datetime(2026, 10, 25, 9, 0, tzinfo=rules.ZONE)
    assert not rules.due(rule, montag_7) and not rules.due(rule, sonntag_9)
    assert rules.due(rule, montag_9)

    monkeypatch.setattr(rules.timezone, "now", lambda: montag_9)
    rules.run()
    assert [m.subject for m in mail.outbox] == ["Wochenstart 2026-10-19"]
    rules.run()  # derselbe Tag: nicht noch einmal
    assert len(mail.outbox) == 1


# --- API --------------------------------------------------------------------------


def post(client, path, body=None, method="post"):
    return getattr(client, method)(path, data=json.dumps(body or {}), content_type="application/json")


def test_nur_admins(client, db):
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    assert client.get("/api/automationen/rules").status_code == 403


def test_api(admin):
    data = admin.get("/api/automationen/rules").json()
    assert [t["name"] for t in data["tools"]] == ["probe_note"]

    body = {"name": "Gewonnen", "event": "probe.lead.won", "action": "email",
            "config": {"to": "team@x.de", "subject": "Gewonnen: {title}"}}
    assert post(admin, "/api/automationen/rules", {**body, "name": ""}).status_code == 400
    created = post(admin, "/api/automationen/rules", body).json()
    [rule] = created["rules"]
    assert rule["created_by"] == "chef" and rule["enabled"] is True

    url = f"/api/automationen/rules/{created['id']}"
    assert post(admin, url, {"enabled": False}, "put").json()["rules"][0]["enabled"] is False
    changed = post(admin, url, {**body, "name": "Neu"}, "put").json()["rules"][0]
    assert changed["name"] == "Neu"

    run = post(admin, f"{url}/run").json()  # mit dem Beispiel des Ereignisses
    assert run["state"] == "done" and mail.outbox[0].subject == "Gewonnen: Webseite"
    assert len(admin.get(f"{url}/runs").json()["runs"]) == 1

    assert admin.delete(url).json()["rules"] == []


def test_regel_eines_ex_admins_ruht(chef, django_capture_on_commit_callbacks):
    rule = regel(chef)
    chef.is_staff = False
    chef.save()
    emit(django_capture_on_commit_callbacks)
    rules.run()
    run = RuleRun.objects.get()
    assert run.state == RuleRun.FAILED and "kein aktiver Administrator" in run.error and not mail.outbox
    rule.refresh_from_db()
    assert rule.enabled is False


def test_wer_aendert_handelt(admin, chef):
    other = get_user_model().objects.create_user("zweite", password="geheim123", is_staff=True)
    rule = regel(other)
    body = {"name": "Neu", "event": "probe.lead.won", "action": "email",
            "config": {"to": "team@x.de", "subject": "x"}}
    post(admin, f"/api/automationen/rules/{rule.pk}", body, "put")
    rule.refresh_from_db()
    assert rule.created_by == chef


def test_platzhalter_bringt_keine_weiteren_empfaenger(chef, django_capture_on_commit_callbacks):
    regel(chef)  # An: {contact_email}, team@x.de
    emit(django_capture_on_commit_callbacks, {**EXAMPLE, "contact_email": "anna@muster.de, spam@evil.example"})
    rules.run()
    assert mail.outbox[0].to == ["team@x.de"]


def test_alte_sitzung_aendert_keine_regeln(admin, chef):
    """Wie Webhooks: anlegen, aendern, einschalten, ausfuehren nur frisch angemeldet (Review w3, F5)."""
    from core.backend.accounts.reauth import SESSION_KEY

    rule = regel(chef)
    session = admin.session
    session[SESSION_KEY] = 0
    session.save()
    body = {"name": "Neu", "event": "probe.lead.won", "action": "webhook", "config": {"url": "https://x.example"}}
    for response in (post(admin, "/api/automationen/rules", body),
                     post(admin, f"/api/automationen/rules/{rule.pk}", body, "put"),
                     post(admin, f"/api/automationen/rules/{rule.pk}", {"enabled": True}, "put"),
                     post(admin, f"/api/automationen/rules/{rule.pk}/run")):
        assert response.status_code == 403 and response.json()["code"] == "reauth_required"
    # Schaden begrenzen geht immer.
    assert post(admin, f"/api/automationen/rules/{rule.pk}", {"enabled": False}, "put").status_code == 200
    assert admin.delete(f"/api/automationen/rules/{rule.pk}").status_code == 200


def test_laeufe_einer_regel(admin, chef):
    rule = regel(chef, action="tool", config={"tool": "probe_note", "arguments": {"lead_id": "{id}", "summary": "ok"}})
    andere = regel(chef, name="Andere")
    rid = rule.pk
    assert admin.get(f"/api/automationen/rules/{rid}/runs").json() == {"runs": []}

    assert post(admin, f"/api/automationen/rules/{rid}/run").json()["state"] == "done"
    rule.config = {**rule.config, "arguments": {"lead_id": "{id}", "summary": "kaputt"}}
    rule.save()
    assert post(admin, f"/api/automationen/rules/{rid}/run").json()["state"] == "failed"
    post(admin, f"/api/automationen/rules/{andere.pk}/run")

    runs = admin.get(f"/api/automationen/rules/{rid}/runs").json()["runs"]
    # Der neueste zuerst, mit Fehler und dem Beispiel, mit dem er lief - die der anderen Regel nicht.
    assert [r["state"] for r in runs] == ["failed", "done"]
    assert "kaputt" in runs[0]["error"] and runs[1]["error"] == ""
    assert runs[1]["event"] == "probe.lead.won" and runs[1]["payload"]["data"]["id"] == "56"
    assert runs[1]["finished_at"] is not None


def test_laeufe_einer_regel_hoechstens_50(admin, chef):
    rule = regel(chef)
    RuleRun.objects.bulk_create([RuleRun(rule=rule, payload={"event": "probe.lead.won"}) for _ in range(60)])
    assert len(admin.get(f"/api/automationen/rules/{rule.pk}/runs").json()["runs"]) == 50


def test_laeufe_einer_regel_nur_fuer_admins(client, chef):
    rule = regel(chef)
    RuleRun.objects.create(rule=rule, payload={"event": "probe.lead.won", "data": {"contact_email": "anna@muster.de"}})
    get_user_model().objects.create_user("anna", password="geheim123")
    assert client.login(username="anna", password="geheim123")
    response = client.get(f"/api/automationen/rules/{rule.pk}/runs")
    assert response.status_code == 403 and "anna@muster.de" not in response.content.decode()
    client.logout()
    assert client.get(f"/api/automationen/rules/{rule.pk}/runs").status_code == 401
    assert client.login(username="chef", password="geheim123")
    assert client.get(f"/api/automationen/rules/{rule.pk + 1000}/runs").status_code == 404


def test_mails_einer_regel_sind_gebremst(chef, django_capture_on_commit_callbacks, monkeypatch):
    """
    Eine Regel mit Empfaenger aus dem Ereignis (etwa einem oeffentlichen Formular) verschickt nicht beliebig viele
    Mails: je Regel und Stunde, und je Empfaenger und Tag begrenzt.
    """
    monkeypatch.setattr(rules, "MAILS_PER_RULE_HOUR", 3)
    monkeypatch.setattr(rules, "MAILS_PER_ADDRESS_DAY", 2)
    regel(chef, config={"to": "{contact_email}", "subject": "Danke", "text": "Hallo"})
    for adresse in ("a@x.de", "a@x.de", "a@x.de", "b@x.de", "c@x.de"):
        emit(django_capture_on_commit_callbacks, {**EXAMPLE, "contact_email": adresse})
    rules.run()
    an = [m.to[0] for m in mail.outbox]
    assert an.count("a@x.de") == 2 and len(an) == 3
    assert RuleRun.objects.filter(state=RuleRun.FAILED).count() == 2
