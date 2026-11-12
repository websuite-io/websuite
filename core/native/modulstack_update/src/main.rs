//! `modulstack-update-tool` - die Stuecke des Update-Dienstes (`core/deploy/linux/update.sh`), die als
//! root fremde Daten lesen: bisher `python3 -I channels.py` und kleine Python-Stuecke im Skript.
//! Plan: `docs/roadmap/v1-3-10/rust.md`, Stufe 3.
//!
//!   modulstack-update-tool version
//!   modulstack-update-tool channels latest alpha|beta|business|community < tags   wie `channels.py latest`
//!                                                                     (der alte Name release gilt weiter)
//!   modulstack-update-tool channels newer A B                            Ende 0, wenn A neuer ist
//!   modulstack-update-tool channels stage TAG
//!   modulstack-update-tool request < update.json                         "kanal auto halt"
//!   modulstack-update-tool status DATEI state message channel running target trigger 0|1
//!   modulstack-update-tool failed-target DATEI
//!
//! Liegt root-eigen unter /usr/local/lib/modulstack (wie bisher channels.py) und wird nie still aus dem
//! Baum des Dienstes uebernommen. Fehlt es, nimmt update.sh die Python-Fassung.

use std::fs::{self, OpenOptions};
use std::io::{Read, Write};
use std::os::unix::fs::OpenOptionsExt;
use std::process::ExitCode;
use std::time::{SystemTime, UNIX_EPOCH};

use modulstack_safe::{channels, update};

/// Mehr als so viele Tags liest der Dienst nicht (Python las alles).
const MAX_TAGS_INPUT: u64 = 16 << 20;
/// Groesse von status.json, die gelesen wird.
const MAX_STATUS: u64 = 1 << 20;

fn stdin(limit: u64) -> Option<Vec<u8>> {
    let mut data = Vec::new();
    std::io::stdin()
        .take(limit + 1)
        .read_to_end(&mut data)
        .ok()?;
    (data.len() as u64 <= limit).then_some(data)
}

fn usage() -> ExitCode {
    eprintln!(
        "Aufruf: modulstack-update-tool version | channels latest alpha|beta|business|community < tags | channels newer A B \
         | channels stage TAG | request < update.json | status DATEI state message channel running target trigger 0|1 \
         | failed-target DATEI"
    );
    ExitCode::from(2)
}

fn print_line(text: &str) -> ExitCode {
    let mut out = std::io::stdout().lock();
    if writeln!(out, "{text}").is_err() {
        return ExitCode::FAILURE;
    }
    ExitCode::SUCCESS
}

fn channels_cmd(args: &[String]) -> ExitCode {
    match args {
        [cmd, channel] if cmd == "latest" && channels::channel_name(channel).is_some() => {
            let Some(data) = stdin(MAX_TAGS_INPUT) else {
                return ExitCode::FAILURE;
            };
            let Ok(text) = String::from_utf8(data) else {
                return ExitCode::FAILURE;
            };
            match channels::latest(channels::py_splitlines(&text), channel) {
                Some(tag) => print_line(tag),
                None => ExitCode::SUCCESS,
            }
        }
        [cmd, a, b] if cmd == "newer" => {
            if channels::newer(a, b) {
                ExitCode::SUCCESS
            } else {
                ExitCode::FAILURE
            }
        }
        [cmd, tag] if cmd == "stage" => match channels::stage_of(tag) {
            Some(stage) => print_line(stage),
            None => ExitCode::FAILURE,
        },
        _ => usage(),
    }
}

/// Neu schreiben, dann tauschen - die App liest nie eine halbe Datei.
fn write_status(path: &str, json: &str) -> std::io::Result<()> {
    let tmp = format!("{path}.neu");
    let _ = fs::remove_file(&tmp);
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o640)
        .open(&tmp)?;
    file.write_all(json.as_bytes())?;
    file.sync_all()?;
    fs::rename(&tmp, path)
}

fn main() -> ExitCode {
    let args: Vec<String> = match std::env::args_os()
        .skip(1)
        .map(|a| a.into_string())
        .collect()
    {
        Ok(args) => args,
        Err(_) => return usage(),
    };
    match args.as_slice() {
        [cmd] if cmd == "version" => print_line(env!("CARGO_PKG_VERSION")),
        [cmd, rest @ ..] if cmd == "channels" => channels_cmd(rest),
        [cmd] if cmd == "request" => match stdin(update::MAX_REQUEST as u64) {
            Some(data) => print_line(&update::request(&data)),
            None => ExitCode::FAILURE,
        },
        [
            cmd,
            path,
            state,
            message,
            channel,
            running,
            target,
            trigger,
            outdated,
        ] if cmd == "status" => {
            let secs = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map(|d| d.as_secs())
                .unwrap_or(0);
            let at = update::iso_utc(secs);
            let json = update::status_json(&update::Status {
                state,
                message,
                channel,
                running,
                target,
                trigger,
                scripts_outdated: outdated == "1",
                at: &at,
            });
            match write_status(path, &json) {
                Ok(()) => ExitCode::SUCCESS,
                Err(_) => {
                    eprintln!("status.json liess sich nicht schreiben.");
                    ExitCode::FAILURE
                }
            }
        }
        [cmd, path] if cmd == "failed-target" => {
            let mut data = Vec::new();
            if let Ok(file) = fs::File::open(path) {
                let _ = file.take(MAX_STATUS).read_to_end(&mut data);
            }
            let target = update::failed_target(&data);
            print_line(&target)
        }
        _ => usage(),
    }
}
