"""
Regeln ohne Code (Core 1.3.4, Stufe 3) - der Parser und die Bedingungen, ohne Datenbank.

Die gemeinsamen Faelle (`core/frontend/api/customRules.cases.json`) prueft auch der Browser
(`customRules.test.ts`): beide Seiten muessen dasselbe ergeben.
"""

import json
import time
from pathlib import Path

import pytest

from core.backend.database import custom_rules
from core.backend.database.custom_rules import RuleError, compile_formula, evaluate, matches

CASES = json.loads((Path(__file__).resolve().parents[2] / "frontend" / "api" / "customRules.cases.json")
                   .read_text(encoding="utf-8"))
TYPES = CASES["types"]


def source_of(case: dict) -> str:
    if "repeat" in case:
        prefix, count, suffix = case["repeat"]
        return prefix * count + suffix
    return case["formula"]


@pytest.mark.parametrize("case", CASES["conditions"], ids=lambda c: json.dumps(c["condition"])[:60])
def test_gemeinsame_bedingungen(case):
    assert matches(case["condition"], case["record"], TYPES) is case["result"]


@pytest.mark.parametrize("case", CASES["formulas"], ids=lambda c: source_of(c)[:40])
def test_gemeinsame_ausdruecke(case):
    source = source_of(case)
    if "error" in case:
        with pytest.raises(RuleError) as caught:
            compile_formula(source, TYPES)
        assert caught.value.code == case["error"]
    else:
        assert evaluate(compile_formula(source, TYPES), case["record"]) == case["result"]


# --- Sicherheit -------------------------------------------------------------------------------


def test_kein_eval_im_parser():
    """Der Parser baut nur Tupel; das Modul ruft kein eval, exec, compile, __import__ oder getattr."""
    import ast

    tree = ast.parse(Path(custom_rules.__file__).read_text(encoding="utf-8"))
    called = {node.func.id for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    assert not called & {"eval", "exec", "compile", "__import__", "getattr", "globals", "locals", "vars"}


def test_keine_seiteneffekte():
    """Ein Ausdruck liest die Zeile, aendert sie nie."""
    record = {"x_menge": 2, "x_name": "A"}
    before = dict(record)
    evaluate(compile_formula("concat(x_name, x_menge * 2)", TYPES), record)
    assert record == before


@pytest.mark.parametrize("source", [
    "(" * 5000 + "1" + ")" * 5000,
    "-" * 5000 + "1",
    "1+" * 5000 + "1",
    "concat(" * 300 + "1" + ")" * 300,
    "x" * 100000,
])
def test_grosse_eingaben_enden_schnell(source):
    """Tiefe, Laenge und Zahl der Bausteine sind begrenzt - kein RecursionError, keine lange Rechnung."""
    started = time.perf_counter()
    with pytest.raises(RuleError) as caught:
        compile_formula(source, TYPES)
    assert caught.value.code in ("too_long", "too_deep")
    assert time.perf_counter() - started < 0.5


def test_text_im_ergebnis_ist_begrenzt():
    record = {"x_name": "a" * 9000}
    value = evaluate(compile_formula("concat(x_name, x_name, x_name)", TYPES), record)
    assert len(value) == custom_rules.LIMITS["text_result"]


# --- Bedingungen pruefen ----------------------------------------------------------------------


def test_bedingung_wird_gesaeubert():
    cleaned = custom_rules.clean_condition(
        {"match": "any", "items": [{"field": "x_menge", "op": "gt", "value": "5", "extra": 1},
                                   {"field": "x_name", "op": "empty", "value": "weg"}]}, TYPES)
    assert cleaned == {"match": "any", "items": [{"field": "x_menge", "op": "gt", "value": 5},
                                                 {"field": "x_name", "op": "empty"}]}
    assert custom_rules.clean_condition({"match": "all", "items": []}, TYPES) is None


@pytest.mark.parametrize("raw", [
    "status == 'done'",
    {"match": "some", "items": [{"field": "status", "op": "eq", "value": "x"}]},
    {"match": "all", "items": [{"field": "x_weg", "op": "eq", "value": "x"}]},
    {"match": "all", "items": [{"field": "status", "op": "like", "value": "x"}]},
    {"match": "all", "items": [{"field": "status", "op": "gt", "value": "x"}]},
    {"match": "all", "items": [{"field": "x_menge", "op": "contains", "value": "1"}]},
    {"match": "all", "items": [{"field": "x_menge", "op": "eq", "value": "viel"}]},
    {"match": "all", "items": [{"field": "x_start", "op": "eq", "value": "morgen"}]},
    {"match": "all", "items": [{"field": "x_eilt", "op": "eq", "value": "ja"}]},
    {"match": "all", "items": [{"field": "status", "op": "eq", "value": ""}]},
    {"match": "all", "items": [{"field": "status", "op": "eq", "value": "x" * 201}]},
    {"match": "all", "items": [{"field": "status", "op": "empty"}] * 21},
])
def test_falsche_bedingungen(raw):
    with pytest.raises(RuleError):
        custom_rules.clean_condition(raw, TYPES)


def test_feld_nennt_sich_nicht_selbst():
    with pytest.raises(RuleError):
        custom_rules.clean_condition({"match": "all", "items": [{"field": "x_name", "op": "empty"}]}, TYPES,
                                     own="x_name")


def test_riesige_ganzzahl_ist_keine_zahl():
    """Eine Ganzzahl jenseits von float ist keine Zahl - kein OverflowError (500)."""
    assert custom_rules.as_number(10 ** 400) is None
    assert custom_rules.normalize(10 ** 400, "number") is None
    with pytest.raises(RuleError):
        custom_rules.clean_condition({"match": "all", "items": [{"field": "x_menge", "op": "eq", "value": 10 ** 400}]},
                                     TYPES)
