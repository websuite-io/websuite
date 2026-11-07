"""
Was dieses Modul zur Sicherung beitraegt.

Der Rahmen - Transaktion, Reihenfolge, Aufraeumen nach einem Rollback - steht in
`core.backup`. Hier steht nur, was fuer Skripte, Abschnitte, Fortschritt und
Aufnahmen gilt: die Reihenfolge der Vorwaertsverweise, die Sonderfaelle alter
Dateien, die deutschen Zaehler.

Das Kommando `manage.py import_backup` und der Endpunkt `/api/account/import`
laufen beide hierueber - dass `test_import_backup.py` unveraendert gruen bleibt,
ist der Beweis, dass die Herausloesung mechanisch war.
"""

import mimetypes

from core.backend.i18n import tr

from django.core.files.base import ContentFile

from core.backend.platform.backup import (
    FORMAT,
    READABLE_FORMATS,
    ID_NAMESPACE,
    READABLE_VERSIONS,
    VERSION,
    as_float,
    as_int,
    as_time,
    as_uuid,
    check_header,
    decode_data_url,
    files_from_data_urls,
    row_to_dict,
    serialize_value,
)

from .models import (
    DeliveryRun,
    LearningProgress,
    PracticeAttempt,
    Recording,
    Script,
    ScriptBranch,
    ScriptFile,
    ScriptLearning,
    ScriptOpenAnswer,
    ScriptRun,
    ScriptSection,
    ScriptVersion,
)

__all__ = [
    # Weitergereicht, damit `import_backup` und `account.py` ihre Importe
    # behalten koennen - beide sprechen weiter mit diesem Modul.
    "FORMAT",
    "READABLE_FORMATS",
    "VERSION",
    "READABLE_VERSIONS",
    "ID_NAMESPACE",
    "as_uuid",
    "as_time",
    "as_float",
    "as_int",
    "check_header",
    "decode_data_url",
    "files_from_data_urls",
    "row_to_dict",
    "serialize_value",
    "ScriptsBackup",
]

#: Reihenfolge und Namen, wie sie in der Datei stehen. Vorwaertsverweise
#: zwingen den Import zu einer anderen Folge; die loest `restore` selbst auf.
EXPORT_TABLES = (
    "scripts",
    "script_sections",
    "script_branches",
    "script_open_answers",
    "learning_progress",
    "practice_attempts",
    "audio_recordings",
    "video_recordings",
    "script_versions",
    "delivery_runs",
    "script_runs",
    "script_learning",
)


class ScriptsBackup:
    """Der Beitrag von „Skript ueben"."""

    module = "scripts"
    #: Als bisher einziges Modul ohne Nachbarn beliebig; 100 ist die Mitte.
    order = 100

    def tables(self):
        return EXPORT_TABLES

    def file_stats(self, user):
        """Aufnahmen und Word-Dateien, gezaehlt aus der Datenbank."""
        from django.db.models import Count, Sum

        count = size = 0
        for model in (Recording, ScriptFile):
            agg = model.objects.filter(user=user).aggregate(count=Count("id"), bytes=Sum("file_size"))
            count += agg["count"] or 0
            size += agg["bytes"] or 0
        return count, size

    def files(self, user):
        """
        Jede Datei dieses Moduls als `(pfad, FieldFile)`.

        Der Pfad ist genau der, unter dem die Zeile sie nennt - `storage_path`
        bei einer Aufnahme, `path` bei einer Word-Datei. Nur so findet der
        Import die Bytes zur Zeile wieder.
        """
        for recording in Recording.objects.filter(user=user).iterator(chunk_size=200):
            if recording.file:
                yield recording.file.name, recording.file
        for stored in ScriptFile.objects.filter(user=user).iterator(chunk_size=200):
            if stored.file:
                yield stored.path, stored.file

    def clear(self, user) -> None:
        """
        Die Zeilen dieses Benutzers loeschen - nur fuer `mode="replace"`.

        Reihenfolge von hinten nach vorne durch die Verweise, damit kein
        Fremdschluessel ins Leere zeigt, bevor die Zeile selbst faellt.
        """
        Recording.objects.filter(user=user).delete()
        ScriptRun.objects.filter(user=user).delete()
        ScriptLearning.objects.filter(user=user).delete()
        DeliveryRun.objects.filter(user=user).delete()
        PracticeAttempt.objects.filter(user=user).delete()
        LearningProgress.objects.filter(user=user).delete()
        ScriptOpenAnswer.objects.filter(user=user).delete()
        ScriptBranch.objects.filter(user=user).delete()
        ScriptVersion.objects.filter(user=user).delete()
        ScriptFile.objects.filter(user=user).delete()
        # Erst die Verweise loesen, dann die Abschnitte: `root_section` zeigt vom
        # Skript auf einen Abschnitt und ist `SET_NULL`, aber `links_to_script`
        # zeigt zurueck.
        Script.objects.filter(user=user).update(root_section=None)
        ScriptSection.objects.filter(user=user).delete()
        Script.objects.filter(user=user).delete()

    def restore(self, user, data, open_file, written_paths) -> dict[str, int]:
        """
        Was in `import_backup` stand, ohne Kommandozeile drumherum.

        **Jede Zeile gehoert dem, der einliest - oder sie wird uebersprungen.**
        Die Kennungen kommen aus der Datei, und eine Kennung kann auf die Zeile
        eines anderen Kontos zeigen: aus Versehen, weil zwei Konten dieselbe
        Sicherung einlesen, oder mit Absicht. Bis 0.7 suchte der Import nur ueber
        die Kennung, fand dann die fremde Zeile und schrieb sie um - Inhalt *und*
        Eigentuemer wechselten. Jetzt gilt:

        - eine Kennung, die einem anderen Konto gehoert, wird nicht angefasst und
          gezaehlt (`Fremde Zeilen`);
        - Verweise gelten nur auf eigene Zeilen - ein Abschnitt, dessen Skript
          fremd ist, faellt mit;
        - jedes Nachtragen (Wurzel, Verweis, Zeitpunkt) filtert auf den Eigentuemer.
        """
        written: dict[str, int] = {}
        foreign = 0

        def rows(store):
            return data.get(store) or []

        def fremd(model, store, key="id"):
            """Die Kennungen aus `store`, die schon einem anderen Konto gehoeren."""
            ids = {as_uuid(row.get(key)) for row in rows(store)} - {None}
            if not ids:
                return set()
            return set(
                model.objects.filter(id__in=ids).exclude(user=user).values_list("id", flat=True)
            )

        # 1 - Skripte, ohne root_section: das zeigt auf einen Abschnitt, den es noch
        #     nicht gibt.
        foreign_scripts = fremd(Script, "scripts")
        foreign += len(foreign_scripts)
        for row in rows("scripts"):
            if as_uuid(row.get("id")) in foreign_scripts:
                continue
            Script.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "title": row.get("title") or "Ohne Titel",
                    "description": row.get("description") or "",
                    "mastery_achieved": bool(row.get("mastery_achieved")),
                    "master_practice_completed": bool(row.get("master_practice_completed")),
                    "tags": row.get("tags") or [],
                    "default_grading": row.get("default_grading") or "verbatim",
                    "chain_progress": as_int(row.get("chain_progress")),
                    "current_version": row.get("current_version") or "",
                    # Fehlt in Sicherungen von vor den Notizen, und an ist die
                    # Vorgabe, mit der ein Skript angelegt wird.
                    "notes_enabled": row.get("notes_enabled", True) is not False,
                    # Fehlt in Sicherungen von vor der Sorte - bis dahin war
                    # jedes Skript ein Telefonskript.
                    "kind": "video" if row.get("kind") == "video" else "phone",
                },
            )
        written[tr("Skripte")] = len(rows("scripts")) - len(foreign_scripts)
        own_scripts = set(Script.objects.filter(user=user).values_list("id", flat=True))

        # 2 - Abschnitte, ohne links_to_script aus demselben Grund.
        foreign_sections = fremd(ScriptSection, "script_sections")
        foreign += len(foreign_sections)
        sections_written = 0
        for row in rows("script_sections"):
            if as_uuid(row.get("id")) in foreign_sections:
                continue
            if as_uuid(row.get("script_id")) not in own_scripts:
                # Das Skript ist fremd oder fehlt - ein Abschnitt darunter gehoerte
                # sonst diesem Konto, haenge aber an einem fremden Skript.
                continue
            sections_written += 1
            ScriptSection.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "script_id": as_uuid(row.get("script_id")),
                    "section_text": row.get("section_text") or "",
                    "section_order": as_int(row.get("section_order"), 1),
                    "title": row.get("title") or "",
                    "goal": row.get("goal") or "",
                    "grading": row.get("grading") or "verbatim",
                    "key_words": row.get("key_words") or [],
                    "key_points": row.get("key_points") or [],
                    "note": row.get("note") or "",
                    # Fehlt in Sicherungen von vor 0.11 - dann bedeutet der
                    # Abschnitt nichts, wie damals.
                    "outcome": str(row.get("outcome") or "")[:40],
                    "pos_x": row.get("pos_x"),
                    "pos_y": row.get("pos_y"),
                },
            )
        written[tr("Abschnitte")] = sections_written

        # 3 - die zwei Vorwaertsverweise, jetzt da beide Seiten existieren.
        # Nur die eigenen: ein Verweis auf eine fremde Zeile ist kein Verweis.
        known_sections = set(ScriptSection.objects.filter(user=user).values_list("id", flat=True))
        known_scripts = own_scripts

        for row in rows("scripts"):
            root = as_uuid(row.get("root_section_id"))
            if root in known_sections:
                Script.objects.filter(id=as_uuid(row.get("id")), user=user).update(
                    root_section_id=root
                )

        for row in rows("script_sections"):
            target = as_uuid(row.get("links_to_script_id"))
            if target in known_scripts:
                ScriptSection.objects.filter(id=as_uuid(row.get("id")), user=user).update(
                    links_to_script_id=target
                )

        # 4 - Zweige, ausser denen, deren Enden gelöscht wurden: ein Zweig ins Leere
        #     zeichnet einen Knopf, der nirgends hinführt.
        kept = 0
        foreign_branches = fremd(ScriptBranch, "script_branches")
        foreign += len(foreign_branches)
        for row in rows("script_branches"):
            source = as_uuid(row.get("from_section_id"))
            target = as_uuid(row.get("to_section_id"))
            if source not in known_sections or target not in known_sections:
                continue
            if as_uuid(row.get("id")) in foreign_branches:
                continue
            if as_uuid(row.get("script_id")) not in known_scripts:
                continue
            ScriptBranch.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "script_id": as_uuid(row.get("script_id")),
                    "from_section_id": source,
                    "to_section_id": target,
                    "label": row.get("label") or "",
                    "position": as_int(row.get("position")),
                    "from_handle": row.get("from_handle") or "",
                    "to_handle": row.get("to_handle") or "",
                    "outcome": str(row.get("outcome") or "")[:40],
                },
            )
            kept += 1
        written[tr("Zweige")] = kept

        foreign_answers = fremd(ScriptOpenAnswer, "script_open_answers")
        foreign += len(foreign_answers)
        answers_written = 0
        for row in rows("script_open_answers"):
            source = as_uuid(row.get("from_section_id"))
            if source not in known_sections:
                continue
            if as_uuid(row.get("id")) in foreign_answers:
                continue
            if as_uuid(row.get("script_id")) not in known_scripts:
                continue
            answers_written += 1
            continued = as_uuid(row.get("continued_to_section_id"))
            ScriptOpenAnswer.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "script_id": as_uuid(row.get("script_id")),
                    "from_section_id": source,
                    "answer_text": row.get("answer_text") or "",
                    "continued_to_section_id": continued if continued in known_sections else None,
                    "resolved": bool(row.get("resolved")),
                },
            )
        written[tr("Offene Antworten")] = answers_written

        # Lernstand, Versuche und Aufnahmen duerfen auch an Abschnitten geteilter Skripte haengen
        # (1.0): das Skript steht in der Sicherung seines Besitzers, der eigene Lernstand daran in der
        # eigenen. Gilt nur, solange die Freigabe noch besteht - sonst faellt die Zeile wie bisher.
        from core.backend.database.sharing import condition
        from core.backend.registry import TABLES

        practice_sections = known_sections | set(
            ScriptSection.objects.filter(condition(TABLES["script_sections"], user)).values_list("id", flat=True)
        )
        practice_scripts = known_scripts | set(
            Script.objects.filter(condition(TABLES["scripts"], user)).values_list("id", flat=True)
        )

        # 5 - Fortschritt. Die Felder, die der Browser später bekam, können auf
        #     älteren Zeilen fehlen, also hat jedes eine Vorgabe.
        progress_written = 0
        foreign_progress = fremd(LearningProgress, "learning_progress")
        foreign += len(foreign_progress)
        for row in rows("learning_progress"):
            section = as_uuid(row.get("section_id"))
            if section not in practice_sections:
                continue
            if as_uuid(row.get("id")) in foreign_progress:
                continue
            LearningProgress.objects.update_or_create(
                section_id=section,
                user=user,
                defaults={
                    "id": as_uuid(row.get("id")),
                    "user": user,
                    "reliability_score": as_float(row.get("reliability_score")),
                    "speech_score": as_float(row.get("speech_score")),
                    "clean_streak": as_int(row.get("clean_streak")),
                    "cue_level": max(1, min(5, as_int(row.get("cue_level"), 1))),
                    "last_practiced": as_time(row.get("last_practiced")),
                    "due_at": as_time(row.get("due_at")),
                    "interval_min": as_int(row.get("interval_min")),
                    "lapses": as_int(row.get("lapses")),
                },
            )
            progress_written += 1
        written[tr("Fortschritt")] = progress_written

        attempts_written = 0
        foreign_attempts = fremd(PracticeAttempt, "practice_attempts")
        foreign += len(foreign_attempts)
        for row in rows("practice_attempts"):
            section = as_uuid(row.get("section_id"))
            if section not in practice_sections:
                continue
            if as_uuid(row.get("id")) in foreign_attempts:
                continue
            attempt, _ = PracticeAttempt.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "section_id": section,
                    "mode": max(1, min(5, as_int(row.get("mode"), 1))),
                    "channel": row.get("channel") or PracticeAttempt.TYPED,
                    "error_count": as_int(row.get("error_count")),
                    "typed_text": row.get("typed_text") or "",
                    # Fehlt in Sicherungen von vor der Spalte - dann bleibt sie
                    # NULL, also unbekannt, statt geraten zu werden.
                    "script_version": row.get("script_version"),
                },
            )
            # completed_at ist auto_now_add, der echte Zeitpunkt muss also danach
            # nachgetragen werden - sonst sieht jeder Versuch nach heute aus und die
            # Fehlerstatistik verliert ihre Reihenfolge.
            when = as_time(row.get("completed_at"))
            if when:
                PracticeAttempt.objects.filter(id=attempt.id, user=user).update(completed_at=when)
            attempts_written += 1
        written[tr("Versuche")] = attempts_written

        # 6 - Aufnahmen: Metadaten aus den zwei Tabellen, Bytes aus `open_file`.
        recordings = 0
        for store, kind in (
            ("audio_recordings", Recording.AUDIO),
            ("video_recordings", Recording.VIDEO),
        ):
            foreign_recordings = fremd(Recording, store)
            foreign += len(foreign_recordings)
            for row in rows(store):
                section = as_uuid(row.get("section_id"))
                if section not in practice_sections:
                    continue
                if as_uuid(row.get("id")) in foreign_recordings:
                    continue

                recording, _ = Recording.objects.update_or_create(
                    id=as_uuid(row.get("id")),
                    defaults={
                        "user": user,
                        "section_id": section,
                        "kind": kind,
                        "duration": as_float(row.get("duration")),
                        "file_size": as_int(row.get("file_size")),
                        "mime_type": row.get("mime_type") or "",
                    },
                )

                path = row.get("storage_path")
                if path and not recording.file:
                    content = open_file(str(path))
                    if content is not None:
                        name = str(path).rsplit("/", 1)[-1]
                        recording.file.save(name, ContentFile(content), save=True)
                        written_paths.append(recording.file.name)
                recordings += 1
        written[tr("Aufnahmen")] = recordings

        # 6b - die Runden, die ein Skript durchlaufen hat, mit der Word-Datei je
        #      Runde. Sie wegzulassen hiesse jede frühere Formulierung wegzuwerfen,
        #      und genau dafür gibt es Versionen.
        versions = 0
        foreign_versions = fremd(ScriptVersion, "script_versions")
        foreign += len(foreign_versions)
        for row in rows("script_versions"):
            script = as_uuid(row.get("script_id"))
            if script not in known_scripts:
                continue
            if as_uuid(row.get("id")) in foreign_versions:
                continue

            version, _ = ScriptVersion.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "script_id": script,
                    "version": row.get("version") or "1.0",
                    "note": row.get("note") or "",
                    "file_path": row.get("file_path") or "",
                    "file_name": row.get("file_name") or "",
                    "snapshot": row.get("snapshot") or {},
                },
            )
            when = as_time(row.get("created_at"))
            if when:
                ScriptVersion.objects.filter(id=version.id, user=user).update(created_at=when)

            if version.file_path:
                content = open_file(str(version.file_path))
                stored = ScriptFile.objects.filter(user=user, path=version.file_path).first()
                if content is not None and stored is None:
                    stored = ScriptFile(
                        user=user,
                        path=version.file_path,
                        file_size=len(content),
                        # Aus dem Namen geraten statt aus der Datei gelesen: in
                        # Version 1 stand der Typ an der Data-URL, in einem ZIP steht
                        # er nirgends. Der Name trägt ihn in beiden Fällen - und für
                        # `.docx` ist die Antwort eindeutig.
                        mime_type=mimetypes.guess_type(version.file_path)[0] or "",
                    )
                    stored.file.save(
                        version.file_path.replace("/", "_"), ContentFile(content), save=True
                    )
                    written_paths.append(stored.file.name)
            versions += 1
        written[tr("Versionen")] = versions

        runs_written = 0
        foreign_runs = fremd(DeliveryRun, "delivery_runs")
        foreign += len(foreign_runs)
        for row in rows("delivery_runs"):
            script = as_uuid(row.get("script_id"))
            if script not in practice_scripts:
                continue
            if as_uuid(row.get("id")) in foreign_runs:
                continue
            runs_written += 1
            run, _ = DeliveryRun.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "script_id": script,
                    "metrics": row.get("metrics") or {},
                    "script_version": row.get("script_version"),
                },
            )
            when = as_time(row.get("created_at"))
            if when:
                DeliveryRun.objects.filter(id=run.id, user=user).update(created_at=when)
        written[tr("Vortragsläufe")] = runs_written

        # Die Durchgaenge - der Zaehler „x von 100". Fehlen in Sicherungen von
        # vor 0.7; dann steht der Zaehler nach dem Einlesen auf null.
        full_runs = 0
        foreign_full_runs = fremd(ScriptRun, "script_runs")
        foreign += len(foreign_full_runs)
        for row in rows("script_runs"):
            script = as_uuid(row.get("script_id"))
            if script not in practice_scripts or as_uuid(row.get("id")) in foreign_full_runs:
                continue
            channel = row.get("channel")
            if channel not in dict(ScriptRun.CHANNELS):
                continue
            full_run, _ = ScriptRun.objects.update_or_create(
                id=as_uuid(row.get("id")),
                defaults={
                    "user": user,
                    "script_id": script,
                    "channel": channel,
                    "script_version": row.get("script_version"),
                    "variant": row.get("variant") or "",
                },
            )
            when = as_time(row.get("completed_at"))
            if when:
                ScriptRun.objects.filter(id=full_run.id, user=user).update(completed_at=when)
            full_runs += 1
        written[tr("Durchgänge")] = full_runs

        # Der Stand am ganzen Skript, je Konto (1.0). Aeltere Sicherungen tragen ihn am Skript selbst -
        # dann wird er der des Besitzers, wie bei der Migration.
        learning = 0
        if "script_learning" in data:
            foreign_learning = fremd(ScriptLearning, "script_learning")
            foreign += len(foreign_learning)
            source = [r for r in rows("script_learning") if as_uuid(r.get("id")) not in foreign_learning]
        else:
            source = [{"script_id": r.get("id"), "chain_progress": r.get("chain_progress"),
                       "mastery_achieved": r.get("mastery_achieved"),
                       "master_practice_completed": r.get("master_practice_completed")}
                      for r in rows("scripts")
                      if r.get("chain_progress") or r.get("mastery_achieved") or r.get("master_practice_completed")]
        for row in source:
            script = as_uuid(row.get("script_id"))
            if script not in practice_scripts:
                continue
            defaults = {
                "chain_progress": as_int(row.get("chain_progress")),
                "mastery_achieved": bool(row.get("mastery_achieved")),
                "master_practice_completed": bool(row.get("master_practice_completed")),
            }
            if row.get("id") and not ScriptLearning.objects.filter(user=user, script_id=script).exists():
                defaults["id"] = as_uuid(row.get("id"))
            ScriptLearning.objects.update_or_create(user=user, script_id=script, defaults=defaults)
            learning += 1
        written[tr("Stand je Skript")] = learning
        if foreign:
            # Nur wenn es vorkommt: der Satz soll auffallen, nicht immer dastehen.
            written[tr("Fremde Zeilen übersprungen")] = foreign

        # 7 - Die eigenen Einstellungen, und die Hebung alter Dateien.
        #
        #     Die Plattform hat `user_settings` schon geschrieben (Design,
        #     Helligkeit, Akzent) - das ist nicht mehr unsere Sache. Unsere sechs
        #     Felder liegen heute in `module_settings` unter "scripts".
        #
        #     In einer Sicherung von **vor** dem Umbau standen sie dagegen auf
        #     oberster Ebene der `user_settings`-Zeile. Nur dieses Modul weiss,
        #     dass `wrong_word_penalty` ihm gehoert - also hebt es sie hier
        #     selbst herueber. Eine neue Datei bringt sie nicht mit, und dann
        #     darf hier auch nichts geschrieben werden: sonst setzte ein Import
        #     die Werte still auf die Vorgaben zurueck.
        from core.backend.platform.models import ModuleSettings

        ALTE_FELDER = (
            "wrong_word_penalty",
            "missing_word_penalty",
            "extra_word_penalty",
            "success_reward",
            "speech_engine",
            "whisper_model",
        )

        for row in rows("user_settings"):
            # `spelling_penalty` wird gelesen und fallen gelassen: das Feld hatte
            # nie einen Leser, und die Spalte ist weg.
            gehoben = {name: row[name] for name in ALTE_FELDER if name in row}
            if not gehoben:
                # Eine Datei nach dem Umbau - sie traegt die Werte in
                # `module_settings`, und die hat die Plattform schon geschrieben.
                continue

            zeile, _ = ModuleSettings.objects.get_or_create(
                user=user, module="scripts", defaults={"values": {}}
            )
            # Zusammenfuehren statt ersetzen: was die Plattform aus
            # `module_settings` schon geschrieben hat, ist der neuere Stand.
            werte = dict(gehoben)
            werte.update(zeile.values or {})
            zeile.values = werte
            zeile.save(update_fields=["values", "updated_at"])

        # `ai_provider_settings` aus alten Sicherungen wird uebergangen: das Modell
        # ist seit 0.7 geloescht (Sicherheit, Posten 8). Die Datei bleibt lesbar -
        # nur ein Schluessel, den sie vielleicht traegt, landet nirgends mehr.

        return written
