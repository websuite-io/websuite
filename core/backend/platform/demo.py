"""
Demo-Daten (Core 1.3.7) - eine zweite Instanz zum Vorfuehren, neben der produktiven.

Jedes Modul meldet in `ready()` an, was es als Demo anlegt (`register_demo_data` in der Registry);
der Core kennt kein Modul und ruft nur der Reihe nach (`demo_data_in_order`). Wer die Konten, die
Unternehmen und den Zeitplan dazu stellt, ist ein Modul (in WebSuite: `demo`).

**Nur auf einer Demo-Instanz.** Anlegen und vor allem Zuruecksetzen (Loeschen!) laufen nur, wenn der
Server ausdruecklich als Demo gestartet ist: `MODULSTACK_DEMO=1` (`settings.DEMO`). Das ist keine
Einstellung in der Oberflaeche - ein Admin, ein erbeuteter Zugang oder ein Fehlklick koennen eine
produktive Instanz nicht zur Demo machen. Jeder Weg hierher (API, Zeitplan, Befehl) geht durch
`require_demo`.

**Ruhig.** Waehrend des Anlegens meldet `events.emit` nichts (`events.muted`): keine Regeln, keine
Webhooks, kein Ereignisspeicher. Was die Kennzahlen zeigen sollen, schreiben die Module selbst mit
Datum in den Ereignisspeicher (`event_log.record(..., at=...)`), verteilt ueber die letzten 90 Tage.

**Wiederholbar.** Jedes Modul bekommt einen eigenen festen Zufall (`context.random(modul)`); zweimal
auf leerem Stand angelegt, entsteht derselbe Bestand (Namen, Anzahl, Status). Daten relativ zu
`context.now`.
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from datetime import datetime

from django.apps import apps
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from ninja.errors import HttpError

from core.backend import registry
from core.backend.i18n import fill
from core.backend.registry import DemoData, demo_data_in_order
from core.backend.registry.state import is_enabled

log = logging.getLogger(__name__)

#: Der feste Zufall - aendert er sich, sieht jede Demo anders aus.
SEED = "websuite-demo-2026"


class DemoRefused(Exception):
    """Keine Demo-Instanz - hier wird nichts angelegt und nichts geloescht."""


def is_demo_instance() -> bool:
    """Ist dieser Server ausdruecklich als Demo gestartet (`MODULSTACK_DEMO=1`)?"""
    return bool(getattr(settings, "DEMO", False))


def require_demo() -> None:
    if not is_demo_instance():
        raise DemoRefused("Keine Demo-Instanz (MODULSTACK_DEMO=1 fehlt) - es wird nichts angelegt oder gelöscht.")


# --- Demo-Konten: auf einer Demo nur Arbeit in den Daten, nie die Plattform -------------------------


def is_demo_account(user) -> bool:
    """Ist das ein Konto der Demo (`DemoAccount`)? Je Objekt einmal gefragt."""
    if user is None or not getattr(user, "is_authenticated", False) or getattr(user, "pk", None) is None:
        return False
    cached = getattr(user, "_modulstack_demo_account", None)
    if cached is None:
        from .models import DemoAccount

        cached = DemoAccount.objects.filter(user_id=user.pk).exists()
        try:
            user._modulstack_demo_account = cached
        except AttributeError:
            pass
    return cached


def demo_locked(user) -> bool:
    """
    Gilt fuer dieses Konto die Sperre der Demo? Nur auf einer Demo-Instanz und nur fuer Demo-Konten -
    das Konto des Betreibers (`createsuperuser`) und jede produktive Instanz bleiben unberuehrt.
    """
    return is_demo_instance() and is_demo_account(user)


def mark_accounts(users) -> None:
    """Diese Konten als Demo-Konten markieren - die Konten, die das Anlegen der Demo nutzt."""
    from .models import DemoAccount

    for user in users:
        if user is not None and getattr(user, "pk", None) is not None:
            DemoAccount.objects.get_or_create(user_id=user.pk)
            try:
                user._modulstack_demo_account = True
            except AttributeError:
                pass


def on_user_created(sender, instance, created, **kwargs):
    """
    Auf einer Demo-Instanz ist jedes neue Konto ein Demo-Konto - ausser einem Superuser (der Betreiber,
    `createsuperuser`). So bleibt auch ein Zugang gesperrt, den ein Besucher irgendwo anlegt.
    """
    if created and not kwargs.get("raw") and is_demo_instance() and not instance.is_superuser:
        mark_accounts([instance])


class DemoLocked(HttpError):
    """Ein Demo-Konto will an die Plattform (Schluessel, Module, Einstellungen …) - 403 statt Rueckfrage."""

    def __init__(self):
        from core.backend.i18n import tr

        super().__init__(403, tr("In der Demo nicht möglich."))


@dataclass
class DemoContext:
    """
    Was ein Anbieter beim Anlegen bekommt.

    - `admin`, `team`: Konten (Administrator, Team ohne Adminrecht); `users` weitere nach Namen.
    - `companies`: die Unternehmen der Demo, das erste ist das Haupt-Unternehmen.
    - `passwords`: bekannte Passwoerter nach Rolle (`portal` fuer die Zugaenge des Kunden-Portals).
    - `now`: der Zeitpunkt, von dem aus alle Daten gerechnet werden.
    - `results`: was die Module davor zurueckgaben (`results["crm"]`) - nur Daten, keine Objekte
      anderer Module; wer mehr braucht, liest ueber deren `public/`.
    - `scale`: Faktor fuer grosse Bestaende (Core 1.3.8, `manage.py leistungstest --scale`). Bei 1 der
      gewohnte kleine Bestand; darueber legt ein Anbieter, der es kann, zusaetzlich Masse an (schnell,
      etwa mit `bulk_create`) - wie viel je Faktor, sagt das Modul in seiner `demo.py`.
    """

    admin: object
    team: object
    companies: list
    passwords: dict = field(default_factory=dict)
    users: dict = field(default_factory=dict)
    now: datetime = field(default_factory=timezone.now)
    results: dict = field(default_factory=dict)
    scale: int = 1

    def random(self, module: str) -> random.Random:
        """Ein eigener, fester Zufall je Modul - unabhaengig davon, welche Module davor liefen."""
        return random.Random(f"{SEED}:{module}")

    @property
    def company(self):
        return self.companies[0]


def providers() -> list[DemoData]:
    """Die eingeschalteten Anbieter in der Reihenfolge des Anlegens."""
    return demo_data_in_order(is_enabled)


def app_label(module: str) -> str:
    return module.replace(".", "_")


def clear_module(module: str) -> int:
    """
    Alle Zeilen aller Modelle der Django-App eines Moduls - die Vorgabe, wenn ein Anbieter kein
    eigenes `clear` hat. Rueckwaerts in der Reihenfolge der Modelle; Kaskaden regelt Django.
    """
    try:
        config = apps.get_app_config(app_label(module))
    except LookupError:
        return 0
    deleted = 0
    for model in reversed(list(config.get_models())):
        if model._meta.managed and not model._meta.proxy:
            # `all_objects`: auch, was im Papierkorb liegt (Core 1.3.8) - `objects` saehe es nicht.
            deleted += getattr(model, "all_objects", model._default_manager).all().delete()[0]
    return deleted


def run(context: DemoContext, *, reset: bool = False) -> list[dict]:
    """
    Alle eingeschalteten Anbieter anlegen lassen - mit `reset` erst rueckwaerts loeschen. Jeder in
    seiner Transaktion: scheitert einer, steht es im Ergebnis, die anderen laufen weiter.

    Gibt je Anbieter `{"module", "label", "ok", "result"}` zurueck. Ohne Demo-Instanz `DemoRefused`.
    """
    require_demo()
    from .events import muted

    ordered = providers()
    if reset:
        clear(context, ordered)
    from django.contrib.auth import get_user_model

    before = set(get_user_model().objects.values_list("pk", flat=True))
    mark_accounts([context.admin, context.team, *context.users.values()])
    out = []
    with muted():
        for entry in ordered:
            try:
                with transaction.atomic():
                    result = entry.create(context)
                context.results[entry.module] = result if isinstance(result, dict) else {}
                summary = result.get("summary", "") if isinstance(result, dict) else str(result or "")
                line = {"module": entry.module, "label": entry.label, "ok": True}
                if isinstance(summary, dict):
                    # `tr_later`: deutsch gemerkt, in der Sprache des Lesers gezeigt (`translated`).
                    line.update(result=fill(summary["key"], summary["values"]), key=summary["key"],
                                values=summary["values"])
                else:
                    line["result"] = summary
                out.append(line)
            except Exception as error:  # noqa: BLE001 - ein Modul darf die anderen nicht aufhalten
                log.exception("Demo-Daten von %s", entry.module)
                out.append({"module": entry.module, "label": entry.label, "ok": False,
                            "result": type(error).__name__})
    # Was die Anbieter an Konten anlegen (etwa die Zugaenge des Kunden-Portals), ist ein Demo-Konto.
    mark_accounts(get_user_model().objects.exclude(pk__in=before))
    return out


def translated(results: list[dict]) -> list[dict]:
    """Die Ergebnisse des letzten Laufs in der Sprache, die gerade gilt (Zeilen mit `key` und `values`)."""
    from core.backend.i18n import show

    return [{**r, "result": show(r["key"], r["values"])} if r.get("key") else r for r in results]


def clear(context: DemoContext, ordered: list[DemoData] | None = None) -> None:
    """Die Daten aller Anbieter loeschen, rueckwaerts (Tickets vor dem CRM). Nur auf einer Demo."""
    require_demo()
    from core.backend.database.trash import deleting_for_real

    from .events import muted

    # Zuruecksetzen loescht wirklich - nichts davon landet im Papierkorb (Core 1.3.8).
    with muted(), deleting_for_real():
        for entry in reversed(ordered if ordered is not None else providers()):
            with transaction.atomic():
                if entry.clear is not None:
                    entry.clear(context)
                else:
                    clear_module(entry.module)


def registered() -> list[dict]:
    """Was angemeldet ist - fuer die Einstellungsseite (auch abgeschaltete, mit `enabled`)."""
    return [{"module": d.module, "label": d.label, "enabled": is_enabled(d.module)} for d in registry.DEMO_DATA.values()]


def inventory(module: str) -> dict[str, int]:
    """Wie viele Zeilen je Modell der Django-App eines Moduls - fuer Tests („derselbe Bestand“) und die Seite."""
    try:
        config = apps.get_app_config(app_label(module))
    except LookupError:
        return {}
    # Mit dem Papierkorb - eine Zeile darin ist noch da.
    return {model._meta.model_name: getattr(model, "all_objects", model._default_manager).count()
            for model in config.get_models()}


# --- Zuruecksetzen der Plattform: was Besucher hinterlassen koennten ---------------------------------


def demo_account_ids() -> list:
    from .models import DemoAccount

    return list(DemoAccount.objects.values_list("user_id", flat=True))


def operator_ids(kept=()) -> set:
    """Die Konten des Betreibers: die gemerkten (`kept`) und jeder Superuser, der kein Demo-Konto ist."""
    from django.contrib.auth import get_user_model

    superusers = get_user_model().objects.filter(is_superuser=True).exclude(demo_account__isnull=False)
    return set(kept) | set(superusers.values_list("pk", flat=True))


def revoke_sessions(user_ids) -> int:
    """Alle Sitzungen dieser Konten beenden (Sitzungen in der Datenbank)."""
    from django.contrib.sessions.models import Session

    wanted = {str(pk) for pk in user_ids}
    if not wanted:
        return 0
    gone = 0
    for session in Session.objects.all().iterator():
        try:
            data = session.get_decoded()
        except Exception:  # noqa: BLE001 - eine kaputte Sitzung ist keine
            data = {}
        if str(data.get("_auth_user_id", "")) in wanted:
            session.delete()
            gone += 1
    return gone


def _empty_folder(folder) -> int:
    """Den Inhalt eines Ordners loeschen - nie ausserhalb, Verweise werden entfernt, nicht verfolgt."""
    import shutil
    from pathlib import Path

    folder = Path(folder)
    if folder.is_symlink() or not folder.is_dir():
        return 0
    gone = 0
    for child in folder.iterdir():
        if child.is_symlink() or not child.is_dir():
            child.unlink(missing_ok=True)
        else:
            shutil.rmtree(child)
        gone += 1
    return gone


def clear_files(keep_users=()) -> int:
    """
    Hochgeladenes der Demo loeschen: `MEDIA_ROOT` (Anhaenge, Aufnahmen), Logos der Unternehmen und die
    Profilbilder ausser denen des Betreibers. Nur auf einer Demo, nur diese Ordner.
    """
    from pathlib import Path

    require_demo()
    gone = _empty_folder(settings.MEDIA_ROOT)
    gone += _empty_folder(Path(settings.DATA_DIR) / "brand" / "companies")
    avatars = Path(settings.DATA_DIR) / "avatars"
    if avatars.is_dir() and not avatars.is_symlink():
        keep = {str(pk) for pk in keep_users}
        for path in avatars.iterdir():
            if path.stem not in keep and (path.is_symlink() or path.is_file()):
                path.unlink(missing_ok=True)
                gone += 1
    return gone


def clear_platform(keep_users=()) -> dict:
    """
    Was ein Besucher an der Plattform hinterlassen koennte, auf den Stand der Demo: Schluessel und
    Sitzungen der Demo-Konten, ihre Einstellungen, Ansichten und Links, Webhooks, Zusatzfelder, eigene
    Tabellen und hochgeladene Dateien. Die Konten des Betreibers (`keep_users`, Superuser) bleiben
    unberuehrt. Nur auf einer Demo.
    """
    require_demo()
    from .models import (ApiKey, CustomCheck, CustomField, CustomTable, FieldChange, LinkedApp, ModuleSettings,
                         SavedView, UserSettings, Webhook)

    operators = operator_ids(keep_users)
    demo = [pk for pk in demo_account_ids() if pk not in operators]
    with transaction.atomic():
        out = {
            "keys": ApiKey.objects.filter(user_id__in=demo).delete()[0],
            "sessions": revoke_sessions(demo),
            "settings": UserSettings.objects.filter(user_id__in=demo).delete()[0]
            + ModuleSettings.objects.filter(user_id__in=demo).delete()[0],
            "views": SavedView.objects.filter(owner_id__in=demo).delete()[0],
            "links": LinkedApp.objects.filter(owner_id__in=demo).delete()[0],
            "webhooks": Webhook.objects.exclude(created_by_id__in=operators).delete()[0],
            "fields": CustomField.objects.all().delete()[0] + CustomCheck.objects.all().delete()[0],
            "tables": CustomTable.objects.all().delete()[0],
            # Der Verlauf je Feld (Core 1.3.8) - was Besucher geaendert haben, geht mit.
            "history": FieldChange.objects.all().delete()[0],
        }
    from core.backend.database.custom_tables import ensure_current

    ensure_current(force=True)
    out["files"] = clear_files(operators)
    return out
