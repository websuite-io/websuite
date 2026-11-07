"""
Welche Vorlagen eingespielt sind - der Workflow selbst lebt im Programm (n8n).

`Automation` merkt sich, wo: Programm, Kennung dort, das Abonnement im Core (`core.Webhook`),
die Version der Vorlage und die Pruefsumme beim Einspielen (fuer spaetere Updates).
"""

from django.conf import settings
from django.db import models


class Automation(models.Model):
    template = models.CharField(max_length=120)
    provider = models.CharField(max_length=40)
    version = models.CharField(max_length=20, blank=True, default="")
    remote_id = models.CharField(max_length=100)
    #: Das Abonnement im Core - leer, wenn die Vorlage selbst startet (Zeitplan).
    webhook_id = models.CharField(max_length=36, blank=True, default="")
    checksum = models.CharField(max_length=64, blank=True, default="")
    active = models.BooleanField(default=True)
    #: Warum das Programm sie nicht einschaltet (etwa „Missing required credential: smtp“) - leer,
    #: sobald sie laeuft.
    problem = models.CharField(max_length=500, blank=True, default="")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("template",)
        constraints = [models.UniqueConstraint(fields=("provider", "template"), name="automationen_once")]


class Rule(models.Model):
    """
    Eine eigene Regel - ein Formular statt eines Workflows (`rules.py`).

    *Wenn* ein Ereignis des Core (oder ein Zeitplan), *falls* alle Bedingungen gelten, *dann*
    eine Aktion: Mail, Webhook oder ein Werkzeug eines Moduls (dieselben, die es fuer MCP
    anmeldet). Ausgefuehrt wird mit den Rechten dessen, der sie angelegt hat.
    """

    EVENT, SCHEDULE = "event", "schedule"
    TRIGGERS = [(EVENT, "Ereignis"), (SCHEDULE, "Zeitplan")]
    EMAIL, WEBHOOK, TOOL = "email", "webhook", "tool"
    ACTIONS = [(EMAIL, "Mail"), (WEBHOOK, "Webhook"), (TOOL, "Werkzeug")]

    name = models.CharField(max_length=100)
    enabled = models.BooleanField(default=True)
    trigger = models.CharField(max_length=10, choices=TRIGGERS, default=EVENT)
    #: Bei `event`: der Name (`crm.organization.created`).
    event = models.CharField(max_length=100, blank=True, default="")
    #: Bei `schedule`: Uhrzeit `HH:MM` und Wochentage (0 = Montag).
    time = models.CharField(max_length=5, blank=True, default="")
    weekdays = models.JSONField(default=list, blank=True)
    #: `[{field, op, value}]` - alle muessen gelten. `op`: eq, neq, contains, empty, not_empty.
    conditions = models.JSONField(default=list, blank=True)
    action = models.CharField(max_length=10, choices=ACTIONS, default=EMAIL)
    #: Mail: `to`, `subject`, `text`; Webhook: `url`; Werkzeug: `tool`, `arguments`.
    config = models.JSONField(default=dict, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    last_run_at = models.DateTimeField(null=True, blank=True)
    last_ok = models.BooleanField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ("name",)


class RuleRun(models.Model):
    """Ein Lauf einer Regel - Warteschlange und Protokoll (`rules.run`)."""

    PENDING, DONE, FAILED = "pending", "done", "failed"
    STATES = [(PENDING, "Wartet"), (DONE, "Erledigt"), (FAILED, "Gescheitert")]

    rule = models.ForeignKey(Rule, on_delete=models.CASCADE, related_name="runs")
    #: Der Rumpf des Ereignisses (`id`, `event`, `at`, `data`) - beim Zeitplan `event` = `schedule`.
    payload = models.JSONField(default=dict)
    state = models.CharField(max_length=10, choices=STATES, default=PENDING, db_index=True)
    result = models.CharField(max_length=300, blank=True, default="")
    error = models.CharField(max_length=300, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
