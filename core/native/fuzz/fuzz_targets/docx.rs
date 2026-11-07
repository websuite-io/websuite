//! Beliebige Bytes als `word/document.xml`: kein Panic; der Text kommt nur aus den Daten.
#![no_main]

use libfuzzer_sys::fuzz_target;
use modulstack_safe::docx::paragraphs;

fuzz_target!(|data: &[u8]| {
    let text: usize = paragraphs(data).iter().map(String::len).sum();
    // Jedes Zeichen der Ausgabe stammt aus den Daten oder aus einer Ersetzung (Tab, Umbruch, Entitaet,
    // Ersatzzeichen) - mehr als dreimal so viel kann es nicht werden.
    assert!(text <= data.len() * 3 + 3);
});
