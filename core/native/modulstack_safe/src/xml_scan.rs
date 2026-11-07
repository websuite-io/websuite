//! XML ohne Parser zerlegen - **linear**, auch wenn Endtags fehlen.
//!
//! Dieselben Regeln wie `core/backend/platform/xml_scan.py`, damit beide Fassungen gleich zerlegen:
//! keine Entitaeten, keine DTD, also nichts, was sich aufblaehen liesse; jedes Tag wird einmal
//! angefasst. Ein Element ohne Endtag endet am naechsten Starttag desselben Namens. Namensraeume
//! (`x:row`) gelten wie ohne.

/// `\w` in einem Bytes-Muster von Python: nur ASCII.
fn is_word(b: u8) -> bool {
    b.is_ascii_alphanumeric() || b == b'_'
}

/// `[\w.-]`
fn is_name(b: u8) -> bool {
    is_word(b) || b == b'.' || b == b'-'
}

/// `\s` in einem Bytes-Muster von Python.
fn is_space(b: u8) -> bool {
    matches!(b, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c)
}

/// Ein Tag des Namens `name` ab `<` an `pos`: `<(/?)(?:[\w.-]+:)?name(?=[\s/>])([^<>]*)>`.
/// Rueckgabe: (Endtag?, Anfang und Ende der Attribute, Ende des Tags).
fn tag_at(data: &[u8], pos: usize, name: &[u8]) -> Option<(bool, usize, usize, usize)> {
    let mut i = pos + 1;
    let closing = data.get(i) == Some(&b'/');
    if closing {
        i += 1;
    }
    // Mit Praefix zuerst (wie das Muster), sonst ohne. Ein Praefix ist der ganze Lauf aus
    // Namenszeichen vor einem `:` - kuerzer passte nie, ein Namenszeichen ist kein `:`.
    let mut run = i;
    while run < data.len() && is_name(data[run]) {
        run += 1;
    }
    let mut candidates = Vec::with_capacity(2);
    if run > i && data.get(run) == Some(&b':') {
        candidates.push(run + 1);
    }
    candidates.push(i);
    for start in candidates {
        let end = start + name.len();
        if data.len() < end || &data[start..end] != name {
            continue;
        }
        match data.get(end) {
            Some(&b) if is_space(b) || b == b'/' || b == b'>' => {}
            _ => continue,
        }
        // `[^<>]*>` - endet am naechsten `>`; ein `<` davor heisst: kein Tag.
        let mut k = end;
        while k < data.len() && data[k] != b'<' && data[k] != b'>' {
            k += 1;
        }
        if data.get(k) == Some(&b'>') {
            return Some((closing, end, k, k + 1));
        }
    }
    None
}

/// Ein Element: Attribute, Inhalt (Anfang, Ende), aeussere Grenzen (Anfang, Ende).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Span {
    pub attrs: (usize, usize),
    pub body: (usize, usize),
    pub outer: (usize, usize),
}

/// Alle Elemente `name` in einem Durchlauf - wie `spans()` in Python.
pub fn spans(data: &[u8], name: &[u8]) -> Vec<Span> {
    let mut out = Vec::new();
    // Attribute, Anfang des Elements, Anfang des Inhalts
    let mut pending: Option<((usize, usize), usize, usize)> = None;
    let mut pos = 0;
    while let Some(offset) = data[pos..].iter().position(|&b| b == b'<') {
        let at = pos + offset;
        let Some((closing, a0, a1, tag_end)) = tag_at(data, at, name) else {
            pos = at + 1;
            continue;
        };
        pos = tag_end;
        if closing {
            if let Some((attrs, outer_start, body_start)) = pending.take() {
                out.push(Span {
                    attrs,
                    body: (body_start, at),
                    outer: (outer_start, tag_end),
                });
            }
            continue;
        }
        if let Some((attrs, outer_start, body_start)) = pending.take() {
            // ohne Endtag - endet hier
            out.push(Span {
                attrs,
                body: (body_start, at),
                outer: (outer_start, at),
            });
        }
        // `attrs.rstrip().endswith(b"/")`: selbstschliessend
        let mut trimmed = a1;
        while trimmed > a0 && is_space(data[trimmed - 1]) {
            trimmed -= 1;
        }
        if trimmed > a0 && data[trimmed - 1] == b'/' {
            out.push(Span {
                attrs: (a0, trimmed - 1),
                body: (tag_end, tag_end),
                outer: (at, tag_end),
            });
        } else {
            pending = Some(((a0, a1), at, tag_end));
        }
    }
    if let Some((attrs, outer_start, body_start)) = pending {
        out.push(Span {
            attrs,
            body: (body_start, data.len()),
            outer: (outer_start, data.len()),
        });
    }
    out
}

/// `(Attribute, Inhalt)` je Element.
pub fn elements<'a>(data: &'a [u8], name: &[u8]) -> Vec<(&'a [u8], &'a [u8])> {
    spans(data, name)
        .into_iter()
        .map(|s| (&data[s.attrs.0..s.attrs.1], &data[s.body.0..s.body.1]))
        .collect()
}

/// Der Inhalt des ersten Elements `name`.
pub fn first<'a>(data: &'a [u8], name: &[u8]) -> Option<&'a [u8]> {
    spans(data, name)
        .into_iter()
        .next()
        .map(|s| &data[s.body.0..s.body.1])
}

/// `data` ohne die Elemente `name` (samt Inhalt).
pub fn without(data: &[u8], name: &[u8]) -> Vec<u8> {
    let mut out = Vec::with_capacity(data.len());
    let mut last = 0;
    for span in spans(data, name) {
        out.extend_from_slice(&data[last..span.outer.0]);
        last = span.outer.1;
    }
    out.extend_from_slice(&data[last..]);
    out
}

/// Die Attribute eines Tags - `x:r` als `r`; ein doppelter Name gilt mit dem letzten Wert (wie ein
/// `dict` in Python). Muster: `(?<![\w:.-])([\w.-]+(?::[\w.-]+)?)\s*=\s*"([^"]*)"`.
pub fn attributes(attrs: &[u8]) -> Vec<(&[u8], &[u8])> {
    let mut found: Vec<(&[u8], &[u8])> = Vec::new();
    let mut i = 0;
    while i < attrs.len() {
        let behind_ok = i == 0 || !(is_name(attrs[i - 1]) || attrs[i - 1] == b':');
        if !behind_ok || !is_name(attrs[i]) {
            i += 1;
            continue;
        }
        // `[\w.-]+` - immer der ganze Lauf: kuerzer stuende ein Namenszeichen vor `:`, `=` oder Leerraum.
        let mut j = i;
        while j < attrs.len() && is_name(attrs[j]) {
            j += 1;
        }
        // `(?::[\w.-]+)?` - gierig zuerst; der Name ist dann der Teil nach dem `:`.
        if attrs.get(j) == Some(&b':') {
            let mut k = j + 1;
            while k < attrs.len() && is_name(attrs[k]) {
                k += 1;
            }
            if k > j + 1
                && let Some((v0, v1, end)) = value_after(attrs, k)
            {
                set_attr(&mut found, &attrs[j + 1..k], &attrs[v0..v1]);
                i = end;
                continue;
            }
        }
        if let Some((v0, v1, end)) = value_after(attrs, j) {
            set_attr(&mut found, &attrs[i..j], &attrs[v0..v1]);
            i = end;
            continue;
        }
        // Kein Treffer ab hier; innerhalb des Laufs verbietet der Blick zurueck jeden Anfang.
        i = j;
    }
    found
}

/// Wie `dict[name] = value`: ein spaeterer Wert ersetzt den frueheren.
fn set_attr<'a>(found: &mut Vec<(&'a [u8], &'a [u8])>, name: &'a [u8], value: &'a [u8]) {
    found.retain(|(n, _)| *n != name);
    found.push((name, value));
}

/// `\s*=\s*"([^"]*)"` ab `pos`: (Anfang, Ende des Werts, Ende des Treffers).
fn value_after(data: &[u8], pos: usize) -> Option<(usize, usize, usize)> {
    let mut i = pos;
    while i < data.len() && is_space(data[i]) {
        i += 1;
    }
    if data.get(i) != Some(&b'=') {
        return None;
    }
    i += 1;
    while i < data.len() && is_space(data[i]) {
        i += 1;
    }
    if data.get(i) != Some(&b'"') {
        return None;
    }
    let start = i + 1;
    let end = start + data[start..].iter().position(|&b| b == b'"')?;
    Some((start, end, end + 1))
}

/// Ein Attribut nach Namen - `None`, wenn es fehlt.
pub fn attr<'a>(list: &[(&'a [u8], &'a [u8])], name: &[u8]) -> Option<&'a [u8]> {
    list.iter().rev().find(|(n, _)| *n == name).map(|(_, v)| *v)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn elemente_mit_und_ohne_endtag() {
        let data = b"<row r=\"1\"><c>a</c></row><row r=\"2\"><c>b</c><row><c>c</c>";
        let rows = elements(data, b"row");
        assert_eq!(rows.len(), 3);
        assert_eq!(rows[0].1, b"<c>a</c>");
        assert_eq!(rows[1].1, b"<c>b</c>");
        assert_eq!(rows[2].1, b"<c>c</c>");
    }

    #[test]
    fn namensraum_und_selbstschliessend() {
        let data = b"<x:c r=\"A1\"/><x:c r=\"B1\">1</x:c>";
        let cells = elements(data, b"c");
        assert_eq!(cells.len(), 2);
        assert_eq!(cells[0], (&b" r=\"A1\""[..], &b""[..]));
        assert_eq!(cells[1].1, b"1");
    }

    #[test]
    fn aehnliche_namen_zaehlen_nicht() {
        assert!(elements(b"<rows><rowx>", b"row").is_empty());
    }

    #[test]
    fn attribute_wie_python() {
        let list = attributes(b" r=\"A1\" t = \"s\" x:r=\"B2\" ");
        assert_eq!(attr(&list, b"t"), Some(&b"s"[..]));
        // `x:r` ueberschreibt `r` wie im dict
        assert_eq!(attr(&list, b"r"), Some(&b"B2"[..]));
    }

    #[test]
    fn ohne_elemente() {
        assert_eq!(
            without(b"<si><t>a</t><rPh><t>x</t></rPh></si>", b"rPh"),
            b"<si><t>a</t></si>".to_vec()
        );
    }

    #[test]
    fn linear_bei_vielen_offenen_tags() {
        let data = b"<row>".repeat(200_000);
        assert_eq!(spans(&data, b"row").len(), 200_000);
    }
}
