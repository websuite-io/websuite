# Rust im Core

**Status:** ○ geplant (6.11.2026). Gewünscht am 6.11.2026: die Teile des Core, die **sicher** sein
müssen, und die, die **sehr schnell** sein müssen, gezielt in Rust – und Rust soll auch für Module
nutzbar sein. Teil von [Core 1.3.10](index.md).

**Grundsatz: nicht umschreiben, sondern gezielt ersetzen.** Python bleibt die Sprache des Core und
der Module (rund 95 000 Zeilen, 156 Modelle, 442 Endpunkte, dazu 58 000 Zeilen Tests). Eine
vollständige Umschreibung kostete 1 bis 3 Personenjahre und nähme die Module zur Laufzeit, die Anpassung
je Kunde und Django mit Sitzung, CSRF und ORM. Rust kommt dorthin, wo es mehr bringt als es kostet:

| Kriterium | Beispiel |
|---|---|
| **Fremde Daten zerlegen** – Dateien, die ein Mensch oder ein fremder Server liefert | Excel/CSV/vCard beim Import, ZIP-Pakete aus dem Store |
| **Mit erhöhten Rechten laufen** – root, oder Code, der den Server ändert | der Update-Dienst `modulstack-update` |
| **Große Datenmengen am Stück** – Ströme über viele hundert MB | Voll-Sicherung packen und verschlüsseln, große Exporte |
| **Fremden Code ausführen** – im Sandkasten, mit Grenzen | Rust- und Skript-Code von Modulen (WASM) |

Was **kein** Kandidat ist, steht unten unter [Was in Python bleibt](#was-in-python-bleibt).

## Drei Wege, Rust einzubinden

| Weg | Wie | Wofür | Heute schon so |
|---|---|---|---|
| **1 Erweiterung im Prozess** | ein Rust-Paket `modulstack_native` mit PyO3, als Wheel gebaut (maturin); Python ruft `from core.backend.native import tabular` | schnelle, reine Funktionen: Parser, Prüfsummen, Packen | `cryptography`, `nh3` (Bereinigen von HTML), `pydantic_core` sind Rust im Prozess |
| **2 Eigenes Programm** | eine Binärdatei, aufgerufen mit Argumentliste, Frist und festen Grenzen (`run_logged`) | was andere Rechte hat (root) oder abstürzen darf, ohne die App mitzunehmen | — |
| **3 WebAssembly (WASM)** | `wasmtime` im Core (über Weg 1), Module liefern `.wasm` mit | **Rust für Module**: fremder Code im Sandkasten, plattformunabhängig | — |

Python bleibt der Gastgeber: Django nimmt Anfragen an, prüft Rechte und ruft Rust dort, wo es zählt.
Ein Rust-Teil kennt keine Datenbank, keine Sitzung und kein Modul – er bekommt Bytes und Grenzen und gibt
Daten oder einen Fehler zurück.

## Kandidaten im Core

| Teil | Heute | Warum Rust | Weg | Stufe |
|---|---|---|---|---|
| **Tabellen lesen:** CSV, Excel (xlsx), vCard | `platform/tabular.py`, `platform/xml_scan.py` – eigener Scanner ohne XML-Parser, Grenze **10 000 Zeilen** | Sicherheit (fremde Dateien, selbstgeschriebener Scanner) und Tempo (größere Dateien möglich, Import aus CSV/Excel aus [1.3.8](../v1-3-8/index.md)) | 1 | 1 |
| **Text aus Word lesen** (docx) | `docx_text` in den Gesprächen von Skript | dieselbe Art fremder Datei; wird eine öffentliche Funktion des Core, die Module nutzen | 1 | 1 |
| ~~**Pakete prüfen und entpacken**~~ (gestrichen, siehe [Stufe 2](#stufe-2-signaturen-7112026)) | `installer/manifest.py` (`check_archive`: Pfade, Symlinks, Größe, Verhältnis) und `installer/runner.py` (`extractall`) – Prüfen und Entpacken sind zwei Schritte | Sicherheit: Code von außen; ein Schritt, der beim Entpacken die **echten** Bytes zählt, nicht die angegebenen | 2 | 2 |
| **Signaturen prüfen** | `platform/signatures.py` ruft `ssh-keygen -Y verify` als Unterprozess | kein fremdes Programm mehr nötig, gleiche Prüfung (SSHSIG) im Prozess | 1 | 2 |
| **Update-Dienst als root** | `modulstack-update` (Shell und eine root-eigene Kopie von `channels.py`): Paket laden, Prüfsumme, Sicherung, tauschen | Sicherheit: läuft als root, lädt aus dem Netz; mit [Editionen](../v1-3/editionen.md) kommt der Business-Schlüssel dazu | 2 | 3 |
| **Voll-Sicherung packen und verschlüsseln** | `platform/fullbackup/archive.py`, `crypto.py` (Python-Schleife über `cryptography`) | Tempo bei großen Datenmengen; nur nach Messung | 1 | 5 |
| **Große Exporte schreiben** (xlsx, CSV) | `tabular.write_xlsx`, `platform/list_export.py` | Tempo bei großen Listen; nur nach Messung | 1 | 5 |

**Messen vor dem Umbau:** Für die Tempo-Kandidaten (Stufe 5) gibt es zuerst einen Messpunkt im
Leistungstest (`register_load_check`, `npm run leistung`). Umgebaut wird nur, was dort die Grenze reißt.

## Was in Python bleibt

| Teil | Warum |
|---|---|
| Anmeldung, Sitzung, CSRF, Passwörter, zweiter Faktor | Django ist geprüft und gepflegt; ein Nachbau wäre ein neues Risiko, kein Gewinn (`docs/konzept/sicherheit.md`: Bausteine nehmen, nicht neu bauen) |
| Rechte, Sicherheitsvertrag (`access.py`, `missing_write_rights`, `SESSION_ONLY`) | hängen am ORM und an den Modulen; eine zweite Rechte-Logik wäre verboten |
| Kryptografie (`sealed.py`, Edition, Signaturen der Sitzung) | `cryptography` ist innen schon Rust; keine eigene Kryptografie |
| HTML bereinigen | `nh3` ist schon Rust |
| Abfragen und Listen | der Engpass ist die Datenbank: die Übersicht der Kampagnen wurde mit einer besseren Abfrage von 1 236 auf 683 ms schneller, nicht mit einer anderen Sprache |
| Dateien ausliefern | macht Caddy (`X-Accel-Redirect`), Python liefert keine Bytes |

## Rust für Module

**Module nutzen Rust über WebAssembly, nicht als eingebaute Binärdatei.**

Warum nicht als PyO3-Erweiterung im Modul: Ein Store-Paket müsste kompilierte Dateien je Plattform
(amd64, arm64, glibc-Fassung) mitbringen, sie liefen mit allen Rechten im Prozess der App, und ein
Fehler darin könnte ihn abstürzen lassen. Prüfen ließe sich so ein Paket kaum.

**WASM** löst alle drei Punkte:

- **Eine Datei für alle Plattformen:** `modules/<modul>/wasm/<name>.wasm`, gebaut mit
  `cargo build --target wasm32-wasip2`, im Paket wie jede andere Datei, mit Prüfsumme und Signatur.
- **Sandkasten:** kein Zugriff auf Dateien, Netz oder Umgebung, außer der Core reicht ihn ausdrücklich
  durch – und nur, was die `permissions` der `module.json` erlauben (`db` → `ws.get`/`ws.save` mit den
  Rechten des Kontos, `network` → über `outbound/client.py` mit dessen Regeln).
- **Grenzen:** Rechenzeit (fuel), Speicher und Laufzeit je Aufruf; wird eine überschritten, endet nur der
  Aufruf, mit Fehler und Eintrag im Protokoll.

**Schnittstelle** (Komponentenmodell, WIT): Der Core legt eine Welt `modulstack:module` fest, mit
`log`, `get`, `save`, `http` (nur mit Recht) und Ein- und Ausgabe als JSON. Python ruft:

```python
from core.backend.native import wasm

ergebnis = wasm.call("crm", "dubletten", "finde", {"rows": rows}, user=request.user)
```

**Wofür Module es nutzen:** rechenlastige Teile mit klarer Eingabe – Dubletten finden, Bewertungen und
Prognosen, Audio- und Textanalyse, eigene Dateiformate lesen. Endpunkte, Modelle und Oberfläche bleiben
im Modul in Python und Svelte.

**Mit den Server-Skripten aus [1.3.4](../v1-3-4/index.md#ebene-2--kleine-skripte):** Dort ist für
kleine Skripte von Admins **RestrictedPython** in einem eigenen Prozess geplant. **Entschieden am
6.11.2026:** Die Server-Skripte laufen stattdessen im selben **WASM-Sandkasten** – ein Sandkasten statt
zwei, und einer, dessen Grenzen das Laufzeitsystem erzwingt statt einer eingeschränkten Sprache. Welche
Skriptsprache im Sandkasten läuft (etwa Python oder JavaScript, nach WASM übersetzt), klärt Stufe 4.

**Schichtregeln:** Ein Modul ruft WASM nur über `core.backend.native.wasm`, nie `wasmtime` selbst. Den
Rust-Quelltext seines `.wasm` legt es unter `modules/<modul>/wasm/src/` ab (AGPL, wie das Modul), damit
jeder das Paket nachbauen kann.

## Bau und Auslieferung

- **Ort:** ein Cargo-Workspace unter `core/native/` mit `modulstack_native` (Weg 1, PyO3) und den
  Programmen (Weg 2). `core/` bleibt modulfrei – auch in Rust.
- **Gebaut wird am Mac beim Freigeben** (`npm run release`, wie Oberfläche und Doku, [Kanäle](../v1-3/kanaele.md)):
  Wheels und Programme für **Linux amd64 und arm64** (entschieden 6.11.2026), ins Paket gelegt. Der Server baut kein Rust. Das
  Docker-Image baut es in einer eigenen Stufe.
- **Ohne Rust im Notfall:** Solange eine Rust-Fassung neu ist, bleibt die Python-Fassung daneben, und
  `MODULSTACK_NATIVE=0` schaltet zurück. Erst wenn die Rust-Fassung eine Version lang ohne Fehler lief,
  fällt die Python-Fassung weg.
- **Entwicklung:** `rustup` mit den Zielen `wasm32-wasip2` und Linux; `npm run check` ruft `cargo fmt
  --check`, `cargo clippy -D warnings` und `cargo test`.

## Regeln für Rust im Projekt

Stehen seit 6.11.2026 hier und in
[`docs/konzept/sicherheit.md`](../../konzept/sicherheit.md#regeln-beim-entwerfen):

- `#![forbid(unsafe_code)]` in jedem Paket; ausgenommen nur die Grenze zu Python, die PyO3 erzeugt.
- **Kein Panic über die Grenze:** jeder Aufruf aus Python fängt Panics und gibt einen Python-Fehler ohne
  Pfad- und Speicherdetails zurück.
- **Grenzen sind Pflicht:** jede Funktion, die fremde Daten liest, nimmt Höchstwerte für Größe, Zahl und
  Tiefe – dieselben, die heute in Python stehen (`MAX_ROWS`, `MAX_UNPACKED_BYTES` …), aus einer Quelle.
- **Fuzzing** (`cargo fuzz`) für jeden Parser, vor dem Einbau und in `npm run security`.
- **Abhängigkeiten** mit `cargo deny` (Lizenzen verträglich mit AGPL, bekannte Lücken) und `cargo audit`
  in `npm run security`; neue Pakete nur mit Grund.
- **Gleiche Ergebnisse:** Jeder Rust-Teil besteht die Tests seiner Python-Fassung und einen Vergleich auf
  einer Sammlung echter und kaputter Dateien.
- **Keine eigene Kryptografie** – in Rust wie in Python.

## Stufen

| Stufe | Was | Aufwand | Status |
|---|---|---|---|
| 0 | Gerüst: Cargo-Workspace `core/native/`, PyO3 und maturin, Bau für amd64/arm64 im Release und im Docker-Image, Prüfungen in `npm run check` und `npm run security`, Schalter `MODULSTACK_NATIVE` | 1 Woche | ✅ (6.11.2026) |
| 1 | **Tabellen und Word lesen** in Rust: CSV, xlsx, vCard, docx; gleiche Tests, Vergleich, Fuzzing; Grenze von 10 000 Zeilen neu bestimmen | 1 Woche | ✅ (7.11.2026) – offen nur die Grenze von 10 000 Zeilen |
| 2 | **Signaturen** ohne `ssh-keygen` (Ed25519); das Entpacken bleibt in Python ([Begründung](#stufe-2-signaturen-7112026)) | 1–1½ Wochen | ✅ (7.11.2026) |
| 3 | **Update-Dienst** als Rust-Programm (root): (a) fremde Daten lesen – Kanal-Regel, Auftrag der App, Stand; (b) Paket laden und prüfen, Business-Schlüssel; (c) Sicherung, Tauschen, Rückweg | 2 Wochen | 🚧 (a) ✅, (b) anders gelöst ✅ (7.11.2026), (c) ○ |
| 4 | **WASM für Module:** `wasmtime`, Welt `modulstack:module`, Rechte aus `permissions`, Grenzen, Beispielmodul, eigenes Sicherheits-Review | 3–4 Wochen | ○ |
| 5 | Nach Messung: Voll-Sicherung packen und verschlüsseln, große Exporte | je 1 Woche | ○ |

Zusammen etwa **9 bis 11 Wochen**, verteilbar: Stufe 1 bis 3 bringen die Sicherheit, Stufe 4 bringt Rust
für Module, Stufe 5 nur, wo gemessen nötig.

**Fertig, wenn** Import, Signaturprüfung und Update-Dienst in Rust laufen und ihre Python-Tests bestehen, ein
Modul eine eigene `.wasm`-Funktion mit seinen Rechten und Grenzen aufruft, und `npm run check` und
`npm run security` Rust mitprüfen.

## Stufe 3: Update-Dienst (ab 7.11.2026)

`modulstack-update` (`update.sh`) bleibt vorerst das Skript, das alles der Reihe nach tut; was darin als
root fremde Daten liest, übernimmt Schritt für Schritt das Programm `modulstack-update-tool`
(`core/native/modulstack_update/`). Alles auf einmal neu zu schreiben, wäre am heikelsten Ort der größte
Sprung.

- **(a) Fremde Daten lesen** ✅ (7.11.2026): die Kanal-Regel (`channels.rs`, statt `python3 channels.py`
  als root), der Auftrag der App (`update.json`, vom Dienst-Benutzer geschrieben), der letzte Fehlschlag
  und der Stand für die App (`status.json`, neu geschrieben und getauscht, Rechte 640). Grenzen: Auftrag
  4 KiB, Tags 16 MiB, Stand 1 MiB.
  - **Gleich entschieden:** `test_update_tool.py` vergleicht das Programm mit `channels.py` (rund 1 000
    zufällige Tags mit Nullen vorne, langen Zahlen, Leerraum, Zeilen aus `git ls-remote`, Zeilenenden,
    die nur Python kennt) und mit den Python-Stücken, die `update.sh` ohne das Programm nimmt – sie
    werden aus dem Skript gelesen, nicht abgeschrieben.
  - **Dabei gefunden:** `channels.py` nahm mit `\d` auch Ziffern anderer Schriften (`v١.3.0`); jetzt nur
    ASCII, wie Rust. Das Python-Stück für den Auftrag brach bei `auto` als Liste ab und – je nach Locale –
    bei Bytes außerhalb von UTF-8; ein Stand, der kein Objekt war, beendete mit `set -e` das ganze
    Update. Das Programm nimmt in diesen Fällen die Vorgaben.
  - **Ausgeliefert** wie der Rust-Teil: `npm run native -- wheels` baut es für amd64 und arm64
    (cargo-zigbuild, glibc 2.17), `npm run release` legt es nach `native/`, `install.sh --prebuilt` legt es
    root-eigen nach `/usr/local/lib/modulstack/`. `update.sh` nimmt es nur root-eigen, wenn es antwortet
    und `MODULSTACK_NATIVE` nicht `0` ist; sonst Python. Geprüft in Debian 13 auf arm64 und amd64.
  - Fuzz-Ziel `update` (rund 1,4 Millionen Läufe ohne Fund).
- **(b) Paket laden und prüfen** – anders gelöst (7.11.2026): Business lädt Paket und Code über den
  Lizenzserver ([Editionen](../v1-3/editionen.md)); das macht ein kleiner Client in `update.sh`
  (`LICENSE_CLIENT`, Python-Standardbibliothek) **als Dienst-Benutzer**, mit Frist, Größengrenze, Prüfsumme
  und nur Adressen des Lizenzservers. Root fasst die geladenen Daten nicht an – ein Rust-Programm dafür
  brächte kaum Sicherheit. Offen bleibt die **Signatur** der Releases (Prüfsumme und Paket kommen heute vom
  selben Server); die Prüfung kann `sshsig.rs` aus Stufe 2 übernehmen.
- **(c) Sicherung, Tauschen, Rückweg** ○: der Ablauf selbst (`pg_dump`, `systemctl`, Prüfung der
  Gesundheit, Zurückspielen) – zuletzt, wenn (a) und (b) im Betrieb laufen.
- **Offen:** Eine neue Fassung des Programms kommt heute nur mit `install.sh --prebuilt` auf den Server.
  Wie bei `update.sh` soll `modulstack-update` sie nach einem Update nennen und den Befehl zum Übernehmen
  zeigen – nie still.

## Stufe 2: Signaturen (7.11.2026)

- **`sshsig.rs`** in `modulstack_safe` prüft SSHSIG wie `ssh-keygen -Y verify`, mit der Bibliothek
  `ssh-key` (RustCrypto, nur Ed25519) – keine eigene Kryptografie. Gelesen wird die Vertrauensliste
  (`core/keys/allowed_signers`): Name, `namespaces="…"`, Schlüssel; der erste passende Name in der
  Reihenfolge der Liste, wie bisher.
- **Nur, was sicher gleich ist:** andere Schlüsseltypen (RSA, ECDSA, FIDO), Platzhalter in Namen oder
  Zwecken, Namenslisten und weitere Optionen (`valid-before`, `cert-authority` …) meldet Rust als
  „unsupported“, dann entscheidet `ssh-keygen` wie bisher. RSA und P-256 sind in Rust bewusst nicht dabei:
  für `rsa` gibt es eine offene Lücke (Marvin), `p256` zieht `crypto-bigint` 0.5 mit einem Hinweis von
  `cargo audit` nach sich.
- **`signatures.py`** fragt erst Rust, sonst `ssh-keygen` (`verify_ssh_keygen` bleibt,
  `MODULSTACK_NATIVE=0` schaltet zurück). Gemessen: 0,1 statt 11 ms je Prüfung, kein Unterprozess.
- **Vergleich** (`test_signatures_native.py`) mit echten Signaturen von `ssh-keygen -Y sign`: richtiger
  und falscher Schlüssel, falscher Zweck, veränderte Daten, derselbe Schlüssel unter zwei Namen, zufällig
  beschädigte Signaturen, Weiterreichen an `ssh-keygen`, RSA. Fuzz-Ziel `sshsig` (rund 3 Millionen Läufe
  ohne Fund).
- **Entpacken gestrichen:** Ein Nachbau von Prüfen und Entpacken in Rust brächte kaum Sicherheit.
  `zipfile` von Python liest jeden Eintrag höchstens bis zur angegebenen Größe und prüft die Prüfsumme
  (CRC), legt keine Symlinks und keine Rechte an, und `check_archive` prüft dieselbe Datei, die danach
  entpackt wird. Die „echten Bytes“ zählt Python also schon; ein zweiter Entpacker wäre neuer Code am
  heikelsten Ort, ohne neue Prüfung.

## Stufe 1: CSV und xlsx (6.11.2026)

- **`table.rs` und `xml_scan.rs`** in `modulstack_safe`: dieselben Regeln wie `tabular.py` und
  `xml_scan.py` – der Leser des Moduls `csv` von Python als Zustandsautomat (Leerzeilen, offenes
  Anführungszeichen am Ende, Feldgrenze 131 072), die Kodierung (UTF-8 mit BOM, sonst Windows-1252, sonst
  Latin-1), der lineare XML-Scanner, Zahlen und Zeichenreferenzen wie in Python. Ohne die Sperre von
  Python (`py.detach`).
- **`tabular.py`** liest CSV und xlsx mit Rust, wenn es da ist; die Python-Fassung bleibt daneben
  (`_read_csv_python`, `_read_xlsx_python`). Fehler kommen als Schlüssel (`rows`, `csv`, `xlsx`,
  `xlsx_size`, `no_sheet`) und werden dort der Satz an den Nutzer.
- **Vergleich** (`test_tabular_native.py`): feste Fälle und rund 9 700 zufällige, auch kaputte Eingaben,
  laufen durch beide Fassungen – gleiches Ergebnis oder gleicher Satz. Bewusst nicht gleich: benannte
  Entitäten von HTML außer den fünf von XML in einer xlsx (Python ersetzt `&nbsp;`, Rust lässt es stehen).
- **Gemessen** bei 10 000 Zeilen: xlsx 48 statt 319 ms (6,7-mal schneller), CSV gleich schnell (das Modul
  `csv` von Python ist in C) – bei CSV zählen Sicherheit und Grenzen, nicht Tempo.
- **Lieferkette:** `cargo audit` meldete für `zip` 7.3 vier Lücken (alle im Entpacken auf die Platte, das
  hier nicht genutzt wird); angehoben auf `zip` 9.4, dafür Rust ab 1.95.
- **Fuzzing** (7.11.2026): `npm run native -- fuzz` mit drei Zielen (`csv`, `xlsx`, `xml_scan`) in
  `core/native/fuzz/`, je über eine Million Läufe ohne Fund; geprüft wird, dass kein Panic entsteht und die
  Grenzen gelten.
- **vCard und docx** (7.11.2026): `vcard.rs` (Regeln von `_read_vcard`) und `docx.rs` (Regeln des
  bisherigen `docx_text`). `docx_text` ist jetzt eine Funktion des Core
  (`core/backend/platform/documents.py`), die jedes Modul nutzen kann; die CRM-Erweiterung Gespräche ruft sie.
  Dateien über 50 MB liest weiter Python (öffnet das ZIP stückweise). Vergleichstests mit rund 5 000
  zufälligen vCards und Word-Inhalten, Fuzzing für beide.
- **Offen:** die Grenze von 10 000 Zeilen neu bestimmen – eine Entscheidung über das Produkt, nicht über
  Rust (xlsx mit 10 000 Zeilen in 48 ms).

## Stufe 0: erledigt (6.11.2026) ✅

- **Workspace `core/native/`:** `modulstack_safe` (reines Rust, `unsafe` verboten, die Logik) und
  `modulstack_native` (PyO3-Grenze, `unsafe` nur dort, wo PyO3 es erzeugt). Jeder Aufruf läuft durch
  `guard`: ein Fehler wird `NativeError` mit eigenem Satz, ein Panic `NativeError("interner Fehler")` –
  nie ein `PanicException`. Python für 3.13 und neuer (`abi3`), PyO3 0.30.
- **Python-Seite `core/backend/native/`:** lädt die Erweiterung, prüft die Fassung, `MODULSTACK_NATIVE=0`
  schaltet ab; fehlt sie, läuft alles in Python weiter. Einstellungen → Über → Technische Details zeigt
  „Rust-Teil“ mit Fassung oder „läuft in Python“.
- **Bauen:** `npm run native` (ins `.venv`, Entwicklung), `npm run native -- wheels` (Linux amd64 und
  arm64 vom Mac aus mit zig, manylinux 2.17). `npm run release` legt sie als `native/` ins Paket;
  `install.sh` (mit `--prebuilt`) und `update.sh` installieren das passende, ohne ein Update abzubrechen.
  Das Docker-Image baut sie in einer eigenen Stufe (`native`) für seine Plattform.
- **Prüfen:** `npm run check` ruft `cargo fmt --check`, `cargo clippy -D warnings` und `cargo test`;
  `npm run security` ruft `cargo deny` (Lücken, Lizenzen verträglich mit AGPL, nur crates.io, `deny.toml`)
  und `cargo audit`.
- **Tests:** Grenze, Panic, Abschalten, fehlende Erweiterung (pytest); Auswahl des Pakets je Architektur
  und Weiterlaufen ohne Paket oder bei Fehler (führt die Funktion aus `install.sh` und `update.sh` aus).
- **Am Mac einrichten:** `brew install rustup cargo-deny cargo-audit`, dann `rustup default stable` und
  `rustup target add wasm32-wasip2 x86_64-unknown-linux-gnu aarch64-unknown-linux-gnu`;
  `.venv/bin/pip install -r core/native/requirements-build.txt`, dann `npm run native`.
- **Geprüft:** die vom Mac gebauten Pakete laden in Debian 12 mit Python 3.13 auf arm64 und amd64
  (Container), mit gleichem Verhalten bei Grenze und Panic; das Docker-Image baut die Stufe `native`, im
  fertigen Image ist der Rust-Teil aktiv, `MODULSTACK_NATIVE=0` schaltet ihn ab.

## Entschieden (6.11.2026)

- **Plattformen:** Linux amd64 und arm64.
- **Server-Skripte aus 1.3.4:** im WASM-Sandkasten statt mit RestrictedPython.
- **Regeln für Rust** hier und im Sicherheitskonzept.

## Offen

- **Skriptsprache im Sandkasten** für die Server-Skripte (Python oder JavaScript nach WASM übersetzt) –
  in Stufe 4.
- **Lizenzserver:** steht außerhalb des Repositories; wird er auch in Rust geschrieben, kann er die
  Prüfung der Schlüssel (`edition.py`) als gemeinsames Paket teilen.
