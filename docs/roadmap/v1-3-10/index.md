# 1.3.10: Rust im Core

**Status:** 🚧 in Arbeit (6.11.2026). Gewünscht am 6.11.2026; Stufe 0 bis 2 gebaut (Gerüst, Tabellen und Word, Signaturen), Stufe 3 begonnen (Update-Dienst).

Die Teile des Core, die **sicher** sein müssen (fremde Dateien, Pakete aus dem Store, der Update-Dienst als
root) und die, die **schnell** sein müssen, kommen gezielt in Rust – Python bleibt die Sprache von Core und
Modulen. Module nutzen Rust über **WebAssembly** im Sandkasten des Core. Der ganze Plan:
[Rust im Core](rust.md).

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| [Gerüst](rust.md#stufen): Cargo-Workspace `core/native/`, PyO3, Bau im Release und im Docker-Image, Prüfungen, Schalter `MODULSTACK_NATIVE` | 1 Woche | ✅ (6.11.2026) |
| [Tabellen und Word lesen](rust.md#kandidaten-im-core) in Rust (CSV, xlsx, vCard, docx) | 1 Woche | ✅ (7.11.2026) |
| [Signaturen ohne `ssh-keygen`](rust.md#stufe-2-signaturen-7112026) (Ed25519); Entpacken bleibt in Python | 1–1½ Wochen | ✅ (7.11.2026) |
| [Update-Dienst](rust.md#stufe-3-update-dienst-ab-7112026) als Rust-Programm (root) – Schritt (a) fremde Daten lesen | 2 Wochen | 🚧 (a) ✅ (7.11.2026) |
| [WASM für Module](rust.md#rust-für-module): Sandkasten mit Rechten und Grenzen, Beispielmodul, Sicherheits-Review | 3–4 Wochen | ○ |
| Nach Messung: Voll-Sicherung, große Exporte | je 1 Woche | ○ |

**Fertig, wenn** Import, Paketprüfung und Update-Dienst in Rust laufen und ihre Python-Tests bestehen und ein
Modul eine eigene `.wasm`-Funktion mit seinen Rechten aufruft.
