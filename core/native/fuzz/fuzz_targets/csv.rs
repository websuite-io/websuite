//! Beliebige Bytes als CSV: kein Panic, die Grenzen gelten (Zeilen, Spalten).
#![no_main]

use libfuzzer_sys::fuzz_target;
use modulstack_safe::table::{TableLimits, read_csv};

const LIMITS: TableLimits = TableLimits { max_rows: 200, max_columns: 20, max_xml: 1 << 20, max_shared: 4000 };

fuzz_target!(|data: &[u8]| {
    if let Ok(rows) = read_csv(data, LIMITS) {
        assert!(rows.len() <= LIMITS.max_rows + 1);
        assert!(rows.iter().all(|row| row.len() <= LIMITS.max_columns));
    }
});
