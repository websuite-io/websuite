"""
Was „Skript üben“ ueber `/api/db` hinaus anbietet - `/api/scripts/…` (1.0).

- `GET /team` - **Lernstand des Teams** fuer Leitende (Recht `scripts.team`): je geteiltem Skript, das
  das Konto sieht, die Mitglieder der Gruppen mit Freigabe, in denen der Leitende selbst ist
  (Administratoren: alle), aus seinen Unternehmen, und wie weit jedes ist - Anteil, gemeistert,
  faellig, zuletzt geuebt, Durchgaenge. Nur Zahlen; Mitschnitte und getippte Texte bleiben beim Konto.
- `GET /storage` - **Platz der eigenen Aufnahmen** je Skript.
- `POST /storage/cleanup` - eigene Aufnahmen loeschen, die aelter sind als `days` Tage (optional nur
  eines Skripts). Dasselbe tut der Zeitplan `scripts.cleanup` fuer Konten, die eine Frist eingestellt
  haben.
"""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum
from django.utils import timezone
from ninja import Body, Router
from ninja.errors import HttpError

from core.backend.database.sharing import condition
from core.backend.i18n import tr
from core.backend.platform.models import ModuleSettings, Share
from core.backend.registry import TABLES
from core.backend.registry.rights import require_right

from .models import LearningProgress, Recording, Script, ScriptRun, ScriptSection

router = Router()

TEAM_RIGHT = "scripts.team"
MAX_SCORE = 15
#: So viele Tage behaelt eine Frist hoechstens - laenger ist „behalten“.
MAX_KEEP_DAYS = 3650


def _member_row(user, sections: list, progress: dict, runs: dict, now) -> dict:
    rows = [progress.get((user.pk, s)) for s in sections]
    total = len(sections)
    score = sum(min(MAX_SCORE, r["reliability_score"] or 0) + min(MAX_SCORE, r["speech_score"] or 0)
                for r in rows if r)
    mastered = sum(1 for r in rows if r and (r["reliability_score"] or 0) >= MAX_SCORE
                   and (r["speech_score"] or 0) >= MAX_SCORE)
    due = sum(1 for r in rows if r is None or r["due_at"] is None or r["due_at"] <= now)
    practiced = [r["last_practiced"] for r in rows if r and r["last_practiced"]]
    return {
        "username": user.get_username(),
        "name": user.get_full_name() or user.get_username(),
        "sections": total,
        "started": sum(1 for r in rows if r),
        "mastered": mastered,
        "percent": round(100 * score / (total * 2 * MAX_SCORE)) if total else 0,
        "due": due,
        "last_practiced": max(practiced).isoformat() if practiced else None,
        "runs": runs.get(user.pk, 0),
    }


def _shared_companies(lead):
    """`None` (alle) fuer Administratoren und mit nur einem Unternehmen - sonst: teilt ein Konto eines mit dem Leitenden?"""
    from core.backend.database.companies import member_ids
    from core.backend.platform.models import Company

    if lead.is_staff or Company.objects.count() < 2:
        return None
    mine = set(member_ids(lead))
    return lambda user: bool(mine & set(member_ids(user)))


@router.get("/team")
def team(request):
    require_right(request.user, TEAM_RIGHT)
    now = timezone.now()
    shares = Share.objects.filter(table="scripts")
    scripts = (Script.objects.filter(condition(TABLES["scripts"], request.user))
               .filter(pk__in=shares.values("row_id"), archived=False, is_template=False)
               .select_related("user").order_by("title"))
    User = get_user_model()
    result = []
    lead = request.user
    # Leitende sehen nur ihre eigenen Gruppen (Administratoren alle) - und nur Konten ihrer Unternehmen.
    own_groups = None if lead.is_staff else set(lead.groups.values_list("name", flat=True))
    companies = _shared_companies(lead)
    for script in scripts:
        groups = sorted(g for g in shares.filter(row_id=script.pk).values_list("group", flat=True)
                        if own_groups is None or g in own_groups)
        owner = Q(pk=script.user_id) if lead.is_staff or script.user_id == lead.pk else Q(pk__in=[])
        members = [m for m in User.objects.filter(Q(groups__name__in=groups) | owner, is_active=True)
                   .distinct().order_by("username") if companies is None or companies(m)]
        sections = list(ScriptSection.objects.filter(script=script).values_list("pk", flat=True))
        progress = {
            (row["user_id"], row["section_id"]): row
            for row in LearningProgress.objects.filter(section_id__in=sections, user__in=members).values(
                "user_id", "section_id", "reliability_score", "speech_score", "due_at", "last_practiced")
        }
        runs = dict(ScriptRun.objects.filter(script=script, user__in=members)
                    .values_list("user_id").annotate(n=Count("id")).values_list("user_id", "n"))
        result.append({
            "id": str(script.pk),
            "title": script.title,
            "owner": script.user.get_username(),
            "groups": groups,
            "members": [_member_row(m, sections, progress, runs, now) for m in members],
        })
    return {"scripts": result}


@router.get("/overview")
def overview(request):
    """
    Lernstand je Skript fuer die Liste - eine Anfrage statt zwei je Skript (1.0, Leistung).

    Je sichtbarem Skript die Werte jedes Abschnitts (getippt, gesprochen) und wie viele faellig sind -
    nur aus dem eigenen Lernstand. Ohne Abschnitte, die nur auf ein anderes Skript weiterleiten.
    Bei eigenen Skripten dazu `shared`: die Gruppen, mit denen der Besitzer es geteilt hat.
    """
    now = timezone.now()
    scripts = Script.objects.filter(condition(TABLES["scripts"], request.user)).values("pk")
    # In der Datenbank gezaehlt statt jeden Abschnitt nach Python zu holen (Leistungstest Core 1.3.8:
    # 100 000 Skripte, 1,1 s): je Skript die Zahl der Abschnitte, dazu nur die geuebten mit Werten.
    counts = (ScriptSection.objects.filter(script_id__in=scripts, links_to_script__isnull=True)
              .order_by().values("script_id").annotate(n=Count("id")).values_list("script_id", "n"))
    practiced: dict = {}
    for script_id, typed, spoken, due_at in (
            LearningProgress.objects.filter(user=request.user, section__script_id__in=scripts,
                                            section__links_to_script__isnull=True)
            .values_list("section__script_id", "reliability_score", "speech_score", "due_at")):
        entry = practiced.setdefault(script_id, ([], [0]))
        entry[0].append([typed, spoken])
        if due_at is not None and due_at > now:
            entry[1][0] += 1
    untouched = [0, 0]
    result: dict[str, dict] = {}
    for script_id, total in counts.iterator(chunk_size=2000):
        scores, waiting = practiced.get(script_id, ([], [0]))
        # Nie geuebte Abschnitte zaehlen mit 0/0 und als faellig.
        result[str(script_id)] = {"scores": scores + [untouched] * (total - len(scores)), "due": total - waiting[0]}
    # Der Besitzer sieht an der Karte, mit welchen Gruppen er geteilt hat - nur bei eigenen Skripten.
    own = Script.objects.filter(user=request.user).values_list("pk", flat=True)
    for row_id, group in Share.objects.filter(table="scripts", row_id__in=own) \
            .order_by("group").values_list("row_id", "group"):
        result.setdefault(str(row_id), {"scores": [], "due": 0}).setdefault("shared", []).append(group)
    return {"scripts": result}


@router.get("/storage")
def storage(request):
    rows = (Recording.objects.filter(user=request.user)
            .values("section__script_id", "section__script__title")
            .annotate(count=Count("id"), bytes=Sum("file_size"))
            .order_by("-bytes"))
    scripts = [{
        "script_id": str(row["section__script_id"]) if row["section__script_id"] else None,
        "title": row["section__script__title"] or "",
        "count": row["count"],
        "bytes": row["bytes"] or 0,
    } for row in rows]
    return {"scripts": scripts, "bytes": sum(s["bytes"] for s in scripts),
            "count": sum(s["count"] for s in scripts), "keep_days": keep_days(request.user)}


def keep_days(user) -> int:
    """Die Frist des Kontos in Tagen (Einstellungen → Skript üben), 0 heisst: behalten."""
    row = ModuleSettings.objects.filter(user=user, module="scripts").first()
    try:
        value = int((row.values or {}).get("recordings_keep_days") or 0) if row else 0
    except (TypeError, ValueError):
        return 0
    return max(0, min(MAX_KEEP_DAYS, value))


def delete_old(user, days: int, script_id=None) -> tuple[int, int]:
    """Eigene Aufnahmen aelter als `days` Tage loeschen - `(anzahl, bytes)`. Dateien raeumt `signals.py`."""
    old = Recording.objects.filter(user=user, created_at__lt=timezone.now() - timedelta(days=days))
    if script_id:
        old = old.filter(section__script_id=script_id)
    stats = old.aggregate(n=Count("id"), b=Sum("file_size"))
    old.delete()
    return stats["n"] or 0, stats["b"] or 0


@router.post("/storage/cleanup")
def cleanup(request, body: dict = Body(...)):
    try:
        days = int(body.get("days"))
    except (TypeError, ValueError):
        raise HttpError(400, tr("Tage als ganze Zahl."))
    if days < 0 or days > MAX_KEEP_DAYS:
        raise HttpError(400, tr("Zwischen 0 und {max} Tagen.", max=MAX_KEEP_DAYS))
    script_id = body.get("script_id") or None
    count, size = delete_old(request.user, days, script_id)
    return {"deleted": count, "bytes": size}


def scheduled_cleanup() -> str:
    """Der Zeitplan `scripts.cleanup`: je Konto mit Frist die aelteren Aufnahmen loeschen."""
    total = 0
    for row in ModuleSettings.objects.filter(module="scripts").select_related("user"):
        days = keep_days(row.user)
        if days:
            total += delete_old(row.user, days)[0]
    return tr("{count} Aufnahmen gelöscht", count=total)


#: Vor dieser Stunde (Ortszeit des Servers) erinnert der Zeitplan nicht - niemand will um drei Uhr nachts
#: eine Meldung, auch wenn der Zeitplan dann laeuft.
REMINDER_FROM_HOUR = 8


def reminder_enabled(user) -> bool:
    """Erinnerung an faellige Uebungen - an, solange das Konto sie nicht abschaltet (Einstellungen)."""
    row = ModuleSettings.objects.filter(user=user, module="scripts").first()
    return not row or (row.values or {}).get("due_reminder", True) is not False


def due_count(user, now=None) -> int:
    """
    Faellige Abschnitte des Kontos: in Skripten, die es sieht und schon zu ueben begonnen hat, ohne
    Archiv und Vorlagen. Ein nie begonnenes geteiltes Skript erinnert nicht - das waere Werbung.
    """
    now = now or timezone.now()
    started = LearningProgress.objects.filter(user=user).values("section__script_id")
    sections = ScriptSection.objects.filter(
        script__in=Script.objects.filter(condition(TABLES["scripts"], user), archived=False, is_template=False,
                                         pk__in=started),
        links_to_script__isnull=True,
    )
    total = sections.count()
    not_due = LearningProgress.objects.filter(user=user, section__in=sections, due_at__gt=now).count()
    return total - not_due


def send_reminders(now=None) -> str:
    """Der Zeitplan `scripts.reminder`: einmal am Tag je Konto eine Meldung, wenn etwas faellig ist."""
    from core.backend.platform.notifications import notify

    now = now or timezone.now()
    if timezone.localtime(now).hour < REMINDER_FROM_HOUR:
        return tr("Noch zu früh am Tag")
    User = get_user_model()
    sent = 0
    for user in User.objects.filter(pk__in=LearningProgress.objects.values("user_id"), is_active=True):
        if not reminder_enabled(user):
            continue
        count = due_count(user, now)
        if count and notify(user, module="scripts", key="scripts.reminder.due", params={"count": count},
                            href="/scripts/practice", dedupe=f"due-{timezone.localdate(now).isoformat()}"):
            sent += 1
    return tr("{count} Erinnerungen", count=sent)
