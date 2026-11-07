"""
Die KI im Portal: was das Team einstellt, und wie oft ein Zugang gefragt hat.

Unterhaltungen werden **nicht** gespeichert (Datenschutz, entschieden am 26.10.2026): sie leben
nur in der Sitzung des Browsers. Gezaehlt wird je Zugang und Tag - ohne Inhalt -, damit das
Tageslimit auch ueber mehrere Prozesse des Servers hinweg gilt (ein Zwischenspeicher je Prozess
reichte dafuer nicht). Jede Zeile nennt die Organisation des Zugangs: so gilt auch ein Limit je
Organisation (die Kosten), egal wie viele Zugaenge sie hat.
"""

from django.conf import settings
from django.db import models


class PortalKiSettings(models.Model):
    """Eine Zeile (`pk=1`), gepflegt von Administratoren unter CRM → Einstellungen → Kunden-Portal."""

    #: „Fragen Sie uns“ im Portal an - sonst gibt es Knopf und Endpunkt nicht. Ab Werk aus: jede Frage
    #: schickt Daten des Kunden an den KI-Dienst und kostet - ein Admin schaltet es bewusst ein.
    ask_enabled = models.BooleanField(default=False)
    #: So viele Fragen darf ein Zugang am Tag stellen.
    daily_limit = models.PositiveIntegerField(default=30)
    #: So viele Fragen duerfen alle Zugaenge einer Organisation zusammen am Tag stellen.
    organization_daily_limit = models.PositiveIntegerField(default=100)

    @classmethod
    def load(cls) -> "PortalKiSettings":
        return cls.objects.get_or_create(pk=1)[0]


class AskCount(models.Model):
    """Wie oft ein Zugang an einem Tag gefragt hat - nur die Zahl."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    #: Die Organisation des Zugangs (Kennung als Text) - fuer das Limit je Organisation.
    organization_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    day = models.DateField()
    count = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "day"], name="kundenportal_ki_askcount_tag")]


class PortalKnowledge(models.Model):
    """
    „Antworten für Kunden“ eines Unternehmens (Core 1.3.5, Stufe 4): Oeffnungszeiten, Vorgehen,
    haeufige Fragen - geht als Kontext mit jeder Frage eines Zugangs **dieses** Unternehmens mit, nie
    mit der eines anderen. Eine Zeile je Unternehmen.
    """

    company = models.OneToOneField("core.Company", on_delete=models.CASCADE, primary_key=True, related_name="+")
    knowledge = models.TextField(blank=True, default="")

    @classmethod
    def text_of(cls, company_id) -> str:
        if not company_id:
            return ""
        return cls.objects.filter(company_id=company_id).values_list("knowledge", flat=True).first() or ""
