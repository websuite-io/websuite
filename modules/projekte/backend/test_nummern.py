"""
Nummern Stufe 2 (CRM 0.7): `PR{n}` ueber alle Projekte, stabil, vom Import setzbar - und einmal
umstellen (`projekte_nummern_umstellen`: `--probe`, echt, zweiter Lauf).
"""

import io

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.management import CommandError, call_command

from . import numbers
from .models import Project, ProjectCounter


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def orgs(anna):
    Organization = apps.get_model("crm", "Organization")
    return Organization.objects.create(user=anna, name="Acme"), Organization.objects.create(user=anna, name="Beta")


def alt(project, display, number):
    """Eine Kennung wie vor Stufe 2 (je Organisation gezaehlt) - so liegen die Daten vor dem Umstellen."""
    Project.objects.filter(pk=project.pk).update(display_id=display, number=number)


def test_pr_zaehlt_ueber_alle_und_nie_doppelt(anna, orgs):
    acme, beta = orgs
    a = Project.objects.create(user=anna, name="A", organization=acme)
    b = Project.objects.create(user=anna, name="B", organization=beta)
    c = Project.objects.create(user=anna, name="C")
    assert [p.display_id for p in (a, b, c)] == [f"{acme.display_id}PR1", f"{beta.display_id}PR2", "PR3"]
    # Das zuletzt geloeschte gibt seine Nummer nicht wieder her.
    c.delete()
    assert Project.objects.create(user=anna, name="D").display_id == "PR4"
    assert ProjectCounter.objects.get().value == 4


def test_der_import_setzt_eine_freie_nummer(anna, orgs):
    acme, _ = orgs
    p = Project.objects.create(user=anna, name="Aus NocoDB", organization=acme, number=40)
    assert p.display_id == f"{acme.display_id}PR40"
    # Hinter der hoechsten geht es weiter; eine vergebene Nummer bekommt niemand zweimal.
    assert Project.objects.create(user=anna, name="Neu").display_id == "PR41"
    assert Project.objects.create(user=anna, name="Doppelt", number=40).display_id == "PR42"


def test_die_nummer_bleibt(anna, orgs):
    acme, beta = orgs
    p = Project.objects.create(user=anna, name="A", organization=acme)
    p.organization, p.name, p.status = beta, "Anders", Project.ACTIVE
    p.save()
    p.refresh_from_db()
    assert (p.display_id, p.number) == (f"{acme.display_id}PR1", 1)


def test_ein_unbekanntes_produkt_geht_nicht(anna):
    from core.backend.database.errors import DataRuleError

    with pytest.raises(DataRuleError):
        Project.objects.create(user=anna, name="A", product_id="00000000-0000-0000-0000-000000000001")
    with pytest.raises(DataRuleError):
        Project.objects.create(user=anna, name="A", product_id="kein-produkt")
    assert not Project.objects.exists()


def test_umstellen_probe_echt_und_einmal(anna, orgs, settings):
    acme, beta = orgs
    a = Project.objects.create(user=anna, name="A", organization=acme)
    b = Project.objects.create(user=anna, name="B", organization=beta)
    c = Project.objects.create(user=anna, name="C", organization=acme)
    alt(a, f"{acme.display_id}PR1", 1), alt(b, f"{beta.display_id}PR1", 1), alt(c, f"{acme.display_id}PR2", 2)
    gesehen = []

    def merken(sender, project_id, old, new, **kwargs):
        gesehen.append((old, new))
        return {"gesehen": 1}

    numbers.project_renumbered.connect(merken, dispatch_uid="test_merken")
    try:
        probe = numbers.renumber(probe=True)
        assert [new for *_, new in probe["plan"].changes] == [f"{beta.display_id}PR2", f"{acme.display_id}PR3"]
        assert probe["others"]["gesehen"] == 2
        assert Project.objects.get(pk=b.pk).display_id == f"{beta.display_id}PR1"  # nichts gespeichert
        assert numbers.renumbered_at() is None

        gesehen.clear()
        result = numbers.renumber()
    finally:
        numbers.project_renumbered.disconnect(dispatch_uid="test_merken")
    assert result["plan"].unchanged == 1 and len(result["plan"].changes) == 2
    assert gesehen == [(f"{beta.display_id}PR1", f"{beta.display_id}PR2"), (f"{acme.display_id}PR2", f"{acme.display_id}PR3")]
    assert [(p.display_id, p.number) for p in Project.objects.order_by("created_at")] == [
        (f"{acme.display_id}PR1", 1), (f"{beta.display_id}PR2", 2), (f"{acme.display_id}PR3", 3)]
    assert Project.objects.create(user=anna, name="Neu").display_id == "PR4"
    assert (settings.DATA_DIR / numbers.MARKER).exists()
    with pytest.raises(numbers.RenumberError):
        numbers.renumber()
    assert numbers.renumber(again=True)["plan"].changes == []


def test_ein_ring_geht_ueber_eine_kennung_auf_zeit(anna, orgs):
    """Das aeltere hatte PR2, das juengere PR1 - getauscht, ohne dass zwei zugleich dieselbe tragen."""
    acme, _ = orgs
    a = Project.objects.create(user=anna, name="Aelter", organization=acme)
    b = Project.objects.create(user=anna, name="Juenger", organization=acme)
    alt(a, f"{acme.display_id}PR2", 2), alt(b, f"{acme.display_id}PR1", 1)
    result = numbers.renumber()
    assert result["moves"] == 3
    a.refresh_from_db(), b.refresh_from_db()
    assert (a.display_id, b.display_id) == (f"{acme.display_id}PR1", f"{acme.display_id}PR2")


def test_der_befehl(anna, orgs):
    acme, _ = orgs
    p = Project.objects.create(user=anna, name="Kasse", organization=acme)
    alt(p, f"{acme.display_id}PR7", 7)
    out = io.StringIO()
    call_command("projekte_nummern_umstellen", "--probe", stdout=out)
    assert "PR7 → " in out.getvalue() and "Probe" in out.getvalue()
    assert Project.objects.get(pk=p.pk).number == 7
    call_command("projekte_nummern_umstellen", stdout=io.StringIO())
    assert Project.objects.get(pk=p.pk).display_id == f"{acme.display_id}PR1"
    with pytest.raises(CommandError):
        call_command("projekte_nummern_umstellen", stdout=io.StringIO())


@pytest.mark.django_db
def test_eigener_kreis_neben_dem_gemeinsamen_zaehler():
    """
    Der gemeinsame Zaehler hat `pk=1` von Hand - unter PostgreSQL bekam der Kreis eines Unternehmens
    sonst auch die 1, das Anlegen scheiterte still und `lock_counter` fand keine Zeile.
    """
    from core.backend.platform.models import Company

    from .models import ProjectCounter, lock_counter

    from django.db import transaction

    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    with transaction.atomic():
        shared = lock_counter()
        own = lock_counter(zweite.pk)
    assert shared.pk == 1 and shared.company_id is None
    assert own.pk != 1 and own.company_id == zweite.pk
    assert ProjectCounter.objects.count() == 2


@pytest.mark.django_db
def test_zaehler_eines_unternehmens_zuerst_nimmt_nicht_pk_1():
    """Kam der Kreis eines Unternehmens vor dem gemeinsamen, bekam er `pk=1` - beide zaehlten auf einer Zeile."""
    from core.backend.platform.models import Company

    from .models import ProjectCounter, lock_counter

    from django.db import transaction

    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    ProjectCounter.objects.all().delete()
    with transaction.atomic():
        own = lock_counter(zweite.pk)
        shared = lock_counter()
    assert shared.pk == 1 and shared.company_id is None
    assert own.pk != 1 and own.company_id == zweite.pk
