//! Tabellen lesen - CSV und Excel (xlsx), dieselben Regeln wie `core/backend/platform/tabular.py`.
//!
//! Hier steht nur das Zerlegen fremder Dateien in Zeilen aus Text; Kopfzeile, leere Zeilen und die
//! Saetze an den Nutzer bleiben in Python (`read_table`). Grenzen kommen aus Python ([`TableLimits`]),
//! damit sie an einer Stelle stehen.

use std::io::{Cursor, Read};

use crate::xml_scan::{attr, attributes, elements, first, without};

/// Hoechstwerte fuer eine hochgeladene Tabelle - die Werte aus `tabular.py`.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct TableLimits {
    pub max_rows: usize,
    pub max_columns: usize,
    /// Groesse eines entpackten Eintrags einer xlsx.
    pub max_xml: u64,
    /// Zahl der geteilten Texte einer xlsx.
    pub max_shared: usize,
}

/// Warum eine Datei nicht gelesen wurde - Python macht daraus den Satz an den Nutzer.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum TableError {
    TooManyRows,
    CsvUnreadable,
    XlsxTooBig,
    XlsxUnreadable,
    NoSheet,
    NoVcard,
}

impl TableError {
    /// Der Schluessel, den Python kennt (`tabular.py`, `_NATIVE_ERRORS`).
    pub fn code(&self) -> &'static str {
        match self {
            TableError::TooManyRows => "rows",
            TableError::CsvUnreadable => "csv",
            TableError::XlsxTooBig => "xlsx_size",
            TableError::XlsxUnreadable => "xlsx",
            TableError::NoSheet => "no_sheet",
            TableError::NoVcard => "no_vcard",
        }
    }
}

// --- Text ---------------------------------------------------------------------------------------

/// Windows-1252 fuer 0x80-0x9F; `None` an den fuenf Stellen, die Python dort nicht kennt.
const CP1252: [Option<char>; 32] = [
    Some('\u{20AC}'),
    None,
    Some('\u{201A}'),
    Some('\u{0192}'),
    Some('\u{201E}'),
    Some('\u{2026}'),
    Some('\u{2020}'),
    Some('\u{2021}'),
    Some('\u{02C6}'),
    Some('\u{2030}'),
    Some('\u{0160}'),
    Some('\u{2039}'),
    Some('\u{0152}'),
    None,
    Some('\u{017D}'),
    None,
    None,
    Some('\u{2018}'),
    Some('\u{2019}'),
    Some('\u{201C}'),
    Some('\u{201D}'),
    Some('\u{2022}'),
    Some('\u{2013}'),
    Some('\u{2014}'),
    Some('\u{02DC}'),
    Some('\u{2122}'),
    Some('\u{0161}'),
    Some('\u{203A}'),
    Some('\u{0153}'),
    None,
    Some('\u{017E}'),
    Some('\u{0178}'),
];

/// Wie `_decode`: UTF-8 (BOM weg), sonst Windows-1252, sonst Latin-1 - jeweils fuer die ganze Datei.
pub fn decode(data: &[u8]) -> String {
    let body = data.strip_prefix(b"\xEF\xBB\xBF").unwrap_or(data);
    if let Ok(text) = std::str::from_utf8(body) {
        return text.to_owned();
    }
    let cp1252: Option<String> = data
        .iter()
        .map(|&b| match b {
            0x80..=0x9F => CP1252[usize::from(b - 0x80)],
            _ => Some(char::from(b)),
        })
        .collect();
    cp1252.unwrap_or_else(|| data.iter().map(|&b| char::from(b)).collect())
}

/// Leerraum wie `str.isspace()` in Python: Unicode-Leerraum und dazu 0x1C-0x1F.
fn py_space(c: char) -> bool {
    c.is_whitespace() || ('\u{1c}'..='\u{1f}').contains(&c)
}

/// `str.strip()` aus Python.
pub fn py_strip(text: &str) -> &str {
    text.trim_matches(py_space)
}

// --- CSV ----------------------------------------------------------------------------------------

/// So lang darf ein Feld sein - die Grenze des Moduls `csv` von Python (`field_size_limit`).
const FIELD_LIMIT: usize = 131_072;

#[derive(Clone, Copy, PartialEq, Eq)]
enum State {
    StartRecord,
    StartField,
    InField,
    InQuotedField,
    QuoteInQuotedField,
    EatCrnl,
}

/// Ein Zeichen oder das Ende einer Zeile (`EOL` im Modul `csv`).
#[derive(Clone, Copy, PartialEq, Eq)]
enum Input {
    Char(char),
    Eol,
}

/// Der Leser des Moduls `csv` von Python (Dialekt `excel`, eigenes Trennzeichen, `strict=False`).
struct CsvParser {
    delimiter: char,
    state: State,
    field: String,
    field_len: usize,
    fields: Vec<String>,
    done: Vec<Vec<String>>,
}

impl CsvParser {
    fn save_field(&mut self) {
        self.fields.push(std::mem::take(&mut self.field));
        self.field_len = 0;
    }

    fn add_char(&mut self, c: char) -> Result<(), TableError> {
        if self.field_len >= FIELD_LIMIT {
            return Err(TableError::CsvUnreadable);
        }
        self.field.push(c);
        self.field_len += 1;
        Ok(())
    }

    fn finish_record(&mut self) {
        self.done.push(std::mem::take(&mut self.fields));
    }

    fn process(&mut self, input: Input) -> Result<(), TableError> {
        let d = self.delimiter;
        let is_nl = |c: char| c == '\n' || c == '\r';
        match self.state {
            State::StartRecord => match input {
                Input::Eol => self.finish_record(),
                Input::Char(c) if is_nl(c) => self.state = State::EatCrnl,
                Input::Char(_) => {
                    self.state = State::StartField;
                    return self.process(input);
                }
            },
            State::StartField => match input {
                Input::Eol => {
                    self.save_field();
                    self.state = State::StartRecord;
                    self.finish_record();
                }
                Input::Char(c) if is_nl(c) => {
                    self.save_field();
                    self.state = State::EatCrnl;
                }
                Input::Char('"') => self.state = State::InQuotedField,
                Input::Char(c) if c == d => self.save_field(),
                Input::Char(c) => {
                    self.add_char(c)?;
                    self.state = State::InField;
                }
            },
            State::InField => match input {
                Input::Eol => {
                    self.save_field();
                    self.state = State::StartRecord;
                    self.finish_record();
                }
                Input::Char(c) if is_nl(c) => {
                    self.save_field();
                    self.state = State::EatCrnl;
                }
                Input::Char(c) if c == d => {
                    self.save_field();
                    self.state = State::StartField;
                }
                Input::Char(c) => self.add_char(c)?,
            },
            State::InQuotedField => match input {
                Input::Eol => {}
                Input::Char('"') => self.state = State::QuoteInQuotedField,
                Input::Char(c) => self.add_char(c)?,
            },
            State::QuoteInQuotedField => match input {
                Input::Char('"') => {
                    self.add_char('"')?;
                    self.state = State::InQuotedField;
                }
                Input::Char(c) if c == d => {
                    self.save_field();
                    self.state = State::StartField;
                }
                Input::Eol => {
                    self.save_field();
                    self.state = State::StartRecord;
                    self.finish_record();
                }
                Input::Char(c) if is_nl(c) => {
                    self.save_field();
                    self.state = State::EatCrnl;
                }
                Input::Char(c) => {
                    self.add_char(c)?;
                    self.state = State::InField;
                }
            },
            State::EatCrnl => match input {
                Input::Eol => {
                    self.state = State::StartRecord;
                    self.finish_record();
                }
                Input::Char(c) if is_nl(c) => {}
                Input::Char(_) => return Err(TableError::CsvUnreadable),
            },
        }
        Ok(())
    }
}

/// Wie `_read_csv`: Trennzeichen aus der ersten Zeile, je Zeile hoechstens `max_columns` Zellen,
/// jede ohne Leerraum am Rand.
pub fn read_csv(data: &[u8], limits: TableLimits) -> Result<Vec<Vec<String>>, TableError> {
    let text = decode(data);
    let first_line = text.split('\n').next().unwrap_or("");
    // `max((";", ",", "\t"), key=first.count)` - bei Gleichstand das erste.
    let mut delimiter = ';';
    let mut best = first_line.matches(';').count();
    for candidate in [',', '\t'] {
        let count = first_line.matches(candidate).count();
        if count > best {
            best = count;
            delimiter = candidate;
        }
    }
    let mut parser = CsvParser {
        delimiter,
        state: State::StartRecord,
        field: String::new(),
        field_len: 0,
        fields: Vec::new(),
        done: Vec::new(),
    };
    let mut rows: Vec<Vec<String>> = Vec::new();
    let take_done =
        |parser: &mut CsvParser, rows: &mut Vec<Vec<String>>| -> Result<(), TableError> {
            for row in parser.done.drain(..) {
                rows.push(
                    row.iter()
                        .take(limits.max_columns)
                        .map(|cell| py_strip(cell).to_owned())
                        .collect(),
                );
                if rows.len() > limits.max_rows + 1 {
                    return Err(TableError::TooManyRows);
                }
            }
            Ok(())
        };
    // Zeilen enden an `\n`, `\r` oder `\r\n` (`StringIO(newline="")`); danach kommt `EOL`.
    let chars: Vec<char> = text.chars().collect();
    let mut line_open = false;
    for (index, &c) in chars.iter().enumerate() {
        parser.process(Input::Char(c))?;
        line_open = true;
        let line_ends = c == '\n' || (c == '\r' && chars.get(index + 1) != Some(&'\n'));
        if line_ends {
            parser.process(Input::Eol)?;
            line_open = false;
            take_done(&mut parser, &mut rows)?;
        }
    }
    if line_open {
        parser.process(Input::Eol)?;
        take_done(&mut parser, &mut rows)?;
    }
    // Ende der Datei mitten im Datensatz (etwa ein Anfuehrungszeichen, das nie endet): mit
    // `strict=False` gilt der Datensatz, wie er ist.
    if parser.field_len != 0 || parser.state == State::InQuotedField {
        parser.save_field();
        parser.finish_record();
        take_done(&mut parser, &mut rows)?;
    }
    Ok(rows)
}

// --- xlsx ---------------------------------------------------------------------------------------

/// Die Entitaeten von XML und Zeichenreferenzen - wie `html.unescape` fuer das, was in einer xlsx
/// vorkommt. Benannte Entitaeten von HTML (ausser den fuenf von XML) bleiben stehen: XML kennt sie
/// nicht, Excel schreibt sie nicht.
pub fn unescape(raw: &[u8]) -> String {
    let text = String::from_utf8_lossy(raw);
    if !text.contains('&') {
        return text.into_owned();
    }
    let mut out = String::with_capacity(text.len());
    let mut rest: &str = &text;
    while let Some(pos) = rest.find('&') {
        out.push_str(&rest[..pos]);
        let after = &rest[pos + 1..];
        match entity(after) {
            Some((replacement, used)) => {
                out.push_str(&replacement);
                rest = &after[used..];
            }
            None => {
                out.push('&');
                rest = after;
            }
        }
    }
    out.push_str(rest);
    out
}

/// Eine Entitaet nach `&`: Ersatz und Zahl der verbrauchten Bytes.
fn entity(s: &str) -> Option<(String, usize)> {
    if let Some(digits) = s.strip_prefix('#') {
        let (hex, body) = match digits.strip_prefix(['x', 'X']) {
            Some(h) => (true, h),
            None => (false, digits),
        };
        let len = body
            .bytes()
            .take_while(|b| {
                if hex {
                    b.is_ascii_hexdigit()
                } else {
                    b.is_ascii_digit()
                }
            })
            .count();
        if len == 0 {
            return None;
        }
        let number =
            u32::from_str_radix(&body[..len], if hex { 16 } else { 10 }).unwrap_or(u32::MAX);
        let mut used = 1 + usize::from(hex) + len;
        if body[len..].starts_with(';') {
            used += 1;
        }
        return Some((charref(number), used));
    }
    for (name, value, needs_semicolon) in [
        ("amp", "&", false),
        ("lt", "<", false),
        ("gt", ">", false),
        ("quot", "\"", false),
        ("AMP", "&", false),
        ("LT", "<", false),
        ("GT", ">", false),
        ("QUOT", "\"", false),
        ("apos", "'", true),
    ] {
        if let Some(after) = s.strip_prefix(name) {
            if after.starts_with(';') {
                return Some((value.to_owned(), name.len() + 1));
            }
            if !needs_semicolon {
                return Some((value.to_owned(), name.len()));
            }
        }
    }
    None
}

/// Eine Zeichenreferenz wie in `html.unescape` (`_replace_charref`).
fn charref(number: u32) -> String {
    let invalid = |n: u32| -> Option<&'static str> {
        Some(match n {
            0x00 => "\u{FFFD}",
            0x0D => "\r",
            0x80 => "\u{20AC}",
            0x81 => "\u{81}",
            0x82 => "\u{201A}",
            0x83 => "\u{0192}",
            0x84 => "\u{201E}",
            0x85 => "\u{2026}",
            0x86 => "\u{2020}",
            0x87 => "\u{2021}",
            0x88 => "\u{02C6}",
            0x89 => "\u{2030}",
            0x8A => "\u{0160}",
            0x8B => "\u{2039}",
            0x8C => "\u{0152}",
            0x8D => "\u{8D}",
            0x8E => "\u{017D}",
            0x8F => "\u{8F}",
            0x90 => "\u{90}",
            0x91 => "\u{2018}",
            0x92 => "\u{2019}",
            0x93 => "\u{201C}",
            0x94 => "\u{201D}",
            0x95 => "\u{2022}",
            0x96 => "\u{2013}",
            0x97 => "\u{2014}",
            0x98 => "\u{02DC}",
            0x99 => "\u{2122}",
            0x9A => "\u{0161}",
            0x9B => "\u{203A}",
            0x9C => "\u{0153}",
            0x9D => "\u{9D}",
            0x9E => "\u{017E}",
            0x9F => "\u{0178}",
            _ => return None,
        })
    };
    if let Some(text) = invalid(number) {
        return text.to_owned();
    }
    if (0xD800..=0xDFFF).contains(&number) || number > 0x10FFFF {
        return "\u{FFFD}".to_owned();
    }
    let dropped = matches!(number, 0x1..=0x8 | 0xE..=0x1F | 0x7F..=0x9F | 0xFDD0..=0xFDEF | 0xB)
        || (number & 0xFFFE) == 0xFFFE;
    if dropped {
        return String::new();
    }
    char::from_u32(number).map(String::from).unwrap_or_default()
}

/// Wie `_number`: `12.0` als `12`, sonst der Text, wie er war.
pub fn number(raw: &str) -> String {
    let trimmed = py_strip(raw);
    let candidate: String;
    let text = if trimmed.contains('_') {
        // Python erlaubt `_` nur zwischen Ziffern.
        let bytes = trimmed.as_bytes();
        let ok = bytes.iter().enumerate().all(|(i, &b)| {
            b != b'_'
                || (i > 0
                    && bytes[i - 1].is_ascii_digit()
                    && bytes.get(i + 1).is_some_and(u8::is_ascii_digit))
        });
        if !ok {
            return raw.to_owned();
        }
        candidate = trimmed.replace('_', "");
        candidate.as_str()
    } else {
        trimmed
    };
    let Ok(value) = text.parse::<f64>() else {
        return raw.to_owned();
    };
    if value.is_finite() && value.fract() == 0.0 && value.abs() < 1e15 {
        // `str(int(value))` - ganze Zahl unter 1e15 passt verlustfrei in i64.
        #[allow(clippy::cast_possible_truncation)]
        let whole = value as i64;
        return whole.to_string();
    }
    raw.to_owned()
}

/// Wie `_column`: Spalte aus `A1` (`A` = 0); -1 ohne Buchstaben am Anfang.
fn column(reference: &[u8]) -> i64 {
    let letters: Vec<u8> = reference
        .iter()
        .copied()
        .take_while(u8::is_ascii_uppercase)
        .collect();
    if letters.is_empty() {
        return -1;
    }
    let mut index: i64 = 0;
    for b in letters {
        index = index.saturating_mul(26).saturating_add(i64::from(b - 64));
    }
    index - 1
}

struct Xlsx<'a> {
    archive: zip::ZipArchive<Cursor<&'a [u8]>>,
    names: Vec<String>,
    limits: TableLimits,
}

impl Xlsx<'_> {
    fn entry(&mut self, name: &str) -> Result<Vec<u8>, TableError> {
        let mut file = self
            .archive
            .by_name(name)
            .map_err(|_| TableError::XlsxUnreadable)?;
        if file.size() > self.limits.max_xml {
            return Err(TableError::XlsxTooBig);
        }
        let mut data = Vec::new();
        file.by_ref()
            .take(self.limits.max_xml + 1)
            .read_to_end(&mut data)
            .map_err(|_| TableError::XlsxUnreadable)?;
        if data.len() as u64 > self.limits.max_xml {
            return Err(TableError::XlsxTooBig);
        }
        Ok(data)
    }

    fn has(&self, name: &str) -> bool {
        self.names.iter().any(|n| n == name)
    }

    /// Wie `_first_sheet`.
    fn first_sheet(&mut self) -> Result<String, TableError> {
        if self.has("xl/worksheets/sheet1.xml") {
            return Ok("xl/worksheets/sheet1.xml".to_owned());
        }
        if self.has("xl/_rels/workbook.xml.rels") {
            let rels = self.entry("xl/_rels/workbook.xml.rels")?;
            for (raw, _) in elements(&rels, b"Relationship") {
                let list = attributes(raw);
                let kind = attr(&list, b"Type").unwrap_or(b"");
                let Some(target) = attr(&list, b"Target").filter(|t| !t.is_empty()) else {
                    continue;
                };
                if !kind.ends_with(b"/worksheet") {
                    continue;
                }
                let target = String::from_utf8_lossy(target);
                let target = target.trim_start_matches('/');
                let path = if target.starts_with("xl/") {
                    target.to_owned()
                } else {
                    format!("xl/{target}")
                };
                if self.has(&path) {
                    return Ok(path);
                }
                break;
            }
        }
        let mut sheets: Vec<&String> = self
            .names
            .iter()
            .filter(|n| n.starts_with("xl/worksheets/") && n.ends_with(".xml"))
            .collect();
        sheets.sort();
        sheets
            .first()
            .map(|s| (*s).clone())
            .ok_or(TableError::NoSheet)
    }
}

/// Wie `_read_xlsx`: das erste Blatt als Zeilen aus Text.
pub fn read_xlsx(data: &[u8], limits: TableLimits) -> Result<Vec<Vec<String>>, TableError> {
    let archive =
        zip::ZipArchive::new(Cursor::new(data)).map_err(|_| TableError::XlsxUnreadable)?;
    // Ein Name, der sich nicht lesen laesst, macht das Archiv unlesbar.
    let names: Vec<String> = archive
        .file_names()
        .map(|name| name.map(std::borrow::Cow::into_owned))
        .collect::<Result<_, _>>()
        .map_err(|_| TableError::XlsxUnreadable)?;
    let mut book = Xlsx {
        archive,
        names,
        limits,
    };

    let mut shared: Vec<String> = Vec::new();
    if book.has("xl/sharedStrings.xml") {
        let xml = book.entry("xl/sharedStrings.xml")?;
        for (_, item) in elements(&xml, b"si") {
            if shared.len() > limits.max_shared {
                return Err(TableError::XlsxTooBig);
            }
            let item = without(item, b"rPh");
            shared.push(
                elements(&item, b"t")
                    .into_iter()
                    .map(|(_, t)| unescape(t))
                    .collect(),
            );
        }
    }
    let sheet_name = book.first_sheet()?;
    let sheet = book.entry(&sheet_name)?;

    let mut rows: Vec<Vec<String>> = Vec::new();
    for (_, row_body) in elements(&sheet, b"row") {
        if rows.len() > limits.max_rows + 1 {
            return Err(TableError::TooManyRows);
        }
        let mut cells: Vec<(usize, String)> = Vec::new();
        let mut position: i64 = 0;
        for (cell_attrs, body) in elements(row_body, b"c") {
            let list = attributes(cell_attrs);
            let index = match attr(&list, b"r").filter(|r| !r.is_empty()) {
                Some(reference) => column(reference),
                None => position,
            };
            position = index.saturating_add(1);
            let Ok(slot) = usize::try_from(index) else {
                continue;
            };
            if slot >= limits.max_columns {
                continue;
            }
            let kind = attr(&list, b"t").unwrap_or(b"n");
            let value = if kind == b"inlineStr" {
                elements(body, b"t")
                    .into_iter()
                    .map(|(_, t)| unescape(t))
                    .collect()
            } else {
                let raw = first(body, b"v").map(unescape).unwrap_or_default();
                match kind {
                    b"s" => {
                        let ascii_digits =
                            !raw.is_empty() && raw.bytes().all(|b| b.is_ascii_digit());
                        raw.parse::<usize>()
                            .ok()
                            .filter(|_| ascii_digits)
                            .and_then(|i| shared.get(i).cloned())
                            .unwrap_or_default()
                    }
                    b"b" => if raw == "1" { "TRUE" } else { "FALSE" }.to_owned(),
                    b"n" if !raw.is_empty() => number(&raw),
                    _ => raw,
                }
            };
            let value = py_strip(&value).to_owned();
            match cells.iter_mut().find(|(i, _)| *i == slot) {
                Some(existing) => existing.1 = value,
                None => cells.push((slot, value)),
            }
        }
        let width = cells.iter().map(|(i, _)| i + 1).max().unwrap_or(0);
        let mut row = vec![String::new(); width];
        for (i, value) in cells {
            row[i] = value;
        }
        rows.push(row);
    }
    Ok(rows)
}

#[cfg(test)]
mod tests {
    use super::*;

    const LIMITS: TableLimits = TableLimits {
        max_rows: 10_000,
        max_columns: 100,
        max_xml: 60 * 1024 * 1024,
        max_shared: 1_000_000,
    };

    fn csv(text: &str) -> Vec<Vec<String>> {
        read_csv(text.as_bytes(), LIMITS).unwrap_or_default()
    }

    #[test]
    fn trennzeichen_aus_der_ersten_zeile() {
        assert_eq!(csv("a;b\n1;2"), vec![vec!["a", "b"], vec!["1", "2"]]);
        assert_eq!(csv("a,b\n1,2"), vec![vec!["a", "b"], vec!["1", "2"]]);
        assert_eq!(csv("a\tb"), vec![vec!["a", "b"]]);
    }

    #[test]
    fn anfuehrungszeichen_und_umbrueche_im_feld() {
        assert_eq!(csv("\"a;b\";\"x\"\"y\"\r\n"), vec![vec!["a;b", "x\"y"]]);
        assert_eq!(csv("\"zwei\nzeilen\";z"), vec![vec!["zwei\nzeilen", "z"]]);
    }

    #[test]
    fn leere_zeilen_bleiben_wie_in_python() {
        assert_eq!(csv("a\n\nb\r\n"), vec![vec!["a"], vec![], vec!["b"]]);
    }

    #[test]
    fn offenes_anfuehrungszeichen_am_ende() {
        assert_eq!(csv("a;\"offen"), vec![vec!["a", "offen"]]);
    }

    #[test]
    fn zu_viele_zeilen() {
        let limits = TableLimits {
            max_rows: 2,
            ..LIMITS
        };
        assert_eq!(
            read_csv(b"a\nb\nc\nd\n", limits),
            Err(TableError::TooManyRows)
        );
    }

    #[test]
    fn feld_ueber_der_grenze() {
        let long = "x".repeat(FIELD_LIMIT + 1);
        assert_eq!(
            read_csv(long.as_bytes(), LIMITS),
            Err(TableError::CsvUnreadable)
        );
    }

    #[test]
    fn kodierung() {
        assert_eq!(decode(b"\xEF\xBB\xBFa"), "a");
        assert_eq!(decode(b"M\xfcller \x80"), "Müller €");
        // ein Byte, das Windows-1252 nicht kennt: die ganze Datei als Latin-1
        assert_eq!(decode(b"\x80\x81"), "\u{80}\u{81}");
    }

    #[test]
    fn zahlen_wie_python() {
        assert_eq!(number("12.0"), "12");
        assert_eq!(number("0.1"), "0.1");
        assert_eq!(number("1e3"), "1000");
        assert_eq!(number("1_000"), "1000");
        assert_eq!(number("1__0"), "1__0");
        assert_eq!(number("-0.0"), "0");
        assert_eq!(number("1e16"), "1e16");
        assert_eq!(number("abc"), "abc");
    }

    #[test]
    fn entitaeten() {
        assert_eq!(
            unescape(b"a &amp; b &lt;c&gt; &#228; &#x41; &apos;"),
            "a & b <c> ä A '"
        );
        assert_eq!(unescape(b"&ampx &nbsp; &#0;"), "&x &nbsp; \u{FFFD}");
    }

    #[test]
    fn spalten() {
        assert_eq!(column(b"A1"), 0);
        assert_eq!(column(b"AA7"), 26);
        assert_eq!(column(b"1"), -1);
    }

    #[test]
    fn kaputtes_zip() {
        assert_eq!(
            read_xlsx(b"kein zip", LIMITS),
            Err(TableError::XlsxUnreadable)
        );
    }
}
