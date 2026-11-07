//! Die Grenze zwischen Python und Rust im Core (Plan: `docs/roadmap/v1-3-10/rust.md`).
//!
//! Hier steht nur Uebersetzung: Python-Werte rein, [`modulstack_safe`] rufen, Ergebnis oder
//! `NativeError` raus. Jeder Aufruf laeuft durch [`guard`]: ein Panic in Rust wird ein
//! `NativeError` ohne Details - er geht nie als Absturz oder `PanicException` an Python.

use std::panic::{AssertUnwindSafe, catch_unwind};

use pyo3::create_exception;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

create_exception!(
    modulstack_native,
    NativeError,
    PyValueError,
    "Fehler aus dem Rust-Teil des Core - nur ein eigener Satz, nie Pfade oder Speicher."
);

/// Fuehrt `f` aus; ein Panic wird zu `NativeError("interner Fehler")`, ein [`modulstack_safe::Error`]
/// zu `NativeError` mit dessen Satz.
fn guard<T>(f: impl FnOnce() -> Result<T, modulstack_safe::Error>) -> PyResult<T> {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(Ok(value)) => Ok(value),
        Ok(Err(error)) => Err(NativeError::new_err(error.to_string())),
        Err(_) => Err(NativeError::new_err("interner Fehler")),
    }
}

/// Fassung des Rust-Teils.
#[pyfunction]
fn version() -> &'static str {
    modulstack_safe::VERSION
}

/// Prueft die Groesse einer Eingabe - die kleinste echte Funktion, mit der Python den Weg
/// Bytes rein, Grenze, Fehler raus prueft.
#[pyfunction]
fn check_size(data: &[u8], max_bytes: usize) -> PyResult<()> {
    guard(|| modulstack_safe::Limits { max_bytes }.check_size(data))
}

fn limits(
    max_rows: usize,
    max_columns: usize,
    max_xml: u64,
    max_shared: usize,
) -> modulstack_safe::table::TableLimits {
    modulstack_safe::table::TableLimits {
        max_rows,
        max_columns,
        max_xml,
        max_shared,
    }
}

/// Faengt einen Panic wie [`guard`], gibt einen Fehler beim Lesen als `NativeError` mit dessen Schluessel
/// (`rows`, `csv`, `xlsx`, `xlsx_size`, `no_sheet`) zurueck - Python macht daraus den Satz.
fn table_guard(
    f: impl FnOnce() -> Result<Vec<Vec<String>>, modulstack_safe::table::TableError>,
) -> PyResult<Vec<Vec<String>>> {
    match catch_unwind(AssertUnwindSafe(f)) {
        Ok(Ok(rows)) => Ok(rows),
        Ok(Err(error)) => Err(NativeError::new_err(error.code())),
        Err(_) => Err(NativeError::new_err("interner Fehler")),
    }
}

/// Eine CSV-Datei als Zeilen aus Text - wie `tabular._read_csv`. Ohne die Sperre von Python.
#[pyfunction]
fn read_csv(
    py: Python<'_>,
    data: &[u8],
    max_rows: usize,
    max_columns: usize,
) -> PyResult<Vec<Vec<String>>> {
    let limits = limits(max_rows, max_columns, 0, 0);
    py.detach(|| table_guard(|| modulstack_safe::table::read_csv(data, limits)))
}

/// Das erste Blatt einer xlsx als Zeilen aus Text - wie `tabular._read_xlsx`. Ohne die Sperre von Python.
#[pyfunction]
fn read_xlsx(
    py: Python<'_>,
    data: &[u8],
    max_rows: usize,
    max_columns: usize,
    max_xml: u64,
    max_shared: usize,
) -> PyResult<Vec<Vec<String>>> {
    let limits = limits(max_rows, max_columns, max_xml, max_shared);
    py.detach(|| table_guard(|| modulstack_safe::table::read_xlsx(data, limits)))
}

/// Visitenkarten (vCard) als Zeilen mit festen Spalten - wie `tabular._read_vcard` ohne Kopfzeile.
#[pyfunction]
fn read_vcard(py: Python<'_>, data: &[u8], max_rows: usize) -> PyResult<Vec<Vec<String>>> {
    py.detach(|| table_guard(|| modulstack_safe::vcard::read_vcard(data, max_rows)))
}

/// Der Text einer docx - `None`, wenn die Datei nicht passt (Python macht daraus einen leeren Text).
#[pyfunction]
fn docx_text(py: Python<'_>, data: &[u8], max_xml: u64) -> PyResult<Option<String>> {
    py.detach(|| guard(|| Ok(modulstack_safe::docx::docx_text(data, max_xml))))
}

/// Wer `data` signiert hat (SSHSIG, Ed25519) - `None` ohne gueltige Signatur eines Vertrauten.
/// `NativeError("unsupported")`: diese Liste oder Signatur prueft ssh-keygen (Python faellt darauf zurueck).
#[pyfunction]
fn sshsig_verify(
    py: Python<'_>,
    data: &[u8],
    signature: &[u8],
    namespace: &str,
    allowed: &str,
) -> PyResult<Option<String>> {
    py.detach(|| {
        match catch_unwind(AssertUnwindSafe(|| {
            modulstack_safe::sshsig::verify(data, signature, namespace, allowed)
        })) {
            Ok(Ok(name)) => Ok(name),
            Ok(Err(_)) => Err(NativeError::new_err("unsupported")),
            Err(_) => Err(NativeError::new_err("interner Fehler")),
        }
    })
}

/// Nur fuer den Test der Grenze: loest in Rust einen Panic aus. Python muss `NativeError` sehen.
#[pyfunction]
fn _panic_for_test() -> PyResult<()> {
    guard(|| -> Result<(), modulstack_safe::Error> {
        #[allow(clippy::panic)]
        {
            panic!("Test")
        }
    })
}

#[pymodule]
fn modulstack_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("NativeError", m.py().get_type::<NativeError>())?;
    m.add_function(wrap_pyfunction!(version, m)?)?;
    m.add_function(wrap_pyfunction!(check_size, m)?)?;
    m.add_function(wrap_pyfunction!(read_csv, m)?)?;
    m.add_function(wrap_pyfunction!(read_xlsx, m)?)?;
    m.add_function(wrap_pyfunction!(read_vcard, m)?)?;
    m.add_function(wrap_pyfunction!(docx_text, m)?)?;
    m.add_function(wrap_pyfunction!(sshsig_verify, m)?)?;
    m.add_function(wrap_pyfunction!(_panic_for_test, m)?)?;
    Ok(())
}
