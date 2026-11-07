//! Beliebige Bytes als vCard: kein Panic, die Grenze gilt, jede Zeile hat die festen Spalten.
#![no_main]

use libfuzzer_sys::fuzz_target;
use modulstack_safe::vcard::{COLUMNS, read_vcard};

fuzz_target!(|data: &[u8]| {
    if let Ok(rows) = read_vcard(data, 50) {
        assert!(rows.len() <= 51);
        assert!(rows.iter().all(|row| row.len() == COLUMNS));
    }
});
