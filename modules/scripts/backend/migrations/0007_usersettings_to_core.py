"""
`UserSettings` zieht in die Plattform - mit den Daten, nicht ohne sie.

Die vier Plattformspalten (Design, Zeitstempel, Helligkeit, Akzent) gehen nach
`core.UserSettings`, die sechs fachlichen nach `core.ModuleSettings` unter dem
Schluessel "scripts".

**Warum kein `SeparateDatabaseAndState`:** das waere noetig, wenn dieselbe
Tabelle unter einem neuen Label weiterleben soll. Hier entsteht aber eine *neue*
Tabelle mit *anderem* Zuschnitt - die alte wird wirklich geloescht. Ein echtes
Kopieren ist hier nicht nur einfacher, es haelt auch `core/0001_initial` auf
einer frischen Datenbank anwendbar, auf der dieses Modul gar nicht installiert
ist. Das ist der ganze Punkt einer Plattform.

Rueckwaerts geht beides: `DeleteModel` legt die alte Tabelle leer wieder an, und
`RunPython` fuellt sie aus der Plattform zurueck. Django fuehrt die Operationen
rueckwaerts in umgekehrter Reihenfolge aus, die Folge stimmt also.
"""

from django.db import migrations

#: Was diesem Modul gehoert, mit den Vorgaben von vorher. Die Vorgaben stehen
#: hier und nicht im Modell, weil in einem freien JSON niemand sie erzwingt.
FELDER = (
    ("wrong_word_penalty", 0.5),
    ("missing_word_penalty", 0.5),
    ("extra_word_penalty", 0.5),
    ("success_reward", 1.0),
    ("speech_engine", "auto"),
    ("whisper_model", "onnx-community/whisper-base"),
)


def nach_core(apps, schema_editor):
    Alt = apps.get_model("scripts", "UserSettings")
    Konto = apps.get_model("core", "UserSettings")
    Modul = apps.get_model("core", "ModuleSettings")

    for alt in Alt.objects.all().iterator():
        neu, _ = Konto.objects.update_or_create(
            user_id=alt.user_id,
            defaults={
                "theme": alt.theme or {},
                "theme_saved_at": alt.theme_saved_at,
                "brightness": alt.brightness,
                "accent": alt.accent,
            },
        )
        # `created_at`/`updated_at` sind auto_now_add/auto_now und spraengen beim
        # Speichern auf jetzt. Nachtraeglich per update() setzen - dasselbe
        # Mittel, das `backup_io` fuer die Zeitstempel importierter Zeilen
        # benutzt.
        Konto.objects.filter(pk=neu.pk).update(
            created_at=alt.created_at, updated_at=alt.updated_at
        )

        Modul.objects.update_or_create(
            user_id=alt.user_id,
            module="scripts",
            defaults={"values": {name: getattr(alt, name) for name, _ in FELDER}},
        )


def zurueck_nach_scripts(apps, schema_editor):
    Alt = apps.get_model("scripts", "UserSettings")
    Konto = apps.get_model("core", "UserSettings")
    Modul = apps.get_model("core", "ModuleSettings")

    for konto in Konto.objects.all().iterator():
        eigen = (
            Modul.objects.filter(user_id=konto.user_id, module="scripts")
            .values_list("values", flat=True)
            .first()
            or {}
        )
        werte = {name: eigen.get(name, vorgabe) for name, vorgabe in FELDER}

        alt, _ = Alt.objects.update_or_create(
            user_id=konto.user_id,
            defaults={
                **werte,
                "theme": konto.theme or {},
                "theme_saved_at": konto.theme_saved_at,
                "brightness": konto.brightness,
                "accent": konto.accent,
            },
        )
        Alt.objects.filter(pk=alt.pk).update(
            created_at=konto.created_at, updated_at=konto.updated_at
        )


class Migration(migrations.Migration):

    dependencies = [
        ("scripts", "0006_drop_spelling_penalty"),
        # Die Zieltabellen muessen stehen, bevor kopiert wird.
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(nach_core, zurueck_nach_scripts),
        migrations.DeleteModel(name="UserSettings"),
    ]
