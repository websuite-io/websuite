"""
Tabellen lesen und schreiben - CSV, Excel (xlsx) und vCard, nur mit der Standardbibliothek (Core 1.3.8).

Fuer den Import (`imports.py`) und den Export einer Liste (`list_export.py`). Kein `openpyxl`: eine
xlsx ist ein ZIP mit XML, und wir brauchen davon nur Zellen als Text. Gelesen wird **ohne XML-Parser**
(wie `docx_text` in `documents.py`) - keine Entitaeten, keine DTD, also nichts, was sich aufblaehen
liesse; dazu Grenzen beim Entpacken (Groesse je Eintrag, Zahl der Zeilen und Spalten).

    headers, rows = read_table("kunden.xlsx", data)     # [str], [[str, ...], ...]
    data = write_xlsx(["Name", "Ort"], [["Acme", "Berlin"]])

- **CSV:** Kodierung UTF-8 (mit oder ohne BOM), sonst Windows-1252; Trennzeichen `;`, `,` oder Tab,
  erkannt an der ersten Zeile. Geschrieben mit `;` und BOM - so oeffnet Excel sie in Deutschland richtig.
- **xlsx:** das erste Blatt; Zahlen und Text als Text, Wahrheitswerte als `TRUE`/`FALSE`. Datumszellen
  kommen als Zahl (Excel zaehlt Tage) - ein Datum zum Importieren besser als Text in der Tabelle.
- **vCard (.vcf):** jede Karte eine Zeile mit festen Spalten (`VCARD_HEADERS`): Organisation, Name,
  Position, E-Mail, Telefon, Adresse, Website, Notiz.
- **Formeln beim Schreiben:** Text, der (auch nach Leerzeichen) mit `=`, `+`, `-`, `@` beginnt, bekommt
  ein `'` davor - eine Liste aus Daten soll beim Oeffnen nichts ausrechnen (CSV-Injection); in der CSV
  steht jede Zelle in Anfuehrungszeichen.
- **Ohne Parser, aber linear:** zerlegt wird mit `xml_scan.py` - fehlende Endtags machen die Zerlegung
  nicht quadratisch.
- **Rust (Core 1.3.10):** CSV, xlsx und vCard liest der Rust-Teil (`core/native/modulstack_safe/src/table.rs`),
  wenn er da ist - mit denselben Regeln; `test_tabular_native.py` vergleicht beide Fassungen.
"""

from __future__ import annotations

import csv
import html
import io
import re
import zipfile
from xml.sax.saxutils import escape

from . import xml_scan

#: Grenzen fuer eine Datei, die jemand hochlaedt.
MAX_ROWS = 10_000
MAX_COLUMNS = 100
MAX_CELL = 2_000
#: So gross darf ein entpackter Eintrag einer xlsx sein - ein ZIP kann sonst klein sein und riesig werden.
MAX_XML = 60 * 1024 * 1024
#: So viele geteilte Texte - mehr Zellen als `MAX_ROWS` x `MAX_COLUMNS` braucht keine Tabelle.
MAX_SHARED = MAX_ROWS * MAX_COLUMNS


class TableError(ValueError):
    """Die Datei laesst sich nicht als Tabelle lesen - der Satz geht an den Nutzer."""


def kind_of(name: str) -> str:
    lower = (name or "").lower()
    for ending, kind in ((".csv", "csv"), (".txt", "csv"), (".tsv", "csv"), (".xlsx", "xlsx"),
                         (".vcf", "vcard"), (".vcard", "vcard")):
        if lower.endswith(ending):
            return kind
    return ""


def read_table(name: str, data: bytes) -> tuple[list[str], list[list[str]]]:
    """Kopfzeile und Zeilen einer Datei - leere Zeilen fallen weg, jede Zeile so lang wie der Kopf."""
    from core.backend.i18n import tr

    kind = kind_of(name)
    if kind == "csv":
        table = _read_csv(data)
    elif kind == "xlsx":
        table = _read_xlsx(data)
    elif kind == "vcard":
        return _read_vcard(data)
    else:
        raise TableError(tr("Nur CSV, Excel (xlsx) oder vCard (vcf)."))
    table = [row for row in table if any(cell.strip() for cell in row)]
    if not table:
        raise TableError(tr("Die Datei ist leer."))
    headers = [cell.strip()[:120] for cell in table[0]][:MAX_COLUMNS]
    while headers and not headers[-1]:
        headers.pop()
    if not headers:
        raise TableError(tr("Die erste Zeile braucht die Namen der Spalten."))
    headers = [header or tr("Spalte {n}", n=index + 1) for index, header in enumerate(headers)]
    rows = table[1:]
    if len(rows) > MAX_ROWS:
        raise TableError(tr("Höchstens {max} Zeilen je Datei.", max=MAX_ROWS))
    width = len(headers)
    return headers, [[cell[:MAX_CELL] for cell in (row + [""] * width)[:width]] for row in rows]


# --- Rust ------------------------------------------------------------------------------------------


def _native_table(kind: str, data: bytes) -> list[list[str]] | None:
    """
    CSV oder xlsx mit dem Rust-Teil (`core/native/`, `table.rs`) - dieselben Regeln wie die
    Python-Fassung darunter, die bleibt, solange Rust neu ist (`MODULSTACK_NATIVE=0`). `None`, wenn es
    den Rust-Teil nicht gibt. Fehler kommen als Schluessel und werden hier der Satz an den Nutzer.
    """
    from core.backend import native
    from core.backend.i18n import tr

    module = native.module()
    if module is None:
        return None
    try:
        if kind == "csv":
            return module.read_csv(data, MAX_ROWS, MAX_COLUMNS)
        return module.read_xlsx(data, MAX_ROWS, MAX_COLUMNS, MAX_XML, MAX_SHARED)
    except native.error_type() as error:
        code = str(error)
        messages = {
            "rows": tr("Höchstens {max} Zeilen je Datei.", max=MAX_ROWS),
            "csv": tr("Die CSV-Datei lässt sich nicht lesen."),
            "xlsx_size": tr("Die Excel-Datei ist zu groß."),
            "xlsx": tr("Die Excel-Datei lässt sich nicht lesen."),
            "no_sheet": tr("In der Excel-Datei ist kein Blatt."),
        }
        fallback = messages["csv"] if kind == "csv" else messages["xlsx"]
        raise TableError(messages.get(code, fallback)) from None


# --- CSV ------------------------------------------------------------------------------------------


def _decode(data: bytes) -> str:
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1")


def _read_csv(data: bytes) -> list[list[str]]:
    rows = _native_table("csv", data)
    return rows if rows is not None else _read_csv_python(data)


def _read_csv_python(data: bytes) -> list[list[str]]:
    text = _decode(data)
    first = text.split("\n", 1)[0]
    delimiter = max((";", ",", "\t"), key=first.count)
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
    rows = []
    from core.backend.i18n import tr

    try:
        for row in reader:
            rows.append([cell.strip() for cell in row[:MAX_COLUMNS]])
            if len(rows) > MAX_ROWS + 1:
                raise TableError(tr("Höchstens {max} Zeilen je Datei.", max=MAX_ROWS))
    except csv.Error:
        # Ein Feld ueber der Grenze des Moduls `csv` oder ein Anfuehrungszeichen, das nie endet.
        raise TableError(tr("Die CSV-Datei lässt sich nicht lesen."))
    return rows


# --- xlsx -----------------------------------------------------------------------------------------

#: Zerlegt wird linear (`xml_scan.py`) - ein `(.*?)</row>` liefe bei fehlenden Endtags quadratisch.
RELATIONSHIP = re.compile(rb"<(?:[\w.-]+:)?Relationship(?=[\s/>])([^<>]*)>")


def _text(raw: bytes) -> str:
    """XML-Text ohne Parser: die fuenf Entitaeten und Zeichenreferenzen - mehr kennt eine xlsx nicht."""
    return html.unescape(raw.decode("utf-8", "replace"))


def _entry(archive: zipfile.ZipFile, name: str) -> bytes:
    from core.backend.i18n import tr

    info = archive.getinfo(name)
    if info.file_size > MAX_XML:
        raise TableError(tr("Die Excel-Datei ist zu groß."))
    with archive.open(info) as source:
        data = source.read(MAX_XML + 1)
    if len(data) > MAX_XML:
        raise TableError(tr("Die Excel-Datei ist zu groß."))
    return data


def _column(ref: bytes) -> int:
    letters = re.match(rb"[A-Z]+", ref or b"")
    if not letters:
        return -1
    index = 0
    for char in letters.group(0):
        index = index * 26 + (char - 64)
    return index - 1


def _first_sheet(archive: zipfile.ZipFile) -> str:
    names = set(archive.namelist())
    if "xl/worksheets/sheet1.xml" in names:
        return "xl/worksheets/sheet1.xml"
    if "xl/_rels/workbook.xml.rels" in names:
        for match in RELATIONSHIP.finditer(_entry(archive, "xl/_rels/workbook.xml.rels")):
            attrs = xml_scan.attributes(match.group(1))
            if not attrs.get(b"Type", b"").endswith(b"/worksheet") or not attrs.get(b"Target"):
                continue
            target = attrs[b"Target"].decode("utf-8", "replace").lstrip("/")
            path = target if target.startswith("xl/") else f"xl/{target}"
            if path in names:
                return path
            break
    sheets = sorted(n for n in names if n.startswith("xl/worksheets/") and n.endswith(".xml"))
    if not sheets:
        from core.backend.i18n import tr

        raise TableError(tr("In der Excel-Datei ist kein Blatt."))
    return sheets[0]


def _read_xlsx(data: bytes) -> list[list[str]]:
    rows = _native_table("xlsx", data)
    return rows if rows is not None else _read_xlsx_python(data)


def _read_xlsx_python(data: bytes) -> list[list[str]]:
    from core.backend.i18n import tr

    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            shared = []
            if "xl/sharedStrings.xml" in archive.namelist():
                for _, item in xml_scan.elements(_entry(archive, "xl/sharedStrings.xml"), b"si"):
                    if len(shared) > MAX_SHARED:
                        raise TableError(tr("Die Excel-Datei ist zu groß."))
                    item = xml_scan.without(item, b"rPh")
                    shared.append("".join(_text(part) for _, part in xml_scan.elements(item, b"t")))
            sheet = _entry(archive, _first_sheet(archive))
    except (zipfile.BadZipFile, KeyError, OSError, RuntimeError):
        raise TableError(tr("Die Excel-Datei lässt sich nicht lesen."))
    rows: list[list[str]] = []
    for _, row_body in xml_scan.elements(sheet, b"row"):
        if len(rows) > MAX_ROWS + 1:
            raise TableError(tr("Höchstens {max} Zeilen je Datei.", max=MAX_ROWS))
        cells: dict[int, str] = {}
        position = 0
        for cell_attrs, body in xml_scan.elements(row_body, b"c"):
            attrs = xml_scan.attributes(cell_attrs)
            index = _column(attrs.get(b"r", b"")) if attrs.get(b"r") else position
            position = index + 1
            if index < 0 or index >= MAX_COLUMNS:
                continue
            kind = attrs.get(b"t", b"n")
            if kind == b"inlineStr":
                value = "".join(_text(part) for _, part in xml_scan.elements(body, b"t"))
            else:
                found = xml_scan.first(body, b"v")
                raw = _text(found) if found is not None else ""
                if kind == b"s":
                    value = shared[int(raw)] if raw.isdigit() and int(raw) < len(shared) else ""
                elif kind == b"b":
                    value = "TRUE" if raw == "1" else "FALSE"
                elif kind == b"n" and raw:
                    value = _number(raw)
                else:
                    value = raw
            cells[index] = value.strip()
        width = max(cells) + 1 if cells else 0
        rows.append([cells.get(i, "") for i in range(width)])
    return rows


def _number(raw: str) -> str:
    """`12.0` als `12`, `0.1` bleibt - Telefonnummern und Postleitzahlen stehen in Excel oft als Zahl."""
    try:
        number = float(raw)
    except ValueError:
        return raw
    if number.is_integer() and abs(number) < 1e15:
        return str(int(number))
    return raw


# --- vCard ----------------------------------------------------------------------------------------


def vcard_headers() -> list[str]:
    from core.backend.i18n import tr

    return [tr("Organisation"), tr("Vorname"), tr("Nachname"), tr("Position"), tr("E-Mail"), tr("Telefon"),
            tr("Straße"), tr("PLZ"), tr("Ort"), tr("Land"), tr("Website"), tr("Notiz")]


def _unescape_vcard(value: str) -> str:
    return re.sub(r"\\([nN,;\\])", lambda m: "\n" if m.group(1) in "nN" else m.group(1), value)


def _split_vcard(value: str) -> list[str]:
    return [_unescape_vcard(part) for part in re.split(r"(?<!\\);", value)]


def _read_vcard(data: bytes) -> tuple[list[str], list[list[str]]]:
    """Mit dem Rust-Teil (`vcard.rs`), wenn er da ist - sonst `_read_vcard_python`."""
    from core.backend import native
    from core.backend.i18n import tr

    module = native.module()
    if module is None:
        return _read_vcard_python(data)
    try:
        rows = module.read_vcard(data, MAX_ROWS)
    except native.error_type() as error:
        if str(error) == "rows":
            raise TableError(tr("Höchstens {max} Zeilen je Datei.", max=MAX_ROWS)) from None
        raise TableError(tr("In der Datei ist keine vCard.")) from None
    return vcard_headers(), [[cell[:MAX_CELL] for cell in row] for row in rows]


def _read_vcard_python(data: bytes) -> tuple[list[str], list[list[str]]]:
    from core.backend.i18n import tr

    text = _decode(data).replace("\r\n", "\n").replace("\r", "\n")
    # Gefaltete Zeilen: eine Zeile, die mit Leerzeichen oder Tab beginnt, gehoert zur vorigen.
    text = re.sub(r"\n[ \t]", "", text)
    rows: list[list[str]] = []
    card: dict | None = None
    for line in text.split("\n"):
        if not line.strip():
            continue
        name, _, value = line.partition(":")
        params = name.split(";")
        prop = params[0].split(".")[-1].upper()
        if prop == "BEGIN" and value.strip().upper() == "VCARD":
            card = {}
            continue
        if card is None:
            continue
        if prop == "END":
            rows.append(_vcard_row(card))
            card = None
            if len(rows) > MAX_ROWS:
                raise TableError(tr("Höchstens {max} Zeilen je Datei.", max=MAX_ROWS))
            continue
        kinds = ",".join(params[1:]).upper()
        card.setdefault(prop, []).append((kinds, value.strip()))
    if not rows:
        raise TableError(tr("In der Datei ist keine vCard."))
    return vcard_headers(), [[cell[:MAX_CELL] for cell in row] for row in rows]


def _pick(card: dict, prop: str, prefer: tuple[str, ...] = ()) -> str:
    values = card.get(prop) or []
    for wanted in prefer:
        for kinds, value in values:
            if wanted in kinds:
                return value
    return values[0][1] if values else ""


def _vcard_row(card: dict) -> list[str]:
    n = _split_vcard(_pick(card, "N")) + [""] * 5
    last, first = n[0].strip(), n[1].strip()
    if not (first or last):
        full = _unescape_vcard(_pick(card, "FN")).strip()
        first, _, last = full.rpartition(" ")
        if not first:
            first, last = "", full
    org = _split_vcard(_pick(card, "ORG"))[0].strip()
    adr = _split_vcard(_pick(card, "ADR", ("WORK",))) + [""] * 7
    phone = _pick(card, "TEL", ("WORK", "CELL", "VOICE"))
    return [org, first, last, _unescape_vcard(_pick(card, "TITLE") or _pick(card, "ROLE")).strip(),
            _pick(card, "EMAIL", ("WORK", "PREF")).strip(), phone.replace("tel:", "").strip(),
            adr[2].strip(), adr[5].strip(), adr[3].strip(), adr[6].strip(),
            _pick(card, "URL").strip(), _unescape_vcard(_pick(card, "NOTE")).strip()]


# --- Schreiben ------------------------------------------------------------------------------------


#: Womit eine Formel beginnt - Text, der so anfaengt, bekommt ein `'` davor.
FORMULA = ("=", "+", "-", "@", "\t", "\r", "\n")


def safe_cell(value) -> str:
    """Ein Wert als Text fuer eine Tabelle - Formeln werden zu Text (`'=…`)."""
    if value is None:
        return ""
    if isinstance(value, bool):
        text = "TRUE" if value else "FALSE"
    elif isinstance(value, (list, dict)):
        import json

        text = json.dumps(value, ensure_ascii=False)
    else:
        text = str(value)
    # Auch nach Leerzeichen: manche Programme schneiden sie ab und rechnen dann.
    if text[:1] in FORMULA or text.lstrip(" \t\r\n")[:1] in FORMULA:
        return "'" + text
    return text


def write_csv(headers: list[str], rows) -> bytes:
    out = io.StringIO()
    # Jede Zelle in Anfuehrungszeichen: Trennzeichen, Zeilenumbrueche und Formelzeichen im Text
    # bleiben so Teil der Zelle, gleich wie ein Programm die Datei liest.
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n", quoting=csv.QUOTE_ALL)
    writer.writerow([safe_cell(h) for h in headers])
    for row in rows:
        writer.writerow([safe_cell(value) for value in row])
    return ("﻿" + out.getvalue()).encode("utf-8")


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _ref(column: int, row: int) -> str:
    letters = ""
    column += 1
    while column:
        column, rest = divmod(column - 1, 26)
        letters = chr(65 + rest) + letters
    return f"{letters}{row}"


def write_xlsx(headers: list[str], rows) -> bytes:
    """Eine xlsx mit einem Blatt, jede Zelle als Text (`inlineStr`) - die Kopfzeile fett und fixiert."""
    lines = []
    for r, row in enumerate([headers, *rows], start=1):
        cells = []
        for c, value in enumerate(row):
            text = _CONTROL.sub("", safe_cell(value))
            if not text:
                continue
            style = ' s="1"' if r == 1 else ""
            cells.append(f'<c r="{_ref(c, r)}" t="inlineStr"{style}><is><t xml:space="preserve">'
                         f'{escape(text)}</t></is></c>')
        lines.append(f'<row r="{r}">{"".join(cells)}</row>')
    sheet = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
             '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
             '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" '
             'state="frozen"/></sheetView></sheetViews>'
             f'<sheetData>{"".join(lines)}</sheetData></worksheet>')
    files = {
        "[Content_Types].xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            '</Types>'),
        "_rels/.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>'),
        "xl/workbook.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<sheets><sheet name="Export" sheetId="1" r:id="rId1"/></sheets></workbook>'),
        "xl/_rels/workbook.xml.rels": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
            '</Relationships>'),
        "xl/styles.xml": (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font><font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="1"><fill><patternFill patternType="none"/></fill></fills>'
            '<borders count="1"><border/></borders>'
            '<cellStyleXfs count="1"><xf/></cellStyleXfs>'
            '<cellXfs count="2"><xf fontId="0"/><xf fontId="1" applyFont="1"/></cellXfs>'
            '</styleSheet>'),
        "xl/worksheets/sheet1.xml": sheet,
    }
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return out.getvalue()
