"""
Ticket und Verlauf.

**Gemeinsame Daten.** Wie im CRM sieht jedes Konto alle Tickets; `user` heisst
„angelegt von" und wird beim Entfernen eines Kontos nur geleert.

**Kennung.** Neben der UUID trägt jedes Ticket eine Nummer nach dem
[ID-Schema](../../../docs/module/crm/roadmap/funktionsliste.md#allgemeine-verlinkungen-und-id-regeln):
vorn der Datensatz, an dem es beim Anlegen hängt (`parent` - die Organisation `O3305`, mit Projekt
`O3305PR1`), dahinter `T{n}`, gezählt je `parent`: `O3305T4`, `O3305PR1T1`. Sie wird beim ersten
Speichern vergeben und nie geändert - auch nicht, wenn das Ticket später an ein Projekt kommt
(entschieden am 25.10.2026). Bis dahin hiessen Tickets `T1`, `T2` … über alle; sie behielten ihre
Zahl und bekamen die Organisation davor (Migration `0008`).

**Projekt** (Nummern Stufe 3, CRM 0.7). Solange die Erweiterung `projekte.tickets` an ist, kommt
jedes neue Ticket mit Organisation an ein Projekt - das gewählte (`project_id` beim Anlegen) oder
das Projekt „Support“ der Organisation - und seine Nummer beginnt mit dem Projekt
(`O10012P1001PR4T1`, `n` je Projekt). Die Tickets selbst kennen keine Projekte: wer einordnet,
meldet sich in `parents.py` an. Ohne Organisation bleibt es `T{n}`.

**Verlauf.** Anlegen, Statuswechsel, Änderungen und Kommentare stehen als `TicketEvent`
am Ticket - geschrieben von `signals.py`, Kommentare über `api.py`. Ein Eintrag wird nie
geändert; der Verlauf ist das, was passiert ist.

**Unternehmen** (Core 1.3.5, Stufe 3). Jedes Ticket gehört dem Unternehmen, in dem es angelegt wird
(`CompanyOwned`: das gewählte, unter „Alle“ das im Formular; Formulare der Webseite und Abgleiche
nennen ihres). Ohne Angabe gilt das Unternehmen seiner Organisation - so landen Anliegen aus dem
Portal richtig. Bei getrennter Kundenkartei muss die Organisation demselben Unternehmen gehören
(`organization_fits_company`), bei gemeinsamer darf es jede sein. Verlauf und Anhänge folgen dem
Ticket (`tables.py`: `company_filter`).
"""

import os
import re
import secrets
import uuid

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.db.models import Max
from django.utils import timezone

from core.backend.database.companies import number_prefix
from core.backend.database.models import CompanyOwned, CompanySettings, Owned
from core.backend.database.trash import Trashable
from core.backend.database.errors import DataRuleError
from core.backend.i18n import tr
from modules.crm.public import organization_company, organization_fits_company

from . import parents



#: Steuerzeichen (C0, DEL, C1) und Zeilen-/Absatztrenner - im Titel werden sie Leerzeichen.
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029]")

class Ticket(Trashable, Owned, CompanyOwned):
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    WAITING = "waiting"
    DONE = "done"
    STATUSES = (
        (OPEN, "Offen"),
        (IN_PROGRESS, "In Arbeit"),
        (WAITING, "Wartet"),
        (DONE, "Erledigt"),
    )
    PRIORITIES = (("low", "Niedrig"), ("normal", "Normal"), ("high", "Hoch"))

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    #: `n` aus `T{n}`, gezählt je `parent`.
    number = models.PositiveIntegerField(null=True, blank=True)
    #: Was vor `T{n}` steht - die Kennung der Organisation oder des Projekts beim Anlegen.
    parent = models.CharField(max_length=60, blank=True, default="", editable=False)
    #: Die ganze Nummer, `{parent}T{number}` - gespeichert, damit man nach ihr suchen kann.
    display_id = models.CharField(max_length=80, blank=True, default="", editable=False, db_index=True)
    title = models.CharField(max_length=300)
    description = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUSES, default=OPEN, db_index=True)
    priority = models.CharField(max_length=10, choices=PRIORITIES, default="normal")
    #: Woran das Ticket hängt. Eine gelöschte Organisation nimmt ihre Tickets nicht mit.
    organization = models.ForeignKey(
        "crm.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    contact = models.ForeignKey("crm.Contact", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    #: Wann es erledigt wurde - leer, solange es offen ist.
    closed_at = models.DateTimeField(null=True, blank=True)
    #: Woher das Ticket kommt, wenn nicht aus der WebSuite - etwa `nextcloud_deck` mit der Id der
    #: Karte (Ticket 0.3). Gesetzt von Erweiterungen ueber `public/`.
    external_source = models.CharField(max_length=40, blank=True, default="")
    external_id = models.CharField(max_length=100, blank=True, default="")
    #: Fristen (Ticket 0.5, `sla.py`): wann das Team zuerst reagiert hat - erste Antwort an den
    #: Kunden oder erster Wechsel weg von „Offen“. Leer, solange niemand reagiert hat.
    first_response_at = models.DateTimeField(null=True, blank=True)
    #: Wann die Frist fuer die erste Antwort bzw. die Loesung verstrichen ist - je einmal gemeldet.
    response_breached_at = models.DateTimeField(null=True, blank=True)
    resolve_breached_at = models.DateTimeField(null=True, blank=True)
    #: Wann die Fristen faellig sind (Ticket 0.6, `sla.py`) - mit den Geschaeftszeiten des Unternehmens
    #: gerechnet und hier gespeichert, damit Liste, Ampel und Zeitplan dasselbe sehen. Leer ohne Frist.
    response_due_at = models.DateTimeField(null=True, blank=True)
    resolve_due_at = models.DateTimeField(null=True, blank=True)
    #: Kategorie und Warteschlange (Ticket 0.6, `routing.py`): der Schluessel einer Kategorie aus den
    #: Einstellungen des Unternehmens und der Name der Gruppe, die das Ticket bearbeitet. Beides sieht
    #: nur das Team - nie das Portal.
    category = models.CharField(max_length=60, blank=True, default="", db_index=True)
    queue = models.CharField(max_length=150, blank=True, default="", db_index=True)

    class Meta:
        ordering = ("-updated_at",)
        constraints = [
            models.UniqueConstraint(fields=("external_source", "external_id"), condition=~models.Q(external_id=""),
                                    name="tickets_external_unique"),
            models.UniqueConstraint(fields=("display_id",), condition=~models.Q(display_id=""),
                                    name="tickets_display_id_unique"),
        ]

    def __str__(self):
        return f"{self.display_id} {self.title}"

    #: Der Teil vor `T{n}`, wenn ihn der Aufrufer kennt - etwa das Projekt, das ein Kunde im Portal
    #: gewählt hat (`create_customer_ticket(..., parent=…)`). Nur beim ersten Speichern gelesen.
    parent_hint: str | None = None
    #: Einordnen lassen (`parents.py`) - aus nur beim Einlesen einer Sicherung, deren Zuordnungen
    #: danach selbst kommen.
    place_in_parent: bool = True
    _project_choice = None

    @property
    def project_id(self):
        """
        Das Projekt, an das ein neues Ticket kommt - nur zum Schreiben (`/api/db`, MCP): die Wahl
        reicht `save` an den, der einordnet (`parents.py`). Gelesen ist sie leer; die Zuordnung steht
        bei der Erweiterung (`projekte_ticket_links`). An einem bestehenden Ticket ordnet sie es
        einem anderen Projekt zu - die Nummer bleibt.
        """
        return self._project_choice

    @project_id.setter
    def project_id(self, value):
        self._project_choice = str(value).strip() if value not in (None, "") else None

    def save(self, *args, **kwargs):
        # Einzeilig: der Titel steht im Betreff der Mails, und dort lehnt Django jeden Umbruch ab -
        # die Mail ginge still nicht hinaus (Sicherheits-Review 25.10.2026). Auch Steuerzeichen, die
        # kein Leerraum sind (NUL, ESC …), und Zeilentrenner werden Leerzeichen.
        self.title = " ".join(_CONTROL.sub(" ", self.title or "").split())
        if self.status == self.DONE and self.closed_at is None:
            self.closed_at = timezone.now()
        elif self.status != self.DONE:
            self.closed_at = None
        self._check_company()
        from .routing import apply_rules, assign_automatically, check_routing, routing_before

        before = routing_before(self)
        if before is None or before["category"] != self.category:
            apply_rules(self)
        if self.place_in_parent and (before is None or before["category"] != self.category
                                     or before["queue"] != self.queue):
            # Ticket 0.7: Betreuer der Organisation oder reihum - nur ohne Zustaendigen, nie beim Rueckspielen.
            assign_automatically(self, new=before is None)
        check_routing(self, before)
        placer = parents.provider() if self.place_in_parent else None
        with transaction.atomic():
            if self.display_id:
                placement = placer.place(self, self._project_choice, "") if placer and self._project_choice else None
                result = super().save(*args, **kwargs)
            else:
                placement = placer.place(self, self._project_choice, self.parent_hint or "") if placer else None
                self.parent = placement.prefix if placement else (self.parent_hint or self._organization_prefix())
                result = self._save_numbered(*args, **kwargs)
            if placement:
                placement.attach(self)
        self._project_choice = None
        return result

    def _save_numbered(self, *args, **kwargs):
        # Eine Zahl, die schon dabei ist (Sicherung), bleibt, wenn sie unter diesem `parent` frei ist.
        # `all_objects`: ein Ticket im Papierkorb (Core 1.3.8) behaelt seine Nummer - sie bleibt vergeben.
        if self.number and not Ticket.all_objects.filter(parent=self.parent, number=self.number).exclude(pk=self.pk).exists():
            self.display_id = f"{self.parent}T{self.number}"
            return super().save(*args, **kwargs)
        # Die nächste Nummer unter diesem `parent` - zwei gleichzeitige Anlagen versuchen es erneut.
        for _ in range(5):
            siblings = Ticket.all_objects.filter(parent=self.parent).exclude(pk=self.pk)
            self.number = (siblings.aggregate(m=Max("number"))["m"] or 0) + 1
            self.display_id = f"{self.parent}T{self.number}"
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError:
                if Ticket.all_objects.filter(display_id=self.display_id).exclude(pk=self.pk).exists():
                    continue
                raise
        self.display_id = ""
        raise DataRuleError(tr("Keine freie Ticketnummer gefunden."))

    def _check_company(self) -> None:
        """
        Das Unternehmen steht fest, bevor die Nummer vergeben wird (das Projekt „Support“ gibt es je
        Organisation und Unternehmen): ohne Angabe das seiner Organisation, sonst das des Schreibenden.
        Eine Organisation, die bei getrennter Kartei einem anderen gehoert, geht auf keinem Weg.
        """
        if self.company_id is None and self.organization_id:
            self.company_id = organization_company(self.organization_id)
        self.ensure_company()
        if not self._state.adding and self.pk:
            before = type(self).all_objects.filter(pk=self.pk).values_list("company_id", flat=True).first()
            if before is not None and str(before) != str(self.company_id):
                # Das Unternehmen wechselt nicht (wie bei der Organisation im CRM) - Nummer, Projekt
                # „Support“ und Abgleiche haengen daran.
                raise DataRuleError(tr("Das Unternehmen lässt sich nicht ändern."))
        if not organization_fits_company(self.organization_id, self.company_id):
            raise DataRuleError(tr("Diese Organisation gehört zu einem anderen Unternehmen."))

    def _organization_prefix(self) -> str:
        """
        Was ohne Projekt vor `T{n}` steht: die Kennung der Organisation - mit dem Kurzzeichen des
        Unternehmens davor, wenn es das eingestellt hat (Stufe 6: `OM-O5T1`, ohne Organisation `OM-T1`).
        Dann zaehlt `n` je Unternehmen, auch an einer Organisation der gemeinsamen Kartei.
        """
        prefix = number_prefix(self.company_id)
        if not self.organization_id:
            return prefix
        Organization = Ticket._meta.get_field("organization").related_model
        return prefix + (Organization.objects.filter(pk=self.organization_id).values_list("display_id", flat=True).first() or "")


class TicketEvent(Owned):
    """Ein Eintrag im Verlauf - nie geändert."""

    CREATED = "created"
    COMMENT = "comment"
    STATUS_CHANGE = "status_change"
    CHANGE = "change"
    #: Der Kunde hat das Anliegen zurueckgezogen (Portal „Stornieren“) - danach ist es erledigt.
    CANCELLED = "cancelled"
    #: Ein anderes Ticket wurde hierher zusammengefuehrt (Ticket 0.6) - nur fuer das Team.
    MERGED = "merged"
    #: Aufgeteilt (Ticket 0.7, `split.py`): Eintraege gingen in ein neues Ticket bzw. kamen aus einem -
    #: `changes` = `{"split_to": [id, nummer]}` bzw. `{"split_from": [id, nummer]}`. Nur fuer das Team.
    SPLIT = "split"
    KINDS = (
        (CREATED, "Angelegt"),
        (COMMENT, "Kommentar"),
        (STATUS_CHANGE, "Statuswechsel"),
        (CHANGE, "Änderung"),
        (CANCELLED, "Storniert"),
        (MERGED, "Zusammengeführt"),
        (SPLIT, "Aufgeteilt"),
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField(max_length=20, choices=KINDS)
    body = models.TextField(blank=True, default="")
    status_from = models.CharField(max_length=20, blank=True, default="")
    status_to = models.CharField(max_length=20, blank=True, default="")
    #: `{feld: [vorher, nachher]}` bei `change`.
    changes = models.JSONField(default=dict, blank=True)
    #: Ein Kommentar, den der Kunde lesen darf (Antwort an ihn oder von ihm) - sonst eine
    #: interne Notiz. Angelegt und Statuswechsel sieht der Kunde immer, Änderungen nie.
    public = models.BooleanField(default=False)
    #: Geschrieben von einem Kunden (Portal-Konto) - bleibt so, auch wenn sein Zugang geht.
    from_customer = models.BooleanField(default=False)
    #: Woher der Eintrag kommt: leer = in der WebSuite entstanden; sonst die Erweiterung, die ihn
    #: eingespielt hat (`nextcloud_deck`). Zurueckgeschickt wird nur, was hier entstand.
    source = models.CharField(max_length=40, blank=True, default="")
    #: Die Id drüben (etwa des Kommentars in Deck) - gegen doppeltes Einspielen.
    external_id = models.CharField(max_length=100, blank=True, default="")
    #: Wer schrieb, wenn es kein Konto hier ist (Name aus Deck).
    author_name = models.CharField(max_length=150, blank=True, default="")
    #: Kam beim Zusammenfuehren aus diesem Ticket (seine alte Nummer) - leer, wenn hier entstanden.
    merged_from = models.CharField(max_length=80, blank=True, default="")

    class Meta:
        ordering = ("created_at",)

    @property
    def visible_to_customer(self) -> bool:
        return self.kind in (self.CREATED, self.STATUS_CHANGE, self.CANCELLED) or (self.kind == self.COMMENT and self.public)


#: Endungen, die auf der Platte bleiben duerfen. Alles andere wird `.bin` - ein Webserver, der den
#: Typ nach der Endung waehlt, macht aus einer hochgeladenen `x.html` sonst eine Seite. Der Name,
#: den man sieht und herunterlaedt, bleibt der echte (`TicketAttachment.name`).
SAFE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".pdf", ".txt", ".csv", ".docx", ".xlsx", ".pptx",
                   ".odt", ".ods", ".zip", ".mp3", ".mp4", ".m4a", ".mov", ".eml", ".msg"}


def attachment_path(instance, filename: str) -> str:
    """`tickets/<ticket>/<zufall>-<name>` - der Zufall, damit zwei gleich benannte Dateien sich nicht treffen."""
    base, ext = os.path.splitext(os.path.basename(filename or "datei"))
    safe = re.sub(r"[^A-Za-z0-9._-]+", "-", base).strip("-")[:80] or "datei"
    ext = ext.lower() if ext.lower() in SAFE_EXTENSIONS else ".bin"
    return f"tickets/{instance.ticket_id}/{uuid.uuid4().hex[:12]}-{safe}{ext}"


class TicketAttachment(Owned):
    """
    Eine Datei an einem Ticket - immer an einem Eintrag im Verlauf (dem „angelegt“ oder einem
    Kommentar). Wer sie sieht, folgt dem Eintrag: an einer internen Notiz nur das Team.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="attachments")
    event = models.ForeignKey(TicketEvent, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to=attachment_path, max_length=300)
    #: Der Name, wie er hochgeladen wurde - zum Anzeigen und Herunterladen.
    name = models.CharField(max_length=255)
    size = models.PositiveBigIntegerField(default=0)
    #: Am Inhalt erkannt (Bilder, PDF), sonst `application/octet-stream`.
    content_type = models.CharField(max_length=100, default="application/octet-stream")
    #: Aus einem anderen System eingespielt (`helpdesk` …) und seine Kennung dort - gegen doppeltes Holen.
    source = models.CharField(max_length=40, blank=True, default="")
    external_id = models.CharField(max_length=140, blank=True, default="")

    class Meta:
        ordering = ("created_at",)

    @property
    def visible_to_customer(self) -> bool:
        return self.event.visible_to_customer



class TicketSla(CompanySettings):
    """
    Die Fristen je Prioritaet (Ticket 0.5) - unter Einstellungen → Tickets.

    `targets`: `{"high": {"response": 60, "resolve": 480}, ...}` in Minuten; fehlt ein Wert,
    gilt fuer diese Prioritaet keine Frist. Gerechnet wird durchgehend (Kalenderzeit).

    Je Unternehmen (Core 1.3.5, Stufe 6, `CompanySettings`): die Zeile `pk=1` gilt fuer alle, ein
    Unternehmen kann eigene Fristen haben - ein Ticket rechnet mit denen seines Unternehmens.
    """

    enabled = models.BooleanField(default=False)
    targets = models.JSONField(default=dict, blank=True)
    #: Geschaeftszeiten (Ticket 0.6): `{"enabled", "days": [0..6], "start": "08:00", "end": "17:00",
    #: "timezone": "Europe/Berlin", "holidays": ["2026-12-25", ...]}` - die Fristen zaehlen nur darin.
    hours = models.JSONField(default=dict, blank=True)

    @classmethod
    def load(cls) -> "TicketSla":
        """Die gemeinsamen Fristen."""
        return cls.shared()


def new_form_token() -> str:
    return secrets.token_urlsafe(24)


class TicketForm(Owned, CompanyOwned):
    """
    Ein Formular der Webseite, dessen Einsendungen Tickets werden (Ticket 0.5, `webforms.py`).

    Die Adresse enthaelt `token`; mit `secret` muss die Einsendung signiert sein (OpnForm). Das
    Formular gehoert einem Unternehmen (Stufe 3) - seine Tickets landen dort.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=200)
    token = models.CharField(max_length=64, unique=True, default=new_form_token)
    secret = models.CharField(max_length=200, blank=True, default="")
    #: Prioritaet der Tickets aus diesem Formular.
    priority = models.CharField(max_length=10, choices=Ticket.PRIORITIES, default="normal")
    received_count = models.PositiveIntegerField(default=0)
    last_received_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class TicketTemplates(CompanySettings):
    """
    Textbausteine (Ticket 0.6, `templates.py`): Vorlagen fuer Antworten mit Platzhaltern - fuer alle
    (`pk=1`) oder je Unternehmen (Core 1.3.5, Stufe 6). `items`: `[{"id", "name", "shortcut", "body"}]`.
    Ein Ticket nimmt die Bausteine seines Unternehmens. Name und Kuerzel sieht nur das Team.
    """

    items = models.JSONField(default=list, blank=True)


class TicketRouting(CompanySettings):
    """
    Kategorien, Warteschlangen und Regeln (Ticket 0.6, `routing.py`) - fuer alle oder je Unternehmen.

    - `categories`: `[{"key", "label"}]`
    - `queues`: Namen der Gruppen, die Tickets bearbeiten
    - `rules`: `[{"category", "queue", "assign_to"}]` - ein neues Ticket dieser Kategorie kommt in
      die Warteschlange und, wenn angegeben, an diese Person (aus dem Team des Unternehmens).
    - `assign` (Ticket 0.7): `{"organization_owner": bool, "round_robin": [warteschlange, ...]}` - ohne
      Zustaendigen aus der Regel bekommt ein neues Ticket den Betreuer seiner Organisation im CRM, sonst
      reihum ein Mitglied seiner Warteschlange (`routing.assign_automatically`).
    """

    categories = models.JSONField(default=list, blank=True)
    queues = models.JSONField(default=list, blank=True)
    rules = models.JSONField(default=list, blank=True)
    assign = models.JSONField(default=dict, blank=True)


class TicketAlias(models.Model):
    """
    Ein zusammengefuehrtes Ticket (Ticket 0.6, `merge.py`): seine alte Kennung und Nummer fuehren zum
    Ziel - Verweise, Lesezeichen und Mails in seiner Unterhaltung (`external_source`/`external_id`).
    """

    old_id = models.UUIDField(unique=True)
    display_id = models.CharField(max_length=80, blank=True, default="", db_index=True)
    target = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="+")
    external_source = models.CharField(max_length=40, blank=True, default="")
    external_id = models.CharField(max_length=100, blank=True, default="")
    merged_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                  related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=("external_source", "external_id"), name="tickets_alias_external")]


class TicketNotifySettings(models.Model):
    """Welche Meldungen der Glocke ein Konto bekommt (Ticket 0.6, `notify.py`) - ohne Zeile: alle."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    assigned = models.BooleanField(default=True)
    reply = models.BooleanField(default=True)
    due = models.BooleanField(default=True)
    #: Abwesend (Ticket 0.7): reihum bekommt dieses Konto keine neuen Tickets.
    away = models.BooleanField(default=False)


class TicketPersonalTemplates(models.Model):
    """
    Die eigenen Textbausteine eines Kontos (Ticket 0.7) - neben denen des Unternehmens, nur fuer dieses
    Konto sichtbar. `items` wie bei `TicketTemplates`: `[{"id", "name", "shortcut", "body", "body_en"}]`.
    """

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    items = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)


class TicketSlaRefresh(models.Model):
    """
    Offenes Neurechnen der Faelligkeiten (Ticket 1.0, `sla.request_refresh`): nach dem Aendern der
    Fristen bei sehr vielen offenen Tickets nicht in der Anfrage, sondern im Zeitplan
    `tickets.sla.refresh`. `key` ist die Kennung des Unternehmens, leer fuer die gemeinsamen Fristen -
    je Unternehmen hoechstens ein Eintrag; ein zweites Aendern rueckt nur `requested_at` vor.
    """

    key = models.CharField(max_length=64, unique=True, blank=True, default="")
    requested_at = models.DateTimeField()
