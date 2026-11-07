"""
Was die Webseiten zur Sicherung beitragen - nach demselben Muster wie die Tickets.

- **Seiten** (`webseiten_sites`) mit dem, was ein Mensch eingetragen hat: Name, Adresse, Notizen und
  welche Verbindungen sie nutzen - nur deren `id`. **Zugangsdaten** (Anwendungspasswort von WordPress,
  API-Schluessel von Umami) stehen in den Verbindungen des Core (Einstellungen → Verbindungen) und
  verlassen den Server nie, auch nicht in einer Sicherung (`platform/models.Connection`). Wer auf einem
  neuen Server einspielt, legt die Verbindungen dort neu an und waehlt sie an der Seite. Der Stand der
  letzten Pruefung kommt nicht mit - die naechste Pruefung schreibt ihn neu.
- **Verlauf der Erreichbarkeit** (`webseiten_checks`, 30 Tage) und **Besucher je Tag**
  (`webseiten_days`, nur mit dem Recht „Besucherzahlen sehen“, wie in `/api/db`) - damit Verlauf und
  Kurve nach einem Umzug nicht leer anfangen. Beide sind nur lesbar: ohne Adminrecht spielt der Core sie
  gar nicht erst ein (`platform/backup.restorable`). Eine Zeile nur zu einer Seite, die es gibt.

Eingelesen wird nur, was fehlt; „Alles ersetzen" loescht nichts - die Seiten gehoeren dem Team.
"""

from django.contrib.auth import get_user_model
from django.utils.dateparse import parse_date

from core.backend.platform.backup import as_int, as_time, as_uuid

from .models import Website, WebsiteCheck, WebsiteDay

STATUSES = dict(Website.STATUSES)


def _count(value, limit: int) -> int | None:
    """Eine Zahl, die in das Feld passt (`PositiveSmallIntegerField` …) - sonst leer."""
    number = as_int(value, None)
    return number if number is not None and 0 <= number <= limit else None


class WebseitenBackup:
    module = "webseiten"
    order = 50

    def tables(self):
        return ("webseiten_sites", "webseiten_checks", "webseiten_days")

    def files(self, user):
        return iter(())

    def file_stats(self, user):
        return 0, 0

    def clear(self, user):
        """Absichtlich leer - siehe oben."""

    def restore(self, user, data, open_file, written_paths):
        written = self._sites(user, data)
        sites = set(Website.objects.values_list("pk", flat=True))
        checks = self._checks(data, sites)
        if checks:
            written["Webseiten: Prüfungen"] = checks
        days = self._days(data, sites)
        if days:
            written["Webseiten: Besucher je Tag"] = days
        return written

    @staticmethod
    def _sites(user, data) -> dict:
        users = set(get_user_model().objects.values_list("pk", flat=True))
        existing = set(Website.objects.values_list("pk", flat=True))
        skipped = 0
        new = []
        for row in data.get("webseiten_sites") or []:
            if not isinstance(row, dict):
                continue
            pk = as_uuid(row.get("id"))
            if pk is None or pk in existing:
                skipped += pk is not None
                continue
            owner = as_int(row.get("user_id"), None)
            site = Website(
                id=pk, user_id=owner if owner in users else user.pk,
                name=str(row.get("name") or "")[:200], url=str(row.get("url") or "")[:300],
                connection_id=str(row.get("connection_id") or "")[:36], notes=str(row.get("notes") or ""),
                umami_connection_id=str(row.get("umami_connection_id") or "")[:36],
                umami_website_id=str(row.get("umami_website_id") or "")[:64],
            )
            site.save()
            new.append(site)
            existing.add(pk)
        written = {"Webseiten": len(new)}
        if skipped:
            written["Webseiten: schon vorhanden"] = skipped
        return written

    @staticmethod
    def _checks(data, sites) -> int:
        known = set(WebsiteCheck.objects.filter(website_id__in=sites).values_list("pk", flat=True))
        new, times = [], {}
        for row in data.get("webseiten_checks") or []:
            if not isinstance(row, dict):
                continue
            pk, site, moment = as_uuid(row.get("id")), as_uuid(row.get("website_id")), as_time(row.get("created_at"))
            status = row.get("status")
            if pk is None or pk in known or site not in sites or moment is None or status not in STATUSES:
                continue
            new.append(WebsiteCheck(id=pk, website_id=site, status=status,
                                    http_status=_count(row.get("http_status"), 999),
                                    response_ms=_count(row.get("response_ms"), 2_147_483_647)))
            times[pk] = moment
            known.add(pk)
        WebsiteCheck.objects.bulk_create(new, batch_size=1000)
        # `created_at` setzt Django beim Anlegen - die Zeit aus der Datei gilt (`bulk_update` laesst sie stehen).
        for check in new:
            check.created_at = times[check.pk]
        WebsiteCheck.objects.bulk_update(new, ["created_at"], batch_size=1000)
        return len(new)

    @staticmethod
    def _days(data, sites) -> int:
        known = set(WebsiteDay.objects.filter(website_id__in=sites).values_list("pk", flat=True))
        pairs = set(WebsiteDay.objects.filter(website_id__in=sites).values_list("website_id", "day"))
        new = []
        for row in data.get("webseiten_days") or []:
            if not isinstance(row, dict):
                continue
            pk, site = as_uuid(row.get("id")), as_uuid(row.get("website_id"))
            try:
                day = parse_date(str(row.get("day") or ""))
            except ValueError:
                day = None
            if pk is None or pk in known or site not in sites or day is None or (site, day) in pairs:
                continue
            new.append(WebsiteDay(id=pk, website_id=site, day=day, visitors=_count(row.get("visitors"), 2_147_483_647) or 0,
                                  pageviews=_count(row.get("pageviews"), 2_147_483_647) or 0))
            known.add(pk)
            pairs.add((site, day))
        WebsiteDay.objects.bulk_create(new, batch_size=1000)
        return len(new)
