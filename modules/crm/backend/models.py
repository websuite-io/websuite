"""
Organisation, Kontakt und Aktivitaet - die Tabellen des CRM. Seit CRM 0.9 ohne Lead: die
Organisation traegt den Status (eine Liste, `docs/module/crm/roadmap/v0-7/organisationen.md`); alte
Lead-Kennungen fuehren ueber `LeadAlias` zu ihrer Organisation.

**Gemeinsame Daten.** Jedes angemeldete Konto sieht alles (`scope="shared"` in
`tables.py`). `user` kommt aus `Owned` und heisst hier „angelegt von"; anders
als bei `Owned` loescht das Entfernen eines Kontos die Zeilen **nicht** - es
leert nur dieses Feld. Eine Firma verschwaende sonst mitsamt ihrer Chronik, weil
die Kollegin geht, die sie einmal angelegt hat.

**Zwei Kennungen.** Der Primaerschluessel ist eine UUID wie ueberall. Dazu
traegt jede Zeile, fuer die das ID-Schema ein Kuerzel kennt, eine lesbare
`display_id`: `O12` (Organisation), `O12M3` (Mitarbeiter = Kontakt), `O12KH4`
(Kontakthistorie = Aktivitaet). Sie wird beim ersten Speichern vergeben und
nie wieder geaendert - ausser einmal beim Umstellen auf die KontaktID (`numbers.py`).

**Mehrere Unternehmen (CRM 0.8, Core 1.3.5 Stufe 2).** Jede Zeile traegt ein Unternehmen
(`CompanyOwned`). Die Organisation das, in dem sie angelegt wurde (ihr *Eigentuemer*); ihre Felder
`status`, `source`, `assigned_to`, `contact`, `last_contacted_at` sind der Stand **dieses**
Unternehmens. Fuehrt das Team die Kundenkartei gemeinsam (`CrmSettings.customer_file`), hat jedes
andere Unternehmen, das mit ihr zu tun hat, eine Zeile `OrganizationState`. Kontakte gehoeren dem
Unternehmen ihrer Organisation; die Chronik dem, in dem sie entstand. Was wer sieht und
schreibt, steht in `states.py`.

**Abgleich.** `external_id`, `updated_at` und `synced_at` stehen von Anfang an
an jeder Tabelle: der Abgleich mit NocoDB kommt in CRM 0.2, und Spalten ueber
einen Bestand nachzuruesten waere eine Migration mehr. Der Import aus NocoDB
steht in `nocodb.py`.
"""

import uuid

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.db.models import F, Max
from django.utils import timezone

from core.backend.database.models import CompanyOwned, Owned
from core.backend.database.trash import Trashable

from . import phone
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr


class Shared(Owned):
    """Was alle vier Tabellen teilen: Ersteller ohne Kaskade, Abgleichfelder."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    #: Die Kennung im fremden System (NocoDB). Leer, solange nichts abgeglichen ist. 255 Zeichen: bei
    #: Organisationen ist es `nocodb-org:` plus der Name (bis 200) - mit 100 lehnte PostgreSQL lange Namen
    #: ab, SQLite nahm sie still (gefunden beim Umzug der Beta auf einen Server, 20.10.2026).
    external_id = models.CharField(max_length=255, blank=True, default="", db_index=True)
    synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True


class Phone(models.Model):
    """
    Eine Telefonnummer in ihren Teilen - nie als zusammengesetzter Freitext.

    Gewaehlt wird `tel:+<land><national>`, angezeigt mit Leerzeichen; die Regel
    steht in `phone.py` und in `docs/module/crm/telefonnummern.md`.
    """

    #: Laendervorwahl mit Plus, z. B. `+49`.
    phone_country = models.CharField(max_length=5, blank=True, default="+49")
    #: Orts- oder Netzvorwahl **ohne** fuehrende Null: `30` fuer Berlin, `151` fuer ein Handy.
    phone_area = models.CharField(max_length=8, blank=True, default="")
    #: Die Rufnummer selbst, ohne Vorwahl: `1234567`.
    phone_number = models.CharField(max_length=15, blank=True, default="")
    #: Durchwahl, wenn die Nummer eine Zentrale ist.
    phone_extension = models.CharField(max_length=10, blank=True, default="")

    class Meta:
        abstract = True

    def check_phone(self):
        """Eine falsch zusammengesetzte Nummer wird abgelehnt, nicht still repariert."""
        problems = phone.check(self.phone_country, self.phone_area, self.phone_number, self.phone_extension)
        if problems:
            # DataRuleError (ein IntegrityError), weil die API ihn als 400 mit diesem Satz meldet.
            raise DataRuleError("Telefonnummer: " + " ".join(problems))

    @property
    def phone_dial(self) -> str:
        return phone.dial(self.phone_country, self.phone_area, self.phone_number, self.phone_extension)

    @property
    def phone_display(self) -> str:
        return phone.display(self.phone_country, self.phone_area, self.phone_number, self.phone_extension)


#: Die Status einer Organisation, in der Reihenfolge der Pipeline („Lead“ ist der erste - eine
#: Organisation, mit der noch nichts lief). Seit CRM 0.9 gibt es kein Lead-Modell mehr daneben.
STATUSES = [
    ("lead", "Lead"),
    ("quali_call", "Quali-Call"),
    ("quali_call_followup", "Quali-Call FollowUP"),
    ("mehrwert_call", "Mehrwert-Call"),
    ("mehrwert_call_followup", "Mehrwert-Call FollowUP"),
    ("closing_call", "Closing-Call"),
    ("closing_call_followup", "Closing-Call FollowUP"),
    ("kunde", "Kunde"),
    ("unqualifiziert", "Unqualifizierte"),
    ("gekuendigt", "Gekündigt"),
    ("doppelt", "Doppelt"),
    ("defekt", "Defekt"),
    ("partner", "Zulieferer/Geschäftspartner"),
]


def _counter(organization_id, field: str) -> int:
    """Die naechste Nummer einer Organisation, gezaehlt in der Datenbank selbst."""
    # `all_objects`: auch an einer Organisation im Papierkorb (Core 1.3.8) - die Nummern laufen weiter.
    Organization.all_objects.filter(pk=organization_id).update(**{field: F(field) + 1})
    return Organization.all_objects.values_list(field, flat=True).get(pk=organization_id) - 1


class Organization(Trashable, Shared, Phone, CompanyOwned):
    """
    Eine Firma, ein Verein, eine Person. `company`: das Unternehmen, in dem sie angelegt wurde - ihr
    Stand (Status, Quelle, zustaendig, Ansprechpartner, zuletzt kontaktiert) steht hier; der anderer
    Unternehmen in `OrganizationState` (gemeinsame Kundenkartei, `states.py`).

    Mit Papierkorb (Core 1.3.8, `Trashable`): Loeschen legt sie mit ihren Kontakten beiseite;
    `objects` sieht sie dann nicht mehr, Nummern vergibt `all_objects` (nie doppelt).
    """

    TRASH_WITH = ("contacts",)

    name = models.CharField(max_length=200)
    #: Firma, Verein, Behoerde - frei, weil die Liste von NocoDB kommt.
    kind = models.CharField(max_length=60, blank=True, default="")
    #: Die Branche - frei, wie die Liste in NocoDB („IT & Software" …).
    industry = models.CharField(max_length=100, blank=True, default="")
    street = models.CharField(max_length=200, blank=True, default="")
    postal_code = models.CharField(max_length=20, blank=True, default="")
    city = models.CharField(max_length=100, blank=True, default="")
    country = models.CharField(max_length=60, blank=True, default="")
    website = models.CharField(max_length=300, blank=True, default="")
    email = models.CharField(max_length=254, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    #: Das `{id}` in `O{id}`, nicht die UUID: die hoechste plus eins, oder beim Anlegen mitgegeben (der
    #: Import aus NocoDB gibt die KontaktID mit). Einmal umgestellt mit `numbers.renumber`.
    number = models.PositiveIntegerField(unique=True, null=True, blank=True, editable=False)
    display_id = models.CharField(max_length=40, blank=True, default="", editable=False, db_index=True)
    #: Die naechste freie Nummer fuer `M{n}` und `KH{n}` dieser Organisation.
    next_contact_no = models.PositiveIntegerField(default=1, editable=False)
    next_history_no = models.PositiveIntegerField(default=1, editable=False)

    # Seit CRM 0.7 fuehrt die Organisation, was vorher am Lead stand; seit 0.9 allein.
    STATUSES = STATUSES
    status = models.CharField(max_length=30, choices=STATUSES, default="lead", db_index=True)
    source = models.CharField(max_length=100, blank=True, default="")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    last_contacted_at = models.DateTimeField(null=True, blank=True)
    #: Der Ansprechpartner - ein Kontakt **dieser** Organisation.
    contact = models.ForeignKey(
        "Contact", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    #: Merkmale, die **andere Module** setzen (`public/set_organization_attributes`), je Schluessel `<modul>.<name>` - etwa
    #: `kampagnen.utm_campaign`. Die Liste zeigt und filtert sie ueber die `listFields` jener Module
    #: (`crm.organizations`); das CRM selbst kennt keinen der Schluessel. Seit CRM 0.7, Stufe 2.
    attributes = models.JSONField(default=dict, blank=True)
    #: Die Zeilen aus NocoDB, die zu dieser Organisation gehoeren - eine je Person, wie in NocoDB:
    #: `{"rows": [{...}, ...]}`. Nur lesen; gepflegt vom Abgleich der Erweiterung `crm.nocodb`
    #: (`public/set_organization_external_rows`). Seit CRM 0.7, seit 0.9 die einzige Stelle.
    external_data = models.JSONField(default=dict, blank=True)
    #: Schluessel fuer Dubletten (CRM 0.8, `keys.py`) - beim Speichern aus den Feldern, indiziert: der Hinweis
    #: beim Anlegen fragt gezielt nach ihnen, statt alle Organisationen zu laden (`duplicates.py`).
    name_key = models.CharField(max_length=200, blank=True, default="", db_index=True, editable=False)
    phone_key = models.CharField(max_length=40, blank=True, default="", db_index=True, editable=False)
    domain_key = models.CharField(max_length=200, blank=True, default="", db_index=True, editable=False)
    email_domain = models.CharField(max_length=200, blank=True, default="", db_index=True, editable=False)

    class Meta:
        ordering = ["name"]

    def save(self, *args, **kwargs):
        self.check_phone()
        from . import keys

        keys.fill(self, keys.organization_keys(self), keys.ORGANIZATION_SOURCES, kwargs)
        if self.status not in dict(self.STATUSES):
            raise DataRuleError(tr("Unbekannter Status {status}.", status=repr(self.status)))
        if self.contact_id and str(self.contact.organization_id) != str(self.pk):
            raise DataRuleError(tr("Der Ansprechpartner gehört zu einer anderen Organisation."))
        if self.number is not None and not self.display_id:
            # Eine mitgegebene Nummer (der Import aus NocoDB: die KontaktID, `numbers.number_free`).
            self.display_id = f"O{self.number}"
        if self.number is None:
            with transaction.atomic():
                # Die hoechste vergebene Nummer plus eins. `unique` faengt den
                # seltenen Fall ab, dass zwei gleichzeitig dieselbe ziehen - der
                # zweite bekommt eine Fehlermeldung statt einer doppelten Kennung.
                # Mit dem Papierkorb: eine geloeschte Organisation behaelt ihre Nummer (Core 1.3.8).
                highest = Organization.all_objects.select_for_update().aggregate(m=Max("number"))["m"]
                self.number = (highest or 0) + 1
                self.display_id = f"O{self.number}"
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.display_id} {self.name}"


class Contact(Trashable, Shared, Phone, CompanyOwned):
    """Eine Person einer Organisation - gehoert immer dem Unternehmen ihrer Organisation. Mit Papierkorb."""

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="contacts")
    first_name = models.CharField(max_length=100, blank=True, default="")
    last_name = models.CharField(max_length=100, blank=True, default="")
    role = models.CharField(max_length=100, blank=True, default="")
    email = models.CharField(max_length=254, blank=True, default="")
    linkedin_url = models.CharField(max_length=300, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    #: In welcher Sprache Mails an diesen Kontakt gehen (Ticket 0.7) - leer: die des Unternehmens.
    LANGUAGES = (("", "–"), ("de", "Deutsch"), ("en", "English"))
    language = models.CharField(max_length=5, blank=True, default="", choices=LANGUAGES)
    #: Die Adresse kam aus dem Kunden-Portal, und niemand hat sie bestaetigt (Kunden-Portal 1.0) - etwa
    #: ein Zugang, den ein Verwalter des Kunden fuer eine beliebige Adresse anlegt. Eine solche Adresse
    #: ordnet keine Mail und kein Formular zu (`public.contact_by_email`); das Team bestaetigt sie.
    email_unconfirmed = models.BooleanField(default=False)
    display_id = models.CharField(max_length=40, blank=True, default="", editable=False, db_index=True)
    #: Schluessel fuer Dubletten (CRM 0.8, `keys.py`) - wie an der Organisation.
    phone_key = models.CharField(max_length=40, blank=True, default="", db_index=True, editable=False)
    email_domain = models.CharField(max_length=200, blank=True, default="", db_index=True, editable=False)

    class Meta:
        ordering = ["last_name", "first_name"]

    def save(self, *args, **kwargs):
        self.check_phone()
        if self.language not in {code for code, _label in self.LANGUAGES}:
            self.language = ""
        from . import keys

        keys.fill(self, keys.contact_keys(self), keys.CONTACT_SOURCES, kwargs)
        # Kontakte gehen mit ihrer Organisation - gemeinsam oder getrennt (`states.py`).
        self.company_id = self.organization.company_id
        if not self.display_id:
            with transaction.atomic():
                n = _counter(self.organization_id, "next_contact_no")
                self.display_id = f"{self.organization.display_id}M{n}"
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    @property
    def name(self) -> str:
        return " ".join(part for part in (self.first_name, self.last_name) if part)

    def __str__(self):
        return f"{self.display_id} {self.name}"


class OrganizationState(CompanyOwned):
    """
    Der Stand einer Organisation in einem **anderen** Unternehmen als dem, in dem sie angelegt wurde
    (gemeinsame Kundenkartei, CRM 0.8): bei BIT-TAG Kunde, bei OpenMoto Lead. Der Stand des
    Eigentuemers steht an der Organisation selbst; hier hat er keine Zeile. Geschrieben nur ueber
    `states.write` (Chronik, Webhook).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="states")
    status = models.CharField(max_length=30, choices=STATUSES, default="lead")
    source = models.CharField(max_length=100, blank=True, default="")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    contact = models.ForeignKey(Contact, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    last_contacted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["organization", "company"], name="crm_state_once")]

    def __str__(self):
        return f"{self.organization_id} @ {self.company_id}: {self.status}"


class CrmSettings(models.Model):
    """
    Was fuer das ganze Team gilt (nur Admins, CRM → Einstellungen → Allgemein) - eine Zeile.

    `customer_file`: die Kundenkartei **gemeinsam** fuer alle Unternehmen (eine Organisation gibt es
    einmal, ihr Stand je Unternehmen) oder **getrennt** (jedes Unternehmen sieht nur seine). Ein
    Schalter ohne Datenumbau - siehe `states.py`.
    """

    SHARED, SEPARATE = "shared", "separate"
    CUSTOMER_FILES = [(SHARED, "gemeinsam"), (SEPARATE, "getrennt")]

    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    customer_file = models.CharField(max_length=10, choices=CUSTOMER_FILES, default=SHARED)
    updated_at = models.DateTimeField(auto_now=True)

    @classmethod
    def load(cls) -> "CrmSettings":
        return cls.objects.get_or_create(pk=1)[0]


class LeadAlias(models.Model):
    """
    Eine alte Lead-Kennung und die Organisation, in der der Lead aufging (CRM 0.7, vor dem Entfernen).

    Andere Module, Links (`/crm/lead/<id>`), Webhook-Empfaenger und Vorlagen kennen Lead-IDs. Damit
    sie aufgeloest werden, seit es das Lead-Modell nicht mehr gibt (CRM 0.9), steht jede hier - ohne
    Fremdschluessel auf den Lead. Gefuellt von den Migrationen `0012` und `0019` und beim Einlesen
    einer alten Sicherung mit Leads (`backup_io.py`). Gelesen ueber `public/organization_for_lead`.
    Zieht beim Zusammenfuehren mit (`merge.py`).
    """

    lead_id = models.UUIDField(primary_key=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="lead_aliases")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.lead_id} -> {self.organization_id}"


class CallType(Shared):
    """
    Was fuer ein Anruf es ist - Kaltakquise, Setter Call, Closing Call, oder was ein
    Admin in den Einstellungen dazulegt. Gilt fuers Team.

    Welches Skript zu einem Typ gehoert, waehlt **jedes Konto selbst** (Skripte
    gehoeren einem Konto; `ModuleSettings` des CRM, `call_scripts`). Was ein Ergebnis
    aus dem Skript fuer die Organisation heisst, steht hier: `outcome_status` bildet die
    Schluessel aus `modules/scripts/public` (`appointment`, `not_interested` …) auf
    `STATUSES` ab - je Typ, denn ein Termin nach der Kaltakquise ist ein anderer
    Schritt als einer nach dem Setter Call.
    """

    name = models.CharField(max_length=100)
    position = models.PositiveIntegerField(default=0)
    outcome_status = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["position", "name"]

    def __str__(self):
        return self.name


class Activity(Shared, CompanyOwned):
    """
    Ein Eintrag der Chronik: Anruf, E-Mail, Notiz, Statuswechsel, Aenderung.

    Anrufe, E-Mails und Notizen legt die Oberflaeche an. Statuswechsel,
    Aenderungen und „angelegt" schreibt `signals.py` selbst - so fehlt keiner,
    egal von wo geaendert wird. `user` ist hier der Autor.
    """

    CALL, EMAIL, NOTE, STATUS_CHANGE, CHANGE, CREATED, FOLLOWUP, MERGED = (
        "call", "email", "note", "status_change", "change", "created", "followup", "merged",
    )
    KINDS = [
        (CALL, "Anruf"),
        (EMAIL, "E-Mail"),
        (NOTE, "Notiz"),
        (STATUS_CHANGE, "Statuswechsel"),
        (CHANGE, "Änderung"),
        (CREATED, "Angelegt"),
        # CRM 0.8: eine erledigte Wiedervorlage (`followups.py`) und eine zusammengefuehrte Dublette.
        (FOLLOWUP, "Wiedervorlage"),
        (MERGED, "Zusammengeführt"),
    ]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="activities")
    contact = models.ForeignKey(
        Contact, null=True, blank=True, on_delete=models.SET_NULL, related_name="activities"
    )
    kind = models.CharField(max_length=20, choices=KINDS)
    occurred_at = models.DateTimeField(default=timezone.now)
    display_id = models.CharField(max_length=40, blank=True, default="", editable=False, db_index=True)

    # Nur bei Anrufen.
    reached = models.BooleanField(null=True, blank=True)
    call_type = models.ForeignKey(CallType, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    #: Der Name des Typs beim Anruf - bleibt stehen, wenn der Typ spaeter umbenannt oder geloescht wird.
    call_type_name = models.CharField(max_length=100, blank=True, default="")
    #: Nicht erreicht: `voicemail`, `busy`, `wrong_number`, `call_later` - oder leer.
    not_reached_reason = models.CharField(max_length=20, blank=True, default="")
    #: Die Ergebnisse aus dem Skript, in der Reihenfolge, in der sie fielen (`appointment` …).
    outcomes = models.JSONField(default=list, blank=True)
    appointment = models.BooleanField(null=True, blank=True)
    duration_seconds = models.PositiveIntegerField(null=True, blank=True)
    #: Das Skript, mit dem telefoniert wurde - seine Kennung, **kein** Fremdschluessel (CRM 0.8): das
    #: CRM laeuft ohne das Modul Skript, das Anrufe mit Skript bringt die Erweiterung `crm.anrufe`. Es
    #: gehoert einem Konto; die Kollegin sieht es nicht, deshalb steht der Titel noch einmal daneben.
    script_id = models.UUIDField(null=True, blank=True)
    script_title = models.CharField(max_length=200, blank=True, default="")
    #: Der tatsaechlich gegangene Weg durch den Gespraechsbaum: Abschnitts-ids.
    path = models.JSONField(default=list, blank=True)
    #: Freie Antworten unterwegs: `[{"section_id": …, "text": …}]`.
    answers = models.JSONField(default=list, blank=True)

    # Statuswechsel und Aenderungen.
    status_from = models.CharField(max_length=30, blank=True, default="")
    status_to = models.CharField(max_length=30, blank=True, default="")
    #: `{feld: [vorher, nachher]}`
    changes = models.JSONField(default=dict, blank=True)

    #: Was der Eintrag sagt: die Notiz, der Betreff der E-Mail, „Kontakt angelegt".
    summary = models.CharField(max_length=300, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-occurred_at"]

    def save(self, *args, **kwargs):
        # Wo der Eintrag haengt, folgt aus dem Kontakt, wenn es fehlt - und darf ihm nicht widersprechen.
        if self.contact is not None:
            if not self.organization_id:
                self.organization_id = self.contact.organization_id
            elif str(self.contact.organization_id) != str(self.organization_id):
                raise DataRuleError(tr("Der Kontakt gehört zu einer anderen Organisation."))
        if self.organization_id:
            # Der Eintrag gehoert dem Unternehmen, in dem geschrieben wird (`states.company_for`).
            from .states import company_for

            self.company_id = company_for(self.organization_id, self.company_id)
        if not self.display_id and self.organization_id:
            with transaction.atomic():
                n = _counter(self.organization_id, "next_history_no")
                display = Organization.objects.values_list("display_id", flat=True).get(pk=self.organization_id)
                self.display_id = f"{display}KH{n}"
                return super().save(*args, **kwargs)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.display_id} {self.get_kind_display()}"


class OrganizationAlias(models.Model):
    """
    Eine Organisation, die in einer anderen aufging (Dubletten zusammenfuehren, CRM 0.8) - wie
    `LeadAlias`: alte Links (`/crm/organisation/<id>`), Lesezeichen, Webhook-Empfaenger und andere
    Module loesen die alte Kennung ueber `public/resolve_organization` auf. Ohne Fremdschluessel auf
    die alte Zeile, sonst ginge der Eintrag mit ihr. Fuehrt eine spaetere Zusammenfuehrung die
    Ziel-Organisation weiter, zeigen alle ihre Aliase auf die neue (`merge.py`).
    """

    old_id = models.UUIDField(primary_key=True)
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="aliases")
    #: Kennung und Name der alten Zeile, fuer Suche und Protokoll.
    old_display_id = models.CharField(max_length=40, blank=True, default="", db_index=True)
    old_name = models.CharField(max_length=200, blank=True, default="")
    merged_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="+")
    merged_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.old_display_id or self.old_id} -> {self.organization_id}"


class DuplicateDismissal(models.Model):
    """
    „Keine Dublette“ fuer ein Paar (CRM 0.8) - die Liste der moeglichen Dubletten schlaegt es nicht mehr
    vor. Das Paar steht geordnet (`first` < `second`), damit es nur einmal vorkommt.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    first = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    second = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="+")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["first", "second"], name="crm_dismissal_once")]


class FollowUp(Shared, CompanyOwned):
    """
    Eine Wiedervorlage (CRM 0.8): „am … wieder anrufen“ an einer Organisation, auf Wunsch an einem
    Kontakt, mit Faelligkeit und Zustaendigem. `user` ist, wer sie angelegt hat. Erledigt
    (`done_at`) schreibt sie einen Eintrag in die Chronik (`signals.py`). Faellige meldet einmal am Tag
    die Glocke (`followups.send_reminders`, Zeitplan `crm.followups`). Gehoert dem Unternehmen, in
    dem sie entstand - wie die Chronik.
    """

    CALL, EMAIL, TASK = "call", "email", "task"
    KINDS = [(CALL, "Anruf"), (EMAIL, "E-Mail"), (TASK, "Aufgabe")]

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="followups")
    contact = models.ForeignKey(Contact, null=True, blank=True, on_delete=models.SET_NULL, related_name="followups")
    kind = models.CharField(max_length=10, choices=KINDS, default=CALL)
    title = models.CharField(max_length=200)
    notes = models.TextField(blank=True, default="")
    due_at = models.DateTimeField(db_index=True)
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    done_at = models.DateTimeField(null=True, blank=True, db_index=True)
    done_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="+")

    class Meta:
        ordering = ["done_at", "due_at"]

    def save(self, *args, **kwargs):
        if not (self.title or "").strip():
            raise DataRuleError(tr("Die Wiedervorlage braucht einen Titel."))
        if self.kind not in dict(self.KINDS):
            raise DataRuleError(tr("Unbekannte Art {kind}.", kind=repr(self.kind)))
        if self.contact_id and str(self.contact.organization_id) != str(self.organization_id):
            raise DataRuleError(tr("Der Kontakt gehört zu einer anderen Organisation."))
        if self.organization_id:
            from .states import company_for

            self.company_id = company_for(self.organization_id, self.company_id)
        if self.assigned_to_id and (self._state.adding or self.assigned_to_id != FollowUp.objects.filter(
                pk=self.pk).values_list("assigned_to_id", flat=True).first()):
            # Jeder Weg (API, MCP, Import): zustaendig nur jemand aus dem Team ihres Unternehmens.
            from .states import check_assignee

            check_assignee(self.assigned_to_id, self.company_id)
        return super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.title} ({self.due_at:%Y-%m-%d})"
