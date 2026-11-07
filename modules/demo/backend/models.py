"""
Der Zustand der Demo - eine Zeile (`pk=1`).

Die Passwoerter der Demo-Konten stehen hier im Klartext: sie sind zum Weitergeben da (Einstellungen
→ Demo, wahlweise auf der Anmeldeseite) und gelten nur auf einer Demo-Instanz. Nicht in der
Sicherung und nicht ueber `/api/db` erreichbar. Mit `MODULSTACK_DEMO_PASSWORD` gilt stattdessen
dieses fuer alle Demo-Konten (`service.passwords`).
"""

from django.db import models


class DemoState(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    #: Nachts zuruecksetzen (Zeitplan `demo.nightly`), zur vollen Stunde `reset_hour` (Ortszeit des Servers).
    nightly = models.BooleanField(default=True)
    reset_hour = models.PositiveSmallIntegerField(default=3)
    #: Die Demo-Zugaenge auf der Anmeldeseite zeigen.
    login_hint = models.BooleanField(default=False)
    admin_password = models.CharField(max_length=64, blank=True, default="")
    team_password = models.CharField(max_length=64, blank=True, default="")
    portal_password = models.CharField(max_length=64, blank=True, default="")
    #: Die Konten, die vor der ersten Demo da waren (etwa das des Betreibers) - Zuruecksetzen laesst sie stehen.
    kept_users = models.JSONField(default=list, blank=True)
    generated_at = models.DateTimeField(null=True, blank=True)
    #: Das Ergebnis des letzten Laufs je Modul (`platform.demo.run`).
    last_run = models.JSONField(default=list, blank=True)
    #: Welche Module und Erweiterungen beim letzten Anlegen durch den Betreiber aus waren - das
    #: naechtliche Zuruecksetzen stellt diesen Stand wieder her (`service.restore_modules`).
    disabled_modules = models.JSONField(null=True, blank=True, default=None)
    #: Der Tag des letzten naechtlichen Zuruecksetzens - einmal je Nacht.
    last_nightly = models.DateField(null=True, blank=True)

    @classmethod
    def load(cls) -> "DemoState":
        return cls.objects.get_or_create(pk=1)[0]
