"""
Leistungstest mit grossen Daten (Core 1.3.8) - `manage.py leistungstest`, `npm run leistung`.

Zwei Schritte:

1. **Erzeugen:** die Demo-Anbieter der eingeschalteten Module (`register_demo_data`) mit einem Faktor
   (`DemoContext.scale`); wer es kann, legt zusaetzlich Masse an. Nur auf einer Demo-Instanz
   (`MODULSTACK_DEMO=1`) und nie im Datenordner der Entwicklung (`core/data`) - der Test braucht eine
   Wegwerf-Datenbank (`core/tools/leistung.sh` legt eine an und loescht sie danach).
2. **Messen:** jeder Messpunkt (`register_load_check`) und die des Core (Suche ueber alle Module)
   wird als Administrator aufgerufen, mehrmals; die Tabelle zeigt den Median der Zeit und die Zahl
   der Abfragen gegen die Grenzen. Die Grenzen nennt das Modul; eine Datei `--grenzen` ueberschreibt
   sie je Name (`{"crm.organizations.list": {"max_ms": 500, "max_queries": 10}}`).

Der Core kennt dabei kein Modul: er ruft, was angemeldet ist.
"""

from __future__ import annotations

import json
import secrets
import statistics
import time
from dataclasses import dataclass
from pathlib import Path

from django.conf import settings
from django.db import connection
from django.test import Client

from core.backend.registry import LOAD_CHECKS, LoadCheck
from core.backend.registry.state import is_enabled

#: Konten des Laufs - eigene Namen, damit nichts mit der Demo verwechselt wird.
ADMIN, TEAM = "leistung-admin", "leistung-team"

#: Messpunkte des Core selbst.
CORE_CHECKS = [
    LoadCheck(module="core", name="core.search", label="Suche über alle Module", path="/api/search?q=M%C3%BCller",
              max_ms=1500, max_queries=40),
]


class LoadTestRefused(Exception):
    """Kein Wegwerf-Stand - der Test laeuft nicht."""


def require_throwaway() -> None:
    from core.backend.registry.activation import REPO_ROOT

    if not settings.DEMO:
        raise LoadTestRefused("Nur auf einer Demo-Instanz (MODULSTACK_DEMO=1).")
    if Path(settings.DATA_DIR).resolve() == (REPO_ROOT / "core" / "data").resolve():
        raise LoadTestRefused("Nicht im Datenordner der Entwicklung - eigenes MODULSTACK_DATA_DIR setzen "
                              "(core/tools/leistung.sh).")


def context(scale: int = 1):
    """Zwei Konten (Administrator, Team), zwei Unternehmen - wie die Demo, ohne das Modul Demo."""
    from django.contrib.auth import get_user_model

    from core.backend.database.companies import first_company
    from core.backend.platform.demo import DemoContext
    from core.backend.platform.models import Company

    User = get_user_model()
    users = []
    for username, staff in ((ADMIN, True), (TEAM, False)):
        user = User.objects.filter(username=username).first() or User(username=username)
        user.is_staff, user.is_active = staff, True
        user.email = f"{username}@example.com"
        user.set_unusable_password()
        user.save()
        users.append(user)
    main = first_company()
    second = Company.objects.filter(short="LZ").first() or Company(short="LZ", name="Leistung Zwei")
    second.groups = ["*"]
    second.save()
    # Passwoerter, die niemand kennt - angemeldet wird im Test ohne (`force_login`).
    words = {role: secrets.token_urlsafe(18) for role in ("admin", "team", "portal")}
    return DemoContext(admin=users[0], team=users[1], companies=[main, second], passwords=words,
                       scale=max(1, int(scale)))


def generate(scale: int) -> tuple[object, list[dict], float]:
    """Alle eingeschalteten Anbieter mit Faktor - `(context, ergebnis je Anbieter, Sekunden)`."""
    from core.backend.platform import demo

    require_throwaway()
    ctx = context(scale)
    started = time.perf_counter()
    results = demo.run(ctx)
    return ctx, results, time.perf_counter() - started


def counts() -> dict[str, int]:
    """Zeilen je Tabelle der Module (ueber die Registry) - fuer die Ausgabe."""
    from core.backend.registry import all_tables, table_owner

    out = {}
    for name, table in sorted(all_tables().items()):
        owner = table_owner(name) or "core"
        model = getattr(table, "model", None)
        if owner == "core" or model is None or not is_enabled(owner):
            continue
        try:
            out[name] = model._default_manager.count()
        except Exception:  # noqa: BLE001 - eine Ansicht ohne Tabelle zaehlt nicht
            continue
    return out


@dataclass
class Measured:
    check: LoadCheck
    status: int
    ms: float
    queries: int
    max_ms: int
    max_queries: int
    skipped: str = ""

    @property
    def ok(self) -> bool:
        return not self.skipped and self.status < 400 and self.ms <= self.max_ms and self.queries <= self.max_queries

    def as_dict(self) -> dict:
        return {"name": self.check.name, "label": self.check.label, "module": self.check.module,
                "status": self.status, "ms": round(self.ms, 1), "queries": self.queries, "max_ms": self.max_ms,
                "max_queries": self.max_queries, "ok": self.ok, "skipped": self.skipped}


class _Counter:
    """Zaehlt Abfragen - ohne `connection.queries`, dessen Speicher bei 9000 Eintraegen voll ist."""

    def __init__(self):
        self.count = 0

    def __call__(self, execute, sql, params, many, context):
        self.count += 1
        return execute(sql, params, many, context)


def checks() -> list[LoadCheck]:
    """Die Messpunkte des Core und der eingeschalteten Module."""
    return [*CORE_CHECKS, *(c for c in LOAD_CHECKS if is_enabled(c.module))]


def _resolve(value, ctx):
    return value(ctx) if callable(value) else value


def measure_one(client: Client, check: LoadCheck, ctx, *, repeat: int = 3, limits: dict | None = None) -> Measured:
    limit = (limits or {}).get(check.name, {})
    max_ms = int(limit.get("max_ms", check.max_ms))
    max_queries = int(limit.get("max_queries", check.max_queries))
    path = _resolve(check.path, ctx)
    if not path:
        return Measured(check, 0, 0.0, 0, max_ms, max_queries, skipped="ohne Daten")
    body = _resolve(check.body, ctx)
    times, queries, status = [], 0, 0
    # Ein Lauf vorweg waermt Zwischenspeicher (Registry, Rechte) - gemessen wird danach.
    for attempt in range(repeat + 1):
        counter = _Counter()
        with connection.execute_wrapper(counter):
            started = time.perf_counter()
            if check.method == "GET":
                response = client.get(path)
            else:
                response = getattr(client, check.method.lower())(path, data=json.dumps(body or {}),
                                                                 content_type="application/json")
            elapsed = (time.perf_counter() - started) * 1000
        status = response.status_code
        if attempt:
            times.append(elapsed)
            queries = max(queries, counter.count)
    return Measured(check, status, statistics.median(times), queries, max_ms, max_queries)


def _client(user) -> Client:
    client = Client(SERVER_NAME="localhost", HTTP_HOST="localhost")
    # Ausdruecklich das Modell-Backend: die Bremse davor (`accounts/throttle.py`) meldet niemanden an.
    client.force_login(user, backend="django.contrib.auth.backends.ModelBackend")
    return client


def measure(ctx, *, repeat: int = 3, limits: dict | None = None, only: str = "") -> list[Measured]:
    admin = _client(ctx.admin)
    rows = []
    for check in checks():
        if only and not check.name.startswith(only):
            continue
        client = admin
        if check.user is not None:
            # Ein Messpunkt aus Sicht eines anderen Kontos (etwa eines Portal-Zugangs) - eigene Sitzung.
            user = check.user(ctx)
            if user is None:
                rows.append(Measured(check, 0, 0.0, 0, int(check.max_ms), int(check.max_queries), skipped="ohne Konto"))
                continue
            client = _client(user)
        rows.append(measure_one(client, check, ctx, repeat=repeat, limits=limits))
    return rows


def table(rows: list[Measured]) -> str:
    """Die Ausgabe als Markdown-Tabelle - so kommt sie in `docs/backend/leistung.md`."""
    lines = ["| Messpunkt | Name | Status | Zeit (ms) | Grenze | Abfragen | Grenze | |", "|---|---|---|---|---|---|---|---|"]
    for row in rows:
        mark = "–" if row.skipped else ("✅" if row.ok else "✗")
        lines.append(f"| {row.check.label or row.check.name} | `{row.check.name}` | {row.status or row.skipped} | "
                     f"{row.ms:.0f} | {row.max_ms} | {row.queries} | {row.max_queries} | {mark} |")
    return "\n".join(lines)
