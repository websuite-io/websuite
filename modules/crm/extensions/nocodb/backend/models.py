"""
Die gespiegelten NocoDB-Tabellen (CRM 0.3-0.5, seit 21.10.2026 in der Erweiterung `crm.nocodb`).

Die Tabellen heissen weiter `crm_externalrecord`, `crm_externallink` und `crm_externaltable`
(`db_table`) - beim Umzug aus dem Modul wurde keine Zeile bewegt, nur Django lernte, wem die
Modelle gehoeren (`crm.0009`, `crm_nocodb.0001`, beide `SeparateDatabaseAndState`).
"""

from django.conf import settings
from django.db import models

from core.backend.database.models import Owned


class Mirrored(Owned):
    """Dieselben Felder wie `Shared` im CRM: Ersteller ohne Kaskade, Abgleichfelder."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    external_id = models.CharField(max_length=255, blank=True, default="", db_index=True)
    synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True


class ExternalRecord(Mirrored):
    """
    Eine Zeile einer anderen NocoDB-Tabelle (Sales, Projekte, Abos, Tickets …) - nur gespiegelt.

    Das CRM kennt diese Tabellen nicht als eigene Modelle; es zeigt sie so, wie
    NocoDB sie liefert: `data` traegt alle Felder, Verknuepfungen als ihren
    Anzeigewert. `external_id` ist die Id in NocoDB, `table` der Tabellenname.
    Gepflegt wird nur vom Import - geaendert wird in NocoDB.
    """

    table = models.CharField(max_length=100)
    title = models.CharField(max_length=300, blank=True, default="")
    data = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "crm_externalrecord"
        ordering = ["table", "title"]
        constraints = [models.UniqueConstraint(fields=["table", "external_id"], name="crm_external_record_unique")]

    def __str__(self):
        return f"{self.table}: {self.title}"


class ExternalLink(Mirrored):
    """
    Welcher gespiegelte Datensatz zu welcher Organisation gehoert - direkt oder ueber ein Projekt -,
    und ueber welche Person (`contact`, die Zeile der Personentabelle; leer, wenn sie keinen Kontakt
    hat). Einer je Datensatz und Organisation. Seit CRM 0.9 ohne Lead (Migration `0003`).
    """

    record = models.ForeignKey(ExternalRecord, on_delete=models.CASCADE, related_name="links")
    organization = models.ForeignKey("crm.Organization", on_delete=models.CASCADE, related_name="external_links")
    contact = models.ForeignKey("crm.Contact", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "crm_externallink"
        constraints = [models.UniqueConstraint(fields=["record", "organization"], name="crm_external_link_org")]


class ExternalTable(Mirrored):
    """
    Eine gespiegelte NocoDB-Tabelle selbst: Name, Spalten in der Reihenfolge von
    NocoDB (`[{title, type, options}]`, Typ = `uidt` von NocoDB), Anzahl Zeilen. Damit zeigt das CRM auch leere Tabellen (Server …) und
    ordnet die Spalten wie NocoDB. `external_id` ist die Tabellen-Id in NocoDB.
    """

    name = models.CharField(max_length=100, unique=True)
    #: Anzeigename aus den Einstellungen; leer heisst: der Name aus NocoDB.
    label = models.CharField(max_length=100, blank=True, default="")
    in_sidebar = models.BooleanField(default=True)
    columns = models.JSONField(default=list, blank=True)
    rows = models.PositiveIntegerField(default=0)
    position = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = "crm_externaltable"
        ordering = ["position", "name"]

    def __str__(self):
        return self.name
