"""
Sicherheits-Review der Projekte (Projekt 1.0): Sicherung und Unternehmen.

Je Unternehmen wie `test_anhaenge_import.py`: anna und bert im ersten, cora nur im zweiten.
"""

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.platform.backup import export_files
from core.backend.platform.models import Company, CompanyMember

from .attachments import store
from .backup_io import ProjekteBackup
from .models import Project, Task

PASSWORD = "Richtig-2026-x"


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, bert, cora = (User.objects.create_user(n, password=PASSWORD, email=f"{n}@x.de") for n in ("anna", "bert", "cora"))
    for user, company in ((anna, erste), (bert, erste), (cora, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    with acting_as(anna):
        web = Project.objects.create(user=anna, name="Webseite", company=erste, owner=anna)
        entwurf = Task.objects.create(user=anna, project=web, title="Entwurf")
        fremd = Project.objects.create(user=cora, name="Geheim", company=zweite)
        geheim = Task.objects.create(user=cora, project=fremd, title="Geheim")
    return {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "web": web,
            "entwurf": entwurf, "fremd": fremd, "geheim": geheim}


def test_sicherung_nimmt_nur_anhaenge_der_eigenen_unternehmen(welt):
    """Die Dateien in der Sicherung folgen den Zeilen - nie Anhänge eines fremden Unternehmens."""
    eigen = store(welt["entwurf"], SimpleUploadedFile("plan.txt", b"fuer A"), welt["anna"])
    fremd = store(welt["geheim"], SimpleUploadedFile("geheim.txt", b"nur fuer B"), welt["cora"])
    pfade = {pfad for pfad, _datei in export_files(welt["anna"])}
    assert eigen.file.name in pfade and fremd.file.name not in pfade
    assert ProjekteBackup().file_stats(welt["anna"])[0] == 1


def test_sicherung_ohne_anhaenge_im_papierkorb(welt):
    """Liegt die Aufgabe im Papierkorb, fehlt ihre Zeile in der Sicherung - also auch ihre Datei."""
    anhang = store(welt["entwurf"], SimpleUploadedFile("plan.txt", b"weg"), welt["anna"])
    with acting_as(welt["anna"]):
        welt["entwurf"].delete()
    assert anhang.file.name not in {pfad for pfad, _datei in ProjekteBackup().files(welt["anna"])}


def test_sicherung_haengt_nichts_an_fremde_projekte(welt):
    """Eine Datei mit der Kennung eines Projekts, das das Konto nicht erreicht, legt dort nichts an."""
    from core.backend.platform.backup import restore_atomically

    from .models import Milestone

    fremd = str(welt["web"].pk)
    datei = {"projekte_milestones": [{"id": str(uuid.uuid4()), "project_id": fremd, "title": "Untergeschoben"}],
             "projekte_tasks": [{"id": str(uuid.uuid4()), "project_id": fremd, "title": "Untergeschoben"}]}
    restore_atomically(welt["cora"], datei, lambda path: None)
    assert not Milestone.all_objects.filter(title="Untergeschoben").exists()
    assert not Task.all_objects.filter(title="Untergeschoben").exists()


def test_sicherung_meilenstein_nur_aus_dem_eigenen_projekt(welt):
    """Eine Aufgabe aus der Datei bekommt keinen Meilenstein eines anderen Projekts (wie `Task.save`)."""
    from core.backend.platform.backup import restore_atomically

    from .models import Milestone

    with acting_as(welt["anna"]):
        anderes = Project.objects.create(user=welt["anna"], name="Anderes", company=welt["erste"])
        fremder = Milestone.objects.create(user=welt["anna"], project=anderes, title="Fremd")
    aufgabe = {"id": str(uuid.uuid4()), "project_id": str(welt["web"].pk), "title": "Neu",
               "milestone_id": str(fremder.pk)}
    restore_atomically(welt["anna"], {"projekte_tasks": [aufgabe]}, lambda path: None)
    assert Task.objects.get(pk=aufgabe["id"]).milestone_id is None
