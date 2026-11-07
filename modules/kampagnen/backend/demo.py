"""
Demo-Daten der Kampagnen (Core 1.3.7) - Formulare je Unternehmen und Einsendungen mit Herkunft
(UTM, Formular) an den Organisationen aus dem CRM, ueber die letzten 90 Tage; der erste Kontakt
steht wie beim echten Webhook als Merkmal an der Organisation (`kampagnen.utm_*`). Die Schluessel
der Formulare sind zufaellig wie sonst auch - sie sind Geheimnisse. Geloescht wird mit der Vorgabe.

Im Leistungstest (Faktor ueber 1, `npm run leistung`) kommen je Faktor 50 Einsendungen an den Organisationen
der Masse des CRM dazu (`--scale 1000`: 50 000), verteilt auf 200 Kampagnen und das letzte Jahr.
"""

from __future__ import annotations

from datetime import timedelta

from core.backend.database.actor import acting_as
from core.backend.i18n import tr_later
from modules.crm.public import set_organization_attributes

from .models import Attribution, FormHook

#: Name, Quelle am Lead, Unternehmen (0 oder 1).
FORMS = [("Kontaktformular Webseite", "Webseite", 0), ("Landingpage Herbstaktion", "Kampagne", 0),
         ("Rückrufwunsch", "Webseite", 1)]

#: (utm_source, utm_medium, utm_campaign)
CAMPAIGNS = [("google", "cpc", "herbstaktion-2026"), ("facebook", "paid-social", "herbstaktion-2026"),
             ("newsletter", "email", "newsletter-oktober"), ("google", "cpc", "wartungsvertrag"),
             ("linkedin", "paid-social", "it-check"), ("", "", "")]

PAGES = ["/", "/herbstaktion", "/leistungen/wartung", "/kontakt", "/it-check"]


def create(context) -> dict:
    rng = context.random("kampagnen")
    now = context.now
    companies = context.companies
    with acting_as(context.admin):
        forms = [FormHook.objects.create(user=context.admin, name=name, lead_source=source,
                                         company=companies[index] if index < len(companies) else companies[0])
                 for name, source, index in FORMS]
    organizations = context.results.get("crm", {}).get("organizations", [])
    count = 0
    for org in organizations:
        if org["status"] in ("partner",) or rng.random() < 0.25:
            continue
        own = [f for f in forms if str(f.company_id) == org["company_id"]] or forms
        first = None
        for n in range(rng.randint(1, 2)):
            form = rng.choice(own)
            source, medium, campaign = rng.choice(CAMPAIGNS)
            at = now - timedelta(days=rng.randint(1, 89), hours=rng.randint(0, 12))
            row = Attribution.objects.create(
                organization_id=org["id"], form=form, form_name=form.name, utm_source=source, utm_medium=medium,
                utm_campaign=campaign, landing_page=f"https://www.example.org{rng.choice(PAGES)}", new_lead=n == 0,
                fields={"Firma": org["name"], "Nachricht": "Bitte um Rückruf."})
            Attribution.objects.filter(pk=row.pk).update(created_at=at)
            if first is None or at < first[0]:
                first = (at, {"utm_source": source, "utm_medium": medium, "utm_campaign": campaign})
            FormHook.objects.filter(pk=form.pk).update(received_count=form.received_count + 1)
            form.received_count += 1
            if form.last_received_at is None or at > form.last_received_at:
                form.last_received_at = at
                FormHook.objects.filter(pk=form.pk).update(last_received_at=at)
            count += 1
        if first is not None:
            set_organization_attributes(org["id"], "kampagnen", first[1])
    if getattr(context, "scale", 1) > 1:
        count += bulk(context, forms, BULK_PER_SCALE * context.scale)
    return {"summary": tr_later("{forms} Formulare, {count} Einsendungen", forms=len(forms), count=count)}


#: Je Faktor (`DemoContext.scale`, Core 1.3.8) so viele Einsendungen mehr, auf so viele Kampagnen verteilt.
BULK_PER_SCALE = 50
BULK_CAMPAIGNS = 200
BATCH = 2000


def bulk(context, forms, count: int) -> int:
    """
    Masse fuer den Leistungstest - mit `bulk_create`, ohne Merkmale an der Organisation. Je Organisation der
    Masse des CRM eine Einsendung (die erste ist neu), die Zeit gleichmaessig ueber das letzte Jahr.
    """
    rng = context.random("kampagnen.bulk")
    orgs = context.results.get("crm", {}).get("bulk") or []
    if not orgs:
        return 0
    now = context.now
    by_company = {}
    for form in forms:
        by_company.setdefault(str(form.company_id), []).append(form)
    sources = [c for c in CAMPAIGNS if c[0]]
    days: dict[int, list] = {}
    for offset in range(0, count, BATCH):
        rows = []
        for index in range(offset, min(count, offset + BATCH)):
            org = orgs[index % len(orgs)]
            form = rng.choice(by_company.get(org["company_id"]) or forms)
            source, medium, _ = sources[index % len(sources)]
            rows.append(Attribution(
                organization_id=org["id"], company_id=org["company_id"], form=form, form_name=form.name,
                utm_source=source, utm_medium=medium, utm_campaign=f"kampagne-{index % BULK_CAMPAIGNS:03d}",
                landing_page=f"https://www.example.org{rng.choice(PAGES)}", new_lead=index < len(orgs)))
        Attribution.objects.bulk_create(rows)
        for row in rows:
            days.setdefault(rng.randint(0, 364), []).append(row.pk)
    # `auto_now_add` setzt beim Anlegen „jetzt“ - die Zeit danach je Tag in einer Abfrage (je 500 Kennungen).
    for day, ids in days.items():
        for start in range(0, len(ids), 500):
            Attribution.objects.filter(pk__in=ids[start:start + 500]).update(created_at=now - timedelta(days=day, hours=3))
    return count
