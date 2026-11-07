"""
Wer was in der Sicherung angesehen hat - das Protokoll der Seite „Sicherungen“.

Die Sicherung enthält den ganzen Server (Dateien aller Benutzer, Mails, Schlüssel).
Darum steht jeder Zugriff hier: Öffnen eines Archivs, Suchen, Herunterladen,
Zurückholen, „Jetzt sichern“. Den Namen hält die Zeile selbst fest - ein später
gelöschtes Konto nimmt sein Protokoll nicht mit.
"""

from django.conf import settings
from django.db import models


class BackupAccess(models.Model):
    OPEN, SEARCH, DOWNLOAD, RESTORE, RUN = "open", "search", "download", "restore", "run"
    ACTIONS = ((OPEN, "Geöffnet"), (SEARCH, "Gesucht"), (DOWNLOAD, "Heruntergeladen"),
               (RESTORE, "Zurückgeholt"), (RUN, "Sicherung gestartet"))

    at = models.DateTimeField(auto_now_add=True, db_index=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    username = models.CharField(max_length=150)
    action = models.CharField(max_length=10, choices=ACTIONS)
    archive = models.CharField(max_length=200, blank=True, default="")
    path = models.CharField(max_length=1000, blank=True, default="")
    #: Suchbegriff, Ziel beim Zurückholen.
    detail = models.CharField(max_length=1000, blank=True, default="")

    class Meta:
        ordering = ("-at",)


class Outage(models.Model):
    """
    Ein Ausfall einer App oder eines ihrer Teile (Server 0.1.3, `outages.py`).

    Geoeffnet, wenn der Blick (`health.py`) die App „gestört“ oder „aus“ sieht oder einen Teil
    (Container, Unit) nicht laufen; geschlossen, sobald sie wieder laeuft. ``part`` leer heisst die
    App selbst. Die Dauer ist so genau wie der Abstand der Blicke (1-15 Minuten).
    """

    app = models.CharField(max_length=64, db_index=True)
    app_name = models.CharField(max_length=200, blank=True, default="")
    #: Name des Containers oder der Unit - leer fuer die App als Ganzes.
    part = models.CharField(max_length=200, blank=True, default="")
    #: ``container``, ``unit`` - leer fuer die App.
    kind = models.CharField(max_length=10, blank=True, default="")
    #: Der schlimmste Zustand waehrend des Ausfalls: App ``degraded``/``stopped``/``failed``, Teil ``trouble``/``down``.
    state = models.CharField(max_length=20)
    started_at = models.DateTimeField(db_index=True)
    ended_at = models.DateTimeField(null=True, blank=True, db_index=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ("-started_at",)
        indexes = [models.Index(fields=("app", "part", "ended_at"), name="lw_outage_open")]
