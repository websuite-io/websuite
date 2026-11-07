"""
Regeln ohne Code (Core 1.3.4, Stufe 3) - Bedingungen und berechnete Werte an Zusatzfeldern.

Rein, ohne Datenbank: `custom_fields.py` liest Felder und Werte und ruft hier nur aus. Dieselbe
Logik steht im Browser (`core/frontend/api/customRules.ts`); die gemeinsamen Testfaelle
(`core/frontend/api/customRules.cases.json`) pruefen beide - sonst zeigte das Formular ein Feld,
das der Server anders bewertet.

**Bedingung** - strukturierte Daten, kein Code:

    {"match": "all" | "any", "items": [{"field": "x_art" | "status", "op": "eq", "value": "b2b"}, …]}

Operatoren: `eq` (=), `neq` (≠), `empty` (leer), `not_empty` (nicht leer), `gt` (>), `lt` (<),
`contains` (enthaelt, ohne Gross/Klein). `gt`/`lt` nur bei Zahl und Datum, `contains` nur bei Text.
Felder: die Zusatzfelder der Tabelle und die Spalten, die das Modul freigibt (`Table.rule_columns`).

**Berechneter Wert** - ein Ausdruck aus festen Bausteinen, gelesen von einem kleinen eigenen
Parser (rekursiver Abstieg). Nie `eval`, nie `compile`: der Ausdruck wird zu einem Baum aus Tupeln,
und ausgewertet wird nur, was dieser Baum an festen Faellen kennt. Grammatik:

    formel   = ausdruck
    ausdruck = term { ("+" | "-") term }
    term     = unaer { ("*" | "/" | "×" | "÷") unaer }
    unaer    = "-" unaer | atom
    atom     = ZAHL | TEXT | NAME | FUNKTION "(" [ ausdruck { "," ausdruck } ] ")" | "(" ausdruck ")"
    ZAHL     = Ziffern [ "." Ziffern ]           (hoechstens 20 Zeichen)
    TEXT     = '"' … '"' | "'" … "'"             (ohne Escapes, ohne Zeilenumbruch, hoechstens 200)
    NAME     = [a-z_][a-z0-9_]*                   (ein Feld der Tabelle)

Funktionen: `round(zahl[, stellen 0–6])`, `abs(zahl)`, `min(…)`, `max(…)`, `add_days(datum, tage)`,
`days_between(von, bis)`, `concat(…)`. Operatoren mit Datum: `datum + tage`, `datum - tage`,
`datum - datum` (Tage). Typen werden beim Speichern der Definition geprueft (`compile_formula`).

**Grenzen gegen Missbrauch** (ein Admin schreibt den Ausdruck, aber jedes Speichern rechnet ihn):
hoechstens 500 Zeichen, 200 Bausteine, Tiefe 20, 20 Argumente, 20 Bedingungen; Text im Ergebnis
hoechstens 10 000 Zeichen. Leere Werte machen eine Rechnung leer (`None`), Teilen durch 0 auch.
"""

from __future__ import annotations

import math
import re
from datetime import date

from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr

OPS = ("eq", "neq", "empty", "not_empty", "gt", "lt", "contains")
MATCH = ("all", "any")

LIMITS = {
    "conditions": 20,
    "condition_text": 200,
    "formula": 500,
    "tokens": 200,
    "depth": 20,
    "args": 20,
    "number_literal": 20,
    "text_literal": 200,
    "text_result": 10000,
    "number": 1e15,
    "days": 3_000_000,
}

#: Art eines Felds -> Typ in Regeln. Verweis und Auswahl sind Text (ihr gespeicherter Wert).
TYPE_OF_KIND = {"text": "text", "longtext": "text", "choice": "text", "reference": "text",
                "number": "number", "date": "date", "boolean": "boolean"}

#: Funktion -> (kleinste, groesste Zahl der Argumente).
FUNCTIONS = {
    "round": (1, 2),
    "abs": (1, 1),
    "min": (1, LIMITS["args"]),
    "max": (1, LIMITS["args"]),
    "add_days": (2, 2),
    "days_between": (2, 2),
    "concat": (1, LIMITS["args"]),
}

NUMBER_TEXT = re.compile(r"^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$")
ISO_DATE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")


class RuleError(DataRuleError):
    """Ein Fehler in einer Regel - mit Kennung (`code`) fuer die gemeinsamen Testfaelle."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


# --- Werte -------------------------------------------------------------------------------------


def empty(value) -> bool:
    """Leer: nichts oder Text aus Leerzeichen. `False` und `0` sind Werte."""
    return value is None or (isinstance(value, str) and not value.strip())


def as_number(value):
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        try:
            number = float(value)
        except OverflowError:  # eine Ganzzahl jenseits von float
            return None
    elif isinstance(value, str):
        text = value.strip().replace(",", ".", 1)
        # Nur eine Zahl - `float()` naehme auch `inf`, `1_000` oder Ziffern anderer Schriften.
        if not NUMBER_TEXT.match(text):
            return None
        number = float(text)
    else:
        return None
    return number if math.isfinite(number) else None


def as_date(value):
    """Ein Datum als Zahl der Tage (proleptisch gregorianisch, 0001-01-01 = 1) - oder `None`."""
    if isinstance(value, date):
        return value.toordinal()
    if not isinstance(value, str) or not ISO_DATE.match(value[:10]):
        return None
    try:
        return date.fromisoformat(value[:10]).toordinal()
    except ValueError:
        return None


def date_text(days) -> str | None:
    if days is None or not 1 <= days <= date(9999, 12, 31).toordinal():
        return None
    return date.fromordinal(int(days)).isoformat()


def normalize(value, kind_type: str):
    """Ein Wert der Zeile in der Form, in der Regeln ihn vergleichen."""
    if empty(value):
        return None
    if kind_type == "number":
        return as_number(value)
    if kind_type == "date":
        days = as_date(value)
        return date_text(days) if days is not None else None
    if kind_type == "boolean":
        return value if isinstance(value, bool) else None
    return value if isinstance(value, str) else str(value)


def round_half_away(value: float, digits: int) -> float:
    """Runden wie in der Schule (0,5 nach oben, vom Nullpunkt weg) - im Browser gleich gerechnet."""
    factor = float(10 ** digits)
    rounded = math.floor(abs(value) * factor + 0.5) / factor
    return -rounded if value < 0 else rounded


def number_text(value: float) -> str:
    """Eine Zahl als Text - hoechstens 6 Nachkommastellen, ohne Nullen am Ende; im Browser gleich."""
    if abs(value) >= 1e9:
        return str(int(round_half_away(value, 0)))
    scaled = math.floor(abs(value) * 1e6 + 0.5)
    whole, fraction = int(scaled // 1_000_000), int(scaled % 1_000_000)
    sign = "-" if value < 0 and scaled else ""
    text = f"{sign}{whole}"
    if fraction:
        text += "." + f"{fraction:06d}".rstrip("0")
    return text


# --- Bedingungen -------------------------------------------------------------------------------


def clean_condition(raw, types: dict, *, own: str | None = None):
    """
    Eine Bedingung pruefen und in die gespeicherte Form bringen - `None`, wenn sie keine Zeilen hat.
    `types`: Feld -> Typ (`TYPE_OF_KIND`), `own`: das Feld selbst (darf sich nicht selbst nennen).
    """
    if raw in (None, "", {}):
        return None
    if not isinstance(raw, dict):
        raise RuleError("condition", tr("Eine Bedingung ist ein Objekt mit match und items."))
    match = raw.get("match", "all")
    items = raw.get("items")
    if match not in MATCH:
        raise RuleError("condition", tr("match ist all oder any."))
    if items in (None, []):
        return None
    if not isinstance(items, list):
        raise RuleError("condition", tr("Eine Bedingung ist ein Objekt mit match und items."))
    if len(items) > LIMITS["conditions"]:
        raise RuleError("condition", tr("Höchstens {max} Zeilen je Bedingung.", max=LIMITS["conditions"]))
    out = []
    for item in items:
        if not isinstance(item, dict):
            raise RuleError("condition", tr("Eine Bedingung ist ein Objekt mit match und items."))
        field, op = item.get("field"), item.get("op")
        if not isinstance(field, str) or field not in types or field == own:
            raise RuleError("unknown_field", tr("Die Bedingung nennt ein unbekanntes Feld: {field}.", field=repr(field)))
        if op not in OPS:
            raise RuleError("condition", tr("Unbekannter Vergleich {op}.", op=repr(op)))
        kind_type = types[field]
        if op in ("gt", "lt") and kind_type not in ("number", "date"):
            raise RuleError("type", tr("> und < gehen nur bei Zahl und Datum ({field}).", field=field))
        if op == "contains" and kind_type != "text":
            raise RuleError("type", tr("„enthält“ geht nur bei Text ({field}).", field=field))
        entry = {"field": field, "op": op}
        if op not in ("empty", "not_empty"):
            entry["value"] = clean_condition_value(item.get("value"), kind_type, field)
        out.append(entry)
    return {"match": match, "items": out}


def clean_condition_value(value, kind_type: str, field: str):
    if kind_type == "number":
        number = as_number(value)
        if number is None or abs(number) > LIMITS["number"]:
            raise RuleError("type", tr("Der Wert für {field} muss eine Zahl sein.", field=field))
        return int(number) if number.is_integer() else number
    if kind_type == "date":
        days = as_date(value) if isinstance(value, str) else None
        if days is None:
            raise RuleError("type", tr("Der Wert für {field} muss ein Datum sein (JJJJ-MM-TT).", field=field))
        return date_text(days)
    if kind_type == "boolean":
        if not isinstance(value, bool):
            raise RuleError("type", tr("Der Wert für {field} ist ja oder nein.", field=field))
        return value
    if not isinstance(value, str) or not value.strip():
        raise RuleError("type", tr("Der Wert für {field} fehlt.", field=field))
    if len(value) > LIMITS["condition_text"]:
        raise RuleError("type", tr("Der Wert für {field} ist zu lang (höchstens {max} Zeichen).", field=field,
                                   max=LIMITS["condition_text"]))
    return value


def matches(condition, record: dict, types: dict) -> bool:
    """Trifft die Bedingung auf die Zeile zu? Ohne Bedingung: nein. Ein unbekanntes Feld ist leer."""
    if not condition or not condition.get("items"):
        return False
    results = (test_item(item, record, types) for item in condition["items"])
    return any(results) if condition.get("match") == "any" else all(results)


def test_item(item: dict, record: dict, types: dict) -> bool:
    kind_type = types.get(item.get("field"), "text")
    value = normalize(record.get(item.get("field")), kind_type)
    op = item.get("op")
    if op == "empty":
        return value is None
    if op == "not_empty":
        return value is not None
    if op == "neq":
        return not _equal(value, item.get("value"), kind_type)
    if op == "eq":
        return _equal(value, item.get("value"), kind_type)
    if value is None:
        return False
    if op in ("gt", "lt"):
        if kind_type == "number":
            other = as_number(item.get("value"))
            left = value
        elif kind_type == "date":
            other, left = as_date(item.get("value")), as_date(value)
        else:
            return False
        if other is None or left is None:
            return False
        return left > other if op == "gt" else left < other
    if op == "contains":
        return isinstance(value, str) and str(item.get("value") or "").lower() in value.lower()
    return False


def _equal(value, expected, kind_type: str) -> bool:
    if value is None:
        return False
    if kind_type == "number":
        return value == as_number(expected)
    if kind_type == "date":
        return value == normalize(expected, "date")
    if kind_type == "boolean":
        return value is expected
    return value == expected


# --- Ausdruck: Zerlegen ------------------------------------------------------------------------

TOKEN = re.compile(r"""
    (?P<space>[ \t\r\n]+)
  | (?P<number>[0-9]+(?:\.[0-9]+)?)
  | (?P<text>"[^"\n]*"|'[^'\n]*')
  | (?P<name>[a-z_][a-z0-9_]*)
  | (?P<op>[-+*/×÷(),])
""", re.VERBOSE)

OPERATOR_ALIASES = {"×": "*", "÷": "/"}


def tokenize(source: str) -> list[tuple[str, str]]:
    if not isinstance(source, str):
        raise RuleError("syntax", tr("Der Ausdruck ist Text."))
    if len(source) > LIMITS["formula"]:
        raise RuleError("too_long", tr("Der Ausdruck ist zu lang (höchstens {max} Zeichen).", max=LIMITS["formula"]))
    tokens, position = [], 0
    while position < len(source):
        found = TOKEN.match(source, position)
        if found is None:
            raise RuleError("syntax", tr("Unerwartetes Zeichen an Stelle {position}.", position=position + 1))
        position = found.end()
        kind = found.lastgroup
        value = found.group()
        if kind == "space":
            continue
        if kind == "number" and len(value) > LIMITS["number_literal"]:
            raise RuleError("too_long", tr("Die Zahl an Stelle {position} ist zu lang.", position=found.start() + 1))
        if kind == "text":
            value = value[1:-1]
            if len(value) > LIMITS["text_literal"]:
                raise RuleError("too_long", tr("Der Text an Stelle {position} ist zu lang.", position=found.start() + 1))
        if kind == "op":
            value = OPERATOR_ALIASES.get(value, value)
        tokens.append((kind, value))
        if len(tokens) > LIMITS["tokens"]:
            raise RuleError("too_long", tr("Der Ausdruck hat zu viele Bausteine (höchstens {max}).",
                                           max=LIMITS["tokens"]))
    if not tokens:
        raise RuleError("syntax", tr("Der Ausdruck ist leer."))
    return tokens


class _Parser:
    """Rekursiver Abstieg ueber die Bausteine - jeder Schritt prueft die Tiefe."""

    def __init__(self, tokens, types: dict):
        self.tokens = tokens
        self.index = 0
        self.types = types

    def peek(self):
        return self.tokens[self.index] if self.index < len(self.tokens) else (None, None)

    def take(self):
        token = self.peek()
        self.index += 1
        return token

    def expect(self, value: str):
        kind, found = self.take()
        if kind != "op" or found != value:
            raise RuleError("syntax", tr("Erwartet wird „{expected}“.", expected=value))

    def guard(self, depth: int):
        if depth > LIMITS["depth"]:
            raise RuleError("too_deep", tr("Der Ausdruck ist zu tief verschachtelt (höchstens {max}).",
                                           max=LIMITS["depth"]))

    def expression(self, depth: int):
        """`depth` ist die Verschachtelung: Klammern, Argumente, Minus vor Minus."""
        self.guard(depth)
        node = self.term(depth)
        while self.peek() in (("op", "+"), ("op", "-")):
            _, operator = self.take()
            node = binary(operator, node, self.term(depth))
        return node

    def term(self, depth: int):
        node = self.unary(depth)
        while self.peek() in (("op", "*"), ("op", "/")):
            _, operator = self.take()
            node = binary(operator, node, self.unary(depth))
        return node

    def unary(self, depth: int):
        if self.peek() == ("op", "-"):
            self.take()
            self.guard(depth + 1)
            operand = self.unary(depth + 1)
            if operand[1] != "number":
                raise RuleError("type", tr("Minus vor einem Wert geht nur bei Zahlen."))
            return ("neg", "number", operand)
        return self.atom(depth)

    def atom(self, depth: int):
        kind, value = self.take()
        if kind == "number":
            return ("num", "number", float(value))
        if kind == "text":
            return ("str", "text", value)
        if kind == "op" and value == "(":
            node = self.expression(depth + 1)
            self.expect(")")
            return node
        if kind == "name":
            if self.peek() == ("op", "("):
                return self.call(value, depth + 1)
            if value not in self.types:
                raise RuleError("unknown_field", tr("Unbekanntes Feld {name} im Ausdruck.", name=value))
            kind_type = self.types[value]
            if kind_type == "boolean":
                raise RuleError("type", tr("Ja/Nein-Felder gehen nicht in einen Ausdruck ({name}).", name=value))
            return ("field", kind_type, value)
        if kind is None:
            raise RuleError("syntax", tr("Der Ausdruck endet zu früh."))
        raise RuleError("syntax", tr("Unerwartet: „{token}“.", token=value))

    def call(self, name: str, depth: int):
        if name not in FUNCTIONS:
            raise RuleError("unknown_function", tr("Unbekannte Funktion {name}.", name=name))
        self.expect("(")
        args = []
        if self.peek() != ("op", ")"):
            args.append(self.expression(depth))
            while self.peek() == ("op", ","):
                self.take()
                args.append(self.expression(depth))
                if len(args) > LIMITS["args"]:
                    raise RuleError("arity", tr("Zu viele Argumente für {name}.", name=name))
        self.expect(")")
        low, high = FUNCTIONS[name]
        if not low <= len(args) <= high:
            raise RuleError("arity", tr("{name} braucht {low} bis {high} Argumente.", name=name, low=low, high=high))
        return ("call", function_type(name, args), name, tuple(args))


def binary(operator: str, left, right):
    """Ein Rechenzeichen mit Typpruefung: Zahl mit Zahl, Datum plus/minus Tage, Datum minus Datum."""
    types = (left[1], right[1])
    if types == ("number", "number"):
        result = "number"
    elif operator in ("+", "-") and types == ("date", "number"):
        result = "date"
    elif operator == "-" and types == ("date", "date"):
        result = "number"
    else:
        raise RuleError("type", tr("{operator} passt nicht zu diesen Werten.", operator=operator))
    return ("bin", result, operator, left, right)


def function_type(name: str, args) -> str:
    def need(index: int, expected: str):
        if args[index][1] != expected:
            raise RuleError("type", tr("{name}: Argument {position} muss {expected} sein.", name=name,
                                       position=index + 1, expected=type_label(expected)))

    if name in ("round", "abs", "min", "max"):
        for index in range(len(args)):
            need(index, "number")
        return "number"
    if name == "add_days":
        need(0, "date")
        need(1, "number")
        return "date"
    if name == "days_between":
        need(0, "date")
        need(1, "date")
        return "number"
    return "text"  # concat nimmt alles


def type_label(kind_type: str) -> str:
    return {"number": tr("eine Zahl"), "date": tr("ein Datum"), "text": tr("Text")}.get(kind_type, kind_type)


def compile_formula(source: str, types: dict):
    """Einen Ausdruck lesen und Typen pruefen - der Baum, oder `RuleError`."""
    parser = _Parser(tokenize(source), types)
    node = parser.expression(0)
    if parser.index != len(parser.tokens):
        raise RuleError("syntax", tr("Unerwartet: „{token}“.", token=parser.peek()[1]))
    return node


def fields_of(node) -> set[str]:
    """Die Felder, die ein Baum liest."""
    if node[0] == "field":
        return {node[2]}
    if node[0] == "neg":
        return fields_of(node[2])
    if node[0] == "bin":
        return fields_of(node[3]) | fields_of(node[4])
    if node[0] == "call":
        out: set[str] = set()
        for arg in node[3]:
            out |= fields_of(arg)
        return out
    return set()


# --- Ausdruck: Rechnen -------------------------------------------------------------------------


def evaluate(node, record: dict):
    """Den Baum ueber einer Zeile ausrechnen - Zahl, Datum (`JJJJ-MM-TT`), Text oder `None`."""
    value = _value(node, record)
    if node[1] == "date":
        return date_text(value)
    if node[1] == "number":
        return _finite(value)
    if value is not None and len(value) > LIMITS["text_result"]:
        value = value[:LIMITS["text_result"]]
    return value


def _finite(value):
    if value is None or not math.isfinite(value) or abs(value) > LIMITS["number"]:
        return None
    return value


def _value(node, record: dict):
    """Zahl als float, Datum als Tageszahl, Text als str; `None` fuer leer."""
    tag = node[0]
    if tag == "num":
        return node[2]
    if tag == "str":
        return node[2]
    if tag == "field":
        raw = record.get(node[2])
        if empty(raw):
            return None
        if node[1] == "number":
            return as_number(raw)
        if node[1] == "date":
            return as_date(raw)
        return raw if isinstance(raw, str) else str(raw)
    if tag == "neg":
        value = _value(node[2], record)
        return None if value is None else -value
    if tag == "bin":
        return _binary(node, record)
    return _call(node, record)


def _binary(node, record: dict):
    _, result, operator, left_node, right_node = node
    left, right = _value(left_node, record), _value(right_node, record)
    if left is None or right is None:
        return None
    if left_node[1] == "date" and right_node[1] == "number":
        days = _whole(right)
        if days is None:
            return None
        return _in_range(left + days if operator == "+" else left - days)
    if operator == "+":
        out = left + right
    elif operator == "-":
        out = float(left - right)
    elif operator == "*":
        out = left * right
    else:
        if right == 0:
            return None
        out = left / right
    return _finite(out)


def _whole(value):
    if value is None or not math.isfinite(value) or abs(value) > LIMITS["days"]:
        return None
    return int(round_half_away(value, 0))


def _in_range(days):
    return days if 1 <= days <= date(9999, 12, 31).toordinal() else None


def _call(node, record: dict):
    _, _, name, args = node
    values = [_value(arg, record) for arg in args]
    if name == "concat":
        parts = []
        for arg, value in zip(args, values):
            if value is None:
                continue
            if arg[1] == "number":
                parts.append(number_text(value))
            elif arg[1] == "date":
                parts.append(date_text(value) or "")
            else:
                parts.append(value)
            if sum(len(p) for p in parts) > LIMITS["text_result"]:
                break
        return "".join(parts)
    if any(value is None for value in values):
        return None
    if name == "round":
        digits = 0
        if len(values) == 2:
            digits = _whole(values[1])
            if digits is None or not 0 <= digits <= 6:
                return None
        return _finite(round_half_away(values[0], digits))
    if name == "abs":
        return abs(values[0])
    if name == "min":
        return min(values)
    if name == "max":
        return max(values)
    if name == "add_days":
        days = _whole(values[1])
        return None if days is None else _in_range(values[0] + days)
    if name == "days_between":
        return float(values[1] - values[0])
    return None


def formula_value(source: str, types: dict, record: dict):
    """Ausrechnen, ohne zu werfen: ein Ausdruck, der nicht mehr passt (Feld geloescht), ist leer."""
    try:
        return evaluate(compile_formula(source, types), record)
    except RuleError:
        return None
