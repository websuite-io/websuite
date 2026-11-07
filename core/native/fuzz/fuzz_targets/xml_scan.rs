//! Der XML-Scanner direkt: beliebige Bytes, beliebiger Name - kein Panic, jeder Ausschnitt liegt in den Daten.
#![no_main]

use libfuzzer_sys::fuzz_target;
use modulstack_safe::xml_scan::{attributes, spans, without};

fuzz_target!(|data: &[u8]| {
    let (name, body) = match data.split_first() {
        Some((n, rest)) => (&b"rowcvtsi"[..usize::from(*n % 8).max(1)], rest),
        None => return,
    };
    for span in spans(body, name) {
        assert!(span.attrs.0 <= span.attrs.1 && span.attrs.1 <= body.len());
        assert!(span.body.0 <= span.body.1 && span.body.1 <= body.len());
        assert!(span.outer.0 <= span.outer.1 && span.outer.1 <= body.len());
        let _ = attributes(&body[span.attrs.0..span.attrs.1]);
    }
    assert!(without(body, name).len() <= body.len());
});
