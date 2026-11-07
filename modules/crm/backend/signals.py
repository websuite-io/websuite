"""
Die Chronik schreibt sich selbst.

Jede Aenderung an Organisation oder Kontakt wird ein Eintrag - egal, ob sie aus der Liste, der
Detailansicht, dem Admin oder einem Befehl kommt. Stuende das in der Oberflaeche, fehlte es genau
dort, wo jemand anders aendert.

- Neu angelegt -> `created` („Organisation angelegt").
- Status der Organisation -> `status_change` mit `status_from`/`status_to`.
- Andere beobachtete Felder -> `change` mit `{feld: [vorher, nachher]}`.
- Ein Anruf -> `last_contacted_at` an der Organisation (im Unternehmen, in dem angerufen wurde).

Autor ist, wer gerade schreibt (`current_actor`, von `/api/db` gesetzt) - sonst der, der die Zeile
angelegt hat. Beim Einlesen einer Sicherung (`raw`) und fuer `bulk_create` laufen keine Signale; dort
kommt die Chronik aus der Datei. Der Import aus NocoDB (`importing()`) schreibt kein „angelegt" -
tausend Organisationen bekaemen sonst je zwei Eintraege, die nichts sagen. Aenderungen eines spaeteren
Laufs stehen wie jede andere in der Chronik.

**Statuswechsel melden.** Ein neuer Status - von Menschen, nicht beim Import - geht als Signal
`events.organization_status_changed` hinaus, sobald er in der Datenbank steht (NocoDB schreibt ihn
zurueck); fuer den Eigentuemer von hier, fuer andere Unternehmen aus `states.write`.

Seit CRM 0.9 ohne Leads: was hier fuer sie stand (Abgleich in beide Richtungen, `LeadAlias` beim
Anlegen), entfaellt; die Organisation ist die einzige Wahrheit.
"""

from contextlib import contextmanager
from contextvars import ContextVar

from django.db import transaction
from django.db.models import Q
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from core.backend.database.actor import current_actor

from .models import Activity, Contact, FollowUp, Organization, OrganizationState

#: Welche Felder je Modell als Aenderung in der Chronik erscheinen. Notizfelder
#: und Abgleichfelder bewusst nicht: die einen sind selbst Chronik, die anderen
#: aendert die Maschine.
WATCHED = {
    Organization: ("name", "kind", "industry", "street", "postal_code", "city", "country", "website", "email",
                   "phone_country", "phone_area", "phone_number", "phone_extension",
                   "status", "source", "assigned_to_id", "contact_id"),
    Contact: ("first_name", "last_name", "role", "email", "linkedin_url",
              "phone_country", "phone_area", "phone_number", "phone_extension"),
}

LABELS = {Organization: "Organisation", Contact: "Kontakt"}

_importing: ContextVar[bool] = ContextVar("crm_importing", default=False)


@contextmanager
def importing():
    """Neu angelegte Zeilen bekommen in diesem Block keinen Eintrag „angelegt"."""
    token = _importing.set(True)
    try:
        yield
    finally:
        _importing.reset(token)


def _author(instance):
    actor = current_actor()
    if actor is not None and getattr(actor, "is_authenticated", False):
        return actor
    return instance.user


def _where(instance) -> dict:
    """Woran der Eintrag haengt."""
    if isinstance(instance, Organization):
        # Der Stand an der Organisation ist der ihres Eigentuemers - seine Chronik (CRM 0.8).
        return {"organization": instance, "company_id": instance.company_id}
    return {"organization_id": instance.organization_id, "contact": instance}


def _value(value):
    return "" if value is None else str(value)


@receiver(pre_save, sender=Organization)
@receiver(pre_save, sender=Contact)
def remember_before(sender, instance, raw=False, **kwargs):
    instance._crm_before = None
    if raw or instance._state.adding:
        return
    instance._crm_before = sender.objects.filter(pk=instance.pk).values(*WATCHED[sender]).first()


@receiver(post_save, sender=Organization)
@receiver(post_save, sender=Contact)
def write_history(sender, instance, created, raw=False, **kwargs):
    if raw:
        return
    author = _author(instance)
    where = _where(instance)

    if created:
        if _importing.get():
            return
        Activity.objects.create(
            user=author, kind=Activity.CREATED, summary=f"{LABELS[sender]} angelegt", **where
        )
        return

    before = getattr(instance, "_crm_before", None)
    if not before:
        return

    changes = {}
    for field in WATCHED[sender]:
        old, new = _value(before.get(field)), _value(getattr(instance, field))
        if old != new:
            changes[field] = [old, new]

    status = changes.pop("status", None)
    if status:
        old_label = dict(Organization.STATUSES).get(status[0], status[0])
        new_label = dict(Organization.STATUSES).get(status[1], status[1])
        Activity.objects.create(
            user=author, kind=Activity.STATUS_CHANGE, status_from=status[0], status_to=status[1],
            summary=f"Status: {old_label} → {new_label}", **where,
        )
        status_changed(instance.pk, instance.company_id, *status)
    if changes:
        Activity.objects.create(
            user=author, kind=Activity.CHANGE, changes=changes,
            summary=f"{LABELS[sender]} geändert", **where,
        )


def status_changed(organization_id, company_id, old: str, new: str) -> None:
    """
    `events.organization_status_changed` senden, sobald die Aenderung steht - nicht waehrend des
    Imports (sonst schriebe NocoDB zurueck, was es eben geliefert hat). Fuer jeden Weg gleich: hier fuer
    den Eigentuemer, aus `states.write` fuer andere Unternehmen.
    """
    if _importing.get():
        return
    from .events import organization_status_changed

    transaction.on_commit(lambda: organization_status_changed.send(
        sender=Organization, organization_id=str(organization_id), company_id=str(company_id), old=old, new=new))


@receiver(post_save, sender=Activity)
def note_contact(sender, instance, created, raw=False, **kwargs):
    """Ein Anruf macht die Organisation „zuletzt kontaktiert" - ohne neuen Chronik-Eintrag."""
    if raw or not created or instance.kind != Activity.CALL:
        return
    # `update()` statt `save()`: das ist keine Aenderung, die in die Chronik gehoert. An der
    # Organisation der Stand des Unternehmens, in dem angerufen wurde (`states.py`).
    target = Organization.objects.filter(pk=instance.organization_id, company_id=instance.company_id)
    if not target.exists():
        from .states import ensure

        ensure(instance.organization_id, instance.company_id)
        target = OrganizationState.objects.filter(organization_id=instance.organization_id,
                                                  company_id=instance.company_id)
    target.filter(
        Q(last_contacted_at__isnull=True) | Q(last_contacted_at__lt=instance.occurred_at)
    ).update(last_contacted_at=instance.occurred_at)


# --- Wiedervorlagen (CRM 0.8) -----------------------------------------------------------------------


@receiver(pre_save, sender=FollowUp)
def followup_before(sender, instance, raw=False, **kwargs):
    """Wer erledigt, steht fest - und ob sie es eben erst wurde (fuer den Eintrag in der Chronik)."""
    instance._crm_was_done = None
    if raw:
        return
    if not instance._state.adding:
        instance._crm_was_done = sender.objects.filter(pk=instance.pk).values_list("done_at", flat=True).first()
    if instance.done_at and not instance._crm_was_done:
        actor = current_actor()
        if actor is not None and getattr(actor, "is_authenticated", False):
            instance.done_by = actor
    elif not instance.done_at:
        instance.done_by = None


@receiver(post_save, sender=FollowUp)
def followup_done(sender, instance, created, raw=False, **kwargs):
    """Erledigt -> ein Eintrag „Wiedervorlage“ in der Chronik, einmal."""
    if raw or not instance.done_at or getattr(instance, "_crm_was_done", None):
        return
    Activity.objects.create(
        user=instance.done_by or _author(instance), organization_id=instance.organization_id,
        contact_id=instance.contact_id, company_id=instance.company_id, kind=Activity.FOLLOWUP,
        occurred_at=instance.done_at, summary=instance.title[:300], notes=instance.notes,
    )
