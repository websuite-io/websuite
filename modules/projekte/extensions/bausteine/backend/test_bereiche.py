"""
Bereiche und Listen der Bausteine (Bausteine 0.2.0): Fragen stehen in Bereichen (Zielgruppe, Positionierung …),
aeltere Arten ohne Bereiche bekommen einen; Antworten der Art „Liste“ - auf jedem Weg gleich (API, MCP,
Sicherung, Suche).
"""

import pytest

from core.backend.database.actor import acting_as
from core.backend.database.errors import DataRuleError
from core.backend.registry.rights import write_rights

from .models import Asset, AssetType
from .questions import DEFAULT_SECTION, MAX_SECTIONS, clean_type, with_sections
from .test_bausteine import ablage, baustein, login, send, welt  # noqa: F401 - Fixtures

SECTIONS = [{"id": "zg", "label": "Zielgruppe"}, {"id": "pos", "label": "Positionierung", "help": "Wogegen"}]


def test_fragen_ohne_bereich_landen_im_standardbereich():
    questions, sections = clean_type([{"id": "a", "label": "A"}, {"id": "b", "label": "B"}], None)
    assert sections == [{"id": DEFAULT_SECTION, "label": "", "help": ""}]
    assert [q["section"] for q in questions] == [DEFAULT_SECTION, DEFAULT_SECTION]
    # Keine Fragen, keine Bereiche - nichts erfunden.
    assert clean_type([], []) == ([], [])


def test_fragen_nach_bereichen_geordnet_unbekannter_bereich_ist_der_erste():
    questions, sections = clean_type(
        [{"id": "a", "label": "A", "section": "pos"}, {"id": "b", "label": "B", "section": "gibtsnicht"},
         {"id": "c", "label": "C", "section": "pos"}, {"id": "d", "label": "D", "section": "zg"}], SECTIONS)
    assert [s["id"] for s in sections] == ["zg", "pos"] and sections[1]["help"] == "Wogegen"
    assert [(q["id"], q["section"]) for q in questions] == [("b", "zg"), ("d", "zg"), ("a", "pos"), ("c", "pos")]
    # Leere Bereiche bleiben - man legt sie an, bevor man Fragen hineinschreibt.
    _, kept = clean_type([], [{"id": "leer", "label": "Später"}])
    assert kept == [{"id": "leer", "label": "Später", "help": ""}]


def test_bereiche_begrenzt_und_in_fester_form():
    with pytest.raises(DataRuleError):
        clean_type([], [{"label": str(n)} for n in range(MAX_SECTIONS + 1)])
    with pytest.raises(DataRuleError):
        clean_type([], "kein Array")
    _, sections = clean_type([], [{"id": "Böse ID", "label": "x" * 300}, {"id": "a"}, {"id": "a", "label": "doppelt"}, "kaputt"])
    assert sections[0]["id"] != "Böse ID" and len(sections[0]["label"]) == 120
    assert sections[1]["id"] == "a" and sections[2]["id"] != "a"


def test_aeltere_art_liest_sich_mit_bereich(welt):
    # Eine Zeile wie vor den Bereichen - ohne `sections`, die Fragen ohne `section`.
    AssetType.all_objects.filter(pk=welt["thesis"].pk).update(
        sections=[], questions=[{"id": "kern", "label": "Kern", "kind": "long", "required": True, "help": ""}])
    kind = AssetType.objects.get(pk=welt["thesis"].pk)
    questions, sections = with_sections(kind.questions, kind.sections)
    assert sections[0]["id"] == DEFAULT_SECTION and questions[0]["section"] == DEFAULT_SECTION
    # Gespeichert wird sie in der neuen Form.
    with acting_as(welt["anna"]):
        kind.save()
    kind.refresh_from_db()
    assert kind.sections[0]["id"] == DEFAULT_SECTION and kind.questions[0]["section"] == DEFAULT_SECTION


def test_api_speichert_bereiche_nur_mit_recht(client, welt, settings):
    login(client, welt["anna"])
    body = {"name": "Marketing-Thesis 2", "sections": SECTIONS,
            "questions": [{"label": "Wer?", "kind": "long", "section": "zg"}, {"label": "Wogegen?", "section": "pos"}]}
    assert send(client, "post", "/api/db/projekte_asset_types", body).status_code == 403
    write_rights(settings.DATA_DIR, {"users": {"anna": ["projekte.bausteine.arten"]}})
    response = send(client, "post", "/api/db/projekte_asset_types", body)
    assert response.status_code == 200, response.content
    row = response.json()[0]
    assert [s["label"] for s in row["sections"]] == ["Zielgruppe", "Positionierung"]
    assert [q["section"] for q in row["questions"]] == ["zg", "pos"]
    too_many = send(client, "patch", f"/api/db/projekte_asset_types?id=eq.{row['id']}",
                    {"sections": [{"label": str(n)} for n in range(MAX_SECTIONS + 1)]})
    assert too_many.status_code == 400


def _list_type(welt):
    with acting_as(welt["anna"]):
        return AssetType.objects.create(user=welt["anna"], company=welt["erste"], name="Personas", sections=SECTIONS,
                                        questions=[{"id": "personas", "label": "Personas", "kind": "list", "required": True,
                                                    "section": "zg"},
                                                   {"id": "satz", "label": "Satz", "kind": "text", "section": "pos"}])


def test_liste_als_antwort(client, welt):
    kind = _list_type(welt)
    login(client, welt["anna"])
    response = baustein(client, welt, asset_type_id=str(kind.pk),
                        answers={"personas": ["Petra, 52", "  ", "Jens, 44" + "x" * 3000], "satz": ["eins", "zwei"]})
    assert response.status_code == 200, response.content
    row = response.json()[0]
    assert row["answers"]["personas"][0] == "Petra, 52" and len(row["answers"]["personas"]) == 2
    assert len(row["answers"]["personas"][1]) == 2000
    # Eine Liste an einer Textfrage bleibt erhalten - Zeile fuer Zeile.
    assert row["answers"]["satz"] == "eins\nzwei"
    # Text an einer Listenfrage (MCP, aeltere Antwort) wird eine Liste.
    patched = send(client, "patch", f"/api/db/projekte_assets?id=eq.{row['id']}",
                   {"answers": {"personas": "Anna\nBerta"}, "status": "done"})
    assert patched.status_code == 200, patched.content
    assert patched.json()[0]["answers"]["personas"] == ["Anna", "Berta"]
    # Eine leere Liste ist keine Antwort - Pflicht fehlt.
    assert send(client, "patch", f"/api/db/projekte_assets?id=eq.{row['id']}",
                {"answers": {"personas": []}}).status_code == 400


def test_liste_in_suche_und_mcp(welt):
    from . import mcp_tools
    from .search import search

    kind = _list_type(welt)
    with acting_as(welt["anna"]):
        Asset.objects.create(asset_type=kind, organization=welt["acme"], answers={"personas": ["Petra Bäckermeisterin"]})
    assert [h["href"].startswith("/projekte/bausteine/") for h in search(welt["anna"], "Bäckermeisterin", 10)] == [True]
    listed = mcp_tools.bausteine(welt["anna"], {"organization_id": str(welt["acme"].pk)})
    personas = next(t for t in listed["types"] if t["asset_type"]["name"] == "Personas")
    assert [s["id"] for s in personas["sections"]] == ["zg", "pos"]
    assert personas["questions"][0]["section"] == "zg" and personas["answers"] == {"personas": ["Petra Bäckermeisterin"]}
    with acting_as(welt["anna"]):
        out = mcp_tools.speichern(welt["anna"], {"organization_id": str(welt["acme"].pk), "asset_type_id": str(kind.pk),
                                                 "answers": {"personas": ["Petra", "Jens"]}, "done": True})
    assert out["answers"]["personas"] == ["Petra", "Jens"] and out["state"] == "ready"


def test_sicherung_ohne_bereiche_bekommt_einen(welt):
    from .backup_io import AssetsBackup

    row = {"id": "5b3a4c2e-0000-4000-8000-000000000001", "company_id": str(welt["erste"].pk), "name": "Alt",
           "questions": [{"id": "q", "label": "Frage"}]}
    with acting_as(welt["chef"]):
        AssetsBackup().restore(welt["chef"], {"projekte_asset_types": [row]}, lambda name: b"", [])
    kind = AssetType.objects.get(pk=row["id"])
    assert kind.sections[0]["id"] == DEFAULT_SECTION and kind.questions[0]["section"] == DEFAULT_SECTION


def test_demo_thesis_in_bereichen():
    from .demo import THESIS_QUESTIONS, THESIS_SECTIONS

    questions, sections = clean_type(THESIS_QUESTIONS, THESIS_SECTIONS)
    assert len(sections) >= 3 and 8 <= len(questions) <= 12
    assert {q["section"] for q in questions} == {s["id"] for s in sections}
    assert any(q["kind"] == "list" for q in questions)
