"""Welche Verbindung zu Vaultwarden gilt - mehr weiss die Erweiterung nicht, schon gar kein Geheimnis."""

from django.db import models


class VaultwardenSettings(models.Model):
    connection_id = models.CharField(max_length=36, blank=True, default="")

    @classmethod
    def load(cls) -> "VaultwardenSettings":
        return cls.objects.get_or_create(pk=1)[0]
