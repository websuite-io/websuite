"""
Dokumente im Portal (Kunden-Portal 1.0): nur die eigene Organisation und das eigene Unternehmen, Rechte
je Zugang (Projekt, nur Admins, nur lesen), Uploads nur mit Einstellung, Dateien nie als Seite - und
aus heißt aus.
"""

import json

import pytest
from django.apps import apps
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from core.backend.database.companies import first_company
from core.backend.platform.models import Company
from core.backend.platform.portal import create_portal_user

from .models import DocumentSettings, PortalDocument

PASSWORD = "ein-langes-Passwort-17"
PDF = b"%PDF-1.4 vertrag"
HTML = b"<html><script>alert(1)</script></html>"


@pytest.fixture(autouse=True)
def medien(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.USE_X_ACCEL_REDIRECT = False


@pytest.fixture
def welt(db):
    User = get_user_model()
    team = User.objects.create_user("team", password=PASSWORD, is_staff=True)
    Organization = apps.get_model("crm", "Organization")
    Project = apps.get_model("projekte", "Project")
    acme, fremd = Organization.objects.create(user=team, name="Acme"), Organization.objects.create(user=team, name="Fremd")
    it = Project.objects.create(user=team, name="IT", organization=acme, portal_visible=True)

    def konto(name, organization, company=None):
        return create_portal_user(username=name, email=f"{name}@example.org", password=PASSWORD, module="kundenportal",
                                  subject=str(organization.id), company=company)

    # Die Rechte über das Modell des Moduls - die Schichtregel gilt auch für Tests.
    PortalAccess = apps.get_model("kundenportal", "PortalAccess")

    def rechte(user, **fields):
        PortalAccess.objects.update_or_create(account=user.portal_account, defaults=fields)

    chefin = konto("chefin", acme)
    rechte(chefin, admin=True, all_projects=True, invoices="all", read_only=False, manage_accounts=True)
    ida = konto("ida", acme)
    rechte(ida, admin=False, all_projects=False, project_ids=[str(it.id)], read_only=False)
    leser = konto("leser", acme)
    rechte(leser, admin=False, all_projects=True, read_only=True)
    otto = konto("otto", fremd)
    rechte(otto, admin=True, all_projects=True, read_only=False)
    return {"team": team, "acme": acme, "fremd": fremd, "it": it, "chefin": chefin, "ida": ida, "leser": leser,
            "otto": otto}


def login(username) -> Client:
    client = Client()
    response = client.post("/api/auth/login", data=json.dumps({"username": username, "password": PASSWORD}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    return client


def team_upload(welt, organization, content=PDF, name="vertrag.pdf", **fields):
    client = login("team")
    return client.post(f"/api/kundenportal-dokumente/organizations/{organization.id}",
                       {"file": SimpleUploadedFile(name, content), **fields})


def titles(client):
    response = client.get("/api/portal/documents")
    assert response.status_code == 200, response.content
    return sorted(d["title"] for d in response.json()["documents"])


def test_team_gibt_frei_kunde_laedt_herunter(welt):
    answer = team_upload(welt, welt["acme"], title="Vertrag")
    assert answer.status_code == 200, answer.content
    document = answer.json()
    assert document["content_type"] == "application/pdf"
    chefin = login("chefin")
    assert titles(chefin) == ["Vertrag"]
    file = chefin.get(f"/api/portal/documents/{document['id']}/file")
    assert file.status_code == 200 and b"".join(file.streaming_content) == PDF
    assert file["X-Content-Type-Options"] == "nosniff" and file["Content-Security-Policy"] == "sandbox"
    assert file["Content-Disposition"].startswith("inline")
    assert chefin.get(f"/api/portal/documents/{document['id']}/file?download=true")["Content-Disposition"].startswith("attachment")


def test_html_kommt_nie_als_seite(welt):
    document = team_upload(welt, welt["acme"], content=HTML, name="boese.html").json()
    assert document["content_type"] == "application/octet-stream"
    assert PortalDocument.objects.get(pk=document["id"]).file.name.endswith(".bin")
    file = login("chefin").get(f"/api/portal/documents/{document['id']}/file")
    assert file["Content-Type"] == "application/octet-stream" and file["Content-Disposition"].startswith("attachment")


def test_fremde_organisation_sieht_nichts(welt):
    document = team_upload(welt, welt["acme"], title="Vertrag").json()
    otto = login("otto")
    assert titles(otto) == []
    assert otto.get(f"/api/portal/documents/{document['id']}/file").status_code == 404


def test_fremdes_unternehmen_sieht_nichts(welt):
    """Dieselbe Organisation, ein Zugang bei einem anderen Unternehmen: nur dessen Dokumente."""
    other = Company.objects.create(name="Zweite", short="ZW")
    create_portal_user(username="zweit", email="z@example.org", password=PASSWORD, module="kundenportal",
                       subject=str(welt["acme"].id), company=other)
    document = team_upload(welt, welt["acme"], title="Vertrag").json()
    assert document["company_id"] == str(first_company().pk)
    zweit = login("zweit")
    assert titles(zweit) == []
    assert zweit.get(f"/api/portal/documents/{document['id']}/file").status_code == 404


def test_rechte_je_zugang_projekt_und_nur_admins(welt):
    team_upload(welt, welt["acme"], title="Fuer alle")
    team_upload(welt, welt["acme"], title="Vertrag", admins_only="true")
    team_upload(welt, welt["acme"], title="IT-Anleitung", project_id=str(welt["it"].id))
    assert titles(login("chefin")) == ["Fuer alle", "IT-Anleitung", "Vertrag"]
    assert titles(login("ida")) == ["Fuer alle", "IT-Anleitung"]
    # „nur lesen“ mit allen Projekten: alles ausser dem, was nur Admins sehen.
    assert titles(login("leser")) == ["Fuer alle", "IT-Anleitung"]
    vertrag = PortalDocument.objects.get(title="Vertrag")
    assert login("ida").get(f"/api/portal/documents/{vertrag.id}/file").status_code == 404


def test_unbekanntes_projekt_wird_abgelehnt(welt):
    assert team_upload(welt, welt["acme"], title="X", project_id="00000000-0000-0000-0000-000000000000").status_code == 400


def test_kunde_laedt_nur_mit_einstellung_hoch_und_loescht_nur_eigenes(welt):
    chefin = login("chefin")
    upload = lambda client, name="beleg.pdf": client.post("/api/portal/documents", {"file": SimpleUploadedFile(name, PDF)})  # noqa: E731
    assert upload(chefin).status_code == 403
    DocumentSettings.objects.create(company=first_company(), customer_upload=True)
    assert chefin.get("/api/portal/documents").json()["upload"] is True
    mine = upload(chefin)
    assert mine.status_code == 200 and mine.json()["from_customer"] is True
    # Nur lesen: kein Upload.
    assert upload(login("leser")).status_code == 403
    # Fremde Uploads und Freigaben des Teams löscht ein Kunde nicht.
    ida = login("ida")
    assert ida.delete(f"/api/portal/documents/{mine.json()['id']}").status_code == 403
    vom_team = team_upload(welt, welt["acme"], title="Team").json()
    assert chefin.delete(f"/api/portal/documents/{vom_team['id']}").status_code == 403
    assert chefin.delete(f"/api/portal/documents/{mine.json()['id']}").status_code == 200
    assert not PortalDocument.objects.filter(pk=mine.json()["id"]).exists()


def test_team_ohne_crm_und_fremde_kennung(welt, monkeypatch):
    from . import api

    # Wer das CRM nicht sieht (Freigabe des Moduls), sieht und teilt keine Dokumente.
    monkeypatch.setattr(api, "is_allowed", lambda user, module: False)
    team = login("team")
    assert team.get(f"/api/kundenportal-dokumente/organizations/{welt['acme'].id}").status_code == 403
    assert team.post(f"/api/kundenportal-dokumente/organizations/{welt['acme'].id}",
                     {"file": SimpleUploadedFile("x.pdf", PDF)}).status_code == 403
    monkeypatch.undo()
    assert login("team").delete("/api/kundenportal-dokumente/documents/00000000-0000-0000-0000-000000000000").status_code == 404
    # Ein Portal-Konto kommt an die Wege des Teams nicht heran.
    assert login("chefin").get(f"/api/kundenportal-dokumente/organizations/{welt['acme'].id}").status_code == 403


def test_team_loescht(welt):
    document = team_upload(welt, welt["acme"], title="Weg").json()
    assert login("team").delete(f"/api/kundenportal-dokumente/documents/{document['id']}").status_code == 200
    assert not PortalDocument.objects.filter(pk=document["id"]).exists()
    assert login("chefin").get(f"/api/portal/documents/{document['id']}/file").status_code == 404


def test_einstellung_nur_admin(welt):
    get_user_model().objects.create_user("anna", password=PASSWORD)
    body = json.dumps({"customer_upload": True})
    assert login("anna").put("/api/kundenportal-dokumente/settings", data=body, content_type="application/json").status_code == 403
    assert login("team").put("/api/kundenportal-dokumente/settings", data=body, content_type="application/json").status_code == 200
    assert DocumentSettings.objects.get(company=first_company()).customer_upload is True


def test_einstellung_nur_frisch_angemeldet(welt):
    from core.backend.accounts.reauth import SESSION_KEY

    team = login("team")
    session = team.session
    session[SESSION_KEY] = 0
    session.save()
    body = json.dumps({"customer_upload": True})
    answer = team.put("/api/kundenportal-dokumente/settings", data=body, content_type="application/json")
    assert answer.status_code == 403 and answer.json().get("code") == "reauth_required"
    assert not DocumentSettings.objects.filter(customer_upload=True).exists()


def test_aus_heisst_aus(welt, settings):
    from core.backend.registry.state import ModuleState, write_state

    document = team_upload(welt, welt["acme"], title="Vertrag").json()
    modules = tuple(m.name for m in settings.PRODUCT.modules)
    write_state(settings.DATA_DIR, ModuleState(modules, frozenset({"kundenportal.dokumente"})))
    chefin = login("chefin")
    assert chefin.get("/api/portal/documents").status_code == 404
    assert chefin.get(f"/api/portal/documents/{document['id']}/file").status_code == 404
    assert login("team").get(f"/api/kundenportal-dokumente/organizations/{welt['acme'].id}").status_code == 404
    # Und im ZIP „eigene Daten“ fehlt der Teil.
    import io
    import zipfile

    archive = zipfile.ZipFile(io.BytesIO(b"".join(chefin.post("/api/portal/export").streaming_content)))
    assert not any(name.startswith("dokumente/") for name in archive.namelist())


def test_im_zip_eigene_daten(welt):
    import io
    import zipfile

    DocumentSettings.objects.create(company=first_company(), customer_upload=True)
    team_upload(welt, welt["acme"], title="Vertrag")
    chefin = login("chefin")
    chefin.post("/api/portal/documents", {"file": SimpleUploadedFile("beleg.pdf", PDF)})
    archive = zipfile.ZipFile(io.BytesIO(b"".join(chefin.post("/api/portal/export").streaming_content)))
    names = archive.namelist()
    assert "dokumente/dokumente.json" in names
    assert any(name.startswith("dokumente/eigene/") and name.endswith("beleg.pdf") for name in names)
    # Was das Team freigab, ist Liste - nicht Datei des Kunden.
    assert not any(name.endswith("vertrag.pdf") for name in names)


def test_zu_gross_scheitert_vor_dem_einlesen(welt):
    from .api import MAX_BYTES

    DocumentSettings.objects.create(company=first_company(), customer_upload=True)
    huge = str(MAX_BYTES + 2 * 1024 * 1024)
    chefin = login("chefin")
    assert chefin.post("/api/portal/documents", {"file": SimpleUploadedFile("b.pdf", PDF)},
                       CONTENT_LENGTH=huge).status_code == 413
    team = login("team")
    assert team.post(f"/api/kundenportal-dokumente/organizations/{welt['acme'].id}",
                     {"file": SimpleUploadedFile("v.pdf", PDF)}, CONTENT_LENGTH=huge).status_code == 413
    assert not PortalDocument.objects.exists()


def test_eigene_daten_mit_der_grenze_des_zip(welt, monkeypatch):
    from types import SimpleNamespace

    from . import api

    DocumentSettings.objects.create(company=first_company(), customer_upload=True)
    login("chefin").post("/api/portal/documents", {"file": SimpleUploadedFile("beleg.pdf", PDF)})
    monkeypatch.setattr(api, "visible_documents", lambda scope: list(PortalDocument.objects.all()))
    scope = SimpleNamespace(account=SimpleNamespace(user=welt["chefin"]))

    class Knapp:
        def __init__(self, ok):
            self.ok, self.skipped = ok, []

        def take(self, size):
            return self.ok

        def skip(self, path):
            self.skipped.append(path)

    voll = Knapp(False)
    files = api.export_part(scope, voll)
    assert "dokumente.json" in files and not any(k.startswith("eigene/") for k in files)
    assert voll.skipped and voll.skipped[0].endswith("beleg.pdf")
    # Passt sie, kommt die Datei als Oeffner - gelesen erst beim Schreiben ins ZIP.
    files = api.export_part(scope, Knapp(True))
    opener = next(v for k, v in files.items() if k.startswith("eigene/"))
    with opener() as handle:
        assert handle.read() == PDF


def test_dokumente_ziehen_beim_zusammenfuehren_mit(welt):
    """Zusammenfuehren im CRM (0.8): die Kennung als Text zieht zum Ziel - und die Vorschau nennt sie."""
    assert team_upload(welt, welt["fremd"], title="Vertrag Fremd").status_code == 200
    client = login("team")
    ids = {"target_id": str(welt["acme"].id), "source_ids": [str(welt["fremd"].id)]}
    preview = client.post("/api/crm/merge/preview", data=json.dumps(ids), content_type="application/json").json()
    assert ("kundenportal_dokumente.portaldocument", 1) in [(e["kind"], e["count"]) for e in preview["others"]]
    response = client.post("/api/crm/merge", data=json.dumps({**ids, "confirm": True, "confirm_portal": True}),
                           content_type="application/json")
    assert response.status_code == 200, response.content
    assert PortalDocument.objects.get().organization_id == str(welt["acme"].id)
    assert "Vertrag Fremd" in titles(login("chefin"))


def test_team_laedt_die_datei_an_der_organisation(welt):
    """Das Team öffnet ein freigegebenes Dokument an der Organisation - nie als Seite, ein Portal-Konto nicht."""
    document = team_upload(welt, welt["acme"], title="Vertrag").json()
    file = login("team").get(f"/api/kundenportal-dokumente/documents/{document['id']}/file")
    assert file.status_code == 200 and file["X-Content-Type-Options"] == "nosniff"
    assert file["Content-Security-Policy"] == "sandbox"
    assert login("team").get("/api/kundenportal-dokumente/documents/00000000-0000-0000-0000-000000000000/file").status_code == 404
    assert login("chefin").get(f"/api/kundenportal-dokumente/documents/{document['id']}/file").status_code == 403


def test_downloads_sind_gebremst(welt, monkeypatch):
    """Ein Zugang, der alles zieht, wird nach der Grenze mit 429 und einer Meldung gebremst."""
    # Die Grenze steckt im Modul (über `public/` angeboten); im Test nur über den Namen gesenkt.
    monkeypatch.setattr("modules.kundenportal.backend.access.DOWNLOADS_PER_HOUR", 3)
    document = team_upload(welt, welt["acme"], title="Vertrag").json()
    chefin = login("chefin")
    for _ in range(3):
        assert chefin.get(f"/api/portal/documents/{document['id']}/file").status_code == 200
    gebremst = chefin.get(f"/api/portal/documents/{document['id']}/file")
    assert gebremst.status_code == 429 and "3 Downloads" in gebremst.json()["detail"]
    # Ein anderer Zugang hat sein eigenes Maß.
    assert login("ida").get(f"/api/portal/documents/{document['id']}/file").status_code in (200, 404)


def test_uploads_mit_tagesgrenze_in_bytes(welt, monkeypatch):
    """
    Sicherheit (Runde Kunden-Portal 30.10.2026): Dokumente zählen zur selben Grenze in Bytes je Tag wie
    Anhänge an Anliegen - Löschen setzt sie nicht zurück, ein anderer Zugang hat sein eigenes Maß.
    """
    monkeypatch.setattr("modules.kundenportal.backend.access.UPLOAD_BYTES_PER_DAY", 3 * len(PDF))
    DocumentSettings.objects.create(company=first_company(), customer_upload=True)
    chefin = login("chefin")

    def upload(client):
        return client.post("/api/portal/documents", {"file": SimpleUploadedFile("beleg.pdf", PDF)})

    first = upload(chefin)
    assert first.status_code == 200, first.content
    assert chefin.delete(f"/api/portal/documents/{first.json()['id']}").status_code == 200
    assert upload(chefin).status_code == 200 and upload(chefin).status_code == 200
    gebremst = upload(chefin)
    assert gebremst.status_code == 429 and "MB" in gebremst.json()["detail"]
    assert PortalDocument.objects.filter(from_customer=True).count() == 2
    assert upload(login("ida")).status_code == 200
