"""
Bericht und Prompt zur Pruefung einer App - Seite „Gesundheit“ (Server 0.1.3).

Beides entsteht aus derselben Pruefung (`/api/v2/health/apps/<id>/check/` der Erweiterung, dort
schon geschwaerzt) und den letzten Ausfaellen der App:

- **Bericht** - Markdown zum Herunterladen: App, Zeit, Server, alle Pruefungen, Logs, Ausfaelle.
- **Prompt** - derselbe Inhalt mit einer Bitte an eine KI davor (Ursache, Bestaetigung, Reparatur).
  Er wird nur angezeigt und kopiert; diese Datei schickt nichts an eine KI.

Geschwaerzt wird hier ein zweites Mal (`redact`): die Erweiterung tut es schon, aber ein Bericht
geht in Mails und Chats - doppelt haelt besser.
"""

from __future__ import annotations

import re

from core.backend.i18n import tr

# Dieselben Muster wie in der Erweiterung - reines Python, ohne Django und Libre Workspace.
from modules.libreworkspace.server.websuite.api.redact import text as redact

GIB = 1024**3


def _fence(body: str) -> str:
    """Ein Codeblock, dessen Zaun im Inhalt nicht vorkommt."""
    longest = max((len(m) for m in re.findall(r"`+", body)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{body}\n{fence}"


def duration(seconds) -> str:
    if seconds is None:
        return "–"
    seconds = int(seconds)
    days, rest = divmod(seconds, 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days} d {hours} h"
    if hours:
        return f"{hours} h {minutes} min"
    return f"{minutes} min" if minutes else f"{seconds} s"


def _mark(ok) -> str:
    return "✅" if ok is True else "❌" if ok is False else "ℹ️"


def _check_labels() -> dict:
    """Je Pruefung ihr Name - jeder `tr()` mit festem Text, damit der Katalog ihn findet."""
    return {
        "running": tr("Läuft"),
        "health": tr("Health-Check"),
        "exit_code": tr("Exit-Code"),
        "restarts": tr("Neustarts"),
        "image": tr("Abbild"),
        "ports": tr("Ports"),
        "volume": tr("Platz des Volumes"),
        "result": tr("Ergebnis des letzten Laufs"),
        "reachable": tr("Adresse erreichbar"),
    }


def _check_label(check_id: str) -> str:
    return _check_labels().get(check_id, check_id)


def _server(server: dict | None) -> list[str]:
    if not server:
        return [tr("Keine Werte des Servers.")]
    lines = []
    ram, swap, load = server.get("ram"), server.get("swap"), server.get("load")
    if ram:
        lines.append(tr("- RAM: {used} von {total} MiB belegt ({percent} %), {free} MiB frei",
                        used=ram["used_mb"], total=ram["total_mb"], percent=ram["percent"], free=ram["available_mb"]))
    if swap and swap.get("total_mb"):
        lines.append(tr("- Swap: {used} von {total} MiB ({percent} %)", used=swap["used_mb"],
                        total=swap["total_mb"], percent=swap["percent"]))
    for disk in server.get("disks") or []:
        lines.append(tr("- Platte {mount}: {used} von {total} GiB belegt ({percent} %)", mount=disk["mountpoint"],
                        used=round(disk["used_bytes"] / GIB, 1), total=round(disk["total_bytes"] / GIB, 1),
                        percent=disk["percent"]))
    if load:
        lines.append(tr("- Last: {one} / {five} / {fifteen} bei {cores} Kernen", one=load["one"], five=load["five"],
                        fifteen=load["fifteen"], cores=load["cores"]))
    if server.get("uptime_seconds") is not None:
        lines.append(tr("- Laufzeit seit dem Start: {time}", time=duration(server["uptime_seconds"])))
    if (server.get("reboot") or {}).get("required"):
        lines.append(tr("- Neustart nötig (nach Updates)"))
    return lines or [tr("Keine Werte des Servers.")]


def _checks(checks: list[dict]) -> list[str]:
    out = []
    for check in checks:
        line = f"- {_mark(check.get('ok'))} {_check_label(str(check.get('id')))}: {redact(str(check.get('value') or '–'))}"
        detail = redact(str(check.get("detail") or "")).strip()
        if detail:
            line += f" — {detail}" if "\n" not in detail else "\n\n" + _fence(detail)
        out.append(line)
    return out


def _outages(outages: list[dict]) -> list[str]:
    if not outages:
        return [tr("Keine Ausfälle aufgezeichnet.")]
    out = []
    for row in outages[:20]:
        what = row.get("part") or tr("die App")
        end = tr("läuft noch") if row.get("open") else row.get("ended_at", "")
        out.append(tr("- {start} – {end}: {what}, {state}, Dauer {duration}", start=row.get("started_at", ""),
                      end=end, what=what, state=row.get("state", ""), duration=duration(row.get("duration_seconds"))))
    return out


def body(check: dict, outages: list[dict]) -> str:
    """Der gemeinsame Inhalt von Bericht und Prompt."""
    app = check.get("app") or {}
    lines = [
        tr("**App:** {name} (`{id}`)", name=app.get("name", ""), id=app.get("id", "")),
        tr("**Zustand:** {state}", state=app.get("health", "unknown")),
        tr("**Geprüft:** {time}", time=check.get("checked_at", "")),
    ]
    if app.get("url"):
        lines.append(tr("**Adresse:** {url}", url=app["url"]))
    lines += ["", "## " + tr("Server"), *_server(check.get("server"))]
    lines += ["", "## " + tr("Prüfungen der App"), *_checks(check.get("checks") or [])]
    for part in check.get("parts") or []:
        kind = tr("Container") if part.get("kind") == "container" else tr("Dienst (systemd)")
        lines += ["", f"### {kind}: {part.get('name', '')}",
                  tr("Zustand: {state} ({raw}), Health-Check: {health}, Neustarts: {restarts}, gestartet: {started}",
                     state=part.get("state", ""), raw=part.get("raw_state", ""), health=part.get("health", ""),
                     restarts=part.get("restarts") if part.get("restarts") is not None else "–",
                     started=part.get("started_at") or "–"), "",
                  *_checks(part.get("checks") or []), ""]
        logs = [redact(line) for line in part.get("logs") or []]
        lines.append(tr("Letzte {count} Zeilen Log:", count=len(logs)) if logs else
                     tr("Kein Log gelesen.") if not part.get("logs_read", True) else tr("Das Log ist leer."))
        if logs:
            lines += ["", _fence("\n".join(logs))]
    lines += ["", "## " + tr("Letzte Ausfälle"), *_outages(outages)]
    return "\n".join(lines)


def report(check: dict, outages: list[dict]) -> str:
    app = check.get("app") or {}
    head = [
        "# " + tr("Bericht zur App {name}", name=app.get("name", "")),
        "",
        tr("Erstellt von WebSuite (App „Server“ → Gesundheit). Geheimnisse in Logs und Ausgaben sind geschwärzt; "
           "bitte vor dem Weitergeben trotzdem durchsehen."),
        "",
    ]
    return "\n".join(head) + body(check, outages) + "\n"


def prompt(check: dict, outages: list[dict]) -> str:
    app = check.get("app") or {}
    ask = tr(
        "Ich betreibe einen Linux-Server mit Libre Workspace (Debian, Apps als Docker-Compose-Projekte oder "
        "systemd-Dienste, Caddy davor). Die App „{name}“ hat ein Problem (Zustand: {state}). Unten stehen die "
        "Prüfungen, die Werte des Servers, die letzten Logzeilen jedes Teils und die letzten Ausfälle; "
        "Geheimnisse sind geschwärzt.\n\n"
        "Bitte:\n"
        "1. Nenne die wahrscheinlichste Ursache und woran du sie in den Daten erkennst.\n"
        "2. Sag mir, wie ich sie bestätige (Befehle wie docker compose ps/logs, systemctl status, journalctl).\n"
        "3. Gib die Schritte zur Reparatur, der Reihe nach und ohne Daten zu verlieren.\n"
        "4. Sag, was ich tun kann, damit es nicht wieder passiert.\n"
        "Frag nach, wenn dir etwas fehlt.",
        name=app.get("name", ""), state=app.get("health", "unknown"),
    )
    return ask + "\n\n---\n\n" + body(check, outages) + "\n"
