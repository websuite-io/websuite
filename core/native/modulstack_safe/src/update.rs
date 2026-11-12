//! Was der Update-Dienst (root) an fremden Daten liest und schreibt - dieselben Regeln wie die Stuecke
//! Python, die `core/deploy/linux/update.sh` bisher als root ausfuehrte.
//!
//! - [`request`]: der Auftrag der App (`DATA/update.json`, vom Dienst-Benutzer geschrieben) - nur
//!   bekannte Werte, alles andere wird `-` (Vorgabe).
//! - [`status_json`]: der Stand fuer die App (`STATE/status.json`).
//! - [`failed_target`]: welche Version zuletzt scheiterte.
//!
//! Bewusst anders als Python: JSON mit `NaN`/`Infinity`, einzelnen Surrogaten (`"\ud800"`) oder Zahlen
//! ausserhalb von f64 liest Python, hier gilt es als kaputt (dann die Vorgaben) - die App schreibt solches
//! JSON nie. Und ein Stand, der kein Objekt ist, liess das Python-Stueck abbrechen (und mit `set -e` das
//! ganze Update); hier heisst er „nichts gescheitert“.

use serde_json::{Map, Value};

/// Wie viel vom Auftrag gelesen wird (`head -c 4096` in update.sh).
pub const MAX_REQUEST: usize = 4096;

pub use crate::channels::channel_name;

/// Hoechstens so lang darf eine gewuenschte Version (`target`) sein.
const MAX_TARGET: usize = 40;

/// Eine Version, die die App uebernehmen will (`v1.3.2-beta.3`, `v1.3.2.1`) - nur ein Versions-Tag ohne Leerraum,
/// wie `re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+(\.[0-9]+)?(-(alpha|beta)\.[0-9]+)?", t)` in Python; sonst `-`.
fn target_tag(value: Option<&Value>) -> &str {
    match value {
        Some(Value::String(t))
            if t.len() <= MAX_TARGET && t.trim() == t && crate::channels::parse(t).is_some() =>
        {
            t
        }
        _ => "-",
    }
}

fn object(text: &str) -> Map<String, Value> {
    let text = if text.is_empty() { "{}" } else { text };
    match serde_json::from_str::<Value>(text) {
        Ok(Value::Object(map)) => map,
        _ => Map::new(),
    }
}

/// `{True: "1", False: "0"}.get(x)` in Python: `1`, `1.0` und `true` sind gleich, ebenso `0` und `false`.
fn auto_flag(value: Option<&Value>) -> &'static str {
    match value {
        Some(Value::Bool(true)) => "1",
        Some(Value::Bool(false)) => "0",
        Some(Value::Number(n)) if n.as_f64() == Some(1.0) => "1",
        Some(Value::Number(n)) if n.as_f64() == Some(0.0) => "0",
        _ => "-",
    }
}

/// Woher ein Update kommt (`policy` → `security`/`features`): `direct` oder `test` (erst ueber den Testserver);
/// alles andere `-` (Vorgabe: direkt).
fn policy(d: &Map<String, Value>, kind: &str) -> &'static str {
    match d.get("policy").and_then(|p| p.get(kind)) {
        Some(Value::String(v)) if v == "direct" => "direct",
        Some(Value::String(v)) if v == "test" => "test",
        _ => "-",
    }
}

/// `"kanal auto halt ziel sicherheit funktionen"`, wie es in update.sh ankommt. Wo das Python-Stueck abbrach (kein UTF-8 bei
/// `en_US.UTF-8`, `auto` als Liste oder Objekt: `unhashable`), nahm update.sh alle Vorgaben - hier
/// gleich `- - 0`. Kein UTF-8 heisst hier immer Vorgaben; Python las es unter `C.UTF-8` weiter
/// (`surrogateescape`) - die strengere Fassung gilt.
pub fn request(data: &[u8]) -> String {
    const DEFAULTS: &str = "- - 0 - - -";
    let Ok(text) = std::str::from_utf8(data) else {
        return DEFAULTS.to_owned();
    };
    let d = object(text);
    if matches!(d.get("auto"), Some(Value::Array(_) | Value::Object(_))) {
        return DEFAULTS.to_owned();
    }
    // Neue Namen und der alte `release` - heraus kommt immer der neue.
    let channel = match d.get("channel") {
        Some(Value::String(c)) => channel_name(c).unwrap_or("-"),
        _ => "-",
    };
    let hold = if d.get("hold") == Some(&Value::Bool(true)) {
        "1"
    } else {
        "0"
    };
    format!(
        "{channel} {} {hold} {} {} {}",
        auto_flag(d.get("auto")),
        target_tag(d.get("target")),
        policy(&d, "security"),
        policy(&d, "features")
    )
}

/// Die Felder des Stands, in der Reihenfolge der Argumente von update.sh.
pub struct Status<'a> {
    pub state: &'a str,
    pub message: &'a str,
    pub channel: &'a str,
    pub running: &'a str,
    pub target: &'a str,
    pub trigger: &'a str,
    pub scripts_outdated: bool,
    /// `2026-11-07T03:30:00+00:00`
    pub at: &'a str,
}

pub fn status_json(s: &Status<'_>) -> String {
    let mut map = Map::new();
    for (key, value) in [
        ("state", s.state),
        ("message", s.message),
        ("channel", s.channel),
        ("running", s.running),
        ("target", s.target),
        ("trigger", s.trigger),
    ] {
        map.insert(key.to_owned(), Value::String(value.to_owned()));
    }
    map.insert(
        "scripts_outdated".to_owned(),
        Value::Bool(s.scripts_outdated),
    );
    map.insert("at".to_owned(), Value::String(s.at.to_owned()));
    Value::Object(map).to_string()
}

/// Das Ziel des letzten Laufs, wenn er scheiterte - sonst leer.
pub fn failed_target(data: &[u8]) -> String {
    let Ok(text) = std::str::from_utf8(data) else {
        return String::new();
    };
    let Ok(Value::Object(old)) = serde_json::from_str::<Value>(text) else {
        return String::new();
    };
    if old.get("state") != Some(&Value::String("failed".to_owned())) {
        return String::new();
    }
    // Den Stand schreibt nur root, `target` ist immer Text.
    match old.get("target") {
        Some(Value::String(t)) => t.clone(),
        _ => String::new(),
    }
}

/// Sekunden seit 1970 als ISO 8601 in UTC (`datetime.isoformat(timespec="seconds")`).
pub fn iso_utc(secs: u64) -> String {
    let days = (secs / 86_400) as i64;
    let rest = secs % 86_400;
    // Tage in ein Datum (Howard Hinnant, `civil_from_days`).
    let z = days + 719_468;
    let era = z.div_euclid(146_097);
    let doe = z.rem_euclid(146_097);
    let yoe = (doe - doe / 1460 + doe / 36_524 - doe / 146_096) / 365;
    let doy = doe - (365 * yoe + yoe / 4 - yoe / 100);
    let mp = (5 * doy + 2) / 153;
    let day = doy - (153 * mp + 2) / 5 + 1;
    let month = if mp < 10 { mp + 3 } else { mp - 9 };
    let year = yoe + era * 400 + i64::from(month <= 2);
    format!(
        "{year:04}-{month:02}-{day:02}T{:02}:{:02}:{:02}+00:00",
        rest / 3600,
        rest / 60 % 60,
        rest % 60
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn auftrag() {
        let r = |s: &str| request(s.as_bytes());
        assert_eq!(
            r(r#"{"channel":"beta","auto":true,"hold":true}"#),
            "beta 1 1 - - -"
        );
        assert_eq!(r(r#"{"channel":"x","auto":1.0,"hold":1}"#), "- 1 0 - - -");
        assert_eq!(r(r#"{"auto":0}"#), "- 0 0 - - -");
        assert_eq!(
            r(r#"{"channel":"beta","auto":[1],"hold":true}"#),
            "- - 0 - - -"
        );
        assert_eq!(r("[1]"), "- - 0 - - -");
        assert_eq!(
            r(r#"{"channel":"community","auto":false}"#),
            "community 0 0 - - -"
        );
        assert_eq!(r(r#"{"channel":"release"}"#), "community - 0 - - -");
        assert_eq!(r(""), "- - 0 - - -");
        assert_eq!(r("{kaputt"), "- - 0 - - -");
        assert_eq!(
            request(b"{\"channel\":\"beta\",\"x\":\"\xff\"}"),
            "- - 0 - - -"
        );
    }

    #[test]
    fn woher() {
        let r = |s: &str| request(s.as_bytes());
        assert_eq!(
            r(r#"{"policy":{"security":"direct","features":"test"}}"#),
            "- - 0 - direct test"
        );
        assert_eq!(
            r(r#"{"policy":{"security":"irgendwo","features":1}}"#),
            "- - 0 - - -"
        );
        assert_eq!(r(r#"{"policy":"test"}"#), "- - 0 - - -");
    }

    #[test]
    fn ziel() {
        let r = |s: &str| request(s.as_bytes());
        assert_eq!(
            r(r#"{"channel":"business","target":"v1.3.2-beta.3"}"#),
            "business - 0 v1.3.2-beta.3 - -"
        );
        for kaputt in [
            r#""1.3.2""#,
            r#"" v1.3.2""#,
            r#""v1.3.2; rm -rf /""#,
            r#""v1.3.2-rc.1""#,
            r#"["v1.3.2"]"#,
            r#""v1.3.2-beta.11111111111111111111111111111111""#,
        ] {
            assert_eq!(
                r(&format!(r#"{{"target":{kaputt}}}"#)),
                "- - 0 - - -",
                "{kaputt}"
            );
        }
    }

    #[test]
    fn letzter_fehlschlag() {
        assert_eq!(
            failed_target(br#"{"state":"failed","target":"v1.3.0"}"#),
            "v1.3.0"
        );
        assert_eq!(failed_target(br#"{"state":"done","target":"v1.3.0"}"#), "");
        assert_eq!(failed_target(b"kaputt"), "");
    }

    #[test]
    fn zeit() {
        assert_eq!(iso_utc(0), "1970-01-01T00:00:00+00:00");
        assert_eq!(iso_utc(1_794_022_200), "2026-11-07T03:30:00+00:00");
        assert_eq!(iso_utc(951_782_400), "2000-02-29T00:00:00+00:00");
    }
}
