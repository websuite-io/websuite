//! Text aus einer Word-Datei (docx) - dieselben Regeln wie `docx_text` in Python
//! (`core/backend/platform/documents.py`, frueher in der CRM-Erweiterung Gespraeche).
//!
//! Ohne XML-Parser: ein Durchlauf ueber die Tags, die zaehlen (`<w:p>`, `<w:t>`, `<w:tab/>`, `<w:br/>`),
//! Text nur zwischen `<w:t>` und `</w:t>` im Absatz. Keine Entitaeten ausser denen von XML, keine DTD.

use std::io::{Cursor, Read};

use crate::table::unescape;

/// `\s` in einem Bytes-Muster von Python.
fn is_space(b: u8) -> bool {
    matches!(b, b' ' | b'\t' | b'\n' | b'\r' | 0x0b | 0x0c)
}

/// Ende eines Tags mit Attributen ab `pos` (direkt nach dem Namen): `(?:\s[^<>]*)?` und dann `>` -
/// mit `slash`, ob ein `/` vor `>` erlaubt ist (`<w:p .../>`). Rueckgabe: Ende des Tags.
fn tag_end(data: &[u8], pos: usize, slash: bool) -> Option<usize> {
    match data.get(pos) {
        Some(b'>') => Some(pos + 1),
        Some(b'/') if slash && data.get(pos + 1) == Some(&b'>') => Some(pos + 2),
        Some(&b) if is_space(b) => {
            let mut k = pos;
            while k < data.len() && data[k] != b'<' && data[k] != b'>' {
                k += 1;
            }
            (data.get(k) == Some(&b'>')).then_some(k + 1)
        }
        _ => None,
    }
}

#[derive(Clone, Copy, PartialEq, Eq)]
enum Token {
    ParagraphStart { empty: bool },
    ParagraphEnd,
    TextStart,
    TextEnd,
    Tab,
    Break,
}

/// Der Tag ab `<` an `pos` - die Reihenfolge der Alternativen wie im Muster von Python
/// (`<w:p…/?>`, `</w:p>`, `<w:t…>`, `</w:t>`, `<w:tab/>`, `<w:br/>`).
fn token_at(data: &[u8], pos: usize) -> Option<(Token, usize)> {
    let rest = &data[pos..];
    if rest.starts_with(b"<w:p")
        && let Some(end) = tag_end(data, pos + 4, true)
    {
        let empty = data[end - 2] == b'/';
        return Some((Token::ParagraphStart { empty }, end));
    }
    if rest.starts_with(b"</w:p>") {
        return Some((Token::ParagraphEnd, pos + 6));
    }
    if rest.starts_with(b"<w:t")
        && let Some(end) = tag_end(data, pos + 4, false)
    {
        return Some((Token::TextStart, end));
    }
    if rest.starts_with(b"</w:t>") {
        return Some((Token::TextEnd, pos + 6));
    }
    if rest.starts_with(b"<w:tab/>") {
        return Some((Token::Tab, pos + 8));
    }
    if rest.starts_with(b"<w:br/>") {
        return Some((Token::Break, pos + 7));
    }
    None
}

/// Wie `_docx_paragraphs`: die Absaetze als Text.
pub fn paragraphs(xml: &[u8]) -> Vec<String> {
    let mut out = Vec::new();
    let mut parts: Option<String> = None;
    let mut text_start: Option<usize> = None;
    let mut pos = 0;
    while let Some(offset) = xml[pos..].iter().position(|&b| b == b'<') {
        let at = pos + offset;
        let Some((token, end)) = token_at(xml, at) else {
            pos = at + 1;
            continue;
        };
        pos = end;
        match token {
            Token::ParagraphStart { empty } => {
                if let Some(done) = parts.take() {
                    out.push(done);
                }
                text_start = None;
                if empty {
                    out.push(String::new());
                } else {
                    parts = Some(String::new());
                }
            }
            Token::ParagraphEnd => {
                if let Some(done) = parts.take() {
                    out.push(done);
                }
                text_start = None;
            }
            _ if parts.is_none() => {}
            Token::Tab => parts.get_or_insert_default().push('\t'),
            Token::Break => parts.get_or_insert_default().push('\n'),
            Token::TextEnd => {
                if let Some(start) = text_start.take() {
                    parts
                        .get_or_insert_default()
                        .push_str(&unescape(&xml[start..at]));
                }
            }
            Token::TextStart => text_start = Some(end),
        }
    }
    if let Some(done) = parts {
        out.push(done);
    }
    out
}

/// Wie `docx_text`: der Text aller Absaetze, `None`, wenn die Datei nicht passt (kein ZIP, kein
/// `word/document.xml`, groesser als `max_xml`) - Python macht daraus einen leeren Text.
pub fn docx_text(data: &[u8], max_xml: u64) -> Option<String> {
    let mut archive = zip::ZipArchive::new(Cursor::new(data)).ok()?;
    let mut file = archive.by_name("word/document.xml").ok()?;
    if file.size() > max_xml {
        return None;
    }
    let mut xml = Vec::new();
    file.by_ref().take(max_xml + 1).read_to_end(&mut xml).ok()?;
    if xml.len() as u64 > max_xml {
        return None;
    }
    let text = paragraphs(&xml).join("\n");
    Some(crate::table::py_strip(&text).to_owned())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn absaetze_text_tab_und_umbruch() {
        let xml = b"<w:body><w:p><w:r><w:t>Hallo</w:t><w:tab/><w:t xml:space=\"preserve\"> Welt</w:t></w:r></w:p>\
                    <w:p/><w:p w:rsidR=\"1\"><w:t>a &amp; b</w:t><w:br/><w:t>c</w:t></w:p></w:body>";
        assert_eq!(paragraphs(xml), vec!["Hallo\t Welt", "", "a & b\nc"]);
    }

    #[test]
    fn ohne_endtags_und_aehnliche_namen() {
        let xml = b"<w:p><w:pPr/><w:t>eins<w:p><w:t>zwei</w:t><w:tbl><w:t/>";
        assert_eq!(paragraphs(xml), vec!["", "zwei"]);
    }

    #[test]
    fn text_ausserhalb_eines_absatzes_zaehlt_nicht() {
        assert_eq!(
            paragraphs(b"<w:t>frei</w:t><w:p><w:t>drin</w:t></w:p>"),
            vec!["drin"]
        );
    }

    #[test]
    fn kein_zip() {
        assert_eq!(docx_text(b"kein zip", 1 << 20), None);
    }

    #[test]
    fn linear_bei_vielen_tags() {
        let xml = b"<w:p><w:t>x".repeat(100_000);
        assert_eq!(paragraphs(&xml).len(), 100_000);
    }
}
