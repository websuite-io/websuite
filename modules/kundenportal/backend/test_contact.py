"""
Der Ansprechpartner im Portal (Kunden-Portal 0.5): Vorgabe von Admins, je Organisation mit
Schreibrecht im CRM, im Portal nur der eigene oder die Vorgabe - und Nummern und Links, die nur
wählen, was gemeint ist.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model

from core.backend.accounts.avatar_api import avatar_dir
from core.backend.registry.access import write_access

from .backup_io import KundenportalBackup
from .contact import ContactError, clean, links, normalize_phone, whatsapp_link
from core.backend.database.companies import first_company

from .models import OrganizationContact, PortalContact

PASSWORD = "ein-langes-Passwort-17"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
DEFAULT = {"active": True, "name": "Dustin Ludwig", "role": "Geschäftsführer", "phone": "+49 30 1234567",
           "whatsapp_text": "Hallo & guten Tag?", "email": "kontakt@example.org"}


def send(client, method, url, body=None):
    return getattr(client, method)(url, data=json.dumps(body or {}), content_type="application/json")


@pytest.fixture
def welt(db):
    User = get_user_model()
    admin = User.objects.create_user("chefin", password=PASSWORD, is_staff=True, first_name="Clara", last_name="Chef")
    ben = User.objects.create_user("ben", password=PASSWORD, first_name="Ben")
    Organization = apps.get_model("crm", "Organization")
    acme = Organization.objects.create(user=admin, name="Acme")
    fremd = Organization.objects.create(user=admin, name="Fremd GmbH")
    return {"admin": admin, "ben": ben, "acme": acme, "fremd": fremd}


@pytest.fixture
def chefin(client, welt):
    assert client.login(username="chefin", password=PASSWORD)
    return client


def login_customer(client, welt, organization="acme"):
    """Ein Zugang der Organisation - angelegt von der Chefin, angemeldet über den Anmeldelink."""
    assert client.login(username="chefin", password=PASSWORD)
    response = send(client, "post", "/api/kundenportal/accounts",
                    {"organization_id": str(welt[organization].id), "username": f"kunde-{organization}"})
    assert response.status_code == 200, response.content
    secret = response.json()["link"].split("#", 1)[1]
    client.logout()
    assert send(client, "post", "/api/auth/link", {"secret": secret}).status_code == 200
    return client


# --- Telefon und Links -------------------------------------------------------------------


@pytest.mark.parametrize("raw, e164", [
    ("+49 30 1234567", "+49301234567"),
    ("030 1234567", "+49301234567"),
    ("0049 (0)30 1234567", "+49301234567"),
    ("+49 151-12345678", "+4915112345678"),
    ("+43 1 5123456", "+4315123456"),
    ("", ""),
])
def test_telefon_wird_e164(raw, e164):
    assert normalize_phone(raw) == e164


@pytest.mark.parametrize("raw", [
    "javascript:alert(1)", "tel:+4930123", "+49 30 123\n4567", "+49 30\x001234567", "1234567",
    "+49 30 12", "+49 30 1234567 ext", "+49 30 1234567890123456",
])
def test_telefon_falsch_ist_ein_fehler(raw):
    with pytest.raises(ContactError):
        normalize_phone(raw)


def test_whatsapp_link_nur_ziffern_und_text_kodiert():
    assert whatsapp_link("+49301234567") == "https://wa.me/49301234567"
    link = whatsapp_link("+49301234567", "Hallo & <script>?x=1\nZeile")
    assert link == "https://wa.me/49301234567?text=Hallo%20%26%20%3Cscript%3E%3Fx%3D1%0AZeile"
    assert whatsapp_link("javascript:1") == ""


def test_links_aus_gespeichertem():
    contact = PortalContact(name="A", phone="+49 30 1234567", whatsapp="", whatsapp_text="Hi", email="a@example.org")
    assert links(contact) == {"tel": "tel:+49301234567", "whatsapp": "https://wa.me/49301234567?text=Hi",
                              "mailto": "mailto:a@example.org"}
    # WhatsApp mit eigener Nummer; Kaputtes (am Formular vorbei gespeichert) ergibt keinen Link.
    contact = PortalContact(name="A", phone="javascript:alert(1)", whatsapp="+49 151 12345678", email="x\"@y")
    assert links(contact) == {"tel": "", "whatsapp": "https://wa.me/4915112345678", "mailto": ""}


def test_eingaben_werden_geprueft(welt):
    for bad in ({"name": "A\x00"}, {"name": "A", "email": "javascript:alert(1)"}, {"name": "A", "phone": "abc"},
                {"name": 3}, {"role": "Chef"}, {"name": "A", "whatsapp_text": "Hi"}, {"name": "x" * 151},
                {"name": "A", "photo_user_id": "1 OR 1=1"}):
        with pytest.raises(ContactError):
            clean(bad)
    # Ein Portal-Konto stellt nie das Foto.
    from core.backend.platform.portal import create_portal_user

    kunde = create_portal_user(username="k", email="k@example.org", password=PASSWORD, module="kundenportal",
                               subject=str(welt["acme"].id))
    with pytest.raises(ContactError):
        clean({"name": "A", "photo_user_id": kunde.pk})
    assert clean({"name": "A", "photo_user_id": welt["ben"].pk})["photo_user"] == welt["ben"]


@pytest.mark.parametrize("email", ["a?cc=b@example.org", "a&body=x@example.org", "a%0Ab@example.org",
                                   '"a?cc=x"@example.org', "a#b@example.org"])
def test_mail_ohne_zeichen_mit_bedeutung_im_link(welt, email):
    """`?`, `&`, `%`, `#` im lokalen Teil wuerden aus dem mailto:-Link Kopfzeilen oder Text machen."""
    with pytest.raises(ContactError):
        clean({"name": "A", "email": email})
    # Am Formular vorbei gespeichert: kein Link.
    assert links(PortalContact(name="A", email=email))["mailto"] == ""


# --- Vorgabe: nur Admins ---------------------------------------------------------------------


def test_vorgabe_nur_admins(client, welt):
    assert client.login(username="ben", password=PASSWORD)
    assert client.get("/api/kundenportal/contact").status_code == 403
    assert send(client, "put", "/api/kundenportal/contact", DEFAULT).status_code == 403
    assert not PortalContact.objects.filter(name="Dustin Ludwig").exists()


def test_vorgabe_speichern(chefin, welt):
    response = send(chefin, "put", "/api/kundenportal/contact", {**DEFAULT, "photo_user_id": welt["ben"].pk})
    assert response.status_code == 200, response.content
    data = response.json()
    assert data["contact"]["name"] == "Dustin Ludwig" and data["contact"]["active"] is True
    assert data["contact"]["photo_user_id"] == welt["ben"].pk
    assert {"id": welt["ben"].pk, "name": "Ben", "photo": None} in data["team"]
    assert send(chefin, "put", "/api/kundenportal/contact", {**DEFAULT, "phone": "javascript:alert(1)"}).status_code == 400
    assert send(chefin, "put", "/api/kundenportal/contact", {"active": True}).status_code == 400  # ohne Namen
    assert PortalContact.load(first_company()).phone == "+49 30 1234567"


# --- Portal: nur der eigene oder die Vorgabe -------------------------------------------------


def test_portal_eigene_organisation_sonst_vorgabe(client, welt):
    PortalContact.objects.create(company=first_company(), **DEFAULT)
    OrganizationContact.objects.create(company=first_company(), organization_id=str(welt["fremd"].id), name="Geheim Fremd", phone="+49 40 7654321")
    login_customer(client, welt)
    contact = client.get("/api/portal/contact").json()["contact"]
    assert contact["name"] == "Dustin Ludwig" and contact["role"] == "Geschäftsführer"
    assert contact["links"]["tel"] == "tel:+49301234567"
    assert contact["links"]["whatsapp"] == "https://wa.me/49301234567?text=Hallo%20%26%20guten%20Tag%3F"
    assert contact["links"]["mailto"] == "mailto:kontakt@example.org"
    assert "Geheim" not in json.dumps(client.get("/api/portal/contact").json())

    OrganizationContact.objects.create(company=first_company(), organization_id=str(welt["acme"].id), name="Eigene Betreuerin",
                                       phone="+49 89 1234567")
    contact = client.get("/api/portal/contact").json()["contact"]
    assert contact["name"] == "Eigene Betreuerin" and contact["links"]["tel"] == "tel:+49891234567"


def test_aus_heisst_leer(client, welt):
    PortalContact.objects.create(company=first_company(), **{**DEFAULT, "active": False})
    OrganizationContact.objects.create(company=first_company(), organization_id=str(welt["acme"].id), name="Eigene", phone="+49 89 1234567")
    login_customer(client, welt)
    assert client.get("/api/portal/contact").json() == {"contact": None}
    assert client.get("/api/portal/contact/photo").status_code == 404


def test_team_ohne_vorschau_bekommt_nichts(client, welt):
    PortalContact.objects.create(company=first_company(), **DEFAULT)
    assert client.login(username="ben", password=PASSWORD)
    assert client.get("/api/portal/contact").status_code == 403


def test_vorschau_zeigt_den_ansprechpartner(client, welt):
    PortalContact.objects.create(company=first_company(), **DEFAULT)
    OrganizationContact.objects.create(company=first_company(), organization_id=str(welt["acme"].id), name="Eigene", phone="+49 89 1234567")
    assert client.login(username="ben", password=PASSWORD)
    assert send(client, "post", "/api/kundenportal/preview", {"organization_id": str(welt["fremd"].id)}).status_code == 200
    assert client.get("/api/portal/contact").json()["contact"]["name"] == "Dustin Ludwig"
    assert send(client, "post", "/api/kundenportal/preview", {"organization_id": str(welt["acme"].id)}).status_code == 200
    assert client.get("/api/portal/contact").json()["contact"]["name"] == "Eigene"


def test_foto_nur_des_eigenen_ansprechpartners(client, welt):
    folder = avatar_dir()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{welt['ben'].pk}.png").write_bytes(PNG)
    (folder / f"{welt['admin'].pk}.png").write_bytes(PNG)
    PortalContact.objects.create(company=first_company(), **DEFAULT)
    login_customer(client, welt)
    contact = client.get("/api/portal/contact").json()["contact"]
    assert contact["photo"] is None and client.get("/api/portal/contact/photo").status_code == 404

    PortalContact.objects.filter(company=first_company()).update(photo_user=welt["ben"])
    contact = client.get("/api/portal/contact").json()["contact"]
    assert contact["photo"].startswith("/api/portal/contact/photo?v=")
    assert str(welt["ben"].pk) not in contact["photo"].split("?")[0]
    response = client.get("/api/portal/contact/photo")
    assert response.status_code == 200
    assert response["Content-Security-Policy"] == "sandbox" and response["X-Content-Type-Options"] == "nosniff"
    assert response["Content-Type"] == "image/png"
    # Fremde Bilder des Teams erreicht ein Portal-Konto nicht.
    assert client.get(f"/api/kundenportal/contact/photo/{welt['admin'].pk}").status_code == 403


# --- An der Organisation: Schreibrecht im CRM -------------------------------------------------


def test_organisation_mit_crm_schreibrecht(client, welt):
    PortalContact.objects.create(company=first_company(), **DEFAULT)
    url = f"/api/kundenportal/contact/organizations/{welt['acme'].id}"
    assert client.login(username="ben", password=PASSWORD)
    data = client.get(url).json()
    assert data["can_edit"] is True and data["own"] is None and data["shown"]["name"] == "Dustin Ludwig"
    response = send(client, "put", url, {"name": "Ben Betreuer", "role": "Support", "phone": "030 7654321"})
    assert response.status_code == 200, response.content
    assert response.json()["shown"] == {**response.json()["shown"], "name": "Ben Betreuer", "own": True}
    assert OrganizationContact.objects.get(organization_id=str(welt["acme"].id)).user == welt["ben"]
    assert send(client, "put", url, {"name": "X", "whatsapp": "javascript:alert(1)"}).status_code == 400
    assert send(client, "put", url, {"role": "ohne Namen"}).status_code == 400
    assert send(client, "put", "/api/kundenportal/contact/organizations/gibt-es-nicht", {"name": "X"}).status_code == 404
    response = client.delete(url)
    assert response.status_code == 200 and response.json()["own"] is None
    assert not OrganizationContact.objects.exists()


def test_organisation_ohne_crm_nichts(client, welt, settings):
    write_access(settings.DATA_DIR, {"crm": ("vertrieb",)})  # ben ist nicht in „vertrieb“
    url = f"/api/kundenportal/contact/organizations/{welt['acme'].id}"
    assert client.login(username="ben", password=PASSWORD)
    assert client.get(url).status_code == 403
    assert send(client, "put", url, {"name": "X"}).status_code == 403
    assert client.delete(url).status_code == 403
    assert client.get(f"/api/kundenportal/contact/photo/{welt['admin'].pk}").status_code == 403
    assert not OrganizationContact.objects.exists()


def test_portal_konto_aendert_nichts(client, welt):
    login_customer(client, welt)
    url = f"/api/kundenportal/contact/organizations/{welt['acme'].id}"
    assert send(client, "put", url, {"name": "Ich selbst"}).status_code == 403
    assert send(client, "put", "/api/kundenportal/contact", {**DEFAULT}).status_code == 403
    assert not OrganizationContact.objects.exists()


# --- Sicherung ------------------------------------------------------------------------------


def test_sicherung_nimmt_nur_was_fehlt_und_stimmt(welt):
    OrganizationContact.objects.create(company=first_company(), organization_id=str(welt["fremd"].id), name="Bleibt")
    daten = {
        "kundenportal_contact": [{**DEFAULT, "photo_user_id": 999999}],
        "kundenportal_organization_contacts": [
            {"organization_id": str(welt["acme"].id), "name": "Neu", "phone": "+49 30 1234567"},
            {"organization_id": str(welt["fremd"].id), "name": "Ueberschrieben"},
            {"organization_id": "00000000-0000-0000-0000-000000000000", "name": "Weg"},
        ],
    }
    assert KundenportalBackup().restore(welt["admin"], daten, None, set()) == {
        "kundenportal_contact": 1, "kundenportal_organization_contacts": 1}
    default = PortalContact.load(first_company())
    assert default.name == "Dustin Ludwig" and default.active is True and default.photo_user is None
    assert dict(OrganizationContact.objects.values_list("organization_id", "name")) == {
        str(welt["acme"].id): "Neu", str(welt["fremd"].id): "Bleibt"}
    # Eine Zeile mit gefährlichem Link fällt weg; eine vorhandene Vorgabe bleibt.
    OrganizationContact.objects.all().delete()
    daten = {"kundenportal_contact": [{"name": "Andere"}],
             "kundenportal_organization_contacts": [{"organization_id": str(welt["acme"].id), "name": "X",
                                                     "phone": "javascript:alert(1)"}]}
    assert KundenportalBackup().restore(welt["admin"], daten, None, set()) == {
        "kundenportal_contact": 0, "kundenportal_organization_contacts": 0}
    assert PortalContact.load(first_company()).name == "Dustin Ludwig"


def test_sicherung_exportiert_beide_tabellen(welt):
    from core.backend.platform.backup import export_tables

    PortalContact.objects.create(company=first_company(), **DEFAULT)
    OrganizationContact.objects.create(company=first_company(), organization_id=str(welt["acme"].id), name="Eigene")
    names = {name: queryset.count() for name, _table, queryset in export_tables(welt["admin"])}
    assert names["kundenportal_contact"] == 1 and names["kundenportal_organization_contacts"] == 1
