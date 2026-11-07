"""
Mit der Zeile geht ihre Datei - auch wenn nicht die Zeile geloescht wird, sondern ihr Vorfahr.

Bis 0.7 raeumte nur das Loeschen einer *einzelnen* Aufnahme ihre Datei weg. Ein
Skript oder einen Abschnitt zu loeschen liess die Kaskade die Zeilen entfernen und
die Dateien auf der Platte liegen - und die Oberflaeche sagte dabei „dauerhaft
entfernt". Die Word-Vorlage einer Fassung blieb sogar mit ihrer Zeile liegen, weil
`ScriptFile` keinen Fremdschluessel zum Skript hat.

Zwei Regeln:

- **Erst nach dem Commit.** Wird in einer Transaktion geloescht, die danach
  scheitert - ein „Alles ersetzen", das beim Einlesen abbricht -, stehen die Zeilen
  wieder da. Ihre Dateien muessen es dann auch.
- **Ueber Signale, nicht ueber `delete()`.** Eine Kaskade ruft die `delete()`-Methode
  der Kinder nicht auf, `post_delete` aber schon.
"""

from django.db import transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import Recording, ScriptFile, ScriptVersion


def _remove_after_commit(field) -> None:
    name = field.name if field else ""
    if not name:
        return
    storage = field.storage
    transaction.on_commit(lambda: storage.delete(name))


@receiver(post_delete, sender=Recording, dispatch_uid="scripts.recording.file")
def recording_file(sender, instance, **kwargs):
    _remove_after_commit(instance.file)


@receiver(post_delete, sender=ScriptFile, dispatch_uid="scripts.scriptfile.file")
def script_file(sender, instance, **kwargs):
    _remove_after_commit(instance.file)


@receiver(post_delete, sender=ScriptVersion, dispatch_uid="scripts.version.original")
def version_original(sender, instance, **kwargs):
    """
    Die Word-Vorlage geht mit der letzten Fassung, die auf sie zeigt.

    `ScriptFile` haengt nur ueber `path` an der Fassung. Zeigt noch eine andere
    Fassung desselben Kontos auf dieselbe Datei, bleibt sie. Bei einer Kaskade vom
    Skript her sind alle Fassungen schon geloescht, wenn das Signal kommt - dann
    findet die Abfrage keine mehr, und die Datei geht mit.
    """
    if not instance.file_path:
        return
    still_used = ScriptVersion.objects.filter(
        user_id=instance.user_id, file_path=instance.file_path
    ).exists()
    if not still_used:
        ScriptFile.objects.filter(user_id=instance.user_id, path=instance.file_path).delete()
