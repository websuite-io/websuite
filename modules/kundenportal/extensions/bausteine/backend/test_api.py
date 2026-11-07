"""
Bausteine im Portal (`kundenportal.bausteine` 0.1): das Team gibt Fragen frei, der Kunde beantwortet nur
diese - eigene Organisation, eigenes Unternehmen, Rechte je Zugang; Antworten des Teams in anderen Feldern
bleiben verborgen und unveraendert; fertig setzt nur das Team; Dateien mit den Grenzen des Portals; und aus
heisst aus (die Erweiterung und `projekte.bausteine`).
"""

import io
import json
import zipfile

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from core.backend.database.actor import acting_as
from core.backend.database.companies import first_company
from core.backend.platform.models import Company, CompanyMember
from core.backend.platform.portal import create_portal_user
from core.backend.registry.state import ModuleState, write_state

from .models import AssetRelease

PASSWORD = "ein-langes-Passwort-17"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
HTML = b"<html><script>alert(1)</script></html>"
PORTAL = "/api/portal/bausteine"
TEAM = "/api/kundenportal-bausteine/assets"

QUESTIONS = [
    {"id": "kern", "label": "Kernbotschaft", "kind": "long", "required": True, "section": "kunde"},
    {"id": "ton", "label": "Tonalität", "kind": "choice", "choices": ["locker", "seriös"], "section": "kunde"},
    {"id": "logo", "label": "Logo", "kind": "file", "section": "kunde"},
    {"id": "budget", "label": "Budget intern", "kind": "text", "required": True, "section": "intern"},
    {"id": "skizzen", "label": "Skizzen intern", "kind": "file", "section": "intern"},
]
SECTIONS = [{"id": "kunde", "label": "Für den Kunden"}, {"id": "intern", "label": "Intern"}]
RELEASED = ["kern", "ton", "logo"]


def send(client, method, path, body=None):
    if method == "get":
        return client.get(path)
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


def login(username) -> Client:
    client = Client()
    response = client.post("/api/auth/login", data=json.dumps({"username": username, "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    return client


@pytest.fixture(autouse=True)
def ablage(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.USE_X_ACCEL_REDIRECT = False


@pytest.fixture
def welt(db):
    User = get_user_model()
    erste = first_company()
    erste.groups = []  # nicht „alle“ - sonst saehe das fremde Team das erste Unternehmen
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    team = User.objects.create_user("team", password=PASSWORD, is_staff=True, first_name="Tea")
    fremdteam = User.objects.create_user("fremdteam", password=PASSWORD)
    CompanyMember.objects.create(user=fremdteam, company=zweite)
    Organization = apps.get_model("crm", "Organization")
    Project = apps.get_model("projekte", "Project")
    AssetType = apps.get_model("projekte_bausteine", "AssetType")
    Asset = apps.get_model("projekte_bausteine", "Asset")
    AssetFile = apps.get_model("projekte_bausteine", "AssetFile")
    with acting_as(team):
        acme = Organization.objects.create(user=team, name="Acme", company=erste)
        fremd = Organization.objects.create(user=team, name="Fremd", company=erste)
        it = Project.objects.create(user=team, name="IT", organization=acme, company=erste, portal_visible=True)
        anderes = Project.objects.create(user=team, name="Anderes", organization=acme, company=erste, portal_visible=True)
        art = AssetType.objects.create(user=team, company=erste, name="Marketing-Thesis", description="Intern: so geht's",
                                       questions=QUESTIONS, sections=SECTIONS)
        thesis = Asset.objects.create(user=team, asset_type=art, organization=acme, source_project=it,
                                      answers={"kern": "Alt", "budget": "Geheim 5000"})
        fremde = Asset.objects.create(user=team, asset_type=art, organization=fremd, answers={"kern": "Fremd"})
    skizze = AssetFile(user=team, asset=thesis, question_id="skizzen", name="intern.png", size=len(PNG),
                       content_type="image/png")
    skizze.file.save("intern.png", io.BytesIO(PNG), save=True)

    def konto(name, organization, company=None, **fields):
        user = create_portal_user(username=name, email=f"{name}@example.org", password=PASSWORD, module="kundenportal",
                                  subject=str(organization.id), company=company)
        # Die Rechte über das Modell des Moduls - die Schichtregel gilt auch für Tests.
        apps.get_model("kundenportal", "PortalAccess").objects.update_or_create(account=user.portal_account, defaults=fields)
        return user

    konto("chefin", acme, admin=True, all_projects=True, invoices="all", read_only=False, manage_accounts=True)
    konto("ida", acme, admin=False, all_projects=False, project_ids=[str(it.id)], read_only=False)
    konto("udo", acme, admin=False, all_projects=False, project_ids=[str(anderes.id)], read_only=False)
    konto("leser", acme, admin=False, all_projects=True, read_only=True)
    konto("otto", fremd, admin=True, all_projects=True, read_only=False)
    konto("zweit", acme, company=zweite, admin=True, all_projects=True, read_only=False)
    return {"team": team, "fremdteam": fremdteam, "acme": acme, "fremd": fremd, "it": it, "art": art,
            "thesis": thesis, "fremde": fremde, "skizze": skizze}


def freigeben(welt, asset=None, question_ids=RELEASED):
    asset = asset or welt["thesis"]
    response = send(login("team"), "put", f"{TEAM}/{asset.id}", {"question_ids": question_ids})
    assert response.status_code == 200, response.content
    return response.json()["release"]


def test_team_gibt_frei_kunde_sieht_nur_freigegebene_fragen(welt):
    release = freigeben(welt)
    assert release["state"] == "waiting" and release["question_ids"] == RELEASED and release["released_by"] == "Tea"
    chefin = login("chefin")
    liste = chefin.get(PORTAL).json()["items"]
    assert [(i["name"], i["state"], i["progress"]) for i in liste] == [("Marketing-Thesis", "waiting", {"done": 1, "total": 1})]
    view = chefin.get(f"{PORTAL}/{welt['thesis'].id}").json()
    assert [q["id"] for q in view["questions"]] == RELEASED
    assert [s["id"] for s in view["sections"]] == ["kunde"]
    assert view["answers"] == {"kern": "Alt"} and view["files"] == []
    text = json.dumps(view)
    # Was nicht freigegeben ist, sieht der Kunde nie: Antworten, Fragen, Dateien des Teams, die Anleitung.
    assert "Geheim" not in text and "budget" not in text and "intern.png" not in text and "so geht" not in text
    skizze = chefin.get(f"{PORTAL}/{welt['thesis'].id}/files/{welt['skizze'].id}")
    assert skizze.status_code == 404


def test_ohne_freigabe_nichts(welt):
    chefin = login("chefin")
    assert chefin.get(PORTAL).json()["items"] == []
    assert chefin.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 404
    assert send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "x"}}).status_code == 404


def test_kunde_schreibt_nur_freigegebene_felder(welt):
    freigeben(welt)
    chefin = login("chefin")
    response = send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}",
                    {"answers": {"kern": "Neu", "ton": "locker", "budget": "0", "erfunden": "x"}, "status": "done"})
    assert response.status_code == 200, response.content
    welt["thesis"].refresh_from_db()
    assert welt["thesis"].answers == {"kern": "Neu", "ton": "locker", "budget": "Geheim 5000"}
    assert welt["thesis"].status == "draft" and welt["thesis"].version == 0
    # Leer heisst: die Antwort des Kunden geht weg - die verborgene des Teams bleibt.
    send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "Neu"}})
    welt["thesis"].refresh_from_db()
    assert welt["thesis"].answers == {"kern": "Neu", "budget": "Geheim 5000"}
    # Und der Verlauf nennt den Kunden.
    History = apps.get_model("core", "FieldChange")
    assert History.objects.filter(row_id=str(welt["thesis"].id), actor__username="chefin").exists()


def test_alle_fragen_freigegeben(welt):
    freigeben(welt, question_ids=None)
    view = login("chefin").get(f"{PORTAL}/{welt['thesis'].id}").json()
    assert [q["id"] for q in view["questions"]] == [q["id"] for q in QUESTIONS]
    assert view["answers"] == {"kern": "Alt", "budget": "Geheim 5000"}
    assert [f["name"] for f in view["files"]] == ["intern.png"] and view["files"][0]["own"] is False


def test_kunde_kann_nicht_fertig_setzen(welt):
    """Senden setzt nur die Freigabe auf „gesendet“ - fertig setzt das Team; ein fertiger wird beim Ändern ein Entwurf."""
    freigeben(welt)
    chefin = login("chefin")
    assert send(chefin, "post", f"{PORTAL}/{welt['thesis'].id}/send").status_code == 200
    welt["thesis"].refresh_from_db()
    assert welt["thesis"].status == "draft" and welt["thesis"].version == 0
    # Die Tabellen der Bausteine erreicht ein Portal-Konto nicht.
    patch = send(chefin, "patch", f"/api/db/projekte_assets?id=eq.{welt['thesis'].id}", {"status": "done"})
    assert patch.status_code in (403, 404)
    # Das Team setzt ihn fertig (mit eigener Pflichtfrage), gibt erneut frei - der Kunde ändert: wieder Entwurf.
    with acting_as(welt["team"]):
        welt["thesis"].status = "done"
        welt["thesis"].save()
    assert welt["thesis"].version == 1
    freigeben(welt)
    send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "Ganz neu"}})
    welt["thesis"].refresh_from_db()
    assert (welt["thesis"].status, welt["thesis"].version) == ("draft", 1)


def test_senden_verlangt_pflicht_glocke_fuers_team_und_danach_nur_lesen(welt):
    freigeben(welt)
    chefin = login("chefin")
    send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": ""}})
    fehlt = send(chefin, "post", f"{PORTAL}/{welt['thesis'].id}/send")
    assert fehlt.status_code == 400 and "Kernbotschaft" in fehlt.json()["detail"]
    send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "Fertig gedacht"}})
    gesendet = send(chefin, "post", f"{PORTAL}/{welt['thesis'].id}/send")
    assert gesendet.status_code == 200 and gesendet.json()["state"] == "sent"
    Notification = apps.get_model("core", "Notification")
    meldung = Notification.objects.get(user=welt["team"], module="kundenportal.bausteine")
    assert meldung.params == {"name": "Marketing-Thesis", "organization": "Acme"}
    assert meldung.href == f"/projekte/bausteine/{welt['thesis'].id}"
    # Danach liest der Kunde nur - bis das Team erneut freigibt.
    assert send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "x"}}).status_code == 409
    assert send(chefin, "post", f"{PORTAL}/{welt['thesis'].id}/send").status_code == 409
    assert send(login("team"), "get", f"{TEAM}/{welt['thesis'].id}").json()["release"]["state"] == "sent"
    freigeben(welt)
    assert send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "x"}}).status_code == 200


def test_fremde_organisation_und_fremdes_unternehmen_sehen_nichts(welt):
    freigeben(welt)
    freigeben(welt, welt["fremde"])
    for name in ("otto", "zweit"):
        client = login(name)
        sichtbar = [i["id"] for i in client.get(PORTAL).json()["items"]]
        assert str(welt["thesis"].id) not in sichtbar
        assert client.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 404
        assert send(client, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "Hack"}}).status_code == 404
        assert send(client, "post", f"{PORTAL}/{welt['thesis'].id}/send").status_code == 404
    assert [i["id"] for i in login("otto").get(PORTAL).json()["items"]] == [str(welt["fremde"].id)]
    welt["thesis"].refresh_from_db()
    assert welt["thesis"].answers["kern"] == "Alt"


def test_rechte_je_zugang(welt):
    freigeben(welt)
    # Nur das Projekt, in dem der Baustein entstand.
    assert [i["name"] for i in login("ida").get(PORTAL).json()["items"]] == ["Marketing-Thesis"]
    udo = login("udo")
    assert udo.get(PORTAL).json()["items"] == []
    assert udo.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 404
    # Ohne Projekt sieht ihn nur, wer alle Projekte sieht.
    freigeben(welt, welt["fremde"])
    # „Nur lesen“: sehen ja, schreiben, senden, hochladen nein.
    leser = login("leser")
    assert leser.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 200
    assert send(leser, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "x"}}).status_code == 403
    assert send(leser, "post", f"{PORTAL}/{welt['thesis'].id}/send").status_code == 403
    hoch = leser.post(f"{PORTAL}/{welt['thesis'].id}/files", {"question_id": "logo", "uploads": SimpleUploadedFile("l.png", PNG)})
    assert hoch.status_code == 403


def test_ohne_projekt_nur_wer_alle_projekte_sieht(welt):
    with acting_as(welt["team"]):
        welt["thesis"].source_project = None
        welt["thesis"].save()
    freigeben(welt)
    assert login("ida").get(PORTAL).json()["items"] == []
    assert len(login("chefin").get(PORTAL).json()["items"]) == 1


def test_dateien_nur_an_freigegebenen_fragen_und_nur_eigene_entfernen(welt):
    freigeben(welt)
    chefin = login("chefin")
    base = f"{PORTAL}/{welt['thesis'].id}/files"
    oben = chefin.post(base, {"question_id": "logo", "uploads": SimpleUploadedFile("logo.png", PNG)})
    assert oben.status_code == 200, oben.content
    datei = oben.json()[0]
    assert datei["own"] is True and datei["url"] == f"{base}/{datei['id']}"
    # Nicht freigegebene Dateifrage, keine Dateifrage: abgelehnt.
    assert chefin.post(base, {"question_id": "skizzen", "uploads": SimpleUploadedFile("s.png", PNG)}).status_code == 400
    assert chefin.post(base, {"question_id": "kern", "uploads": SimpleUploadedFile("s.png", PNG)}).status_code == 400
    # Nie als Seite: HTML kommt als Download ohne Typ, mit sandbox.
    html = chefin.post(base, {"question_id": "logo", "uploads": SimpleUploadedFile("x.html", HTML)}).json()[0]
    antwort = chefin.get(html["url"])
    assert antwort["Content-Type"] == "application/octet-stream" and "sandbox" in antwort["Content-Security-Policy"]
    # Die Grenze je Tag zaehlt mit.
    from .api import customer_upload_bytes

    from django.utils import timezone
    from datetime import timedelta

    assert customer_upload_bytes(get_user_model().objects.get(username="chefin"),
                                 timezone.now() - timedelta(days=1)) == len(PNG) + len(HTML)
    # Fremde Dateien (auch die der Kollegin) nicht entfernen.
    ida = login("ida")
    assert send(ida, "delete", f"{base}/{datei['id']}").status_code == 404
    assert send(chefin, "delete", f"{base}/{welt['skizze'].id}").status_code == 404
    assert send(chefin, "delete", f"{base}/{datei['id']}").status_code == 200
    AssetFile = apps.get_model("projekte_bausteine", "AssetFile")
    assert AssetFile.objects.filter(pk=welt["skizze"].pk).exists()


def test_entfernen_macht_einen_fertigen_wieder_zum_entwurf(welt):
    """Auch das Entfernen einer Datei aendert einen fertigen Baustein - das Team prueft und setzt ihn wieder fertig."""
    freigeben(welt)
    chefin = login("chefin")
    base = f"{PORTAL}/{welt['thesis'].id}/files"
    datei = chefin.post(base, {"question_id": "logo", "uploads": SimpleUploadedFile("logo.png", PNG)}).json()[0]
    with acting_as(welt["team"]):
        welt["thesis"].refresh_from_db()
        welt["thesis"].status = "done"
        welt["thesis"].save()
    freigeben(welt)
    assert send(chefin, "delete", f"{base}/{datei['id']}").status_code == 200
    welt["thesis"].refresh_from_db()
    assert (welt["thesis"].status, welt["thesis"].version) == ("draft", 1)


def test_grenze_je_tag_gilt_auch_hier(welt):
    """Was der Zugang heute schon an Bausteine lud, zaehlt fuer die Grenze des Portals (500 MB je Tag)."""
    from core.backend.platform.event_log import record

    from .api import UPLOADED

    chefin = get_user_model().objects.get(username="chefin")
    record(UPLOADED, source="kundenportal", actor=chefin, properties={"size": 500 * 1024 * 1024})
    freigeben(welt)
    hoch = login("chefin").post(f"{PORTAL}/{welt['thesis'].id}/files",
                                {"question_id": "logo", "uploads": SimpleUploadedFile("logo.png", PNG)})
    assert hoch.status_code == 429


def test_team_freigabe_mit_rechten(welt):
    # Fremdes Unternehmen, unbekannte Fragen, leere Auswahl.
    assert send(login("fremdteam"), "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": None}).status_code in (403, 404)
    team = login("team")
    assert send(team, "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": ["gibts-nicht"]}).status_code == 400
    assert send(team, "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": []}).status_code == 400
    assert send(team, "put", f"{TEAM}/00000000-0000-0000-0000-000000000000", {"question_ids": None}).status_code == 404
    assert team.get(f"{TEAM}/{welt['thesis'].id}").json() == {"release": None}
    freigeben(welt)
    assert send(team, "delete", f"{TEAM}/{welt['thesis'].id}").json() == {"deleted": 1}
    assert login("chefin").get(f"{PORTAL}/{welt['thesis'].id}").status_code == 404
    # Ein Portal-Konto gibt nichts frei.
    assert send(login("chefin"), "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": None}).status_code in (403, 404)


def test_papierkorb_versteckt(welt):
    freigeben(welt)
    welt["thesis"].delete()
    chefin = login("chefin")
    assert chefin.get(PORTAL).json()["items"] == []
    assert chefin.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 404


def test_eigene_daten_im_zip(welt):
    freigeben(welt)
    chefin = login("chefin")
    archive = zipfile.ZipFile(io.BytesIO(b"".join(chefin.post("/api/portal/export").streaming_content)))
    assert "fragen/fragen.json" in archive.namelist()
    text = archive.read("fragen/fragen.json").decode()
    assert "Kernbotschaft" in text and "Geheim" not in text


def _aus(settings, *names):
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset(names)))


def test_aus_heisst_aus_die_erweiterung(welt, settings):
    freigeben(welt)
    _aus(settings, "kundenportal.bausteine")
    chefin = login("chefin")
    assert chefin.get(PORTAL).status_code == 404
    assert chefin.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 404
    assert send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "x"}}).status_code == 404
    assert login("team").get(f"{TEAM}/{welt['thesis'].id}").status_code == 404
    archive = zipfile.ZipFile(io.BytesIO(b"".join(chefin.post("/api/portal/export").streaming_content)))
    assert not any(name.startswith("fragen/") for name in archive.namelist())
    # Die Freigabe bleibt - wieder an, ist alles wie vorher.
    assert AssetRelease.objects.filter(asset_id=str(welt["thesis"].id)).exists()
    _aus(settings)
    assert chefin.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 200


def test_aus_heisst_aus_die_bausteine(welt, settings):
    """Ohne `projekte.bausteine` gibt es keinen Anbieter: nichts zu sehen, nichts zu schreiben, nichts freizugeben."""
    freigeben(welt)
    _aus(settings, "projekte.bausteine")
    chefin = login("chefin")
    assert chefin.get(PORTAL).json()["items"] == []
    assert chefin.get(f"{PORTAL}/{welt['thesis'].id}").status_code == 404
    assert send(chefin, "put", f"{PORTAL}/{welt['thesis'].id}", {"answers": {"kern": "x"}}).status_code == 404
    assert send(login("team"), "put", f"{TEAM}/{welt['thesis'].id}", {"question_ids": None}).status_code == 404
    welt["thesis"].refresh_from_db()
    assert welt["thesis"].answers["kern"] == "Alt"


def test_aus_heisst_aus_das_portal(welt, settings):
    freigeben(welt)
    _aus(settings, "kundenportal")
    assert login("team").get(f"{TEAM}/{welt['thesis'].id}").status_code == 404
