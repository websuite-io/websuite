//! Beliebige Vertrauensliste und Signatur: kein Panic. Ohne Ed25519-Schluessel in der Liste nie gueltig.
#![no_main]

use libfuzzer_sys::fuzz_target;
use modulstack_safe::sshsig::verify;

fuzz_target!(|input: (&str, &[u8], &[u8])| {
    let (allowed, signature, data) = input;
    if let Ok(Some(_)) = verify(data, signature, "katalog", allowed) {
        assert!(allowed.contains("ssh-ed25519 "));
    }
});
