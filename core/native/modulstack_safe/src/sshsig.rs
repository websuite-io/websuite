//! Signaturen pruefen wie `ssh-keygen -Y verify` (SSHSIG) - ohne fremdes Programm, fuer Ed25519.
//!
//! Gegenstueck zu `core/backend/platform/signatures.py`. Was hier nicht genau so wie bei ssh-keygen
//! ausgewertet werden kann - andere Schluesseltypen, Platzhalter in Namen oder Namensraeumen, weitere
//! Optionen der Vertrauensliste (`valid-before`, `cert-authority` ...) -, meldet [`Unsupported`]; Python
//! fragt dann ssh-keygen. So aendert sich das Ergebnis nie, nur der Weg.

use ssh_key::{PublicKey, SshSig};

/// Diese Vertrauensliste oder Signatur prueft ssh-keygen (Python faellt darauf zurueck).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Unsupported;

/// Eine Zeile der Vertrauensliste (ALLOWED SIGNERS): Name, erlaubte Namensraeume, Schluessel.
struct Signer {
    principal: String,
    namespaces: Option<Vec<String>>,
    key: PublicKey,
}

/// Die Optionen einer Zeile: `namespaces="a,b"` - Kommas in Anfuehrungszeichen gehoeren zum Wert.
fn parse_options(text: &str) -> Result<Option<Vec<String>>, Unsupported> {
    let mut namespaces = None;
    let mut option = String::new();
    let mut quoted = false;
    let mut options = Vec::new();
    for c in text.chars() {
        match c {
            '"' => {
                quoted = !quoted;
                option.push(c);
            }
            ',' if !quoted => options.push(std::mem::take(&mut option)),
            _ => option.push(c),
        }
    }
    if quoted {
        return Err(Unsupported);
    }
    options.push(option);
    for option in options {
        let Some(value) = option.strip_prefix("namespaces=") else {
            return Err(Unsupported);
        };
        let value = value
            .strip_prefix('"')
            .and_then(|v| v.strip_suffix('"'))
            .ok_or(Unsupported)?;
        let list: Vec<String> = value.split(',').map(str::to_owned).collect();
        if list
            .iter()
            .any(|ns| ns.is_empty() || ns.contains(['*', '?', '!']))
        {
            return Err(Unsupported);
        }
        namespaces = Some(list);
    }
    Ok(namespaces)
}

fn is_key_type(token: &str) -> bool {
    token.starts_with("ssh-") || token.starts_with("ecdsa-") || token.starts_with("sk-")
}

/// Die Vertrauensliste - jede Zeile, die nicht genau so wie bei ssh-keygen verstanden wird, ist
/// [`Unsupported`].
fn parse_allowed(text: &str) -> Result<Vec<Signer>, Unsupported> {
    let mut signers = Vec::new();
    for line in text.lines() {
        let line = line.trim();
        if line.is_empty() || line.starts_with('#') {
            continue;
        }
        let (principal, rest) = line.split_once(char::is_whitespace).ok_or(Unsupported)?;
        if principal.contains(['*', '?', ',', '!', '"']) {
            return Err(Unsupported);
        }
        let rest = rest.trim_start();
        let (namespaces, key_text) = if rest.split_whitespace().next().is_some_and(is_key_type) {
            (None, rest)
        } else {
            // Optionen bis zum ersten Leerraum ausserhalb von Anfuehrungszeichen.
            let mut quoted = false;
            let end = rest
                .char_indices()
                .find(|&(_, c)| {
                    if c == '"' {
                        quoted = !quoted;
                    }
                    c.is_whitespace() && !quoted
                })
                .map(|(i, _)| i)
                .ok_or(Unsupported)?;
            (parse_options(&rest[..end])?, rest[end..].trim_start())
        };
        if !key_text.starts_with("ssh-ed25519 ") {
            return Err(Unsupported);
        }
        let key = PublicKey::from_openssh(key_text).map_err(|_| Unsupported)?;
        signers.push(Signer {
            principal: principal.to_owned(),
            namespaces,
            key,
        });
    }
    Ok(signers)
}

/// Wer `data` signiert hat - in der Reihenfolge der Vertrauensliste wie `signatures.verify`:
/// `Some(name)`, `None` ohne gueltige Signatur eines Vertrauten, [`Unsupported`] fuer ssh-keygen.
pub fn verify(
    data: &[u8],
    signature: &[u8],
    namespace: &str,
    allowed: &str,
) -> Result<Option<String>, Unsupported> {
    let signers = parse_allowed(allowed)?;
    if signers.is_empty() || signature.is_empty() {
        return Ok(None);
    }
    let Ok(sig) = SshSig::from_pem(signature) else {
        return Ok(None);
    };
    if sig.algorithm().as_str() != "ssh-ed25519" {
        return Err(Unsupported);
    }
    // Python fragt ssh-keygen Name fuer Name (in der Reihenfolge des ersten Auftretens), ssh-keygen
    // nimmt dann jede Zeile dieses Namens.
    let mut names: Vec<&str> = Vec::new();
    for signer in &signers {
        if !names.contains(&signer.principal.as_str()) {
            names.push(&signer.principal);
        }
    }
    for name in names {
        for signer in signers.iter().filter(|s| s.principal == name) {
            let allowed_here = signer
                .namespaces
                .as_ref()
                .is_none_or(|list| list.iter().any(|ns| ns == namespace));
            if !allowed_here || signer.key.key_data() != sig.public_key() {
                continue;
            }
            if signer.key.verify(namespace, data, &sig).is_ok() {
                return Ok(Some(name.to_owned()));
            }
        }
    }
    Ok(None)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn leere_liste_und_leere_signatur() {
        assert_eq!(verify(b"x", b"sig", "ns", "# nur Kommentar\n"), Ok(None));
    }

    #[test]
    fn unbekannte_optionen_und_platzhalter_gehen_an_ssh_keygen() {
        let key =
            "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl";
        for line in [
            format!("a valid-before=\"20300101\" {key}"),
            format!("a* {key}"),
            format!("a namespaces=\"x*\" {key}"),
            "a ssh-rsa AAAAB3NzaC1yc2E".to_owned(),
        ] {
            assert_eq!(verify(b"x", b"s", "ns", &line), Err(Unsupported), "{line}");
        }
    }

    #[test]
    fn optionen_mit_kommas_in_anfuehrungszeichen() {
        assert_eq!(
            parse_options("namespaces=\"a,b\""),
            Ok(Some(vec!["a".to_owned(), "b".to_owned()]))
        );
    }
}
