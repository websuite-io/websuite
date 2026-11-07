//! Logik des Core in Rust (Plan: `docs/roadmap/v1-3-10/rust.md`).
//!
//! Hier steht, was fremde Daten zerlegt oder schnell sein muss - ohne `unsafe`, ohne Datenbank,
//! ohne Sitzung, ohne Modul. Jede Funktion, die fremde Eingaben liest, nimmt Grenzen ([`Limits`])
//! und gibt bei Verletzung einen [`Error`] zurueck statt abzubrechen.

#![forbid(unsafe_code)]

use std::fmt;

pub mod channels;
pub mod docx;
pub mod sshsig;
pub mod table;
pub mod update;
pub mod vcard;
pub mod xml_scan;

/// Fassung dieses Pakets - Python zeigt sie unter Einstellungen → Über und prueft, ob die
/// Erweiterung zum Code passt.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

/// Ein Fehler, den Python als `NativeError` sieht: nur ein eigener Satz, nie Pfade oder Speicher.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Error {
    /// Eine Grenze ist ueberschritten (Groesse, Zahl, Tiefe).
    Limit(&'static str),
    /// Die Eingabe hat nicht das erwartete Format.
    Invalid(&'static str),
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::Limit(what) => write!(f, "Grenze ueberschritten: {what}"),
            Error::Invalid(what) => write!(f, "Ungueltige Eingabe: {what}"),
        }
    }
}

impl std::error::Error for Error {}

/// Hoechstwerte fuer eine fremde Eingabe. Kommen aus Python (`core/backend/native/`), damit sie
/// an einer Stelle stehen.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Limits {
    /// Groesse der Eingabe in Bytes.
    pub max_bytes: usize,
}

impl Limits {
    /// Prueft die Groesse einer Eingabe gegen die Grenze.
    pub fn check_size(&self, data: &[u8]) -> Result<(), Error> {
        if data.len() > self.max_bytes {
            return Err(Error::Limit("Groesse"));
        }
        Ok(())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn groesse_innerhalb_der_grenze() {
        assert_eq!(Limits { max_bytes: 3 }.check_size(b"abc"), Ok(()));
    }

    #[test]
    fn groesse_ueber_der_grenze() {
        assert_eq!(
            Limits { max_bytes: 2 }.check_size(b"abc"),
            Err(Error::Limit("Groesse"))
        );
    }

    #[test]
    fn fehlertext_ohne_details() {
        assert_eq!(
            Error::Limit("Groesse").to_string(),
            "Grenze ueberschritten: Groesse"
        );
    }
}
