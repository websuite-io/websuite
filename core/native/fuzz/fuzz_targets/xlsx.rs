//! Beliebige Bytes als xlsx (ZIP mit XML): kein Panic, die Grenzen gelten. Ein Anfang mit gueltigem
//! ZIP-Kopf bringt den Fuzzer schneller in den XML-Teil.
#![no_main]

use libfuzzer_sys::fuzz_target;
use modulstack_safe::table::{TableLimits, read_xlsx};

const LIMITS: TableLimits = TableLimits { max_rows: 200, max_columns: 20, max_xml: 1 << 20, max_shared: 4000 };

fuzz_target!(|data: &[u8]| {
    if let Ok(rows) = read_xlsx(data, LIMITS) {
        assert!(rows.len() <= LIMITS.max_rows + 2);
        assert!(rows.iter().all(|row| row.len() <= LIMITS.max_columns));
    }
});
