"""
`record_changed` - eine Organisation, ein Kontakt oder ein Eintrag der Chronik ist neu, geaendert oder geloescht.

Fuer Erweiterungen, die das CRM in ein anderes System spiegeln (etwa Frappe CRM). Argumente:
`kind` (`organization`, `contact`, `activity`; seit CRM 0.9 kein `lead` mehr), `record_id` (str), `deleted` (bool). Aktivitaeten
nur, wenn Menschen sie schreiben (Anruf, E-Mail, Notiz) - nicht die Eintraege, die die Chronik selbst anlegt. Gesendet nach
`save()` und `delete()`, nicht beim Einlesen einer Sicherung und nicht bei `bulk_create` - wer
alles braucht, holt zusaetzlich planmaessig mit `public/changed_records`.
Erreichbar ueber `modules/crm/public/`.
"""

from django.db.models.signals import post_delete, post_save
from django.dispatch import Signal, receiver

from .models import Activity, Contact, Organization

record_changed = Signal()

#: Der Status einer Organisation hat sich geaendert, von Menschen (nicht beim Import) - gesendet,
#: sobald die Aenderung in der Datenbank steht (`signals.status_changed`). Argumente:
#: `organization_id`, `company_id` (wessen Stand, CRM 0.8), `old`, `new`. Wer den Status in ein anderes
#: System zurueckschreibt (NocoDB), hoert hier zu, statt dass die Chronik ihn kennt. Seit CRM 0.9 statt
#: `lead_status_changed`.
organization_status_changed = Signal()

#: Eine Organisation ging in einer anderen auf (Dubletten zusammenfuehren, CRM 0.8) - gesendet in der
#: Transaktion, nachdem alle Fremdschluessel umgeschrieben sind und bevor die Quelle geloescht wird.
#: Argumente: `source_id`, `target_id` (str), `user`. Fuer Module, die mehr tun muessen als ihren
#: Fremdschluessel (den schreibt das CRM selbst um, `merge.py`) - verbinden ueber `connect_receiver`.
organization_merged = Signal()

#: Vor dem Zusammenfuehren (Vorschau und Lauf): was ein Modul ausser Fremdschluesseln mitzieht.
#: Argumente: `source_ids`, `target_id` (str), `user`. Ein Empfaenger gibt eine Liste von Eintraegen
#: zurueck: `{"kind", "label", "count"}` und je nach Fall `"dropped": True` (geht verloren, eigene
#: Bestaetigung), `"portal": True` (Zugaenge von Kunden sehen danach mehr, eigene Bestaetigung) oder
#: `"blocked": <grund>` (das Konto darf es nicht - kein Zusammenfuehren). Nur lesen, nichts schreiben.
organization_merge_check = Signal()

KINDS = {Organization: "organization", Contact: "contact", Activity: "activity"}
#: Was Menschen in die Chronik schreiben - der Rest (angelegt, geaendert, Statuswechsel) ist Maschine.
WRITTEN = (Activity.CALL, Activity.EMAIL, Activity.NOTE)


def _relevant(sender, instance) -> bool:
    return sender is not Activity or instance.kind in WRITTEN


@receiver(post_save, sender=Organization)
@receiver(post_save, sender=Contact)
@receiver(post_save, sender=Activity)
def saved(sender, instance, raw=False, **kwargs):
    if not raw and _relevant(sender, instance):
        record_changed.send(sender=sender, kind=KINDS[sender], record_id=str(instance.pk), deleted=False)


@receiver(post_delete, sender=Organization)
@receiver(post_delete, sender=Contact)
@receiver(post_delete, sender=Activity)
def deleted(sender, instance, **kwargs):
    if _relevant(sender, instance):
        record_changed.send(sender=sender, kind=KINDS[sender], record_id=str(instance.pk), deleted=True)


# Papierkorb (Core 1.3.8): fuer einen Spiegel ist „im Papierkorb“ geloescht und „zurueck“ neu gespeichert.
# `post_delete` kommt erst beim endgueltigen Loeschen - dann noch einmal `deleted=True`, das ist harmlos.
from core.backend.database.trash import restored as _restored, trashed as _trashed  # noqa: E402


@receiver(_trashed, sender=Organization, dispatch_uid="crm_trashed_organization")
@receiver(_trashed, sender=Contact, dispatch_uid="crm_trashed_contact")
def trashed(sender, ids, **kwargs):
    for record_id in ids:
        record_changed.send(sender=sender, kind=KINDS[sender], record_id=str(record_id), deleted=True)


@receiver(_restored, sender=Organization, dispatch_uid="crm_restored_organization")
@receiver(_restored, sender=Contact, dispatch_uid="crm_restored_contact")
def came_back(sender, ids, **kwargs):
    for record_id in ids:
        record_changed.send(sender=sender, kind=KINDS[sender], record_id=str(record_id), deleted=False)
