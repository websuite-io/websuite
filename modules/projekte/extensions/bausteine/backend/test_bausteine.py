"""
Die Erweiterung `projekte.bausteine`: Bausteinarten mit Recht, Bausteine je Kunde (Fragen, Pflicht,
Version, Gueltigkeit), Dateien, liefernde und benoetigte Meilensteine, Vorlagen - je Unternehmen, und
aus heisst aus.

Zwei Unternehmen: anna und bert im ersten, cora im zweiten; chef ist Administrator in beiden.
"""

import json
import uuid
from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone

from core.backend.database import companies
from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.platform.models import Company, CompanyMember
from core.backend.registry.rights import write_rights
from core.backend.registry.state import ModuleState, write_state
from modules.crm.public import Organization
from modules.projekte.public import Milestone, Project

from . import milestones
from .models import Asset, AssetFile, AssetType, MilestoneAsset, add_months, state_of

PASSWORD = "Richtig-2026-x"
BASE = "/api/projekte/bausteine"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64

THESIS_QUESTIONS = [
    {"id": "kern", "label": "Kernbotschaft", "kind": "long", "required": True},
    {"id": "ton", "label": "Tonalität", "kind": "choice", "choices": ["locker", "seriös"]},
    {"id": "quelle", "label": "Quelle", "kind": "link"},
]


def send(client, method, path, body=None):
    if method == "get":
        return client.get(path)
    return getattr(client, method)(path, data=json.dumps(body if body is not None else {}),
                                   content_type="application/json")


def login(client, user):
    client.logout()
    assert client.login(username=user.username, password=PASSWORD)


@pytest.fixture(autouse=True)
def ablage(settings, tmp_path):
    settings.DATA_DIR = tmp_path
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.USE_X_ACCEL_REDIRECT = False


@pytest.fixture
def welt(db):
    erste = companies.first_company()
    erste.groups = []
    erste.save()
    zweite = Company.objects.create(name="OpenMoto", short="OM", position=1)
    User = get_user_model()
    anna, bert, cora = (User.objects.create_user(n, password=PASSWORD) for n in ("anna", "bert", "cora"))
    chef = User.objects.create_user("chef", password=PASSWORD, is_staff=True)
    for user, company in ((anna, erste), (bert, erste), (cora, zweite), (chef, erste), (chef, zweite)):
        CompanyMember.objects.create(user=user, company=company)
    with acting_as(anna):
        acme = Organization.objects.create(user=anna, name="Acme", company=erste)
        thesis = AssetType.objects.create(user=anna, company=erste, name="Marketing-Thesis",
                                          description="## So geht's\n\n1. Interview", questions=THESIS_QUESTIONS,
                                          valid_months=12)
        logo = AssetType.objects.create(user=anna, company=erste, name="Logo & CI", position=1, questions=[
            {"id": "datei", "label": "Logo-Datei", "kind": "file", "required": True}])
        web = Project.objects.create(user=anna, name="Webseite", company=erste, organization=acme, status="active")
        konzept = Milestone.objects.create(user=anna, project=web, title="Konzept", position=0)
        ads = Project.objects.create(user=anna, name="Local Ads", company=erste, organization=acme, status="active")
        start = Milestone.objects.create(user=anna, project=ads, title="Thesis", position=0)
        kampagne = Milestone.objects.create(user=anna, project=ads, title="Kampagne", position=1)
    with acting_as(cora):
        moto = Organization.objects.create(user=cora, name="Moto GmbH", company=zweite)
        fremd = AssetType.objects.create(user=cora, company=zweite, name="Geheim")
    return {"erste": erste, "zweite": zweite, "anna": anna, "bert": bert, "cora": cora, "chef": chef,
            "acme": acme, "moto": moto, "thesis": thesis, "logo": logo, "fremd": fremd, "web": web,
            "konzept": konzept, "ads": ads, "start": start, "kampagne": kampagne}


def baustein(client, welt, **values):
    body = {"asset_type_id": str(welt["thesis"].pk), "organization_id": str(welt["acme"].pk), **values}
    return send(client, "post", "/api/db/projekte_assets", body)


# --- Bausteinarten ------------------------------------------------------------------------------


def test_arten_lesen_alle_schreiben_nur_mit_recht(client, welt, settings):
    login(client, welt["anna"])
    names = [row["name"] for row in client.get("/api/db/projekte_asset_types").json()]
    assert names == ["Marketing-Thesis", "Logo & CI"]  # nicht „Geheim“ aus dem zweiten Unternehmen
    neu = {"name": "Zielgruppe", "questions": [{"label": "Wer kauft?", "kind": "long"}]}
    assert send(client, "post", "/api/db/projekte_asset_types", neu).status_code == 403
    assert send(client, "patch", f"/api/db/projekte_asset_types?id=eq.{welt['thesis'].pk}",
                {"name": "x"}).status_code == 403
    assert send(client, "delete", f"/api/db/projekte_asset_types?id=eq.{welt['thesis'].pk}").status_code == 403
    write_rights(settings.DATA_DIR, {"users": {"anna": ["projekte.bausteine.arten"]}})
    row = send(client, "post", "/api/db/projekte_asset_types", neu).json()[0]
    assert row["questions"][0]["kind"] == "long" and len(row["questions"][0]["id"]) == 8
    # Administratoren haben das Recht ohnehin.
    login(client, welt["chef"])
    assert send(client, "patch", f"/api/db/projekte_asset_types?id=eq.{row['id']}",
                {"valid_months": 6}).status_code == 200


def test_fragen_in_fester_form():
    from .questions import clean_questions

    out = clean_questions([{"id": "Böse ID", "label": " Farbe ", "kind": "unbekannt"},
                           {"label": ""}, {"id": "a", "label": "A", "kind": "choice", "choices": ["x", "x", ""]}])
    assert [(q["label"], q["kind"]) for q in out] == [("Farbe", "text"), ("A", "choice")]
    assert out[0]["id"] != "Böse ID" and out[1]["id"] == "a" and out[1]["choices"] == ["x"]
    with pytest.raises(DataRuleError):
        clean_questions([{"label": "Ohne Wahl", "kind": "choice"}])
    with pytest.raises(DataRuleError):
        clean_questions([{"label": str(n)} for n in range(51)])


# --- Bausteine ------------------------------------------------------------------------------------


def test_fertig_nur_mit_pflicht_version_zaehlt(client, welt):
    login(client, welt["anna"])
    row = baustein(client, welt, answers={"ton": "locker", "fremd": "weg"}).json()[0]
    assert (row["status"], row["version"], row["answers"]) == ("draft", 0, {"ton": "locker"})
    path = f"/api/db/projekte_assets?id=eq.{row['id']}"
    response = send(client, "patch", path, {"status": "done"})
    assert response.status_code == 400 and "Kernbotschaft" in response.json()["detail"]
    row = send(client, "patch", path, {"status": "done", "answers": {"kern": "Wir sind schnell", "ton": "laut"}}).json()[0]
    assert (row["status"], row["version"], row["answers"]) == ("done", 1, {"kern": "Wir sind schnell"})
    assert row["valid_until"] == add_months(timezone.localdate(), 12).isoformat()
    # Nur ansehen und erneut speichern zaehlt nicht; neue Antworten sind eine neue Fassung.
    assert send(client, "patch", path, {"status": "done"}).json()[0]["version"] == 1
    assert send(client, "patch", path, {"answers": {"kern": "Wir sind schneller"}}).json()[0]["version"] == 2
    # Ein Link nur mit http(s).
    assert send(client, "patch", path, {"answers": {"kern": "x", "quelle": "javascript:alert(1)"}}).status_code == 400
    # Einer je Art und Kunde.
    assert baustein(client, welt).status_code == 400


def test_unternehmen_getrennt(client, welt):
    login(client, welt["cora"])
    assert baustein(client, welt).status_code == 400  # Art des ersten Unternehmens gibt es fuer cora nicht
    login(client, welt["anna"])
    row = baustein(client, welt).json()[0]
    login(client, welt["cora"])
    assert client.get(f"/api/db/projekte_assets?id=eq.{row['id']}").json() == []
    # Gemeinsame Kundenkartei: cora sieht Acme, aber nur die Arten ihres Unternehmens - ohne Bausteine.
    types = client.get(f"{BASE}/organizations/{welt['acme'].pk}").json()["types"]
    assert [(t["asset_type"]["name"], t["state"]) for t in types] == [("Geheim", "missing")]
    # Eine Art des einen Unternehmens an einem Baustein des anderen - auch nicht im Modell.
    with pytest.raises(DataRuleError):
        Asset.objects.create(asset_type=welt["thesis"], organization=welt["acme"], company=welt["zweite"])


def test_gueltigkeit_zu_pruefen(welt):
    with acting_as(welt["anna"]):
        asset = Asset.objects.create(asset_type=welt["thesis"], organization=welt["acme"], status="done",
                                     answers={"kern": "x"})
    assert state_of(asset) == "ready"
    later = asset.valid_until + timedelta(days=1)
    assert state_of(asset, later) == "stale"
    Asset.objects.filter(pk=asset.pk).update(valid_until=timezone.localdate() - timedelta(days=1))
    asset.refresh_from_db()
    assert state_of(asset) == "stale"
    # Erneut fertig: bestaetigt, neue Version.
    asset.save()
    assert (asset.version, state_of(asset)) == (2, "ready")
    assert add_months(timezone.datetime(2026, 1, 31).date(), 1).isoformat() == "2026-02-28"


# --- Meilensteine ---------------------------------------------------------------------------------


def test_fertiger_baustein_erreicht_meilensteine(client, welt):
    login(client, welt["anna"])
    for milestone in (welt["konzept"], welt["start"]):
        assert send(client, "post", "/api/db/projekte_milestone_assets",
                    {"milestone_id": str(milestone.pk), "asset_type_id": str(welt["thesis"].pk)}).status_code == 200
    overview = client.get(f"{BASE}/projects/{welt['ads'].pk}").json()
    assert {(l["milestone_title"], l["state"]) for l in overview["links"]} == {("Thesis", "missing")}
    assert overview["company_id"] == str(welt["erste"].pk)
    # Hoechstens ein Baustein je Meilenstein.
    assert send(client, "post", "/api/db/projekte_milestone_assets",
                {"milestone_id": str(welt["start"].pk), "asset_type_id": str(welt["logo"].pk)}).status_code == 400
    # Ein abgeschlossenes Projekt bleibt, wie es ist.
    Project.objects.filter(pk=welt["web"].pk).update(status="done")
    row = baustein(client, welt, status="done", answers={"kern": "k"}, source_project_id=str(welt["ads"].pk)).json()[0]
    assert row["source_project_name"] == "Local Ads"
    assert Milestone.objects.get(pk=welt["start"].pk).done is True
    assert Milestone.objects.get(pk=welt["konzept"].pk).done is False
    assert Milestone.objects.get(pk=welt["kampagne"].pk).done is False  # ohne Baustein - bleibt offen
    overview = client.get(f"{BASE}/projects/{welt['ads'].pk}").json()
    assert {l["state"] for l in overview["links"]} == {"ready"}
    # Ein neuer Meilenstein, der liefert, was es schon gibt: gleich erreicht („schon vorhanden“).
    with acting_as(welt["anna"]):
        neu = Milestone.objects.create(user=welt["anna"], project=welt["ads"], title="Noch mal", position=2)
    send(client, "post", "/api/db/projekte_milestone_assets",
         {"milestone_id": str(neu.pk), "asset_type_id": str(welt["thesis"].pk)})
    assert Milestone.objects.get(pk=neu.pk).done is True
    # Die Karte an der Organisation: Stand je Art und die Projekte dazu.
    types = client.get(f"{BASE}/organizations/{welt['acme'].pk}").json()["types"]
    thesis = next(t for t in types if t["asset_type"]["name"] == "Marketing-Thesis")
    assert thesis["state"] == "ready" and {p["project_name"] for p in thesis["projects"]} == {"Webseite", "Local Ads"}
    assert next(t for t in types if t["asset_type"]["name"] == "Logo & CI")["state"] == "missing"


def test_verknuepfung_nur_im_selben_unternehmen(client, welt):
    login(client, welt["anna"])
    response = send(client, "post", "/api/db/projekte_milestone_assets",
                    {"milestone_id": str(welt["konzept"].pk), "asset_type_id": str(welt["fremd"].pk)})
    assert response.status_code == 400
    login(client, welt["cora"])
    response = send(client, "post", "/api/db/projekte_milestone_assets",
                    {"milestone_id": str(welt["konzept"].pk), "asset_type_id": str(welt["fremd"].pk)})
    assert response.status_code == 400
    assert client.get(f"{BASE}/projects/{welt['web'].pk}").status_code == 404


def vorlage(client, items, name="SEO"):
    response = send(client, "post", "/api/db/projekte_templates", {"name": name, "items": items})
    assert response.status_code == 200, response.content
    return response.json()[0]


def test_vorlage_traegt_bausteine(client, welt):
    login(client, welt["anna"])
    part = {"type": str(welt["thesis"].pk)}
    # Eine Vorlage aus 0.2: die erste gelieferte Art wird der Baustein, „braucht“ faellt weg.
    alt = {"delivers": ["kein-uuid", str(welt["logo"].pk)], "needs": [str(welt["thesis"].pk)]}
    template = vorlage(client, [{"title": "Konzept", "ext": {"projekte.bausteine": part, "unbekannt": {"x": 1}}, "tasks": []},
                                {"title": "", "ext": {"projekte.bausteine": part}, "tasks": [{"title": "lose"}]},
                                {"title": "Alt", "ext": {"projekte.bausteine": alt}, "tasks": []},
                                {"title": "Nur braucht", "ext": {"projekte.bausteine": {"needs": [str(welt["logo"].pk)]}}}])
    assert template["items"][0]["ext"] == {"projekte.bausteine": {"type": str(welt["thesis"].pk)}}
    assert "ext" not in template["items"][1]
    assert template["items"][2]["ext"] == {"projekte.bausteine": {"type": str(welt["logo"].pk)}}
    assert "ext" not in template["items"][3]
    template = vorlage(client, [template["items"][0]], "SEO 2")
    with acting_as(welt["anna"]):
        Asset.objects.create(asset_type=welt["thesis"], organization=welt["acme"], status="done", answers={"kern": "k"})
        project = Project.objects.create(user=welt["anna"], name="SEO", company=welt["erste"],
                                         organization=welt["acme"], status="active")
    assert send(client, "post", f"/api/projekte/projects/{project.pk}/template",
                {"template_id": template["id"]}).status_code == 200
    milestone = Milestone.objects.get(project=project)
    assert milestone.done is True  # die Thesis gibt es schon
    assert list(MilestoneAsset.objects.filter(milestone=milestone).values_list("asset_type_id", flat=True)) == [
        welt["thesis"].pk]
    again = send(client, "post", f"/api/projekte/projects/{project.pk}/save-template", {"name": "Wieder"}).json()
    row = client.get(f"/api/db/projekte_templates?id=eq.{again['id']}").json()[0]
    assert row["items"][0]["ext"]["projekte.bausteine"] == {"type": str(welt["thesis"].pk)}
    # Eine Art eines anderen Unternehmens kommt nicht an den Meilenstein.
    fremd = vorlage(client, [{"title": "X", "ext": {"projekte.bausteine": {"type": str(welt["fremd"].pk)}}}], "F")
    send(client, "post", f"/api/projekte/projects/{project.pk}/template", {"template_id": fremd["id"]})
    assert not MilestoneAsset.objects.filter(asset_type=welt["fremd"]).exists()


# --- Dateien ---------------------------------------------------------------------------------------


def test_dateien_als_antwort_nie_als_seite(client, welt):
    login(client, welt["anna"])
    row = baustein(client, welt, asset_type_id=str(welt["logo"].pk)).json()[0]
    path = f"/api/db/projekte_assets?id=eq.{row['id']}"
    assert send(client, "patch", path, {"status": "done"}).status_code == 400  # Pflicht: die Datei
    response = client.post(f"{BASE}/assets/{row['id']}/files",
                           {"question_id": "falsch", "uploads": SimpleUploadedFile("logo.png", PNG)})
    assert response.status_code == 400
    response = client.post(f"{BASE}/assets/{row['id']}/files",
                           {"question_id": "datei", "uploads": [SimpleUploadedFile("logo.png", PNG),
                                                                SimpleUploadedFile("x.html", b"<script>1</script>")]})
    assert response.status_code == 200, response.content
    png, html = response.json()
    assert (png["content_type"], html["content_type"]) == ("image/png", "application/octet-stream")
    assert AssetFile.objects.get(pk=html["id"]).file.name.endswith(".bin")
    served = client.get(html["url"])
    assert served["Content-Security-Policy"] == "sandbox" and served["X-Content-Type-Options"] == "nosniff"
    assert served["Content-Disposition"].startswith("attachment")
    assert send(client, "patch", path, {"status": "done"}).json()[0]["version"] == 1
    # Andere Unternehmen sehen die Datei nicht; entfernen nur, wer hochlud (oder ein Admin).
    login(client, welt["cora"])
    assert client.get(png["url"]).status_code == 404
    login(client, welt["bert"])
    assert client.delete(png["url"]).status_code == 403
    login(client, welt["anna"])
    assert client.delete(png["url"]).status_code == 200


# --- Suche, MCP, Sicherung ------------------------------------------------------------------------


def test_suche_nur_was_das_konto_sieht(welt):
    from .search import search

    with acting_as(welt["anna"]):
        Asset.objects.create(asset_type=welt["thesis"], organization=welt["acme"], answers={"kern": "Brot wie früher"})
    assert [h["title"] for h in search(welt["anna"], "früher", 10)] == ["Marketing-Thesis"]
    assert [h["kind"] for h in search(welt["anna"], "Logo", 10)] == ["projekte.bausteine.types"]
    assert search(welt["cora"], "früher", 10) == []


def test_mcp_wie_die_api(welt):
    from core.backend.registry import McpToolError

    from . import mcp_tools

    args = {"organization_id": str(welt["acme"].pk), "asset_type_id": str(welt["thesis"].pk)}
    with acting_as(welt["anna"]):
        with pytest.raises(McpToolError):
            mcp_tools.speichern(welt["anna"], {**args, "done": True})  # Kernbotschaft fehlt
        out = mcp_tools.speichern(welt["anna"], {**args, "answers": {"kern": "Schnell"}, "done": True})
    assert (out["state"], out["version"]) == ("ready", 1)
    listed = mcp_tools.bausteine(welt["anna"], {"organization_id": str(welt["acme"].pk)})
    thesis = next(t for t in listed["types"] if t["asset_type"]["name"] == "Marketing-Thesis")
    assert thesis["answers"] == {"kern": "Schnell"} and thesis["questions"][0]["id"] == "kern"
    with acting_as(welt["cora"]):
        with pytest.raises(McpToolError):
            mcp_tools.speichern(welt["cora"], args)  # Art eines anderen Unternehmens


def test_sicherung_im_rundlauf(client, welt, settings):
    from core.backend.platform.backup import export_tables, restore_atomically, row_to_dict

    login(client, welt["anna"])
    row = baustein(client, welt, asset_type_id=str(welt["logo"].pk)).json()[0]
    client.post(f"{BASE}/assets/{row['id']}/files", {"question_id": "datei", "uploads": SimpleUploadedFile("l.png", PNG)})
    send(client, "patch", f"/api/db/projekte_assets?id=eq.{row['id']}", {"status": "done"})
    send(client, "post", "/api/db/projekte_milestone_assets",
         {"milestone_id": str(welt["kampagne"].pk), "asset_type_id": str(welt["logo"].pk)})
    data, stored = {}, {}
    for name, table, queryset in export_tables(welt["chef"]):
        if name in ("projekte_asset_types", "projekte_assets", "projekte_asset_files", "projekte_milestone_assets"):
            data[name] = [row_to_dict(r, table) for r in queryset]
    record = AssetFile.objects.get()
    stored[record.file.name] = record.file.read()
    assert {k: len(v) for k, v in data.items()} == {"projekte_asset_types": 3, "projekte_assets": 1,
                                                     "projekte_asset_files": 1, "projekte_milestone_assets": 1}
    from core.backend.database.trash import deleting_for_real

    with deleting_for_real():
        MilestoneAsset.objects.all().delete()
        AssetFile.objects.all().delete()
        Asset.all_objects.all().delete()
        AssetType.all_objects.all().delete()
    # Ohne das Recht kommen keine Bausteinarten zurueck - und damit auch keine Bausteine.
    restore_atomically(welt["anna"], data, lambda path: stored.get(path))
    assert not AssetType.all_objects.exists() and not Asset.all_objects.exists()
    # Eine Zeile „braucht“ aus einer Sicherung bis 0.2 faellt weg - der Rest kommt zurueck.
    data["projekte_milestone_assets"].append({**data["projekte_milestone_assets"][0], "id": str(uuid.uuid4()),
                                              "milestone_id": str(welt["start"].pk), "role": "needs"})
    restore_atomically(welt["chef"], data, lambda path: stored.get(path))
    asset = Asset.objects.get()
    assert (asset.status, asset.version, asset.asset_type.name) == ("done", 1, "Logo & CI")
    assert AssetFile.objects.get().content_type == "image/png"
    assert MilestoneAsset.objects.get().milestone_id == welt["kampagne"].pk
    assert AssetType.objects.count() == 3


def test_sicherung_holt_keine_art_ohne_recht_aus_dem_papierkorb(welt):
    """Eine Sicherung ist kein Weg am Recht `projekte.bausteine.arten` vorbei - auch nicht ueber den Papierkorb."""
    from core.backend.platform.backup import restore_atomically

    with acting_as(welt["chef"]):
        welt["thesis"].delete()
    row = {"id": str(welt["thesis"].pk), "name": "Marketing-Thesis", "company_id": str(welt["erste"].pk)}
    restore_atomically(welt["anna"], {"projekte_asset_types": [row]}, lambda path: None)
    assert not AssetType.objects.filter(pk=welt["thesis"].pk).exists()
    restore_atomically(welt["chef"], {"projekte_asset_types": [row]}, lambda path: None)
    assert AssetType.objects.filter(pk=welt["thesis"].pk).exists()


def test_sicherung_verlaengert_keine_gueltigkeit(welt):
    """Version, Fertig und „gültig bis“ aus der Datei nur, soweit die Art es erlaubt - nie am „zu prüfen“ vorbei."""
    import uuid

    from core.backend.platform.backup import restore_atomically

    def einspielen(**values):
        pk = str(uuid.uuid4())
        row = {"id": pk, "asset_type_id": str(welt["thesis"].pk), "organization_id": str(welt["acme"].pk),
               "answers": {"kern": "k"}, "status": "done", **values}
        Asset.all_objects.filter(asset_type=welt["thesis"]).delete()
        restore_atomically(welt["anna"], {"projekte_assets": [row]}, lambda path: None)
        return Asset.objects.get(pk=pk)

    asset = einspielen(valid_until="2999-01-01", version=99, done_at="2999-01-01T00:00:00Z")
    assert asset.valid_until == add_months(timezone.localdate(), 12)
    assert asset.done_at <= timezone.now() and asset.version == 99
    # Kleiner als die eben gezaehlte Version, unlesbar oder zu gross: keine Datenbankfehler.
    assert einspielen(version=-3).version == 1
    assert einspielen(version="1e400").version == 1
    assert einspielen(version=10**12).version == 2_147_483_647
    # Frueher ablaufend bleibt - dann ist er eben zu pruefen.
    gestern = timezone.localdate() - timedelta(days=1)
    assert state_of(einspielen(valid_until=gestern.isoformat())) == "stale"


# --- Aus heisst aus ------------------------------------------------------------------------------


def test_aus_heisst_aus(client, welt, settings):
    login(client, welt["anna"])
    send(client, "post", "/api/db/projekte_milestone_assets",
         {"milestone_id": str(welt["start"].pk), "asset_type_id": str(welt["thesis"].pk)})
    write_state(settings.DATA_DIR, ModuleState(("projekte",), frozenset({"projekte.bausteine"})))
    assert client.get("/api/db/projekte_assets").status_code == 404
    assert client.get("/api/db/projekte_asset_types").status_code == 404
    assert client.get(f"{BASE}/projects/{welt['ads'].pk}").status_code == 404
    with acting_as(welt["anna"]):
        Asset.objects.create(asset_type=welt["thesis"], organization=welt["acme"], status="done", answers={"kern": "k"})
    # Kein Nachfuehren der Meilensteine, keine Verknuepfungen aus Vorlagen - aber der Teil bleibt in der Vorlage.
    assert Milestone.objects.get(pk=welt["start"].pk).done is False
    template = vorlage(client, [{"title": "Konzept", "ext": {"projekte.bausteine": {"type": str(welt["thesis"].pk)}}}])
    assert template["items"][0]["ext"]
    send(client, "post", f"/api/projekte/projects/{welt['web'].pk}/template", {"template_id": template["id"]})
    assert MilestoneAsset.objects.count() == 1
    assert milestones.reach(Asset.objects.get()) == 0
    # Wieder an - ohne Neustart.
    write_state(settings.DATA_DIR, ModuleState(("projekte",), frozenset()))
    assert client.get("/api/db/projekte_assets").status_code == 200


def test_aus_organisation_endgueltig_geloescht_dateien_weg(client, welt, settings, django_capture_on_commit_callbacks):
    """Bausteine aus, Organisation aus dem Papierkorb geloescht: die Dateien der Bausteine gehen mit
    (Aufraeumen laeuft auch bei „aus“, `connect_receiver(..., cleanup=True)`)."""
    import os

    from core.backend.database.trash import purge

    login(client, welt["anna"])
    row = baustein(client, welt, asset_type_id=str(welt["logo"].pk)).json()[0]
    response = client.post(f"{BASE}/assets/{row['id']}/files",
                           {"question_id": "datei", "uploads": SimpleUploadedFile("logo.png", PNG)})
    assert response.status_code == 200, response.content
    path = AssetFile.objects.get().file.path
    write_state(settings.DATA_DIR, ModuleState(("projekte",), frozenset({"projekte.bausteine"})))
    with acting_as(welt["anna"]):
        Organization.objects.get(pk=welt["acme"].pk).delete()
    assert os.path.exists(path)  # im Papierkorb bleibt alles
    with django_capture_on_commit_callbacks(execute=True):
        assert purge(Organization, [welt["acme"].pk]) == 1
    assert not AssetFile.objects.exists() and not os.path.exists(path)
