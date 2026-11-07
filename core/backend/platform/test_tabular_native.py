"""
Python und Rust lesen Tabellen gleich (Core 1.3.10, `core/native/modulstack_safe/src/table.rs`).

Jeder Fall laeuft durch beide Fassungen: dasselbe Ergebnis oder derselbe Satz an den Nutzer. Neben
festen Faellen viele zufaellige - kaputte CSV, Kodierungen, xlsx mit fehlenden Endtags, Entitaeten,
Zahlen. Mit fester Saat, damit ein Fehler wiederholbar ist.

Bewusst nicht verglichen: benannte Entitaeten von HTML ausser den fuenf von XML (`&nbsp;` in einer
xlsx) - XML kennt sie nicht, Excel schreibt sie nicht; Python ersetzt sie, Rust laesst sie stehen.
"""

import io
import random
import zipfile

import pytest

from core.backend import native
from core.backend.platform import tabular

pytestmark = pytest.mark.skipif(not native.available(), reason="Rust-Teil nicht gebaut (`npm run native`)")


def beide(kind: str, data: bytes):
    """(Ergebnis oder Satz) aus Python und aus Rust."""
    def lauf(funktion):
        try:
            return ("ok", funktion(data))
        except tabular.TableError as error:
            return ("fehler", str(error))

    if kind == "csv":
        return lauf(tabular._read_csv_python), lauf(tabular._read_csv)
    return lauf(tabular._read_xlsx_python), lauf(tabular._read_xlsx)


def gleich(kind: str, data: bytes):
    python, rust = beide(kind, data)
    assert python == rust, f"{kind} {data[:200]!r}"


# --- CSV -------------------------------------------------------------------------------------------

FESTE_CSV = [
    "", "a", "a;b\n1;2", "a,b\r\n1,2\r\n", "a\tb\n", "﻿Name;Ort\nAcme;Berlin",
    '"a;b";"c""d"\n', '"zwei\nzeilen";x', 'a;"offen', '"a"b;c', 'a"b;c', "a\n\n\nb", "\r\r\n\n",
    "  a  ;  b  \n", "x;" * 150 + "\n", "\x1c a \x1f;b", 'a;b\n"c\r\nd";e\r\n', ";;;\n;;",
]


@pytest.mark.parametrize("text", FESTE_CSV)
def test_csv_fest(text):
    gleich("csv", text.encode())


@pytest.mark.parametrize("data", [b"M\xfcller;\x80\n", b"\x80\x81;x", b"\xef\xbb\xbfa;b", b"a\xff;b\xfe"])
def test_csv_kodierungen(data):
    gleich("csv", data)


def test_csv_zufaellig():
    zeichen = ["a", "b", "ä", " ", ";", ",", "\t", '"', '"', "\n", "\r", "\r\n", "€", "\x1c", "x"]
    zufall = random.Random(1310)
    for _ in range(4000):
        text = "".join(zufall.choice(zeichen) for _ in range(zufall.randint(0, 40)))
        gleich("csv", text.encode(zufall.choice(["utf-8", "utf-8-sig", "cp1252"]), "replace"))


def test_csv_zufaellige_bytes():
    zufall = random.Random(4711)
    for _ in range(2000):
        gleich("csv", bytes(zufall.choice(b"ab;,\"\n\r \x80\x81\x9d\xc3\xa4\xff") for _ in range(zufall.randint(0, 30))))


def test_csv_grenzen():
    gleich("csv", ("a\n" * (tabular.MAX_ROWS + 5)).encode())
    gleich("csv", ("a\n" * (tabular.MAX_ROWS + 1)).encode())
    gleich("csv", ("x" * 131_073).encode())
    gleich("csv", ('"' + "x" * 131_072 + '"').encode())


# --- xlsx ------------------------------------------------------------------------------------------


def xlsx(sheet: str, shared: str | None = None, extra: dict | None = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
        if shared is not None:
            archive.writestr("xl/sharedStrings.xml", shared)
        for name, body in (extra or {}).items():
            archive.writestr(name, body)
    return out.getvalue()


FESTE_XLSX = [
    xlsx('<sheetData><row><c r="A1" t="s"><v>0</v></c><c r="C1"><v>12.0</v></c></row></sheetData>',
         "<sst><si><t>Name</t></si></sst>"),
    xlsx('<row><c t="inlineStr"><is><t>a &amp; b</t></is></c><c t="b"><v>1</v></c><c t="b"><v>0</v></c></row>'),
    xlsx('<row><c r="B2"><v>1e3</v></c><c><v>0.1</v></c><c r="CZ1"><v>x</v></c></row>'),
    xlsx('<row><c><v>1</v><row><c><v>2</v>'),  # fehlende Endtags
    xlsx('<x:row><x:c r="A1" x:t="s"><x:v>1</x:v></x:c></x:row>', '<sst><si><t>a</t></si><si><r><t>b</t></r><r><t>c</t></r><rPh><t>X</t></rPh></si></sst>'),
    xlsx('<row><c t="s"><v>99</v></c><c t="s"><v>-1</v></c><c t="s"><v>x</v></c></row>', "<sst></sst>"),
    xlsx('<row><c r="A1"><v>&#228;&#x41;&lt;&gt;&quot;&apos;&#0;&#1;</v></c></row>'),
    xlsx('<row><c r="A1" t="str"><v>  frei  </v></c></row>'),
    b"kein zip",
    b"PK\x03\x04kaputt",
]


@pytest.mark.parametrize("data", FESTE_XLSX)
def test_xlsx_fest(data):
    gleich("xlsx", data)


def test_xlsx_erstes_blatt_ueber_die_beziehungen():
    rels = ('<Relationships><Relationship Id="r1" Type=".../styles" Target="styles.xml"/>'
            '<Relationship Id="r2" Type="http://x/worksheet" Target="/xl/worksheets/zwei.xml"/></Relationships>')
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("xl/_rels/workbook.xml.rels", rels)
        archive.writestr("xl/worksheets/zwei.xml", "<row><c><v>2</v></c></row>")
        archive.writestr("xl/worksheets/a.xml", "<row><c><v>1</v></c></row>")
    gleich("xlsx", out.getvalue())
    ohne = io.BytesIO()
    with zipfile.ZipFile(ohne, "w") as archive:
        archive.writestr("xl/workbook.xml", "<workbook/>")
    gleich("xlsx", ohne.getvalue())


def test_xlsx_aus_dem_eigenen_export():
    zufall = random.Random(99)
    werte = ["Acme", "=SUMME(A1)", "  x  ", "ä & <b>", "12", "0.5", "", "-3", "@x", "Zeile\nzwei", '"q"']
    for _ in range(200):
        zeilen = [[zufall.choice(werte) for _ in range(zufall.randint(1, 6))] for _ in range(zufall.randint(0, 8))]
        gleich("xlsx", tabular.write_xlsx(["A", "B", "C"], zeilen))


def test_xlsx_zufaellige_bloecke():
    teile = ["<row>", "</row>", '<c r="A1">', '<c r="B3" t="s">', '<c t="b">', "<c>", "</c>", "<v>", "</v>",
             "1", "2.0", "x", "&amp;", "&#65;", "<is><t>", "</t></is>", '<c r="ZZZ1">', "<c/>", "<row/>", " "]
    zufall = random.Random(2026)
    shared = "<sst><si><t>null</t></si><si><t>eins</t></si><si><t>zwei</t></si></sst>"
    for _ in range(1500):
        blatt = "".join(zufall.choice(teile) for _ in range(zufall.randint(0, 30)))
        gleich("xlsx", xlsx(blatt, shared))


# --- vCard -----------------------------------------------------------------------------------------


def vcard_beide(data: bytes):
    def lauf(funktion):
        try:
            return ("ok", funktion(data))
        except tabular.TableError as error:
            return ("fehler", str(error))

    return lauf(tabular._read_vcard_python), lauf(tabular._read_vcard)


FESTE_VCARDS = [
    "BEGIN:VCARD\r\nN:Muster;Erika;;;\r\nORG:Acme\\, GmbH;Vertrieb\r\nEMAIL;TYPE=WORK:e@acme.example\r\nEND:VCARD\r\n",
    "BEGIN:VCARD\nFN:Max von Muster\nTEL;TYPE=CELL:tel:+49 1\nTEL;TYPE=WORK:030 1\nEND:VCARD\n",
    "BEGIN:VCARD\nitem1.ADR;TYPE=WORK:;;Str. 1;Ort;;12345;DE\nNOTE:a\\nb\n  weiter\nEND:VCARD",
    "BEGIN:VCARD\nFN: \nEND:VCARD\nBEGIN:VCARD\nN:;;;;\nFN:Einwort\nEND:VCARD\n",
    "kein vcard", "", "END:VCARD\nBEGIN:VCARD\nN:x\\\;y;z\n",
]


@pytest.mark.parametrize("text", FESTE_VCARDS)
def test_vcard_fest(text):
    python, rust = vcard_beide(text.encode())
    assert python == rust, text


def test_vcard_zufaellig():
    teile = ["BEGIN:VCARD", "END:VCARD", "N:", "FN:", "ORG:", "TITLE:", "ROLE:", "EMAIL;TYPE=WORK:", "EMAIL;TYPE=pref:",
             "TEL;TYPE=CELL:", "ADR;TYPE=WORK:", "ADR:", "URL:", "NOTE:", "item1.EMAIL:", "Erika", "Muster", ";", "\;",
             "\\n", "\\,", "\\\\", " ", "tel:+49", "ä", ":", "\r\n", "\n", "\n ", "\r", "\t"]
    zufall = random.Random(731)
    for _ in range(3000):
        text = "".join(zufall.choice(teile) for _ in range(zufall.randint(0, 25)))
        python, rust = vcard_beide(text.encode(zufall.choice(["utf-8", "cp1252"]), "replace"))
        assert python == rust, repr(text)


def test_vcard_grenze():
    viele = "BEGIN:VCARD\nFN:a\nEND:VCARD\n" * (tabular.MAX_ROWS + 1)
    python, rust = vcard_beide(viele.encode())
    assert python == rust and python[0] == "fehler"


# --- docx ------------------------------------------------------------------------------------------


def docx(document_xml: bytes, extra: dict | None = None) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("word/document.xml", document_xml)
        for name, body in (extra or {}).items():
            archive.writestr(name, body)
    return out.getvalue()


def docx_gleich(data: bytes):
    from core.backend.platform import documents

    assert documents.docx_text_python(data) == documents.docx_text(data), data[:200]


@pytest.mark.parametrize("xml", [
    b"<w:body><w:p><w:r><w:t>Hallo</w:t><w:tab/><w:t xml:space=\"preserve\"> Welt</w:t></w:r></w:p><w:p/></w:body>",
    b"<w:p><w:pPr/><w:t>eins<w:p><w:t>zwei</w:t><w:tbl><w:t/>",
    b"<w:t>frei</w:t><w:p><w:t>a &amp; b &lt;c&gt; &#228;</w:t><w:br/></w:p>",
    b"<w:p w:rsidR=\"1\"/><w:p\t><w:t\n>x</w:t></w:p>", b"",
])
def test_docx_fest(xml):
    docx_gleich(docx(xml))


def test_docx_kein_word():
    docx_gleich(b"kein zip")
    docx_gleich(docx(b"<w:p><w:t>x</w:t></w:p>")[:40])
    ohne = io.BytesIO()
    with zipfile.ZipFile(ohne, "w") as archive:
        archive.writestr("anders.xml", "<w:p/>")
    docx_gleich(ohne.getvalue())


def test_docx_zufaellig():
    teile = [b"<w:p>", b"</w:p>", b"<w:p/>", b"<w:p w:x=\"1\">", b"<w:pPr>", b"<w:t>", b"</w:t>",
             b"<w:t xml:space=\"preserve\">", b"<w:tab/>", b"<w:br/>", b"<w:tbl>", b"<w:t/>", b"Text", b" ",
             b"&amp;", b"&#65;", b"&lt", b"\xc3\xa4", b"\xff", b"<", b">", b"/", b"\n"]
    zufall = random.Random(2611)
    for _ in range(2000):
        docx_gleich(docx(b"".join(zufall.choice(teile) for _ in range(zufall.randint(0, 30)))))
