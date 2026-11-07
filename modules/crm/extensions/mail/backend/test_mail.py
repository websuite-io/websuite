"""Mails im CRM (`crm.mail`): Zuordnung nach Absender, Ziel fuer Mail, Karte - und aus heisst aus."""

import json
from datetime import datetime, timezone

import pytest
from django.contrib.auth import get_user_model

from core.backend.platform.models import Connection
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import Contact, Organization
from modules.mail.public import ingest_raw, linked_targets, raw_mail

AT = datetime(2026, 10, 28, 9, 0, tzinfo=timezone.utc)
PW = "Richtig-2026-x"


@pytest.fixture(autouse=True)
def daten(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"


@pytest.fixture
def chefin(client, db):
    user = get_user_model().objects.create_user("chefin", password=PW, is_staff=True, is_superuser=True)
    assert client.login(username="chefin", password=PW)
    return user


@pytest.fixture
def postfach(client, chefin):
    connection = Connection.objects.create(kind="mail", label="Support", secret="x", options={
        "imap_host": "imap.example.org", "imap_port": "993", "imap_security": "ssl", "user": "support@example.org",
        "address": "support@example.org"})
    response = client.post("/api/mail/mailboxes", data=json.dumps({"connection_id": str(connection.id), "groups": ["*"]}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    return response.json()["id"]


@pytest.fixture
def firma(chefin):
    org = Organization.objects.create(user=chefin, name="Bäckerei Kim", website="https://www.baeckerei-kim.example")
    Contact.objects.create(user=chefin, organization=org, first_name="Kim", last_name="Bäcker", email="kim@privat.example")
    return org


def mail(postfach, sender, django_capture_on_commit_callbacks, **kwargs):
    with django_capture_on_commit_callbacks(execute=True):
        return ingest_raw(postfach, raw_mail(sender, "Absender", "Hallo", "Text", AT, **kwargs))


def test_kontakt_zuerst(postfach, firma, django_capture_on_commit_callbacks):
    message = mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks)
    assert linked_targets(message["id"], "crm.organization") == [str(firma.id)]


def test_ohne_bestandene_pruefung_keine_zuordnung(postfach, firma, django_capture_on_commit_callbacks):
    falsch = "mx.example.org; spf=fail smtp.mailfrom=fremd.example; dkim=none; dmarc=fail header.from=privat.example"
    message = mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks,
                   headers={"Authentication-Results": falsch})
    assert linked_targets(message["id"], "crm.organization") == []
    gut = "mx.example.org; spf=pass smtp.mailfrom=privat.example; dkim=pass header.d=privat.example; dmarc=pass header.from=privat.example"
    message = mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks,
                   headers={"Authentication-Results": gut})
    assert linked_targets(message["id"], "crm.organization") == [str(firma.id)]


def test_domain_der_website(postfach, firma, django_capture_on_commit_callbacks):
    message = mail(postfach, "chef@baeckerei-kim.example", django_capture_on_commit_callbacks)
    assert linked_targets(message["id"], "crm.organization") == [str(firma.id)]


def test_freemailer_und_automatische_nicht(postfach, firma, django_capture_on_commit_callbacks, chefin):
    Organization.objects.create(user=chefin, name="Gmail-Kunde", email="info@gmail.com")
    assert linked_targets(mail(postfach, "fremd@gmail.com", django_capture_on_commit_callbacks)["id"],
                          "crm.organization") == []
    auto = mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks,
                headers={"Auto-Submitted": "auto-replied"})
    assert linked_targets(auto["id"], "crm.organization") == []


def test_karte_an_der_organisation(client, postfach, firma, django_capture_on_commit_callbacks):
    mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks)
    mails = client.get(f"/api/crm/mail/organizations/{firma.id}/mails").json()["mails"]
    assert [m["from_addr"] for m in mails] == ["kim@privat.example"]
    assert client.get("/api/crm/mail/organizations/00000000-0000-0000-0000-000000000000/mails").status_code == 404


def test_karte_ohne_recht(client, postfach, firma, db):
    get_user_model().objects.create_user("anna", password=PW)
    client.logout()
    assert client.login(username="anna", password=PW)
    assert client.get(f"/api/crm/mail/organizations/{firma.id}/mails").status_code == 403


def test_ziel_in_mail(client, postfach, firma, django_capture_on_commit_callbacks):
    message = mail(postfach, "jemand@anderswo.example", django_capture_on_commit_callbacks)
    groups = {g["target"]: g for g in client.get("/api/mail/targets?q=Bäckerei").json()["groups"]}
    assert groups["crm.organization"]["results"][0]["id"] == str(firma.id)
    link = client.post(f"/api/mail/messages/{message['id']}/links",
                       data=json.dumps({"target": "crm.organization", "target_id": str(firma.id)}),
                       content_type="application/json").json()
    assert link["href"] == f"/crm/organisation/{firma.id}" and link["label"] == "Bäckerei Kim"


@pytest.mark.parametrize("aus", ["crm.mail", "crm"])
def test_aus_heisst_aus(client, postfach, firma, settings, aus, django_capture_on_commit_callbacks):
    """Aus: keine Zuordnung, kein Ziel, die Karte antwortet mit 404."""
    write_state(settings.DATA_DIR, ModuleState(("crm", "mail"), frozenset({aus})))
    message = mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks)
    assert linked_targets(message["id"], "crm.organization") == []
    assert "crm.organization" not in [g["target"] for g in client.get("/api/mail/targets").json()["groups"]]
    assert client.get(f"/api/crm/mail/organizations/{firma.id}/mails").status_code == 404


def test_zuordnen_von_hand_braucht_schreibrecht(chefin, firma):
    from core.backend.registry import TABLES

    from . import assign

    assert assign.allowed(chefin, firma.pk)
    table = TABLES["crm_organizations"]
    original = table.access
    try:
        object.__setattr__(table, "access", lambda user: "read")
        assert not assign.allowed(chefin, firma.pk)
    finally:
        object.__setattr__(table, "access", original)


def test_zuordnung_nur_fuer_wer_die_organisation_sieht(client, postfach, firma, monkeypatch,
                                                         django_capture_on_commit_callbacks):
    """Runde Mail 30.10.2026: eine Mail zeigt die Zuordnung nur, wenn das Konto die Organisation sieht."""
    from . import assign

    message = mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks)
    links = client.get(f"/api/mail/threads/{message['id']}").json()["messages"][0]["links"]
    assert [link["label"] for link in links] == ["Bäckerei Kim"]
    # Wie ein Konto eines anderen Unternehmens (getrennte Kartei) - es sieht die Organisation nicht.
    monkeypatch.setattr(assign, "visible_organizations", lambda user: Organization.objects.none())
    assert client.get(f"/api/mail/threads/{message['id']}").json()["messages"][0]["links"] == []


def test_adresse_an_zwei_organisationen_ordnet_niemand_zu(postfach, firma, chefin, django_capture_on_commit_callbacks):
    """
    Runde Kunden-Portal 30.10.2026: steht eine Adresse an zwei Organisationen (etwa weil ein Portal-Zugang sie
    eintrug), entscheidet nicht die Sortierung - die Mail bleibt ohne Zuordnung, ein Mensch ordnet zu.
    """
    from modules.crm.public import contact_by_email

    assert contact_by_email("kim@privat.example")["organization_id"] == str(firma.id)
    andere = Organization.objects.create(user=chefin, name="Andere GmbH")
    Contact.objects.create(user=chefin, organization=andere, first_name="A", last_name="Aaaa", email="KIM@privat.example")
    assert contact_by_email("kim@privat.example") is None
    message = mail(postfach, "kim@privat.example", django_capture_on_commit_callbacks)
    assert linked_targets(message["id"], "crm.organization") == []
    # Zwei Kontakte derselben Organisation sind eindeutig.
    Contact.objects.filter(organization=andere).update(organization=firma)
    assert contact_by_email("kim@privat.example")["organization_id"] == str(firma.id)
