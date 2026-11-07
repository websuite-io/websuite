"""
Dateien unter MEDIA_ROOT, die keine Zeile mehr kennt - aufgelistet, und auf Wunsch geloescht.

Fuer den Bestand von vor 0.7: bis dahin blieben die Mitschnitte eines geloeschten
Skripts oder Abschnitts auf der Platte. Seitdem raeumt `signals.py` mit, dieser
Befehl holt nach, was vorher liegenblieb.

    python core/backend/manage.py cleanup_media            # nur auflisten
    python core/backend/manage.py cleanup_media --delete   # loeschen

Vorgabe ist das Auflisten: Loeschen ist hier endgueltig, und wer den Befehl zum
ersten Mal laufen laesst, soll sehen, was weg wuerde.
"""

from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from modules.scripts.backend.models import Recording, ScriptFile

#: Die Ordner, in die dieses Modul schreibt (`upload_to` der beiden Modelle).
ORDNER = ("recordings", "script-files")


class Command(BaseCommand):
    help = "Listet Mediendateien ohne Zeile auf und löscht sie mit --delete."

    def add_arguments(self, parser):
        parser.add_argument("--delete", action="store_true", help="Waisen wirklich löschen.")

    def handle(self, *args, delete=False, **options):
        root = Path(settings.MEDIA_ROOT)
        bekannt = set(Recording.objects.exclude(file="").values_list("file", flat=True))
        bekannt |= set(ScriptFile.objects.exclude(file="").values_list("file", flat=True))

        waisen = []
        for ordner in ORDNER:
            basis = root / ordner
            if not basis.is_dir():
                continue
            for datei in basis.rglob("*"):
                if datei.is_file() and datei.relative_to(root).as_posix() not in bekannt:
                    waisen.append(datei)

        groesse = sum(d.stat().st_size for d in waisen)
        for datei in waisen:
            self.stdout.write(datei.relative_to(root).as_posix())
            if delete:
                datei.unlink()

        verb = "gelöscht" if delete else "ohne Zeile (mit --delete löschen)"
        self.stdout.write(f"{len(waisen)} Dateien, {groesse / 1024 / 1024:.1f} MB {verb}.")
