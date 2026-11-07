"""
Eigene Regeln fuer die Erweiterungen des Moduls (ueber `public/`).

Ein Programm, das keine Workflows kennt, sondern Werkzeuge anbietet (Frappe), spielt seine
Vorlagen als Regel ein: *wenn* Ereignis, *falls* Bedingungen, *dann* ein Werkzeug - geprueft
wie im Formular (`rules.clean`), ausgefuehrt mit den Rechten dessen, der einspielt.
"""

from __future__ import annotations

from core.backend.i18n import tr

from .models import Rule, RuleRun
from .rules import RuleError, clean

__all__ = ["RuleError", "add_rule", "remove_rule", "rule_enabled", "rule_runs", "set_rule_enabled"]


def add_rule(spec: dict, *, created_by) -> int:
    """Eine Regel aus `spec` (wie der Rumpf von `POST /api/automationen/rules`) - gibt ihre Kennung zurueck."""
    if created_by is None or not getattr(created_by, "pk", None):
        raise RuleError(tr("Eine Regel braucht ein Konto, das sie angelegt hat."))
    return Rule.objects.create(**clean(spec), created_by=created_by).pk


def set_rule_enabled(rule_id, enabled: bool) -> None:
    if not Rule.objects.filter(pk=int(rule_id)).update(enabled=bool(enabled)):
        raise RuleError(tr("Diese Regel gibt es nicht mehr."))


def rule_enabled(rule_id) -> bool | None:
    return Rule.objects.filter(pk=int(rule_id)).values_list("enabled", flat=True).first()


def remove_rule(rule_id) -> None:
    Rule.objects.filter(pk=int(rule_id)).delete()


def rule_runs(rule_id, limit: int = 10) -> list[dict]:
    """Die letzten Laeufe wie `Provider.runs` sie liefert: `[{id, status, started_at, stopped_at, url}]`."""
    states = {RuleRun.DONE: "success", RuleRun.FAILED: "error", RuleRun.PENDING: "waiting"}
    return [{"id": str(run.pk), "status": states.get(run.state, "error"), "started_at": run.created_at.isoformat(),
             "stopped_at": run.finished_at.isoformat() if run.finished_at else None, "url": "",
             "error": run.error}
            for run in RuleRun.objects.filter(rule_id=int(rule_id)).order_by("-created_at")[:max(1, limit)]]
