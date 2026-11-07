"""
Zusammenfuehren im CRM (0.8) - das Kunden-Portal haelt die Organisation als Kennung in Text: Zugaenge,
Einladungen, Ansprechpartner und Dokumente ziehen zum Ziel mit; Zugaenge verlangen eine eigene
Bestaetigung, ein doppelter Ansprechpartner wird als Verlust genannt. Ist das Modul aus, laeuft nichts.
"""

import json
from datetime import timedelta

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.utils import timezone

from core.backend.database.companies import first_company
from core.backend.platform.models import PortalAccount
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import organization_merge_check

from .models import Invitation, OrganizationContact

PASSWORD = "ein-langes-Passwort-17"


@pytest.fixture
def welt(db, settings, tmp_path):
    settings.DATA_DIR = tmp_path
    User = get_user_model()
    chefin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True)
    kunde = User.objects.create_user("kunde", password=PASSWORD)
    Organization = apps.get_model("crm", "Organization")
    ziel = Organization.objects.create(user=chefin, name="Acme")
    quelle = Organization.objects.create(user=chefin, name="ACME AG")
    company = first_company()
    PortalAccount.objects.create(user=kunde, module="kundenportal", subject=str(quelle.pk), company=company)
    Invitation.objects.create(organization_id=str(quelle.pk), company=company, key_hash="x" * 64,
                              expires_at=timezone.now() + timedelta(days=3))
    OrganizationContact.objects.create(organization_id=str(ziel.pk), company=company, name="Ziel-Kontakt")
    OrganizationContact.objects.create(organization_id=str(quelle.pk), company=company, name="Quelle-Kontakt")
    return {"chefin": chefin, "kunde": kunde, "ziel": ziel, "quelle": quelle}


def send(client, path, body):
    return client.post(path, data=json.dumps(body), content_type="application/json")


@pytest.fixture
def ids(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    return {"target_id": str(welt["ziel"].pk), "source_ids": [str(welt["quelle"].pk)]}


def test_vorschau_nennt_zugaenge_und_verlust(client, welt, ids):
    preview = send(client, "/api/crm/merge/preview", ids).json()
    assert [(e["kind"], e["count"]) for e in preview["portal"]] == [("kundenportal.portalaccount", 1)]
    assert ("kundenportal.organizationcontact", 1) in [(e["kind"], e["count"]) for e in preview["dropped"]]
    assert ("kundenportal.invitation", 1) in [(e["kind"], e["count"]) for e in preview["others"]]


def test_zugaenge_und_einladungen_ziehen_mit_nur_mit_bestaetigung(client, welt, ids):
    assert send(client, "/api/crm/merge", {**ids, "confirm": True, "confirm_loss": True}).status_code == 400
    assert send(client, "/api/crm/merge", {**ids, "confirm": True, "confirm_portal": True}).status_code == 400
    assert PortalAccount.objects.get().subject == str(welt["quelle"].pk)
    response = send(client, "/api/crm/merge", {**ids, "confirm": True, "confirm_loss": True, "confirm_portal": True})
    assert response.status_code == 200, response.content
    ziel = str(welt["ziel"].pk)
    assert PortalAccount.objects.get().subject == ziel
    assert Invitation.objects.get().organization_id == ziel
    assert list(OrganizationContact.objects.values_list("organization_id", "name")) == [(ziel, "Ziel-Kontakt")]


def test_aus_heisst_aus(welt, settings):
    write_state(settings.DATA_DIR, ModuleState(modules=("crm", "kundenportal"), disabled=frozenset({"kundenportal"})))
    answers = [answer for _, answer in organization_merge_check.send(
        sender=None, source_ids=[str(welt["quelle"].pk)], target_id=str(welt["ziel"].pk), user=welt["chefin"])]
    assert all(not answer for answer in answers)
