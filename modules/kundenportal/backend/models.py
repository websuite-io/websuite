"""
Rechte je Portal-Zugang (Kunden-Portal 0.5, entschieden am 26.10.2026).

Warum eine eigene Tabelle und kein JSON-Feld am `PortalAccount` des Core: der Core kennt keine
Rechte eines Moduls - für ihn ist ein Portal-Konto nur „eingeschränkt, gebunden an `subject`“.
Was ein Zugang im Kunden-Portal darf (Projekte, Rechnungen, nur lesen, Zugänge verwalten), weiß nur
dieses Modul. Mit eigener Tabelle sind die Felder getypt, die Regeln stehen an einer Stelle
(`access.py`), die Migration gehört dem Modul, und ein abgeschaltetes oder entferntes Modul lässt
im Core nichts zurück.

Eine Zeile je Zugang (1:1 zu `core.PortalAccount`, mit ihm gelöscht). Fehlt sie (ein Zugang, den
jemand am Modul vorbei angelegt hat), legt `access.access_of` sie an - Admin, wenn die Organisation
noch keinen hat, sonst mit den engsten Rechten.
"""

import uuid

from django.conf import settings
from django.db import models


class PortalAccess(models.Model):
    NONE, PROJECTS, ALL = "none", "projects", "all"
    INVOICES = ((NONE, "keine"), (PROJECTS, "ihrer Projekte"), (ALL, "alle"))

    account = models.OneToOneField(
        "core.PortalAccount", on_delete=models.CASCADE, primary_key=True, related_name="kundenportal_access"
    )
    #: Portal-Admin: sieht alles, verwaltet die Zugänge seiner Organisation. Kein Admin der WebSuite.
    admin = models.BooleanField(default=False)
    #: Alle Projekte der Organisation - sonst nur `project_ids`.
    all_projects = models.BooleanField(default=True)
    #: Die Kennungen der Projekte, die dieser Zugang sieht (Text), wenn nicht `all_projects`.
    project_ids = models.JSONField(default=list, blank=True)
    invoices = models.CharField(max_length=10, choices=INVOICES, default=NONE)
    #: Nur lesen: kein neues Anliegen, keine Antwort, kein Erledigt/Stornieren, keine Anhänge.
    read_only = models.BooleanField(default=False)
    manage_accounts = models.BooleanField(default=False)
    #: Gesperrt durch das Team (im CRM) - eine solche Sperre hebt nur das Team auf, nie ein Portal-Admin.
    locked_by_team = models.BooleanField(default=False)
    #: Der Kontakt der Organisation im CRM, zu dem der Zugang gehört (Kennung, leer ohne).
    contact_id = models.CharField(max_length=64, blank=True, default="")
    #: Mails an den Kunden (Kunden-Portal 0.6), je Zugang abschaltbar: Antwort des Teams, Status
    #: („wartet“, „erledigt“), Frage nach der Zufriedenheit (`tickets.zufriedenheit`) - `notify.py`.
    notify_replies = models.BooleanField(default=True)
    notify_status = models.BooleanField(default=True)
    notify_rating = models.BooleanField(default=True)
    #: Mails, die Erweiterungen anmelden (`register_mail_kind`, etwa `kundenportal.bausteine`): Kennung -> an/aus.
    #: Fehlt eine Kennung, ist die Mail an.
    notify_more = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Zugang {self.account_id}"


class Invitation(models.Model):
    """
    Ein Einladungslink zu einer Organisation (Kunden-Portal 0.5, Stufe 2): wer ihn hat, legt sich
    selbst einen Zugang an. Das Team erstellt ihn im CRM an der Organisation (`invitations.py`).

    Das Geheimnis steht nie in der Datenbank, nur sein SHA-256 (`key_hash`, wie Schlüssel und
    Anmeldelinks des Core). Einmal gültig (`used_at`), `VALID_DAYS` Tage lang, widerrufbar
    (`revoked_at`). E-Mail, Name und Kontakt sind nur Vorschläge für das Formular - der Eingeladene
    kann sie ändern; gebunden ist der Link an die Organisation.
    """

    VALID_DAYS = 14

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: Die Organisation im CRM (Kennung) - an sie bindet der Link.
    organization_id = models.CharField(max_length=64, db_index=True)
    #: Das Unternehmen (Core 1.3.5, Stufe 4) - der neue Zugang gehoert ihm, der Link gilt nur in seinem Portal.
    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="+")
    key_hash = models.CharField(max_length=64, unique=True)
    email = models.CharField(max_length=254, blank=True, default="")
    first_name = models.CharField(max_length=150, blank=True, default="")
    last_name = models.CharField(max_length=150, blank=True, default="")
    #: Der Kontakt, für den die Einladung gedacht ist (Kennung, leer ohne) - nur zum Vorbelegen.
    contact_id = models.CharField(max_length=64, blank=True, default="")
    #: Rechte, die das Team vorgibt (`Rights.fields()`) - `None`: die Vorgabe (`DEFAULT`). Wer als
    #: Erster seiner Organisation einlöst, wird ohnehin Portal-Admin.
    rights = models.JSONField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    used_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="+")
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Einladung {self.id}"


class ContactFields(models.Model):
    """
    Ein Ansprechpartner im Portal (Kunden-Portal 0.5, gewünscht am 26.10.2026): die Karte „Ihr
    Ansprechpartner“ unten in der Seitenleiste. Geprüft und gesäubert wird in `contact.py` - hier
    steht nur, was gespeichert ist.

    Telefon und WhatsApp stehen so, wie sie eingegeben wurden (zum Lesen); gewählt wird die
    E.164-Form, die `contact.normalize_phone` daraus macht. Das Foto ist kein eigener Upload: es ist
    das Profilbild eines Kontos des Teams (`photo_user`) - dieselbe Datei, dieselben Regeln
    (`core/backend/accounts/avatar_api.py`), ausgeliefert über `/api/portal/contact/photo`.
    """

    name = models.CharField(max_length=150, blank=True, default="")
    role = models.CharField(max_length=150, blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    #: Leer: dieselbe Nummer wie `phone`.
    whatsapp = models.CharField(max_length=40, blank=True, default="")
    #: Vorbelegter Text für WhatsApp - optional.
    whatsapp_text = models.CharField(max_length=500, blank=True, default="")
    email = models.CharField(max_length=254, blank=True, default="")
    #: Das Konto des Teams, dessen Profilbild das Foto ist - leer: Initialen.
    photo_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    #: Wer zuletzt geändert hat.
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class PortalContact(ContactFields):
    """
    Die Vorgabe für alle Kunden eines Unternehmens (Core 1.3.5, Stufe 4: eine Zeile je Unternehmen),
    gepflegt von Admins in den Einstellungen des CRM.
    """

    company = models.OneToOneField("core.Company", on_delete=models.CASCADE, related_name="+")
    #: Der Hauptschalter: aus - keine Karte im Portal, auch nicht die einer Organisation.
    active = models.BooleanField(default=False)

    @classmethod
    def load(cls, company) -> "PortalContact":
        return cls.objects.get_or_create(company=company)[0]

    def __str__(self):
        return f"Ansprechpartner (Vorgabe {self.company_id})"


class OrganizationContact(ContactFields):
    """
    Ein eigener Ansprechpartner einer Organisation - ersetzt die Vorgabe; gepflegt an der Organisation
    im CRM. Je Organisation **und** Unternehmen (Stufe 4): bei gemeinsamer Kundenkartei ruft der Kunde
    bei BIT-TAG jemand anderen an als bei OpenMoto.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    #: Die Organisation im CRM (Kennung) - wie bei `Invitation`.
    organization_id = models.CharField(max_length=64)
    company = models.ForeignKey("core.Company", on_delete=models.CASCADE, related_name="+")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization_id", "company"],
                                               name="kundenportal_orgcontact_once")]

    def __str__(self):
        return f"Ansprechpartner {self.organization_id}"


class PortalLogin(models.Model):
    """
    Eine Anmeldung eines Zugangs (Kunden-Portal 0.6, „Aktivität des Kontos“, `activity.py`).

    Gespeichert ist nur, was der Kunde zum Wiedererkennen braucht: wann, mit welchem Browser auf
    welchem System (aus dem User-Agent, ohne Version) und die **gekürzte** Adresse (IPv4 ohne das
    letzte Byte, IPv6 als /48) - nie die volle IP. Die Sitzung steht nur als SHA-256 ihres
    Schlüssels da (`session_hash`): damit erkennt die Seite „dieses Gerät“ und „noch angemeldet“,
    ohne dass die Tabelle einen Schlüssel verrät. Je Zugang bleiben die letzten `KEEP` Zeilen,
    keine älter als `KEEP_DAYS` Tage.
    """

    KEEP = 20
    KEEP_DAYS = 90

    account = models.ForeignKey("core.PortalAccount", on_delete=models.CASCADE, related_name="+")
    at = models.DateTimeField(db_index=True)
    device = models.CharField(max_length=80, blank=True, default="")
    origin = models.CharField(max_length=64, blank=True, default="")
    session_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)

    class Meta:
        ordering = ["-at"]

    def __str__(self):
        return f"Anmeldung {self.account_id} {self.at:%Y-%m-%d %H:%M}"


class EmailChange(models.Model):
    """
    Eine neue E-Mail-Adresse, die noch bestätigt werden muss (Kunden-Portal 0.6, `email_change.py`).

    Das Geheimnis des Links steht nie hier, nur sein SHA-256 (`token_hash`, wie Anmeldelinks und
    Einladungen). Einmal gültig (`used_at`), `VALID_HOURS` Stunden; eine neue Anfrage ersetzt die
    offene. Erst die Bestätigung ändert die Adresse.
    """

    VALID_HOURS = 24

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    account = models.ForeignKey("core.PortalAccount", on_delete=models.CASCADE, related_name="+")
    new_email = models.CharField(max_length=254)
    token_hash = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Neue Adresse {self.account_id}"
