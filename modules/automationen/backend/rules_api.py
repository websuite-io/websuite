"""
`/api/automationen/rules` - eigene Regeln (`rules.py`). Nur fuer Administratoren.

- `GET` - Regeln und die Werkzeuge, die eine Regel aufrufen kann (Name, Titel, Modul, Schema).
- `POST`, `PUT /{id}`, `DELETE /{id}` - anlegen, aendern (auch nur `enabled`), loeschen.
- `GET /{id}/runs` - die letzten 50 Laeufe.
- `POST /{id}/run` - jetzt ausfuehren, mit dem Beispiel des Ereignisses. Die Aktion geschieht
  wirklich (Mail, Webhook, Werkzeug).
"""

from ninja import Body, Router
from ninja.errors import HttpError
from ninja.security import django_auth

from . import rules
from .models import Rule, RuleRun
from core.backend.accounts.reauth import require_recent_login
from core.backend.i18n import tr

router = Router(auth=django_auth)


def require_admin(request) -> None:
    if not request.user.is_staff:
        raise HttpError(403, tr("Regeln richtet nur ein Administrator ein."))


def rule_info(rule: Rule) -> dict:
    return {
        "id": rule.pk, "name": rule.name, "enabled": rule.enabled, "trigger": rule.trigger, "event": rule.event,
        "time": rule.time, "weekdays": rule.weekdays, "conditions": rule.conditions, "action": rule.action,
        "config": rule.config, "created_by": rule.created_by.get_username() if rule.created_by_id else "",
        "last_run_at": rule.last_run_at.isoformat() if rule.last_run_at else None, "last_ok": rule.last_ok,
        "last_error": rule.last_error,
        "pending": rule.runs.filter(state=RuleRun.PENDING).count(),
    }


def run_info(item: RuleRun) -> dict:
    return {"id": item.pk, "state": item.state, "result": item.result, "error": item.error,
            "event": item.payload.get("event", ""), "created_at": item.created_at.isoformat(),
            "finished_at": item.finished_at.isoformat() if item.finished_at else None, "payload": item.payload}


def tool_info(tool) -> dict:
    return {"name": tool.name, "title": tool.title, "description": tool.description, "module": tool.module,
            "input_schema": tool.input_schema}


def overview() -> dict:
    return {"rules": [rule_info(r) for r in Rule.objects.select_related("created_by")],
            "tools": [tool_info(t) for t in rules.tools()]}


def find(rule_id: int) -> Rule:
    rule = Rule.objects.filter(pk=rule_id).first()
    if rule is None:
        raise HttpError(404, tr("Diese Regel gibt es nicht."))
    return rule


def checked(body: dict) -> dict:
    try:
        return rules.clean(body)
    except rules.RuleError as error:
        raise HttpError(400, str(error)) from error


@router.get("")
def list_rules(request):
    require_admin(request)
    return overview()


@router.post("")
def create_rule(request, body: dict = Body(...)):
    require_admin(request)
    require_recent_login(request)
    rule = Rule.objects.create(**checked(body), created_by=request.user)
    return {**overview(), "id": rule.pk}


@router.put("/{rule_id}")
def update_rule(request, rule_id: int, body: dict = Body(...)):
    require_admin(request)
    rule = find(rule_id)
    if set(body) == {"enabled"}:
        # Ausschalten geht immer (Schaden begrenzen), Einschalten nur frisch angemeldet.
        if body["enabled"]:
            require_recent_login(request)
        rule.enabled = bool(body["enabled"])
        rule.save(update_fields=["enabled", "updated_at"])
        return overview()
    require_recent_login(request)
    for key, value in checked(body).items():
        setattr(rule, key, value)
    # Wer sie aendert, handelt ab jetzt mit ihr - nicht mehr der fruehere Anleger.
    rule.created_by = request.user
    rule.save()
    return overview()


@router.delete("/{rule_id}")
def delete_rule(request, rule_id: int):
    require_admin(request)
    find(rule_id).delete()
    return overview()


@router.get("/{rule_id}/runs")
def list_runs(request, rule_id: int):
    require_admin(request)
    return {"runs": [run_info(item) for item in find(rule_id).runs.all()[:50]]}


@router.post("/{rule_id}/run")
def run_now(request, rule_id: int):
    require_admin(request)
    require_recent_login(request)
    return run_info(rules.run_now(find(rule_id)))
