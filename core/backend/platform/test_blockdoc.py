"""Dokumente des Blockeditors am Server: pruefen, anheben, Text, Medien (`platform/blockdoc.py`)."""

import pytest

from core.backend import registry
from core.backend.database.errors import DataRuleError
from core.backend.platform import blockdoc
from core.backend.registry import RegistryError


def doc(*blocks, version=1):
    return {"schemaVersion": version, "content": list(blocks)}


def para(text, id="b1"):
    return {"id": id, "type": "paragraph", "text": text}


def link(href):
    return para([{"text": "hier", "marks": ["link"], "href": href}])


def test_ein_gueltiges_dokument_kommt_bereinigt_zurueck():
    result = blockdoc.validate(doc(
        {"id": "a", "type": "heading", "attrs": {"level": 3, "farbe": "rot"}, "text": [{"text": "Titel", "x": 1}]},
        {"id": "b", "type": "todo", "attrs": {"checked": 1}, "text": [{"text": "Aufgabe", "marks": ["italic", "bold"]}]},
        {"id": "c", "type": "divider", "text": [{"text": "weg"}]},
    ))
    assert result == doc(
        {"id": "a", "type": "heading", "attrs": {"level": 3}, "text": [{"text": "Titel"}]},
        {"id": "b", "type": "todo", "attrs": {"checked": True}, "text": [{"text": "Aufgabe", "marks": ["bold", "italic"]}]},
        {"id": "c", "type": "divider"},
    )


def test_text_als_zeichenkette_wird_ein_abschnitt():
    assert blockdoc.validate(doc(para("Hallo")))["content"][0]["text"] == [{"text": "Hallo"}]


@pytest.mark.parametrize("href", [
    "javascript:alert(1)", "JAVASCRIPT:alert(1)", "java\tscript:alert(1)", "data:text/html,x",
    "//evil.example", "/\\evil.example", "vbscript:x", "https://", "",
])
def test_links_nur_wie_safehref(href):
    with pytest.raises(DataRuleError):
        blockdoc.validate(doc(link(href)))


@pytest.mark.parametrize("href, stored", [
    ("https://example.org/a?b=1", "https://example.org/a?b=1"),
    ("mailto:info@example.org", "mailto:info@example.org"),
    ("tel:+4930123", "tel:+4930123"),
    ("/learn/lektion/1", "/learn/lektion/1"),
    ("example.org/kontakt", "https://example.org/kontakt"),
])
def test_erlaubte_links(href, stored):
    assert blockdoc.validate(doc(link(href)))["content"][0]["text"][0]["href"] == stored


def test_knopf_mit_javascript_wird_abgelehnt():
    with pytest.raises(DataRuleError):
        blockdoc.validate(doc({"id": "k", "type": "button", "attrs": {"href": "javascript:x"}, "text": "Los"}))


@pytest.mark.parametrize("block", [
    {"id": "a", "type": "paragraph", "text": [{"text": "x", "marks": ["script"]}]},
    {"id": "a", "type": "paragraph", "text": [{"marks": ["bold"]}]},
    {"id": "a", "type": "paragraph", "text": {"text": "x"}},
    {"id": "a", "type": "heading", "attrs": {"level": 7}, "text": "x"},
    {"id": "a", "type": "heading", "attrs": {"level": True}, "text": "x"},
    {"id": "a", "type": "quote", "attrs": {"variant": "<b>"}, "text": "x"},
    {"id": "a", "type": "Paragraph"},
    {"id": "a", "type": "<script>"},
    {"id": "a b", "type": "paragraph"},
    {"id": "a", "type": "paragraph", "attrs": []},
    {"id": "a", "type": "image", "attrs": {"media": "../../etc/passwd"}},
    {"id": "a", "type": "image", "attrs": {"media": "m1", "alt": "x" * 501}},
    {"id": "a", "type": "file", "attrs": {"media": "m1", "name": "x" * 501}},
    {"id": "a", "type": "file", "attrs": {"media": "m1", "name": ["a"]}},
    "kein Block",
])
def test_boese_bloecke_werden_abgelehnt(block):
    with pytest.raises(DataRuleError):
        blockdoc.validate(doc(block))


@pytest.mark.parametrize("value", [None, [], "x", {"content": "x", "schemaVersion": 1}, {"content": []},
                                   {"content": [], "schemaVersion": "1"}, {"content": [], "schemaVersion": 0}])
def test_kein_dokument(value):
    with pytest.raises(DataRuleError):
        blockdoc.validate(value)


def test_neuere_fassung_laesst_sich_nicht_speichern():
    with pytest.raises(DataRuleError, match="neueren Fassung"):
        blockdoc.validate(doc(para("x"), version=blockdoc.SCHEMA_VERSION + 1))


def test_grenzen():
    with pytest.raises(DataRuleError, match="zu groß"):
        blockdoc.validate(doc(para("x" * (blockdoc.LIMITS["bytes"] + 1))))
    with pytest.raises(DataRuleError, match="zu viele Blöcke"):
        blockdoc.validate(doc(*[{"id": f"b{i}", "type": "divider"} for i in range(blockdoc.LIMITS["blocks"] + 1)]))
    with pytest.raises(DataRuleError, match="zu lang"):
        blockdoc.validate(doc(para("x" * (blockdoc.LIMITS["chars"] + 1))))
    with pytest.raises(DataRuleError, match="zu viele Abschnitte"):
        blockdoc.validate(doc(para([{"text": "x"}] * (blockdoc.LIMITS["spans"] + 1))))
    with pytest.raises(DataRuleError):
        blockdoc.validate(doc(para("x", id="a" * (blockdoc.LIMITS["key"] + 1))))


def test_nicht_als_json_darstellbar():
    with pytest.raises(DataRuleError, match="kein gültiges JSON"):
        blockdoc.validate(doc(para([{"text": object()}])))


def test_fehlende_und_doppelte_kennungen_werden_neu_vergeben():
    result = blockdoc.validate(doc(para("a", id="x"), para("b", id="x"), {"type": "divider"}))
    ids = [block["id"] for block in result["content"]]
    assert ids[0] == "x" and len(set(ids)) == 3


def test_unbekannte_bloecke_bleiben_unveraendert():
    fremd = {"id": "q", "type": "learn.quiz", "attrs": {"fragen": [{"a": 1}]}, "weiteres": True}
    assert blockdoc.validate(doc(fremd))["content"] == [fremd]


def test_der_block_eines_moduls_prueft_seine_einstellungen(monkeypatch):
    def check(attrs):
        if not isinstance(attrs.get("punkte"), int):
            raise DataRuleError("Punkte fehlen.")
        return {"punkte": attrs["punkte"]}

    monkeypatch.setattr(registry, "BLOCKS", {})
    registry.register_block("core.probe", module="core", check=check, text=True, media=("bild",))
    result = blockdoc.validate(doc({"id": "q", "type": "core.probe", "attrs": {"punkte": 3, "x": 1}, "text": "Frage"}))
    assert result["content"] == [{"id": "q", "type": "core.probe", "attrs": {"punkte": 3}, "text": [{"text": "Frage"}]}]
    with pytest.raises(DataRuleError, match="Punkte"):
        blockdoc.validate(doc({"id": "q", "type": "core.probe", "attrs": {}}))
    assert blockdoc.media_ids(doc({"id": "q", "type": "core.probe", "attrs": {"bild": "m9"}})) == {"m9"}


def test_block_eines_abgeschalteten_moduls_bleibt_unberuehrt(monkeypatch):
    from core.backend.registry import state

    monkeypatch.setattr(registry, "BLOCKS", {})
    registry.register_block("learn.quiz", module="learn", check=lambda attrs: {})
    monkeypatch.setattr(state, "is_enabled", lambda module: module != "learn")
    block = {"id": "q", "type": "learn.quiz", "attrs": {"fragen": [1, 2]}}
    assert blockdoc.validate(doc(block))["content"] == [block]


def test_anmelden_nur_mit_praefix_und_einmal(monkeypatch):
    monkeypatch.setattr(registry, "BLOCKS", {})
    with pytest.raises(RegistryError):
        registry.register_block("quiz", module="learn", check=dict)
    registry.register_block("learn.quiz", module="learn", check=dict)
    with pytest.raises(RegistryError):
        registry.register_block("learn.quiz", module="learn", check=dict)
    with pytest.raises(RegistryError):
        registry.register_block("learn.karte", module="learn", check=None)


def test_text_und_medien():
    stored = blockdoc.validate(doc(
        {"id": "h", "type": "heading", "text": "Einleitung"},
        para([{"text": "Siehe "}, {"text": "Handbuch", "marks": ["link"], "href": "https://example.org"}], id="p"),
        {"id": "i", "type": "image", "attrs": {"media": "m1", "alt": "Schaltplan"}},
        {"id": "v", "type": "video", "attrs": {"media": "m2", "poster": "m3"}},
        {"id": "d", "type": "divider"},
    ))
    assert blockdoc.plain_text(stored) == "Einleitung\nSiehe Handbuch\nSchaltplan"
    assert blockdoc.media_ids(stored) == {"m1", "m2", "m3"}
    assert blockdoc.plain_text(None) == "" and blockdoc.media_ids({"content": "x"}) == set()


def test_datei_behaelt_ihren_namen_und_sonst_nichts():
    stored = blockdoc.validate(doc({"id": "f", "type": "file", "attrs": {"media": "m1", "name": "Plan.pdf", "src": "x"}}))
    assert stored["content"][0]["attrs"] == {"media": "m1", "name": "Plan.pdf"}
