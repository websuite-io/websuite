"""
Demo-Daten der Webseiten (Core 1.3.7) - nur auf einer Demo-Instanz (`MODULSTACK_DEMO=1`).

Sechs erfundene Seiten unter `.example` (nie eine echte Adresse) in jedem Zustand, den die Uebersicht
zeigen kann: laeuft, langsam, Fehler, nicht erreichbar, Zertifikat laeuft bald ab, offene Updates. Je
Seite der Verlauf der Erreichbarkeit der letzten 24 Stunden und - bei vieren - Besucher der letzten 30
Tage, wie sie Umami liefern wuerde. Ohne Verbindungen: auf einer Demo geht nichts nach aussen, und die
Pruefung nach Zeitplan laesst den Stand dort stehen (`checks.check_all_reachability`).

Mit `scale` (Leistungstest, Core 1.3.8) je Faktor `BULK_PER_SCALE` Seiten mehr, je mit kurzem Verlauf.
Geloescht wird mit der Vorgabe (alle Zeilen der App `webseiten`).
"""

from __future__ import annotations

from datetime import timedelta

from core.backend.i18n import tr_later

from .models import Website, WebsiteCheck, WebsiteDay

#: Name, Adresse, Status, Antwortzeit (ms), Zertifikat noch Tage, Updates (Kern, Plugins), Besucher pro Tag.
SITES = [
    ("Bäckerei Sonnenschein", "https://baeckerei-sonnenschein.example", Website.OK, 420, 61, (0, 2), 140),
    ("Autohaus Berger", "https://autohaus-berger.example", Website.OK, 780, 44, (1, 3), 310),
    ("Kanzlei Lehmann", "https://kanzlei-lehmann.example", Website.SLOW, 3900, 72, (0, 0), 55),
    ("Physio am Markt", "https://physio-am-markt.example", Website.OK, 510, 9, (0, 1), 90),
    ("Gartenbau Krüger – Shop", "https://shop.gartenbau-krueger.example", Website.DOWN, None, 35, (0, 0), None),
    ("Hotel Seeblick", "https://hotel-seeblick.example", Website.ERROR, 230, 80, (0, 5), None),
]

NOTES = {
    "Autohaus Berger": "Wartungsvertrag: Updates jeden ersten Dienstag im Monat.",
    "Gartenbau Krüger – Shop": "Hoster informiert, Ticket offen.",
}

DETAIL = {Website.DOWN: "Keine Verbindung zum Server.", Website.ERROR: "Der Server antwortet mit 500.",
          Website.SLOW: "Antwort nach 3,9 s."}

PLUGINS = ["WooCommerce", "Yoast SEO", "Contact Form 7", "Wordfence", "UpdraftPlus", "Elementor"]

#: Je Faktor (`DemoContext.scale`) so viele Seiten mehr - `--scale 1000` gibt 1 000 Seiten mit 24 000 Pruefungen.
BULK_PER_SCALE = 1
BULK_CHECKS = 24
BATCH = 1000


def _updates(core: int, plugins: int) -> dict:
    return {
        "core": [{"name": "WordPress", "version": "6.6.2", "new_version": "6.7.1"}] if core else [],
        "plugins": [{"name": name, "version": "1.0", "new_version": "1.1"} for name in PLUGINS[:plugins]],
        "themes": [],
    }


def _create_with_times(model, rows: list, times: list) -> None:
    """`bulk_create` setzt `created_at` auf jetzt - danach die Zeit des Verlaufs (`bulk_update` laesst sie stehen)."""
    model.objects.bulk_create(rows, batch_size=BATCH)
    for row, moment in zip(rows, times):
        row.created_at = moment
    model.objects.bulk_update(rows, ["created_at"], batch_size=BATCH)


def create(context) -> dict:
    rng = context.random("webseiten")
    now = context.now
    today = now.date()
    checks, times, days = [], [], []
    for name, url, status, ms, cert_days, (core, plugins), visitors in SITES:
        problem = status != Website.OK
        site = Website.objects.create(
            user=context.team, name=name, url=url, notes=NOTES.get(name, ""), status=status,
            http_status={Website.DOWN: None, Website.ERROR: 500}.get(status, 200), response_ms=ms,
            status_detail=DETAIL.get(status, ""), checked_at=now - timedelta(minutes=rng.randint(1, 14)),
            problem_since=now - timedelta(hours=2) if problem else None,
            cert_expires_at=now + timedelta(days=cert_days), cert_issuer="Let's Encrypt",
            wp_version="6.6.2" if core else "6.7.1", php_version=rng.choice(["8.1", "8.2", "8.3"]),
            updates=_updates(core, plugins), updates_count=core + plugins,
            health={"good": rng.randint(15, 22), "recommended": rng.randint(0, 4), "critical": 1 if status == Website.ERROR else 0},
            wordpress_checked_at=now - timedelta(hours=rng.randint(1, 20)),
            visitors_today=round(visitors * 0.4) if visitors else None,
            visitors_7d=visitors * 7 if visitors else None,
            visitors_prev_7d=round(visitors * 7 * rng.uniform(0.8, 1.15)) if visitors else None,
            pageviews_7d=round(visitors * 7 * 2.3) if visitors else None,
            umami_checked_at=now - timedelta(minutes=rng.randint(5, 55)) if visitors else None,
        )
        # Alle 15 Minuten eine Pruefung, die letzten 24 Stunden; ein Problem seit zwei Stunden (8 Pruefungen).
        for step in range(96):
            failing = problem and step < 8
            checks.append(WebsiteCheck(
                user=None, website=site, status=status if failing or status == Website.SLOW else Website.OK,
                http_status=None if failing and status == Website.DOWN else (500 if failing else 200),
                response_ms=None if failing and status == Website.DOWN else max(80, round((ms or 600) * rng.uniform(0.7, 1.3)))))
            times.append(now - timedelta(minutes=15 * step))
        if visitors:
            for back in range(30):
                count = max(0, round(visitors * rng.uniform(0.6, 1.3) * (0.6 if (today - timedelta(days=back)).weekday() >= 5 else 1)))
                days.append(WebsiteDay(user=None, website=site, day=today - timedelta(days=back), visitors=count,
                                       pageviews=round(count * rng.uniform(1.8, 2.8))))
    _create_with_times(WebsiteCheck, checks, times)
    WebsiteDay.objects.bulk_create(days, batch_size=BATCH)
    count = len(SITES)
    if getattr(context, "scale", 1) > 1:
        count += bulk(context, BULK_PER_SCALE * context.scale)
    return {"summary": tr_later("{count} Webseiten mit Verlauf", count=count)}


def bulk(context, count: int) -> int:
    """Masse fuer den Leistungstest - mit `bulk_create`, Adressen unter `.example`."""
    rng = context.random("webseiten.bulk")
    now = context.now
    statuses = [Website.OK] * 8 + [Website.SLOW, Website.DOWN]
    users = [context.admin, context.team]
    for offset in range(0, count, BATCH):
        sites = []
        for index in range(offset, min(count, offset + BATCH)):
            status = statuses[index % len(statuses)]
            plugins = index % 4
            sites.append(Website(
                user=users[index % 2], name=f"Kundenseite {index + 1:05d}", url=f"https://kunde-{index + 1:05d}.example",
                status=status, http_status=None if status == Website.DOWN else 200,
                response_ms=None if status == Website.DOWN else rng.randint(150, 4500 if status == Website.SLOW else 1500),
                checked_at=now, problem_since=now - timedelta(hours=1) if status != Website.OK else None,
                cert_expires_at=now + timedelta(days=rng.randint(3, 90)), cert_issuer="Let's Encrypt",
                wp_version="6.7.1", php_version="8.2", updates=_updates(0, plugins), updates_count=plugins,
                visitors_7d=rng.randint(0, 5000) if index % 2 else None))
        Website.objects.bulk_create(sites)
        checks, times = [], []
        for site in sites:
            for step in range(BULK_CHECKS):
                checks.append(WebsiteCheck(user=None, website=site, status=site.status, http_status=site.http_status,
                                           response_ms=site.response_ms))
                times.append(now - timedelta(minutes=15 * step))
        _create_with_times(WebsiteCheck, checks, times)
    return count
