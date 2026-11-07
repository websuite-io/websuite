//! Beliebige Bytes als Auftrag der App, als Tags und als Stand: kein Panic; der Auftrag hat immer drei
//! bekannte Felder, die neueste Version ist eine Version des Kanals.
#![no_main]

use libfuzzer_sys::fuzz_target;
use modulstack_safe::{channels, update};

fuzz_target!(|data: &[u8]| {
    let line = update::request(data);
    let fields: Vec<&str> = line.split(' ').collect();
    assert!(fields.len() == 3);
    assert!(["-", "alpha", "beta", "release"].contains(&fields[0]));
    assert!(["-", "0", "1"].contains(&fields[1]) && ["0", "1"].contains(&fields[2]));
    let _ = update::failed_target(data);
    if let Ok(text) = std::str::from_utf8(data) {
        for channel in channels::STAGES {
            if let Some(tag) = channels::latest(channels::py_splitlines(text), channel) {
                assert!(channels::in_channel(tag, channel));
            }
        }
    }
});
