from django.apps import AppConfig


class LearnConfig(AppConfig):
    """
    Learn - Lernen in der WebSuite: Akademie → Kurs → Modul → Lektion, Lektionen im Blockeditor des Core
    (`docs/module/learn/`, Bauplan `docs/module/learn/roadmap/v0-1/bauplan.md`).

    Wer einen Kurs sieht, sagt das Teilen mit Gruppen des Core (`core.Share`); Akademien und Kurse legt an, wer
    das Recht `learn.author` hat. Medien liegen in der Ablage des Core (Ort `learn.lesson:<id>`).
    """

    name = "modules.learn.backend"
    label = "learn"
    verbose_name = "Learn"

    def ready(self):
        from core.backend.database.trash import restored
        from core.backend.registry import (
            connect_receiver, register_backup, register_media_access, register_right, register_router, register_tables,
        )

        from . import access, api, positions
        from .backup_io import LearnBackup
        from .models import LearnLesson
        from .tables import TABLES

        register_tables(TABLES, module="learn")
        # Sicherung: eigene Kurse mit allem darunter und der eigene Fortschritt (`backup_io.py`).
        register_backup(LearnBackup(), module="learn")
        register_router("/learn", api.router, module="learn")
        # Akademien und Kurse anlegen - vergeben unter Einstellungen → Gruppen und Rechte.
        register_right(access.AUTHOR, module="learn")
        # Bilder, Videos, Dateien in Lektionen: lesen, wer die Lektion sieht; schreiben, wer den Kurs bearbeitet.
        # Geht eine Lektion endgueltig (Papierkorb geleert), gehen ihre Medien mit.
        register_media_access("learn", read=access.media_read, write=access.media_write, model=LearnLesson,
                              place_of=lambda row: access.lesson_place(row.pk))
        # Was aus dem Papierkorb zurueckkommt, steht am Ende seiner Geschwister.
        connect_receiver(restored, positions.to_end, module="learn", dispatch_uid="learn_restored_to_end")
