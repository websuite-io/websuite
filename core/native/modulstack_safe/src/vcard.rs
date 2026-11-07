//! Visitenkarten (vCard, .vcf) als Zeilen - dieselben Regeln wie `_read_vcard` in
//! `core/backend/platform/tabular.py`. Jede Karte eine Zeile mit festen Spalten (Organisation, Vorname,
//! Nachname, Position, E-Mail, Telefon, Strasse, PLZ, Ort, Land, Website, Notiz); die Kopfzeile und die
//! Saetze an den Nutzer bleiben in Python.

use crate::table::{TableError, decode, py_strip};

/// Wie viele Spalten eine Zeile hat.
pub const COLUMNS: usize = 12;

/// `\\([nN,;\\])` - `\n` wird ein Zeilenumbruch, sonst das Zeichen selbst.
fn unescape(value: &str) -> String {
    let mut out = String::with_capacity(value.len());
    let mut chars = value.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '\\' {
            match chars.peek() {
                Some('n' | 'N') => {
                    out.push('\n');
                    chars.next();
                    continue;
                }
                Some(&next @ (',' | ';' | '\\')) => {
                    out.push(next);
                    chars.next();
                    continue;
                }
                _ => {}
            }
        }
        out.push(c);
    }
    out
}

/// `re.split(r"(?<!\\);", value)` und jedes Stueck ohne Escapes.
fn split(value: &str) -> Vec<String> {
    let mut parts = Vec::new();
    let mut current = String::new();
    let mut previous: Option<char> = None;
    for c in value.chars() {
        if c == ';' && previous != Some('\\') {
            parts.push(unescape(&current));
            current.clear();
        } else {
            current.push(c);
        }
        previous = Some(c);
    }
    parts.push(unescape(&current));
    parts
}

/// Die Werte einer Karte je Eigenschaft: (Arten, Wert), in der Reihenfolge der Datei.
type Card = Vec<(String, Vec<(String, String)>)>;

fn values<'a>(card: &'a Card, prop: &str) -> &'a [(String, String)] {
    card.iter()
        .find(|(p, _)| p == prop)
        .map(|(_, v)| v.as_slice())
        .unwrap_or(&[])
}

/// Wie `_pick`: der erste Wert, dessen Arten eine der bevorzugten enthalten, sonst der erste.
fn pick(card: &Card, prop: &str, prefer: &[&str]) -> String {
    let list = values(card, prop);
    for wanted in prefer {
        if let Some((_, value)) = list.iter().find(|(kinds, _)| kinds.contains(wanted)) {
            return value.clone();
        }
    }
    list.first().map(|(_, v)| v.clone()).unwrap_or_default()
}

fn padded(mut parts: Vec<String>, extra: usize) -> Vec<String> {
    parts.extend(std::iter::repeat_n(String::new(), extra));
    parts
}

/// Wie `_vcard_row`.
fn row(card: &Card) -> Vec<String> {
    let n = padded(split(&pick(card, "N", &[])), 5);
    let mut last = py_strip(&n[0]).to_owned();
    let mut first = py_strip(&n[1]).to_owned();
    if first.is_empty() && last.is_empty() {
        let full = unescape(&pick(card, "FN", &[]));
        let full = py_strip(&full);
        // `full.rpartition(" ")`
        match full.rfind(' ') {
            Some(i) if i > 0 => {
                first = full[..i].to_owned();
                last = full[i + 1..].to_owned();
            }
            _ => {
                first = String::new();
                last = full.to_owned();
            }
        }
    }
    let org = py_strip(&split(&pick(card, "ORG", &[]))[0]).to_owned();
    let adr = padded(split(&pick(card, "ADR", &["WORK"])), 7);
    let phone = pick(card, "TEL", &["WORK", "CELL", "VOICE"]);
    let title = {
        let t = pick(card, "TITLE", &[]);
        if t.is_empty() {
            pick(card, "ROLE", &[])
        } else {
            t
        }
    };
    vec![
        org,
        first,
        last,
        py_strip(&unescape(&title)).to_owned(),
        py_strip(&pick(card, "EMAIL", &["WORK", "PREF"])).to_owned(),
        py_strip(&phone.replace("tel:", "")).to_owned(),
        py_strip(&adr[2]).to_owned(),
        py_strip(&adr[5]).to_owned(),
        py_strip(&adr[3]).to_owned(),
        py_strip(&adr[6]).to_owned(),
        py_strip(&pick(card, "URL", &[])).to_owned(),
        py_strip(&unescape(&pick(card, "NOTE", &[]))).to_owned(),
    ]
}

/// Wie `_read_vcard` ohne Kopfzeile: je Karte eine Zeile; `rows` bei mehr als `max_rows` Karten.
pub fn read_vcard(data: &[u8], max_rows: usize) -> Result<Vec<Vec<String>>, TableError> {
    let text = decode(data).replace("\r\n", "\n").replace('\r', "\n");
    // Gefaltete Zeilen: eine Zeile, die mit Leerzeichen oder Tab beginnt, gehoert zur vorigen.
    let mut unfolded = String::with_capacity(text.len());
    let mut chars = text.chars().peekable();
    while let Some(c) = chars.next() {
        if c == '\n' && matches!(chars.peek(), Some(' ' | '\t')) {
            chars.next();
            continue;
        }
        unfolded.push(c);
    }
    let mut rows = Vec::new();
    let mut card: Option<Card> = None;
    for line in unfolded.split('\n') {
        if py_strip(line).is_empty() {
            continue;
        }
        let (name, value) = line.split_once(':').unwrap_or((line, ""));
        let mut params = name.split(';');
        let prop = params
            .next()
            .unwrap_or("")
            .rsplit('.')
            .next()
            .unwrap_or("")
            .to_uppercase();
        if prop == "BEGIN" && py_strip(value).to_uppercase() == "VCARD" {
            card = Some(Vec::new());
            continue;
        }
        let Some(current) = card.as_mut() else {
            continue;
        };
        if prop == "END" {
            rows.push(row(current));
            card = None;
            if rows.len() > max_rows {
                return Err(TableError::TooManyRows);
            }
            continue;
        }
        let kinds = params.collect::<Vec<_>>().join(",").to_uppercase();
        let entry = (kinds, py_strip(value).to_owned());
        match current.iter_mut().find(|(p, _)| *p == prop) {
            Some((_, list)) => list.push(entry),
            None => current.push((prop, vec![entry])),
        }
    }
    if rows.is_empty() {
        return Err(TableError::NoVcard);
    }
    Ok(rows)
}

#[cfg(test)]
mod tests {
    use super::*;

    const KARTE: &str = "BEGIN:VCARD\r\nVERSION:3.0\r\nN:Muster;Erika;;;\r\nORG:Acme GmbH;Vertrieb\r\n\
        TITLE:Leiterin\r\nEMAIL;TYPE=HOME:privat@example.org\r\nEMAIL;TYPE=WORK:erika@acme.example\r\n\
        TEL;TYPE=CELL:tel:+49 170 1\r\nADR;TYPE=WORK:;;Hauptstr. 1;Berlin;;10115;DE\r\nNOTE:Zeile\\neins\r\n \
        weiter\r\nEND:VCARD\r\n";

    #[test]
    fn eine_karte() {
        let rows = read_vcard(KARTE.as_bytes(), 10).unwrap_or_default();
        assert_eq!(
            rows,
            vec![vec![
                "Acme GmbH",
                "Erika",
                "Muster",
                "Leiterin",
                "erika@acme.example",
                "+49 170 1",
                "Hauptstr. 1",
                "10115",
                "Berlin",
                "DE",
                "",
                "Zeile\neinsweiter",
            ]]
        );
    }

    #[test]
    fn name_aus_fn_wenn_n_fehlt() {
        let rows =
            read_vcard(b"BEGIN:VCARD\nFN:Max von Muster\nEND:VCARD\n", 10).unwrap_or_default();
        assert_eq!(rows[0][1], "Max von");
        assert_eq!(rows[0][2], "Muster");
    }

    #[test]
    fn ohne_karte_und_zu_viele() {
        assert_eq!(read_vcard(b"nichts", 10), Err(TableError::NoVcard));
        let zwei = "BEGIN:VCARD\nFN:a\nEND:VCARD\n".repeat(3);
        assert_eq!(read_vcard(zwei.as_bytes(), 2), Err(TableError::TooManyRows));
    }

    #[test]
    fn maskierte_strichpunkte() {
        assert_eq!(split("a\\;b;c"), vec!["a;b", "c"]);
    }
}
