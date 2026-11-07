"""Konto-Import: kein fremder Urheber an Projekten (Rechte normaler Benutzer)."""

import uuid

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.platform.backup import restore_atomically

from .models import Milestone, Project


@pytest.fixture
def konten(db):
    User = get_user_model()
    return (User.objects.create_user("chefin", password="geheim123", is_staff=True),
            User.objects.create_user("anna", password="geheim123"))


def test_kein_fremder_urheber(konten):
    chefin, anna = konten
    org = apps.get_model("crm", "Organization").objects.create(user=chefin, name="Acme")
    project = {"id": str(uuid.uuid4()), "user_id": chefin.pk, "organization_id": str(org.pk), "name": "Umzug"}
    milestone = {"id": str(uuid.uuid4()), "project_id": project["id"], "user_id": chefin.pk, "title": "Start"}
    restore_atomically(anna, {"projekte_projects": [project], "projekte_milestones": [milestone]}, lambda path: None)
    assert Project.objects.get(pk=project["id"]).user_id == anna.pk
    assert Milestone.objects.get(pk=milestone["id"]).user_id == anna.pk


def test_external_id_nur_vom_admin(konten):
    """`external_id` ist in `/api/db` nur lesbar - ein Konto ohne Adminrecht setzt es auch nicht über eine Datei."""
    from django.db import IntegrityError, transaction

    chefin, anna = konten

    def datei():
        return {"projekte_projects": [{"id": str(uuid.uuid4()), "name": "Umzug", "external_id": "42"}]}

    restore_atomically(anna, datei(), lambda path: None)
    assert list(Project.objects.values_list("external_id", flat=True)) == [""]
    restore_atomically(chefin, datei(), lambda path: None)
    assert Project.objects.filter(external_id="42").count() == 1
    restore_atomically(chefin, datei(), lambda path: None)
    assert Project.objects.filter(external_id="42").count() == 1 and Project.objects.count() == 3
    with pytest.raises(IntegrityError), transaction.atomic():
        Project.objects.create(name="Doppelt", external_id="42")


def _projekt(konto, org, **row):
    from .backup_io import ProjekteBackup

    row = {"id": str(uuid.uuid4()), "name": "Umzug", "organization_id": str(org.pk) if org else None, **row}
    ProjekteBackup().restore(konto, {"projekte_projects": [row]}, lambda path: None, [])
    return Project.objects.get(pk=row["id"])


def test_keine_kennung_einer_anderen_organisation(konten):
    """Eine Kennung aus der Datei gilt nur, wenn sie mit der Kennung der eigenen Organisation beginnt."""
    chefin, _ = konten
    Organization = apps.get_model("crm", "Organization")
    org = Organization.objects.create(user=chefin, name="Acme")
    own = org.display_id
    for fremd in (f"{own}2PR90", f"O99999PR91", f"PR92", f"{own}<b>PR93", f"x{own}PR94", f"{own}P1PR9"):
        number = int(fremd.rsplit("PR", 1)[1])
        project = _projekt(chefin, org, number=number, display_id=fremd)
        assert project.display_id != fremd and project.display_id.startswith(own), fremd
    # Passt sie, bleibt sie.
    assert _projekt(chefin, org, number=95, display_id=f"{own}PR95").display_id == f"{own}PR95"
    # Ohne Organisation nur `PR{n}`.
    assert _projekt(chefin, None, number=96, display_id="PR96").display_id == "PR96"
    assert _projekt(chefin, None, number=97, display_id=f"{own}PR97").display_id != f"{own}PR97"


def test_produkt_nur_wenn_es_das_gibt(konten):
    chefin, _ = konten
    Product = apps.get_model("leistungen", "Product")
    Organization = apps.get_model("crm", "Organization")
    org = Organization.objects.create(user=chefin, name="Acme")
    webseite = Product.objects.create(name="Webseite")
    own, p = org.display_id, webseite.display_id

    gut = _projekt(chefin, org, number=50, display_id=f"{own}{p}PR50", product_id=str(webseite.pk))
    assert (gut.display_id, gut.product_id) == (f"{own}{p}PR50", webseite.pk)

    erfunden = uuid.uuid4()
    falsch = _projekt(chefin, org, number=51, display_id=f"{own}P777PR51", product_id=str(erfunden))
    assert falsch.product_id is None and falsch.display_id != f"{own}P777PR51"
    # Mit vorhandener Nummer bleibt die Kennung - aber ohne das erfundene Produkt.
    ohne = _projekt(chefin, org, number=52, display_id=f"{own}PR52", product_id=str(erfunden))
    assert ohne.product_id is None and ohne.display_id == f"{own}PR52"
    # Das Produkt-Kürzel in der Kennung muss das des Produkts sein.
    anders = _projekt(chefin, org, number=53, display_id=f"{own}P999PR53", product_id=str(webseite.pk))
    assert anders.display_id != f"{own}P999PR53" and anders.product_id == webseite.pk
