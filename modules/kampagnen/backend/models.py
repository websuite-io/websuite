"""
Formular und Herkunft.

**Formular** (`FormHook`): ein OpnForm-Formular, das per Webhook Anfragen schickt. Seine Adresse
enthaelt einen zufaelligen Schluessel (`token`); wer ihn kennt, kann Anfragen einliefern - darum
sehen und aendern Formulare nur Administratoren (`api.py`), nicht `/api/db`. Optional prueft
ein gemeinsames Geheimnis die Signatur von OpnForm (`X-Webhook-Signature`).

**Herkunft** (`Attribution`): je Einsendung eine Zeile an der **Organisation** - UTM,
Klick-Kennungen, Besucher-Kennung, Formular. Eine Organisation, aus der zweimal geschrieben wird,
hat zwei; die erste ist ihr erster Kontakt. `contact` ist die Person, die schrieb (seit CRM 0.9 statt
des Leads; leer, wenn der Kontakt geloescht wurde - die Herkunft bleibt). Organisation und Kontakt
gehoeren dem CRM; verknuepft wird ueber Fremdschluessel als Text (`"crm.Organization"`), importiert wird
aus dem CRM nur `public/`.

**Unternehmen** (Core 1.3.5, Stufe 3). Ein Formular gehoert einem Unternehmen (beim Anlegen gewaehlt);
seine Einsendungen - Organisation, Kontakt und Herkunft - landen dort (`organization_from_form(company_id=…)`). Die
Herkunft traegt das Unternehmen ihres Formulars; ohne Formular (Sicherung von frueher) das ihrer
Organisation.
"""

import secrets

from django.conf import settings
from django.db import models

from core.backend.database.models import CompanyOwned, Owned

#: Was als eigene Spalte gespeichert wird - der Rest der Klick-Kennungen steht in `click_ids`.
UTM_FIELDS = ("utm_source", "utm_medium", "utm_campaign", "utm_content", "utm_term", "utm_id")
CLICK_FIELDS = ("gclid", "fbclid", "li_fat_id", "msclkid")
#: Was OpnForm darueber hinaus kennt (`SubmissionAttribution::PARAMETERS`).
OTHER_PARAMETERS = (
    "utm_source_platform", "utm_creative_format", "utm_marketing_tactic",
    "gbraid", "wbraid", "dclid", "ttclid",
)


def new_token() -> str:
    return secrets.token_urlsafe(24)


class FormHook(Owned, CompanyOwned):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    updated_at = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=200)
    token = models.CharField(max_length=64, unique=True, default=new_token)
    #: Das Geheimnis aus OpnForm (Integration „Webhook“ → Secret) - leer: keine Signaturpruefung.
    secret = models.CharField(max_length=200, blank=True, default="")
    #: Steht als Quelle an einer neuen Organisation, wenn die Einsendung kein `utm_source` hat.
    lead_source = models.CharField(max_length=100, blank=True, default="")
    #: Rolle → Feldname in OpnForm, etwa `{"company": "Name der Firma"}`. Leer: Vorgabe nach Namen.
    mapping = models.JSONField(default=dict, blank=True)
    received_count = models.PositiveIntegerField(default=0)
    last_received_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=300, blank=True, default="")

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class Attribution(Owned, CompanyOwned):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    organization = models.ForeignKey("crm.Organization", on_delete=models.CASCADE, related_name="+")
    #: Die Person, die schrieb (seit CRM 0.9 statt des Leads) - leer, wenn der Kontakt geloescht wurde.
    contact = models.ForeignKey("crm.Contact", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    form = models.ForeignKey(FormHook, null=True, blank=True, on_delete=models.SET_NULL, related_name="attributions")
    #: Bleibt stehen, wenn das Formular geloescht wird.
    form_name = models.CharField(max_length=200, blank=True, default="")
    utm_source = models.CharField(max_length=200, blank=True, default="", db_index=True)
    utm_medium = models.CharField(max_length=200, blank=True, default="")
    utm_campaign = models.CharField(max_length=200, blank=True, default="", db_index=True)
    utm_content = models.CharField(max_length=200, blank=True, default="")
    utm_term = models.CharField(max_length=200, blank=True, default="")
    utm_id = models.CharField(max_length=200, blank=True, default="")
    gclid = models.CharField(max_length=300, blank=True, default="")
    fbclid = models.CharField(max_length=300, blank=True, default="")
    li_fat_id = models.CharField(max_length=300, blank=True, default="")
    msclkid = models.CharField(max_length=300, blank=True, default="")
    #: Die uebrigen Parameter von OpnForm (`gbraid`, `ttclid` …).
    click_ids = models.JSONField(default=dict, blank=True)
    #: Die Besucher-Kennung aus dem Plugin (fuer Umami, Kampagnen 0.4).
    visitor_id = models.CharField(max_length=100, blank=True, default="")
    landing_page = models.CharField(max_length=500, blank=True, default="")
    #: Eine neue Person (`True`) oder eine bekannte, die noch einmal schrieb.
    new_lead = models.BooleanField(default=True)
    #: Die Felder der Einsendung als `{Feldname: Wert}` - zum Nachsehen, ohne Datei-Links.
    fields = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ("-created_at",)

    def save(self, *args, **kwargs):
        # Ohne Unternehmen das des Formulars, sonst das der Organisation.
        if self.company_id is None:
            if self.form_id is not None:
                self.company_id = self.form.company_id
            elif self.organization_id is not None:
                from modules.crm.public import organization_company

                self.company_id = organization_company(self.organization_id)
        return super().save(*args, **kwargs)
