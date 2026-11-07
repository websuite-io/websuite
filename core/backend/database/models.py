"""
Was jede Tabelle teilt, unabhaengig davon, welches Modul sie anlegt.

Dies ist die unterste Schicht der Plattform. Hier darf nichts stehen, was nur ein
Modul braucht - und umgekehrt muss alles hier stehen, was zwei Module sonst
voneinander importieren muessten. Ein Plugin, das von einem anderen Plugin erbt,
laesst sich nicht mehr deinstallieren.
"""

import uuid

from django.conf import settings
from django.db import models


class OwnedQuerySet(models.QuerySet):
    """
    The one way into every table.

    The old cloud schema expressed this as forty-five row-level-security
    policies, all of them the same sentence: you see what belongs to you.
    Here that sentence exists once. Every endpoint starts from `for_user`,
    and a test per model checks that nothing else gets through.
    """

    def for_user(self, user):
        return self.filter(user=user)


class Owned(models.Model):
    """
    Shared shape of every row: a uuid the client may already know, an owner,
    and when it appeared.

    The id is a uuid rather than a sequence because the browser hands one out
    when a passage is created offline, and an imported backup brings its own.

    Jedes Modul erbt hiervon, und bekommt damit die Eigentumspruefung geschenkt.
    Weil die Klasse **abstrakt** ist, traegt sie ihre Felder in die Tabelle des
    erbenden Moduls ein - der Umzug dieser Datei von `scripts` nach `core` hat
    deshalb keine einzige Zeile in der Datenbank angefasst.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = OwnedQuerySet.as_manager()

    class Meta:
        abstract = True


class CompanyOwned(models.Model):
    """
    Eine Zeile gehoert einem Unternehmen (Core 1.3.5, Mehrere Unternehmen).

    Abstrakt wie `Owned`: das Feld `company` landet in der Tabelle des erbenden Moduls, das Modul
    bringt die Migration (vorhandene Zeilen bekommen das erste Unternehmen, `companies.first_company`).
    Mit `Table(company_scoped=True)` filtern `/api/db`, MCP, Sicherung, Zusatzfelder und Rueckverweise
    auf die Unternehmen des Kontos bzw. das gewaehlte (`database/companies.py`).

    `PROTECT`: ein Unternehmen mit Daten laesst sich nicht loeschen - nur abschalten.

    Wer ohne `company` speichert (Code eines Moduls, ein alter Weg), bekommt das Unternehmen, in dem
    der Schreibende gerade arbeitet (`acting_as`), sonst das erste - nie keines.
    """

    company = models.ForeignKey("core.Company", on_delete=models.PROTECT, related_name="+")

    class Meta:
        abstract = True

    def ensure_company(self) -> None:
        """
        Ohne `company`: das Unternehmen, in dem der Schreibende gerade arbeitet, sonst das erste. Fuer
        Modelle, die es schon vor dem Speichern brauchen (die Nummer eines Tickets im Projekt).
        """
        if self.company_id is not None:
            return
        from ninja.errors import HttpError

        from core.backend.database.actor import current_actor
        from core.backend.database.companies import creation_company, first_company

        try:
            self.company_id = creation_company(current_actor()).pk
        except HttpError:
            # Ein Konto ohne Unternehmen (etwa ein Kunde) - die Zeile gehoert dann dem ersten.
            self.company_id = first_company().pk

    def save(self, *args, **kwargs):
        self.ensure_company()
        return super().save(*args, **kwargs)


class CompanySettings(models.Model):
    """
    Einstellungen eines Moduls **je Unternehmen** (Core 1.3.5, Stufe 6) - ein gemeinsamer Wert fuer
    alle und wahlweise ein eigener je Unternehmen.

    Abstrakt: die Felder bringt das Modul (etwa die Fristen der Tickets), dazu kommt `company`. Die
    gemeinsame Zeile hat `pk=1` und kein Unternehmen - so bleibt eine Einstellung, die vorher eine
    Zeile war (`load()` mit `pk=1`), ohne Datenumbau die gemeinsame. Eine Zeile mit `company` gilt
    fuer dieses Unternehmen **ganz** (nicht Feld fuer Feld); ohne eigene Zeile gilt die gemeinsame.

    - `shared()`: die gemeinsame Zeile (angelegt beim ersten Lesen).
    - `own(company_id)`: die eigene Zeile eines Unternehmens oder `None`.
    - `effective(company_id)`: was fuer ein Unternehmen gilt - eigene, sonst gemeinsame.
    - `editable(company_id)`: zum Aendern - ohne Unternehmen die gemeinsame, sonst die eigene
      (angelegt als Kopie der gemeinsamen).
    - `use_shared(company_id)`: die eigene loeschen - danach gilt wieder die gemeinsame.

    Wer was lesen und schreiben darf, prueft der Endpunkt mit `companies.settings_company`: ein
    fremdes Unternehmen gibt es nicht (404), die gemeinsame Zeile schreibt nur, wer zu allen
    Unternehmen gehoert.
    """

    company = models.ForeignKey("core.Company", null=True, blank=True, on_delete=models.CASCADE, related_name="+")

    #: Felder, die beim Anlegen einer eigenen Zeile nicht von der gemeinsamen kopiert werden.
    SETTINGS_NOT_COPIED: tuple = ()

    class Meta:
        abstract = True
        constraints = [
            models.UniqueConstraint(fields=["company"], name="%(app_label)s_%(class)s_one_per_company"),
        ]

    @classmethod
    def shared(cls):
        row = cls.objects.filter(pk=1).first()
        if row is None:
            from .sequences import advance_sequence

            row, created = cls.objects.get_or_create(pk=1, defaults={"company": None})
            if created:
                advance_sequence(cls)
        return row

    @classmethod
    def own(cls, company_id):
        if not company_id:
            return None
        return cls.objects.filter(company_id=company_id).exclude(pk=1).first()

    @classmethod
    def effective(cls, company_id=None):
        return cls.own(company_id) or cls.shared()

    @classmethod
    def editable(cls, company_id=None):
        if not company_id:
            return cls.shared()
        found = cls.own(company_id)
        if found is not None:
            return found
        from django.db import IntegrityError, transaction

        from .sequences import advance_sequence

        shared = cls.shared()
        skip = {"id", "company", *cls.SETTINGS_NOT_COPIED}
        values = {f.attname: getattr(shared, f.attname) for f in cls._meta.concrete_fields
                  if f.name not in skip and not f.primary_key}
        # `pk=1` von Hand (die gemeinsame Zeile) zaehlt PostgreSQL nicht mit - sonst bekaeme die erste
        # eigene Zeile auch die 1.
        advance_sequence(cls)
        try:
            with transaction.atomic():
                return cls.objects.create(company_id=company_id, **values)
        except IntegrityError:
            return cls.objects.get(company_id=company_id)

    @classmethod
    def use_shared(cls, company_id) -> bool:
        if not company_id:
            return False
        deleted, _ = cls.objects.filter(company_id=company_id).exclude(pk=1).delete()
        return bool(deleted)

    @classmethod
    def own_companies(cls) -> set[str]:
        """Die Unternehmen mit eigener Zeile."""
        return {str(pk) for pk in cls.objects.exclude(pk=1).exclude(company=None).values_list("company_id", flat=True)}
