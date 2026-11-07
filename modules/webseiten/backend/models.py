"""
Webseite und Pruefung.

**Gemeinsame Daten.** Wie im CRM sieht jedes Konto alle Seiten; `user` heisst
„angelegt von" und wird beim Entfernen eines Kontos nur geleert.

**Der Stand steht an der Seite.** Die letzte Pruefung (Erreichbarkeit, Zertifikat) und der
letzte Bericht des Plugins (Fassungen, Updates, Website-Zustand) stehen als Felder an der
`Website`, damit die Uebersicht eine Abfrage bleibt. Jede Pruefung der Erreichbarkeit steht
zusaetzlich als `WebsiteCheck` - der Verlauf auf der Detailseite, 30 Tage lang.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.db import models

from core.backend.database.models import Owned


def normalize_url(url: str) -> str:
    """`beispiel.de/` → `https://beispiel.de` - eine Adresse ohne Schema meint HTTPS."""
    url = (url or "").strip()
    if url and "://" not in url:
        url = f"https://{url}"
    return url.rstrip("/") if urlsplit(url).path in ("", "/") else url


class Website(Owned):
    UNKNOWN = "unknown"
    OK = "ok"
    SLOW = "slow"
    ERROR = "error"
    DOWN = "down"
    STATUSES = (
        (UNKNOWN, "Noch nicht geprüft"),
        (OK, "Läuft"),
        (SLOW, "Langsam"),
        (ERROR, "Fehler"),
        (DOWN, "Nicht erreichbar"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=200)
    url = models.CharField(max_length=300)
    #: Die Verbindung `wordpress` aus dem Core (Einstellungen → Verbindungen) - nur die `id`.
    #: Ohne sie gibt es Erreichbarkeit und Zertifikat, aber keine Fassungen und Updates.
    connection_id = models.CharField(max_length=36, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    # --- Erreichbarkeit und Zertifikat (alle 15 Minuten) ---
    status = models.CharField(max_length=10, choices=STATUSES, default=UNKNOWN, db_index=True)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    response_ms = models.PositiveIntegerField(null=True, blank=True)
    status_detail = models.CharField(max_length=300, blank=True, default="")
    checked_at = models.DateTimeField(null=True, blank=True)
    #: Seit wann der Status nicht `ok` ist - fuer „seit 2 Stunden nicht erreichbar".
    problem_since = models.DateTimeField(null=True, blank=True)
    cert_expires_at = models.DateTimeField(null=True, blank=True)
    cert_issuer = models.CharField(max_length=200, blank=True, default="")

    # --- Aus dem Plugin „WebSuite für WordPress" (einmal am Tag) ---
    wp_version = models.CharField(max_length=20, blank=True, default="")
    php_version = models.CharField(max_length=20, blank=True, default="")
    #: `{"core": [...], "plugins": [...], "themes": [...]}`, je Eintrag `name`, `version`, `new_version`.
    updates = models.JSONField(default=dict, blank=True)
    updates_count = models.PositiveIntegerField(default=0)
    #: Website-Zustand: `{"good": n, "recommended": n, "critical": n}` - leer, solange WordPress ihn nie berechnet hat.
    health = models.JSONField(default=dict, blank=True)
    wordpress_checked_at = models.DateTimeField(null=True, blank=True)
    wordpress_error = models.CharField(max_length=300, blank=True, default="")

    # --- Besucher aus Umami (stuendlich, Webseiten 0.2) ---
    #: Die Verbindung `umami` aus dem Core und die Website darin.
    umami_connection_id = models.CharField(max_length=36, blank=True, default="")
    umami_website_id = models.CharField(max_length=64, blank=True, default="")
    visitors_today = models.PositiveIntegerField(null=True, blank=True)
    visitors_7d = models.PositiveIntegerField(null=True, blank=True)
    #: Die sieben Tage davor - fuer „+12 % zur Vorwoche".
    visitors_prev_7d = models.PositiveIntegerField(null=True, blank=True)
    pageviews_7d = models.PositiveIntegerField(null=True, blank=True)
    umami_checked_at = models.DateTimeField(null=True, blank=True)
    umami_error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.url = normalize_url(self.url)[:300]
        if not self.name.strip():
            self.name = urlsplit(self.url).hostname or self.url
        return super().save(*args, **kwargs)


class WebsiteCheck(Owned):
    """Eine Pruefung der Erreichbarkeit - nie geaendert, nach 30 Tagen geloescht."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    website = models.ForeignKey(Website, on_delete=models.CASCADE, related_name="checks")
    status = models.CharField(max_length=10, choices=Website.STATUSES)
    http_status = models.PositiveSmallIntegerField(null=True, blank=True)
    response_ms = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=("website", "-created_at"))]


class WebsiteDay(Owned):
    """Besucher und Seitenaufrufe je Seite und Tag - der Verlauf auf der Detailseite."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    website = models.ForeignKey(Website, on_delete=models.CASCADE, related_name="days")
    day = models.DateField()
    visitors = models.PositiveIntegerField(default=0)
    pageviews = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ("day",)
        constraints = [models.UniqueConstraint(fields=("website", "day"), name="webseiten_day_unique")]
