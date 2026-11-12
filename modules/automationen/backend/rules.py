"""
Eigene Regeln: *wenn* Ereignis oder Zeitplan, *falls* Bedingungen, *dann* eine Aktion.

Ohne fremdes Programm - die Ereignisse kommen vom Core (`register_event_handler`), der Zeitplan
ist die Aufgabe `automationen.rules`. Der Empfaenger (`on_event`) schreibt nur eine Zeile in die
Warteschlange (`RuleRun`); ausgefuehrt wird im Zeitplan, nie in der Anfrage, die das Ereignis
ausloeste.

**Platzhalter** in Texten und Werkzeug-Argumenten: `{feld}` aus dem Inhalt des Ereignisses
(`{title}`, `{contact_email}` …), dazu `{event}` und `{at}`. Unbekannte Felder werden leer.

**Aktionen:**

- `email` - `to` (mehrere mit Komma), `subject`, `text`; ueber die Mail-Einstellungen des Servers.
- `webhook` - `url`; der Rumpf des Ereignisses als JSON, wie bei den Webhooks des Core.
- `tool` - `tool` (ein Werkzeug, das ein Modul fuer MCP anmeldet, etwa `crm_log_activity`) und
  `arguments`; laeuft wie ein MCP-Aufruf: in einer Transaktion, mit `acting_as` dessen, der die
  Regel angelegt hat, nur wenn er das Modul sehen darf. Ein Argument vom Typ `object` (etwa die
  Felder eines Dokuments in Frappe) ist Feld → Text, jeder Text mit Platzhaltern.
"""

from __future__ import annotations

import logging
import re
import uuid
from datetime import datetime, time as clock
from zoneinfo import ZoneInfo

from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from core.backend.database.actor import acting_as
from core.backend.outbound import OutboundError, request
from core.backend.platform.connections import check_url
from core.backend.registry import EVENTS, MCP_TOOLS, McpToolError
from core.backend.registry.access import is_allowed
from core.backend.registry.state import is_enabled

from .models import Rule, RuleRun
from core.backend.i18n import tr

log = logging.getLogger(__name__)

#: Uhrzeiten der Zeitplaene gelten hier - der Server rechnet in UTC.
ZONE = ZoneInfo("Europe/Berlin")
OPS = ("eq", "neq", "contains", "empty", "not_empty")
PLACEHOLDER = re.compile(r"\{([a-z0-9_]+)\}")
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
#: Genau eine Adresse - ein Platzhalter darf nicht mehrere Empfaenger einschmuggeln.
ADDRESS = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")
BATCH = 100


class RuleError(ValueError):
    """Eine Regel, die so nicht gespeichert werden kann - die Meldung sieht der Mensch."""


# --- Pruefen beim Speichern ----------------------------------------------------------


def tools() -> list:
    """Werkzeuge, die eine Regel aufrufen kann: schreibende, deren Modul an ist."""
    return [tool for tool in MCP_TOOLS.values() if tool.writes and is_enabled(tool.module)]


def clean(body: dict) -> dict:
    """Die Felder einer Regel aus dem Formular - geprueft, sonst `RuleError`."""
    name = str(body.get("name") or "").strip()[:100]
    if not name:
        raise RuleError(tr("Die Regel braucht einen Namen."))
    trigger = body.get("trigger") or Rule.EVENT
    values = {"name": name, "trigger": trigger, "enabled": bool(body.get("enabled", True)),
              "event": "", "time": "", "weekdays": [], "conditions": []}
    if trigger == Rule.EVENT:
        event = str(body.get("event") or "")
        if event not in EVENTS:
            raise RuleError(tr("Bitte ein Ereignis wählen."))
        values["event"] = event
        conditions = []
        for item in body.get("conditions") or []:
            field, op = str(item.get("field") or ""), str(item.get("op") or "eq")
            if not field:
                continue
            if op not in OPS:
                raise RuleError(tr("Unbekannter Vergleich {op}.", op=repr(op)))
            conditions.append({"field": field[:60], "op": op, "value": str(item.get("value") or "")[:200]})
        values["conditions"] = conditions
    elif trigger == Rule.SCHEDULE:
        at = str(body.get("time") or "")
        if not TIME.match(at):
            raise RuleError(tr("Die Uhrzeit hat die Form 08:30."))
        days = sorted({int(day) for day in body.get("weekdays") or [] if str(day).isdigit() and 0 <= int(day) <= 6})
        if not days:
            raise RuleError(tr("Bitte mindestens einen Wochentag wählen."))
        values["time"], values["weekdays"] = at, days
    else:
        raise RuleError(tr("Unbekannter Auslöser."))

    action = body.get("action") or Rule.EMAIL
    config = body.get("config") or {}
    if action == Rule.EMAIL:
        to, subject = str(config.get("to") or "").strip(), str(config.get("subject") or "").strip()
        if not to or not subject:
            raise RuleError(tr("Die Mail braucht Empfänger und Betreff."))
        values["config"] = {"to": to[:500], "subject": subject[:200], "text": str(config.get("text") or "")[:5000]}
    elif action == Rule.WEBHOOK:
        try:
            values["config"] = {"url": check_url(str(config.get("url") or ""))}
        except ValueError as error:
            raise RuleError(str(error)) from error
    elif action == Rule.TOOL:
        tool = next((t for t in tools() if t.name == config.get("tool")), None)
        if tool is None:
            raise RuleError(tr("Bitte ein Werkzeug wählen."))
        known = (tool.input_schema or {}).get("properties", {})
        arguments = {}
        for key, value in (config.get("arguments") or {}).items():
            if key not in known:
                continue
            if (known[key] or {}).get("type") == "object":
                cleaned = {str(k)[:140]: str(v)[:2000] for k, v in (value if isinstance(value, dict) else {}).items()
                           if str(k).strip() and str(v) != ""}
                if cleaned:
                    arguments[key] = cleaned
            elif str(value) != "":
                arguments[key] = str(value)
        missing = [key for key in (tool.input_schema or {}).get("required", []) if key not in arguments]
        if missing:
            raise RuleError(tr("Es fehlt: {missing}.", missing=', '.join(missing)))
        values["config"] = {"tool": tool.name, "arguments": arguments}
    else:
        raise RuleError(tr("Unbekannte Aktion."))
    values["action"] = action
    return values


# --- Ereignis -> Warteschlange --------------------------------------------------------


def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "ja" if value else "nein"
    return str(value)


def matches(conditions: list, data: dict) -> bool:
    for condition in conditions or []:
        value = _text(data.get(condition.get("field")))
        wanted, op = _text(condition.get("value")), condition.get("op")
        if op == "eq" and value != wanted:
            return False
        if op == "neq" and value == wanted:
            return False
        if op == "contains" and wanted.lower() not in value.lower():
            return False
        if op == "empty" and value:
            return False
        if op == "not_empty" and not value:
            return False
    return True


def on_event(body: dict) -> None:
    """Vom Core nach jedem Ereignis (`register_event_handler`) - nur einreihen, nicht ausfuehren."""
    data = body.get("data") or {}
    for rule in Rule.objects.filter(enabled=True, trigger=Rule.EVENT, event=body.get("event")):
        if matches(rule.conditions, data):
            RuleRun.objects.create(rule=rule, payload=body)


# --- Ausfuehren -------------------------------------------------------------------


def render(text: str, payload: dict) -> str:
    data = {**(payload.get("data") or {}), "event": payload.get("event", ""), "at": payload.get("at", "")}
    return PLACEHOLDER.sub(lambda m: _text(data.get(m.group(1))), str(text or ""))


def _coerce(value, schema: dict):
    kind = (schema or {}).get("type")
    if isinstance(value, dict):
        return value
    if kind == "integer":
        return int(value)
    if kind == "number":
        return float(value)
    if kind == "boolean":
        return value.strip().lower() in ("1", "true", "ja", "yes", "wahr")
    return value


def _render_argument(value, payload: dict):
    if isinstance(value, dict):
        return {key: render(item, payload) for key, item in value.items()}
    return render(value, payload)


#: Wie viele Mails eine Regel verschickt - auch ein oeffentliches Formular loest Ereignisse aus, und der Empfaenger kann
#: ein Platzhalter daraus sein. Ohne Grenze liesse sich der Mailserver des Kunden fuer Massenmails nutzen.
MAILS_PER_RULE_HOUR = 60
MAILS_PER_ADDRESS_DAY = 5


def _mail_brake(rule: Rule, to: list[str]) -> None:
    from datetime import timedelta

    from core.backend.accounts import throttle

    # Erst je Empfaenger, dann je Regel - eine abgewiesene Mail zaehlt so nicht gegen die anderen.
    for address in to:
        if throttle.too_often(f"automationen-mail:{rule.pk}:{address.lower()}", MAILS_PER_ADDRESS_DAY, timedelta(days=1)):
            raise RuleError(tr("An {address} gingen heute schon {count} Mails dieser Regel.", address=address,
                               count=MAILS_PER_ADDRESS_DAY))
    if throttle.too_often(f"automationen-mail:{rule.pk}", MAILS_PER_RULE_HOUR, timedelta(hours=1)):
        raise RuleError(tr("Diese Regel hat in der letzten Stunde schon {count} Mails verschickt – die nächsten warten.",
                           count=MAILS_PER_RULE_HOUR))


def execute(rule: Rule, payload: dict) -> str:
    """Die Aktion ausfuehren - gibt eine kurze Zeile zurueck oder wirft mit lesbarer Meldung."""
    config = rule.config or {}
    # Eine Regel handelt fuer den, der sie angelegt hat - nur solange er aktiver Administrator ist.
    # Sonst liefe sie nach seinem Weggang mit seinen Rechten und unter seinem Namen weiter.
    owner = rule.created_by
    if owner is None or not owner.is_active or not owner.is_staff:
        Rule.objects.filter(pk=rule.pk).update(enabled=False)
        raise RuleError(tr("Angelegt von einem Konto, das kein aktiver Administrator mehr ist – die Regel ist "
                        "ausgeschaltet. Ein Administrator prüft sie und speichert sie neu."))
    if rule.action == Rule.EMAIL:
        # Erst trennen, dann einsetzen: aus einem Platzhalter (etwa der Mail eines Kunden aus einem
        # Formular) wird hoechstens eine Adresse, nie eine Liste (Sicherheits-Review 21.10.2026).
        to = [address for part in str(config.get("to") or "").split(",")
              if ADDRESS.match(address := render(part, payload).strip())]
        if not to:
            raise RuleError(tr("Kein Empfänger mit Mailadresse."))
        _mail_brake(rule, to)
        EmailMessage(render(config.get("subject"), payload)[:200], render(config.get("text"), payload), to=to).send()
        return f"Mail an {', '.join(to)}"
    if rule.action == Rule.WEBHOOK:
        try:
            response = request("POST", config.get("url", ""), purpose="automationen.rules", json=payload,
                               retry=False, timeout=10)
        except OutboundError as error:
            raise RuleError(str(error)) from error
        return f"Webhook: {response.status_code}"
    if rule.action == Rule.TOOL:
        tool = MCP_TOOLS.get(config.get("tool"))
        user = rule.created_by
        if tool is None or not is_enabled(tool.module):
            raise RuleError(tr("Das Werkzeug gibt es nicht (Modul aus?)."))
        if user is None or not user.is_active or not is_allowed(user, tool.module):
            raise RuleError(tr("Wer die Regel angelegt hat, darf das Modul nicht (mehr) nutzen."))
        properties = (tool.input_schema or {}).get("properties", {})
        try:
            arguments = {key: _coerce(_render_argument(value, payload), properties.get(key, {}))
                         for key, value in (config.get("arguments") or {}).items()}
        except ValueError as error:
            raise RuleError(tr("Ein Argument passt nicht: {error}", error=error)) from error
        try:
            with transaction.atomic(), acting_as(user, via="automation"):
                tool.handler(user, arguments)
        except McpToolError as error:
            raise RuleError(str(error)) from error
        return f"Werkzeug {tool.title}"
    raise RuleError(tr("Unbekannte Aktion."))


def perform(run: RuleRun) -> bool:
    rule = run.rule
    try:
        run.result = execute(rule, run.payload)[:300]
        run.state, ok, error = RuleRun.DONE, True, ""
    except Exception as exc:  # noqa: BLE001 - jede Regel darf scheitern, ohne die anderen
        if not isinstance(exc, RuleError):
            log.exception("Regel %s", rule.pk)
        run.state, ok, error = RuleRun.FAILED, False, (str(exc) or type(exc).__name__)[:300]
    run.error, run.finished_at = error, timezone.now()
    run.save()
    Rule.objects.filter(pk=rule.pk).update(last_run_at=run.finished_at, last_ok=ok, last_error=error)
    return ok


def due(rule: Rule, now: datetime) -> bool:
    """Ein Zeitplan ist faellig: heute ein gewaehlter Tag, Uhrzeit vorbei, heute noch nicht gelaufen."""
    local = now.astimezone(ZONE)
    if local.weekday() not in (rule.weekdays or []) or not TIME.match(rule.time or ""):
        return False
    hour, minute = (int(part) for part in rule.time.split(":"))
    planned = datetime.combine(local.date(), clock(hour, minute), tzinfo=ZONE)
    if local < planned:
        return False
    last = RuleRun.objects.filter(rule=rule).order_by("-created_at").values_list("created_at", flat=True).first()
    return last is None or last < planned


def schedule_payload(now: datetime) -> dict:
    local = now.astimezone(ZONE)
    return {"id": str(uuid.uuid4()), "event": "schedule", "at": now.isoformat(),
            "data": {"date": local.date().isoformat(), "time": local.strftime("%H:%M")}}


def run() -> str:
    """Die Aufgabe `automationen.rules`: faellige Zeitplaene einreihen, Warteschlange abarbeiten."""
    now = timezone.now()
    for rule in Rule.objects.filter(enabled=True, trigger=Rule.SCHEDULE):
        if due(rule, now):
            RuleRun.objects.create(rule=rule, payload=schedule_payload(now))
    pending = list(RuleRun.objects.select_related("rule", "rule__created_by")
                   .filter(state=RuleRun.PENDING, rule__enabled=True).order_by("created_at")[:BATCH])
    done = sum(1 for item in pending if perform(item))
    return f"{done} von {len(pending)} Läufen erledigt." if pending else "Nichts zu tun."


def interval() -> int:
    """Jede Minute, solange es eine eingeschaltete Regel gibt."""
    try:
        return 1 if Rule.objects.filter(enabled=True).exists() else 0
    except Exception:  # Tabelle noch nicht angelegt (vor der ersten Migration)
        return 0


def run_now(rule: Rule) -> RuleRun:
    """„Jetzt ausführen“ - mit dem Beispiel des Ereignisses, sofort, nicht ueber die Warteschlange."""
    if rule.trigger == Rule.EVENT and rule.event in EVENTS:
        payload = {"id": str(uuid.uuid4()), "event": rule.event, "at": timezone.now().isoformat(),
                   "data": dict(EVENTS[rule.event].example)}
    else:
        payload = schedule_payload(timezone.now())
    item = RuleRun.objects.create(rule=rule, payload=payload)
    perform(item)
    item.refresh_from_db()
    return item
