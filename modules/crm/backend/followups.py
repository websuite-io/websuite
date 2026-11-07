"""
Wiedervorlagen (CRM 0.8) - „am … wieder anrufen“, nichts vergessen.

- **Anlegen, aendern, erledigen** ueber `/api/db/crm_followups` (dieselben Rechte wie die Chronik: je
  Unternehmen, nur an sichtbaren Organisationen) und ueber MCP.
- **Erledigt** (`done_at` gesetzt) schreibt einen Eintrag in die Chronik der Organisation (`signals.py`
  `followup_done`) und merkt sich, wer es war (`done_by`).
- **Meldung am Morgen:** der Zeitplan `crm.followups` sieht stuendlich nach und meldet ab
  `REMINDER_FROM_HOUR` (Zeitzone des Servers) jedem Zustaendigen einmal am Tag, wie viele heute
  faellig oder ueberfaellig sind - ueber die Glocke des Core (`notify`, `dedupe` je Tag). Ohne
  Zustaendigen meldet sie dem, der sie angelegt hat.

„Heute“ zaehlt bis Mitternacht in der Zeitzone des Servers (`TIME_ZONE`); gespeichert wird in UTC.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, F
from django.db.models.functions import Coalesce
from django.utils import timezone

from core.backend.i18n import tr

from .models import FollowUp

REMINDER_FROM_HOUR = 7


def end_of_today(now=None) -> datetime:
    now = timezone.localtime(now or timezone.now())
    return timezone.make_aware(datetime.combine(now.date() + timedelta(days=1), time.min), now.tzinfo)


def due(now=None):
    """Offene Wiedervorlagen, die bis heute Abend faellig sind (auch ueberfaellige)."""
    return FollowUp.objects.filter(done_at__isnull=True, due_at__lt=end_of_today(now))


def send_reminders(now=None) -> str:
    """Der Zeitplan `crm.followups`: einmal am Tag je Konto eine Meldung, wenn etwas faellig ist."""
    from core.backend.platform.notifications import notify

    now = now or timezone.now()
    if timezone.localtime(now).hour < REMINDER_FROM_HOUR:
        return tr("Noch zu früh am Tag")
    counts = (due(now).annotate(person=Coalesce(F("assigned_to_id"), F("user_id")))
              .values("person", "company_id").annotate(n=Count("id")))
    # Nur Konten des Teams des Unternehmens der Wiedervorlage - nie ein Portal-Konto.
    from core.backend.database import companies

    team: dict = {}
    people: dict = {}
    for row in counts:
        if not row["person"]:
            continue
        company = str(row["company_id"] or "")
        if company not in team:
            team[company] = set(companies.team_members([company] if company else []).values_list("pk", flat=True))
        if row["person"] in team[company]:
            people[row["person"]] = people.get(row["person"], 0) + row["n"]
    sent = 0
    day = timezone.localdate(now).isoformat()
    for user in get_user_model().objects.filter(pk__in=people, is_active=True):
        if notify(user, module="crm", key="crm.followups.notify", params={"count": people[user.pk]},
                  href="/crm/wiedervorlagen", dedupe=f"followups-{day}"):
            sent += 1
    return tr("{count} Erinnerungen", count=sent)
