//! Update-Kanaele - dieselben Regeln wie `core/backend/platform/channels.py`
//! (`docs/roadmap/v1-3/kanaele.md`). Der Update-Dienst (root) fragt hier statt `python3 channels.py`.
//!
//! Versionen sind Tags: `v1.3.0` (Release), `v1.3.0-beta.4`, `v1.3.0-alpha.2`, ein Sicherheitsupdate mit vierter
//! Stelle `v1.3.2.1` (zaehlt wie `v1.3.2` mit `.0` dahinter). Ein Kanal enthaelt seine
//! Stufe und alle stabileren. Zahlen werden als Ziffernfolge verglichen - beliebig lang wie in Python.

use std::cmp::Ordering;

use crate::table::py_strip;

pub const STAGES: [&str; 3] = ["alpha", "beta", "release"];
/// Die Kanaele (vier Straenge seit 7.11.2026) - Alpha intern, Beta ab Stufe Beta, Business und Community nur
/// Releases (Community 14 Tage spaeter, aus dem oeffentlichen Repository).
pub const CHANNELS: [&str; 4] = ["alpha", "beta", "business", "community"];

/// Der Kanal zu einem Namen, auch zum alten `release` - wie `channel_name` in Python.
pub fn channel_name(value: &str) -> Option<&'static str> {
    match value {
        "alpha" => Some("alpha"),
        "beta" => Some("beta"),
        "business" => Some("business"),
        "community" | "release" => Some("community"),
        _ => None,
    }
}

/// Ab welcher Stufe (Index in `STAGES`) ein Kanal eine Version nimmt.
fn channel_stage(channel: &str) -> Option<usize> {
    match channel_name(channel)? {
        "alpha" => Some(0),
        "beta" => Some(1),
        _ => Some(2),
    }
}

/// Eine Zahl aus ASCII-Ziffern, ohne fuehrende Nullen - vergleichbar ohne Ueberlauf.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Number(String);

impl Number {
    fn parse(text: &str) -> Option<Self> {
        if text.is_empty() || !text.bytes().all(|b| b.is_ascii_digit()) {
            return None;
        }
        let trimmed = text.trim_start_matches('0');
        Some(Self(
            if trimmed.is_empty() { "0" } else { trimmed }.to_owned(),
        ))
    }
}

impl Ord for Number {
    fn cmp(&self, other: &Self) -> Ordering {
        self.0
            .len()
            .cmp(&other.0.len())
            .then_with(|| self.0.cmp(&other.0))
    }
}

impl PartialOrd for Number {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}

/// `(x, y, z, p, stufe, n)` zum Sortieren - wie `parse` in Python; `p` ist die vierte Stelle (sonst 0).
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord)]
pub struct Version(Number, Number, Number, Number, usize, Number);

/// `^v(\d+)\.(\d+)\.(\d+)(?:\.(\d+))?(?:-(alpha|beta)\.(\d+))?$` auf dem Tag ohne Leerraum am Rand.
pub fn parse(tag: &str) -> Option<Version> {
    let rest = py_strip(tag).strip_prefix('v')?;
    let (core, pre) = match rest.split_once('-') {
        Some((core, pre)) => (core, Some(pre)),
        None => (rest, None),
    };
    let mut parts = core.split('.');
    let x = Number::parse(parts.next()?)?;
    let y = Number::parse(parts.next()?)?;
    let z = Number::parse(parts.next()?)?;
    let p = match parts.next() {
        Some(p) => Number::parse(p)?,
        None => Number::parse("0")?,
    };
    if parts.next().is_some() {
        return None;
    }
    let (stage, n) = match pre {
        None => (2, Number::parse("0")?),
        Some(pre) => {
            let (name, n) = pre.split_once('.')?;
            let stage = STAGES[..2].iter().position(|s| *s == name)?;
            (stage, Number::parse(n)?)
        }
    };
    Some(Version(x, y, z, p, stage, n))
}

pub fn stage_of(tag: &str) -> Option<&'static str> {
    parse(tag).map(|v| STAGES[v.4])
}

pub fn in_channel(tag: &str, channel: &str) -> bool {
    match (parse(tag), channel_stage(channel)) {
        (Some(v), Some(min)) => v.4 >= min,
        _ => false,
    }
}

/// Ein Tag aus `git tag` oder `git ls-remote --tags` (`<sha>\trefs/tags/v1.3.0^{}`).
pub fn clean(line: &str) -> &str {
    let tag = py_strip(line).rsplit('\t').next().unwrap_or("");
    let tag = tag.strip_prefix("refs/tags/").unwrap_or(tag);
    tag.strip_suffix("^{}").unwrap_or(tag)
}

/// Die neueste Version im Kanal - bei gleich hohen die erste, wie `max` in Python.
pub fn latest<'a>(tags: impl IntoIterator<Item = &'a str>, channel: &str) -> Option<&'a str> {
    let mut best: Option<(&'a str, Version)> = None;
    for tag in tags.into_iter().map(clean) {
        if tag.is_empty() || !in_channel(tag, channel) {
            continue;
        }
        let Some(version) = parse(tag) else { continue };
        if best.as_ref().is_none_or(|(_, b)| version > *b) {
            best = Some((tag, version));
        }
    }
    best.map(|(tag, _)| tag)
}

/// Ist `candidate` neuer als `running`? Ohne bekannte laufende Version: ja.
pub fn newer(candidate: &str, running: &str) -> bool {
    match (parse(candidate), parse(running)) {
        (None, _) => false,
        (Some(_), None) => true,
        (Some(c), Some(r)) => c > r,
    }
}

/// `str.splitlines()` von Python - auch an `\v`, `\f`, `\x1c`-`\x1e`, `\x85`, U+2028, U+2029.
pub fn py_splitlines(text: &str) -> Vec<&str> {
    let mut lines = Vec::new();
    let mut start = 0;
    let mut chars = text.char_indices().peekable();
    while let Some((i, c)) = chars.next() {
        let boundary = matches!(
            c,
            '\n' | '\r'
                | '\x0b'
                | '\x0c'
                | '\x1c'
                | '\x1d'
                | '\x1e'
                | '\u{85}'
                | '\u{2028}'
                | '\u{2029}'
        );
        if !boundary {
            continue;
        }
        lines.push(&text[start..i]);
        start = i + c.len_utf8();
        if c == '\r' && chars.peek().is_some_and(|&(_, n)| n == '\n') {
            chars.next();
            start += 1;
        }
    }
    if start < text.len() {
        lines.push(&text[start..]);
    }
    lines
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn kanaele() {
        let tags = "v1.2.0\nv1.3.0-beta.4\nv1.3.0-alpha.7\nkein-tag\nabc\trefs/tags/v1.2.9^{}\n";
        let lines = py_splitlines(tags);
        assert_eq!(latest(lines.iter().copied(), "release"), Some("v1.2.9"));
        assert_eq!(latest(lines.iter().copied(), "beta"), Some("v1.3.0-beta.4"));
        assert_eq!(
            latest(lines.iter().copied(), "alpha"),
            Some("v1.3.0-beta.4")
        );
        assert_eq!(latest(lines.iter().copied(), "nix"), None);
        assert_eq!(latest(lines.iter().copied(), "community"), Some("v1.2.9"));
        assert_eq!(latest(lines.iter().copied(), "business"), Some("v1.2.9"));
    }

    #[test]
    fn release_ist_neuer_als_jede_beta() {
        assert!(newer("v1.3.0", "v1.3.0-beta.9"));
        assert!(!newer("v1.3.0-beta.9", "v1.3.0"));
        assert!(newer("v1.3.10", "v1.3.9"));
        assert!(newer("v1.3.0", "unbekannt"));
        assert!(!newer("kaputt", "v1.0.0"));
    }

    #[test]
    fn sicherheitsupdate_mit_vierter_stelle() {
        assert!(newer("v1.3.2.1", "v1.3.2"));
        assert!(newer("v1.3.2.2", "v1.3.2.1"));
        assert!(newer("v1.3.3", "v1.3.2.9"));
        assert!(newer("v1.3.2.1", "v1.3.2.1-beta.3"));
        assert!(newer("v1.3.2.1-beta.1", "v1.3.2"));
        assert_eq!(parse("v1.3.2.0"), parse("v1.3.2"));
        assert_eq!(stage_of("v1.3.2.1"), Some("release"));
        assert_eq!(
            latest(["v1.3.2", "v1.3.2.1", "v1.3.2.1-beta.1"], "business"),
            Some("v1.3.2.1")
        );
    }

    #[test]
    fn lange_zahlen_und_fuehrende_nullen() {
        assert!(newer(
            "v1.3.100000000000000000000000000",
            "v1.3.99999999999999999999999999"
        ));
        assert_eq!(parse("v01.3.0"), parse("v1.3.0"));
        assert_eq!(latest(["v01.3.0", "v1.3.0"], "release"), Some("v01.3.0"));
    }

    #[test]
    fn keine_versionen() {
        for tag in [
            "v1.3",
            "v1.3.0.1.1",
            "v1.3.0.",
            "v1.3.0.x",
            "v1.3.0-rc.1",
            "v1.3.0-beta",
            "v1.3.0-beta.x",
            "1.3.0",
            "v1..0",
            "v١.3.0",
        ] {
            assert_eq!(parse(tag), None, "{tag}");
        }
        assert_eq!(stage_of(" v1.3.0-alpha.2\n"), Some("alpha"));
    }
}
