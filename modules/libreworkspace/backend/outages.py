"""
Ausfaelle der Apps und ihrer Teile - geoeffnet und geschlossen vom Blick (`health.py`).

- **Oeffnen:** eine App wechselt nach „gestört“ (`degraded`) oder „aus“ (`stopped`, `failed`), ein
  Teil nach `trouble` oder `down`. Steht der Ausfall schon offen in der Tabelle, bleibt es dieser
  eine - auch nach einem Neustart der WebSuite, denn offen ist, was in der Tabelle offen ist, nicht
  was im Speicher steht. Wird es schlimmer (gestört → aus), steht der schlimmere Zustand daran.
- **Schliessen:** die App laeuft wieder (`running`), der Teil ist `up` - oder es gibt sie nicht
  mehr (deinstalliert, Teil entfernt, Monitor weg oder Erweiterung aus). „Unbekannt“ aendert nichts: ohne Antwort ist nichts bewiesen.
- **Ereignisse:** `libreworkspace.outage.started` und `.ended` - Automationen machen daraus etwa
  eine Mail.
- **Verfuegbarkeit:** je App der Anteil der Zeit ohne Ausfall der App selbst in 24 h, 7, 30 und
  90 Tagen, dazu Zahl, laengster und mittlerer Ausfall.
- **Monitore** von aussen (`monitors.py`, Uptime Kuma) zaehlen als Teil `Monitor: <name>` ihrer App
  (ohne Zuordnung unter „Uptime Kuma“); den Zustand der App aendern sie nicht.
- **Aufraeumen:** Ausfaelle, die vor mehr als 400 Tagen endeten, gehen.
"""

from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from core.backend.platform.events import notify

from .models import Outage

APP_BAD = {"degraded": 1, "stopped": 2, "failed": 3}
APP_GOOD = {"running"}
PART_BAD = {"trouble": 1, "down": 2}
PART_GOOD = {"up"}
#: Monitore von aussen (Uptime Kuma): Zustand -> Zustand eines Teils; Wartung zaehlt nicht.
MONITOR_STATES = {"up": "up", "down": "down", "pending": "trouble"}
MONITOR_APP, MONITOR_APP_NAME, MONITOR_PREFIX = "uptimekuma", "Uptime Kuma", "Monitor: "
#: Tage, nach denen ein geschlossener Ausfall geht.
KEEP_DAYS = 400
#: Zeitraeume der Verfuegbarkeit - Schluessel fuer die Oberflaeche.
WINDOWS = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30), "90d": timedelta(days=90)}


def _event(outage: Outage) -> dict:
    return {
        "id": str(outage.pk),
        "app": outage.app,
        "app_name": outage.app_name,
        "part": outage.part,
        "kind": outage.kind,
        "state": outage.state,
        "started_at": outage.started_at.isoformat(),
        "ended_at": outage.ended_at.isoformat() if outage.ended_at else None,
        "duration_seconds": outage.duration_seconds,
    }


def _close(outage: Outage, now) -> None:
    outage.ended_at = now
    outage.duration_seconds = max(0, int((now - outage.started_at).total_seconds()))
    outage.save(update_fields=["ended_at", "duration_seconds"])
    notify("libreworkspace.outage.ended", _event(outage))


def _states(overview: dict) -> dict[tuple[str, str], dict]:
    """{(app, teil): {state, kind, name}} - Teil leer fuer die App selbst."""
    found: dict[tuple[str, str], dict] = {}
    for app in overview.get("apps") or []:
        app_id = str(app.get("id") or "")
        if not app_id:
            continue
        name = str(app.get("name") or app_id)[:200]
        found[(app_id, "")] = {"state": str(app.get("health") or "unknown"), "kind": "", "name": name}
        for part in app.get("parts") or []:
            part_name = str(part.get("name") or "")[:200]
            if part_name:
                found[(app_id, part_name)] = {"state": str(part.get("state") or "unknown"),
                                              "kind": str(part.get("kind") or "")[:10], "name": name}
    # Monitore von aussen (`monitors.py`): ein Teil der App, der er zugeordnet ist, sonst „Uptime Kuma“.
    for monitor in overview.get("monitors") or []:
        state = MONITOR_STATES.get(str(monitor.get("state") or ""))
        name = str(monitor.get("name") or "")[:180]
        if state is None or not name:
            continue
        app_id = str(monitor.get("app") or "") or MONITOR_APP
        app_name = found.get((app_id, ""), {}).get("name") or (MONITOR_APP_NAME if app_id == MONITOR_APP else app_id)
        found[(app_id, f"{MONITOR_PREFIX}{name}")] = {"state": state, "kind": "monitor", "name": app_name}
    return found


@transaction.atomic
def record(overview: dict, now=None) -> tuple[int, int]:
    """Ausfaelle nach diesem Blick oeffnen und schliessen - `(geoeffnet, geschlossen)`."""
    now = now or timezone.now()
    current = _states(overview)
    open_rows = {(o.app, o.part): o for o in Outage.objects.select_for_update().filter(ended_at__isnull=True)}
    opened = closed = 0
    for key, info in current.items():
        bad, good = (APP_BAD, APP_GOOD) if key[1] == "" else (PART_BAD, PART_GOOD)
        state = info["state"]
        row = open_rows.get(key)
        if state in bad:
            if row is None:
                row = Outage.objects.create(app=key[0], part=key[1], kind=info["kind"], app_name=info["name"],
                                            state=state, started_at=now)
                notify("libreworkspace.outage.started", _event(row))
                opened += 1
            elif bad.get(state, 0) > bad.get(row.state, 0):
                row.state = state
                row.save(update_fields=["state"])
        elif state in good and row is not None:
            _close(row, now)
            closed += 1
    # Weg ist weg: eine deinstallierte App, ein entfernter Container hat keinen Ausfall mehr.
    for key, row in open_rows.items():
        # Antwortet eine Quelle der Monitore nicht, ist nichts bewiesen - ihre Ausfaelle bleiben offen.
        if row.kind == "monitor" and overview.get("monitor_errors"):
            continue
        if key not in current:
            _close(row, now)
            closed += 1
    return opened, closed


def cleanup(now=None) -> int:
    now = now or timezone.now()
    deleted, _ = Outage.objects.filter(ended_at__lt=now - timedelta(days=KEEP_DAYS)).delete()
    return deleted


def _overlap(outage: Outage, since, now) -> float:
    start = max(outage.started_at, since)
    end = min(outage.ended_at or now, now)
    return max(0.0, (end - start).total_seconds())


def availability(now=None) -> list[dict]:
    """Je App mit Ausfaellen in 90 Tagen: Verfuegbarkeit je Zeitraum, Zahl, laengster und mittlerer Ausfall."""
    now = now or timezone.now()
    since = now - WINDOWS["90d"]
    rows = list(Outage.objects.filter(part="").exclude(ended_at__lt=since))
    names: dict[str, str] = {}
    by_app: dict[str, list[Outage]] = {}
    for row in rows:
        by_app.setdefault(row.app, []).append(row)
        names.setdefault(row.app, row.app_name or row.app)
    parts = Outage.objects.filter(started_at__gte=since).exclude(part="").values_list("app", flat=True)
    part_counts: dict[str, int] = {}
    for app in parts:
        part_counts[app] = part_counts.get(app, 0) + 1
    out = []
    for app, outages in by_app.items():
        windows = {}
        for key, span in WINDOWS.items():
            start = now - span
            down = sum(_overlap(o, start, now) for o in outages)
            windows[key] = round(max(0.0, 100.0 - down / span.total_seconds() * 100), 3)
        durations = [(o.ended_at or now) - o.started_at for o in outages]
        seconds = [int(d.total_seconds()) for d in durations]
        out.append({
            "app": app,
            "name": names[app],
            "availability": windows,
            "count": len(outages),
            "open": sum(1 for o in outages if o.ended_at is None),
            "longest_seconds": max(seconds) if seconds else 0,
            "mean_seconds": int(sum(seconds) / len(seconds)) if seconds else 0,
            "part_outages": part_counts.get(app, 0),
        })
    return sorted(out, key=lambda a: (a["availability"]["30d"], a["name"].lower()))


def as_dict(outage: Outage, now=None) -> dict:
    now = now or timezone.now()
    running = outage.ended_at is None
    return {
        "id": outage.pk,
        "app": outage.app,
        "app_name": outage.app_name or outage.app,
        "part": outage.part,
        "kind": outage.kind,
        "state": outage.state,
        "started_at": outage.started_at.isoformat(),
        "ended_at": outage.ended_at.isoformat() if outage.ended_at else None,
        "duration_seconds": int((now - outage.started_at).total_seconds()) if running else outage.duration_seconds,
        "open": running,
    }


def recent(app: str | None = None, limit: int = 100) -> list[dict]:
    queryset = Outage.objects.all()
    if app:
        queryset = queryset.filter(app=app)
    now = timezone.now()
    return [as_dict(o, now) for o in queryset.order_by("-started_at")[:limit]]


# --- Sicherung -------------------------------------------------------------------


class OutagesBackup:
    """
    Die Ausfaelle in der Sicherung - nur in der eines Administrators (die Seite ist nur fuer sie).

    Eingelesen wird, was fehlt: gleiche App, gleicher Teil, gleicher Beginn ist derselbe Ausfall.
    Offene Ausfaelle kommen als offen zurueck - der naechste Blick schliesst sie, wenn alles laeuft.
    """

    module = "libreworkspace"
    order = 90
    FIELDS = ("app", "app_name", "part", "kind", "state", "started_at", "ended_at", "duration_seconds")

    def tables(self):
        return ()

    def export(self, user):
        from core.backend.database.tables import Table

        queryset = Outage.objects.order_by("started_at") if user.is_staff else Outage.objects.none()
        yield "libreworkspace_outages", Table(Outage, self.FIELDS), queryset

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - die Ausfaelle gehoeren dem Server, nicht einem Konto."""

    def restore(self, user, data, open_file, written_paths):
        from core.backend.platform.backup import as_int, as_time

        if not user.is_staff:
            return {}
        existing = set(Outage.objects.values_list("app", "part", "started_at"))
        new = []
        for row in data.get("libreworkspace_outages") or []:
            if not isinstance(row, dict):
                continue
            started = as_time(row.get("started_at"))
            app = str(row.get("app") or "")[:64]
            part = str(row.get("part") or "")[:200]
            if not app or started is None or (app, part, started) in existing:
                continue
            ended = as_time(row.get("ended_at"))
            new.append(Outage(app=app, part=part, app_name=str(row.get("app_name") or "")[:200],
                              kind=str(row.get("kind") or "")[:10], state=str(row.get("state") or "down")[:20],
                              started_at=started, ended_at=ended,
                              duration_seconds=as_int(row.get("duration_seconds")) if ended else None))
            existing.add((app, part, started))
        Outage.objects.bulk_create(new)
        return {"Ausfälle der Apps": len(new)} if new else {}
