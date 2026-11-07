"""
Demo-Daten des CRM (Core 1.3.7, `register_demo_data`) - nur auf einer Demo-Instanz.

Dreissig erfundene Organisationen in verschiedenen Status (neun Kunden), verteilt auf die
Unternehmen der Demo, je ein bis drei Kontakte mit Ansprechpartner, eine Chronik ueber die letzten
90 Tage (Anrufe, Mails, Notizen, Statuswechsel) und dieselben Schritte im Ereignisspeicher, damit
der Vertriebstrichter im KPI etwas zeigt.

Alles erfunden: E-Mails enden auf `example.org`, Telefonnummern stammen aus den
Bereichen, die die Bundesnetzagentur fuer Film und Fernsehen freihaelt (030 23125 …, 040 66969 …,
069 90009 …, 0221 4710 …, 089 99998 …). Fester Zufall (`context.random("crm")`): zweimal angelegt,
derselbe Bestand.

Die ersten drei Organisationen tragen die Namen aus `crm_demo` - die Befehle des Kunden-Portals
(`kundenportal_demo`) finden so ihre Organisation (Clara Weiß, `clara.weiss@example.org`).
"""

from __future__ import annotations

import re
from datetime import timedelta

from core.backend.database.actor import acting_as
from core.backend.i18n import tr_later
from core.backend.platform import event_log

from .models import Activity, Contact, Organization
from .signals import importing

#: (Ort, PLZ, Vorwahl, Anfang der Rufnummer) - Rufnummern fuer Film und Fernsehen.
CITIES = {
    "Berlin": ("10115", "30", "23125"),
    "Hamburg": ("20095", "40", "66969"),
    "Frankfurt am Main": ("60311", "69", "90009"),
    "Köln": ("50667", "221", "4710"),
    "München": ("80331", "89", "99998"),
}
CITIES_BY_AREA = {area: prefix for _, area, prefix in CITIES.values()}

#: Name, Art, Branche, Ort, Strasse, Status, Unternehmen (0 = das erste, 1 = das zweite).
ORGANIZATIONS = [
    ("Bäckerei Sonnenschein GmbH", "Firma", "Lebensmittel", "Berlin", "Hauptstraße 12", "kunde", 0),
    ("Sportverein Grün-Weiß e.V.", "Verein", "Sport", "Köln", "Am Sportplatz 3", "closing_call", 0),
    ("Müller & Söhne Elektro", "Firma", "Handwerk", "München", "Industrieweg 7", "kunde", 1),
    ("Kanzlei Berger & Partner", "Firma", "Recht", "Hamburg", "Jungfernstieg 21", "kunde", 1),
    ("Zahnarztpraxis Dr. Lindner", "Praxis", "Gesundheit", "Frankfurt am Main", "Zeil 88", "quali_call", 0),
    ("Autohaus Kessler GmbH", "Firma", "Automobil", "Köln", "Aachener Straße 140", "mehrwert_call", 0),
    ("Hotel Am Stadtpark", "Firma", "Gastgewerbe", "Hamburg", "Parkallee 5", "kunde", 1),
    ("Steuerbüro Hoffmann", "Firma", "Finanzen", "Berlin", "Kantstraße 44", "lead", 0),
    ("Gärtnerei Blumenwiese", "Firma", "Gartenbau", "München", "Feldweg 2", "lead", 0),
    ("Physiotherapie Bewegt", "Praxis", "Gesundheit", "Frankfurt am Main", "Berger Straße 210", "kunde", 0),
    ("Schreinerei Holzwerk Nord", "Firma", "Handwerk", "Hamburg", "Am Hafen 17", "quali_call_followup", 1),
    ("Architekturbüro Weitblick", "Firma", "Architektur", "Berlin", "Torstraße 101", "closing_call_followup", 0),
    ("Café Milchschaum", "Firma", "Gastgewerbe", "Köln", "Ehrenstraße 9", "unqualifiziert", 0),
    ("Fahrschule Grünes Licht", "Firma", "Bildung", "München", "Leopoldstraße 55", "kunde", 0),
    ("Immobilien Sander KG", "Firma", "Immobilien", "Frankfurt am Main", "Mainzer Landstraße 31", "gekuendigt", 1),
    ("Tierarztpraxis Pfotenglück", "Praxis", "Gesundheit", "Berlin", "Schönhauser Allee 77", "kunde", 0),
    ("Druckerei Farbenfroh GmbH", "Firma", "Druck", "Köln", "Venloer Straße 300", "mehrwert_call", 0),
    ("Musikschule Taktvoll e.V.", "Verein", "Bildung", "Hamburg", "Grindelallee 60", "lead", 1),
    ("Malerbetrieb Pinselstrich", "Firma", "Handwerk", "München", "Rosenheimer Straße 123", "quali_call", 0),
    ("Optik Klarblick", "Firma", "Einzelhandel", "Frankfurt am Main", "Leipziger Straße 14", "kunde", 0),
    ("Logistik Schnell & Sicher GmbH", "Firma", "Logistik", "Hamburg", "Billstraße 80", "closing_call", 1),
    ("Weingut Sonnenhang", "Firma", "Lebensmittel", "Frankfurt am Main", "Weinbergstraße 4", "lead", 0),
    ("Friseursalon Schnittpunkt", "Firma", "Dienstleistung", "Berlin", "Bergmannstraße 19", "unqualifiziert", 0),
    ("IT-Service Byteweise", "Firma", "IT & Software", "Köln", "Hohenzollernring 48", "partner", 1),
    ("Pflegedienst Herzenswärme", "Firma", "Gesundheit", "München", "Sendlinger Straße 66", "kunde", 0),
    ("Buchhandlung Seitenwind", "Firma", "Einzelhandel", "Hamburg", "Osterstraße 33", "quali_call", 0),
    ("Elektro Funke GmbH", "Firma", "Handwerk", "Berlin", "Frankfurter Allee 150", "gekuendigt", 1),
    ("Fitnessstudio Kraftwerk", "Firma", "Sport", "Frankfurt am Main", "Hanauer Landstraße 190",
     "quali_call_followup", 0),
    ("Reisebüro Fernweh", "Firma", "Tourismus", "Köln", "Schildergasse 70", "lead", 0),
    ("Webagentur Pixelgold", "Firma", "IT & Software", "München", "Lindwurmstraße 90", "partner", 1),
]

#: Die Ansprechpartnerin der Bäckerei - das Kunden-Portal (`kundenportal_demo`) sucht sie.
FIXED_CONTACTS = {0: ("Clara", "Weiß", "Geschäftsführerin", "clara.weiss@example.org")}

FIRST_NAMES = ["Anna", "Jonas", "Lea", "Felix", "Marie", "Paul", "Sophie", "Lukas", "Emma", "Ben", "Hannah", "Elias",
               "Mia", "Noah", "Lina", "Finn", "Clara", "Tom", "Ida", "Jan", "Nora", "David", "Greta", "Moritz"]
LAST_NAMES = ["Schneider", "Fischer", "Weber", "Wagner", "Becker", "Schulz", "Hoffmann", "Koch", "Richter", "Klein",
              "Wolf", "Neumann", "Schwarz", "Zimmermann", "Braun", "Krüger", "Hartmann", "Lange", "Werner", "Krause"]
ROLES = ["Geschäftsführung", "Inhaber", "Büroleitung", "Einkauf", "Buchhaltung", "IT-Verantwortlich", "Vorstand",
         "Praxismanagement", "Marketing"]

#: Der Weg durch die Pipeline bis zu einem Status - die Schritte der Chronik und des Trichters.
PIPELINE = ["lead", "quali_call", "quali_call_followup", "mehrwert_call", "mehrwert_call_followup",
            "closing_call", "closing_call_followup", "kunde"]
SHORTCUTS = {
    "unqualifiziert": ["lead", "quali_call", "unqualifiziert"],
    "gekuendigt": ["lead", "quali_call", "mehrwert_call", "closing_call", "kunde", "gekuendigt"],
    "partner": ["lead", "partner"],
    "kunde": ["lead", "quali_call", "mehrwert_call", "closing_call", "kunde"],
}

CALL_NOTES = ["Bedarf besprochen, Angebot gewünscht.", "Nicht erreicht, Rückruf vereinbart.",
              "Interesse an Wartungsvertrag.", "Termin für Vor-Ort-Besuch abgestimmt.",
              "Fragen zur Laufzeit geklärt.", "Entscheidung fällt nach der Gesellschafterversammlung."]
MAIL_SUBJECTS = ["Angebot verschickt", "Unterlagen nachgereicht", "Terminbestätigung", "Rückfrage zur Rechnung",
                 "Zusammenfassung des Gesprächs"]
NOTES = ["Bevorzugt Anrufe vormittags.", "Entscheidet zusammen mit dem Steuerberater.",
         "Hat bisher eine Lösung vom Mitbewerber.", "Empfehlung von einem bestehenden Kunden."]

UMLAUTS = str.maketrans({"ä": "ae", "ö": "oe", "ü": "ue", "ß": "ss", "Ä": "Ae", "Ö": "Oe", "Ü": "Ue"})


def slug(text: str) -> str:
    plain = text.translate(UMLAUTS).lower()
    for ending in (" gmbh", " e.v.", " kg"):
        plain = plain.replace(ending, "")
    return re.sub(r"[^a-z0-9]+", "-", plain).strip("-")


def steps_to(status: str) -> list[str]:
    if status in SHORTCUTS:
        return SHORTCUTS[status]
    return PIPELINE[: PIPELINE.index(status) + 1]


def create(context) -> dict:
    from .webhook_events import organization_data

    rng = context.random("crm")
    now = context.now
    users = [context.admin, context.team]
    companies = context.companies
    created = []
    with importing():
        for index, (name, kind, industry, city, street, status, company_index) in enumerate(ORGANIZATIONS):
            company = companies[company_index] if company_index < len(companies) else companies[0]
            owner = users[index % 2]
            postal_code, area, prefix = CITIES[city]
            number = f"{prefix}{100 + index * 7:03d}"
            steps = steps_to(status)
            age = rng.randint(55, 90) if "kunde" in steps else rng.randint(4, 60)
            born = now - timedelta(days=age, hours=rng.randint(0, 8))
            with acting_as(owner):
                org = Organization.objects.create(
                    user=owner, company=company, name=name, kind=kind, industry=industry, street=street,
                    postal_code=postal_code, city=city, country="Deutschland",
                    website=f"https://{slug(name)}.example.org", email=f"info@{slug(name)}.example.org",
                    phone_area=area, phone_number=number, status=status, source=rng.choice(
                        ["Empfehlung", "Webseite", "Messe", "Kaltakquise", "Kampagne"]),
                    assigned_to=owner,
                )
                contacts = _contacts(rng, org, owner, index, area, number)
                # Ohne `save`: der Ansprechpartner ist keine Aenderung fuer die Chronik.
                Organization.objects.filter(pk=org.pk).update(
                    contact=contacts[0], last_contacted_at=now - timedelta(days=rng.randint(0, min(age, 20))))
                org.refresh_from_db()
                _history(rng, org, contacts, owner, steps, born, now)
            Organization.objects.filter(pk=org.pk).update(created_at=born)
            Contact.objects.filter(organization=org).update(created_at=born)
            data = organization_data(org)
            event_log.record("crm.organization.created", source="crm", subject_type="crm.organization",
                             subject_id=str(org.pk), actor=owner, properties={**data, "status": "lead"}, at=born)
            for position, (before, after) in enumerate(zip(steps, steps[1:]), start=1):
                at = born + (now - born) * position / len(steps)
                event_log.record("crm.organization.status_changed", source="crm", subject_type="crm.organization",
                                 subject_id=str(org.pk), actor=owner, at=at,
                                 properties={**data, "status": after, "status_from": before, "status_to": after})
            created.append({"id": str(org.pk), "name": org.name, "status": status, "company_id": str(company.pk),
                            "contact_ids": [str(c.pk) for c in contacts], "city": city})
    _followups(rng, created, users, now)
    customers = sum(1 for o in created if o["status"] == "kunde")
    result = {"summary": tr_later("{count} Organisationen, davon {customers} Kunden", count=len(created), customers=customers),
              "organizations": created}
    if getattr(context, "scale", 1) > 1:
        result["bulk"] = bulk(context, BULK_PER_SCALE * context.scale)
        result["summary"] = tr_later("{count} Organisationen, davon {customers} Kunden",
                                     count=len(created) + len(result["bulk"]), customers=customers)
    return result


#: Je Faktor (`DemoContext.scale`, Core 1.3.8) so viele Organisationen mehr - `--scale 1000` gibt 50 000,
#: dazu je eine ein Kontakt und vier Eintraege der Chronik (200 000).
BULK_PER_SCALE = 50
BATCH = 2000


def bulk(context, count: int) -> list[dict]:
    """
    Masse fuer den Leistungstest - mit `bulk_create`, ohne Signale, Chronik-Logik und Ereignisspeicher.
    Namen wiederholen sich (Ort und Branche), damit die Dubletten etwas zu tun haben. Gibt
    `[{id, company_id, status}]` zurueck - fuer Tickets und Projekte.
    """
    from django.db.models import Max

    from . import keys
    from .models import Contact

    rng = context.random("crm.bulk")
    now = context.now
    users = [context.admin, context.team]
    companies = context.companies
    statuses = [s for s, _ in Organization.STATUSES if s not in ("doppelt", "defekt")]
    start = (Organization.objects.aggregate(m=Max("number"))["m"] or 0) + 1
    cities = list(CITIES.items())
    out = []
    for offset in range(0, count, BATCH):
        orgs = []
        for index in range(offset, min(count, offset + BATCH)):
            number = start + index
            city, (postal_code, area, prefix) = cities[index % len(cities)]
            name = f"{rng.choice(LAST_NAMES)} {rng.choice(['Bau', 'Technik', 'Service', 'Handel', 'Praxis', 'Logistik'])} {index // 7}"
            org = Organization(
                user=users[index % 2], company=companies[index % len(companies)], name=name, kind="Firma",
                industry=rng.choice(["Handwerk", "Gesundheit", "Handel", "IT & Software", "Gastgewerbe"]),
                street=f"Musterstraße {index % 200 + 1}", postal_code=postal_code, city=city, country="Deutschland",
                website=f"https://{slug(name)}.example.org", email=f"info@{slug(name)}.example.org",
                phone_area=area, phone_number=f"{prefix}{index % 1000:03d}", status=rng.choice(statuses),
                source="Import", assigned_to=users[index % 2], number=number, display_id=f"O{number}",
                next_contact_no=2, next_history_no=5,
                last_contacted_at=now - timedelta(days=rng.randint(0, 300)))
            keys.fill(org, keys.organization_keys(org), keys.ORGANIZATION_SOURCES, {})
            orgs.append(org)
        Organization.objects.bulk_create(orgs)
        contacts = []
        for org in orgs:
            first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
            contact = Contact(user=org.user, organization=org, company_id=org.company_id, first_name=first,
                              last_name=last, role=rng.choice(ROLES), email=f"{slug(first)}.{slug(last)}@{slug(org.name)}.example.org",
                              phone_area=org.phone_area, phone_number=org.phone_number, display_id=f"{org.display_id}M1")
            keys.fill(contact, keys.contact_keys(contact), keys.CONTACT_SOURCES, {})
            contacts.append(contact)
        Contact.objects.bulk_create(contacts)
        for org, contact in zip(orgs, contacts):
            org.contact = contact
        Organization.objects.bulk_update(orgs, ["contact"], batch_size=500)
        activities = []
        for org, contact in zip(orgs, contacts):
            for n in range(1, 5):
                kind = (Activity.CREATED, Activity.CALL, Activity.EMAIL, Activity.NOTE)[n - 1]
                activities.append(Activity(user=org.user, organization=org, company_id=org.company_id, kind=kind,
                                           contact=contact if kind != Activity.CREATED else None,
                                           summary=rng.choice(MAIL_SUBJECTS), notes=rng.choice(NOTES),
                                           occurred_at=now - timedelta(days=rng.randint(0, 365)),
                                           display_id=f"{org.display_id}KH{n}"))
        Activity.objects.bulk_create(activities)
        out += [{"id": str(o.pk), "company_id": str(o.company_id), "status": o.status} for o in orgs]
    return out


#: Wiedervorlagen der Demo (CRM 0.8): Tage ab heute, Titel, Art - an offenen Organisationen.
FOLLOWUPS = [(-2, "Angebot nachfassen", "call"), (0, "Rückruf Geschäftsführung", "call"),
             (0, "Unterlagen schicken", "email"), (1, "Termin bestätigen", "email"),
             (3, "Nach Entscheidung fragen", "call"), (7, "Vertrag vorbereiten", "task")]


def _followups(rng, created, users, now) -> None:
    """Ein paar Wiedervorlagen - überfällig, heute, später - für beide Konten."""
    from .models import FollowUp

    open_orgs = [o for o in created if o["status"] not in ("kunde", "unqualifiziert", "gekuendigt")]
    for index, ((days, title, kind), org) in enumerate(zip(FOLLOWUPS, open_orgs)):
        owner = users[index % 2]
        due = (now + timedelta(days=days)).replace(hour=9 + 2 * (index % 4), minute=0, second=0, microsecond=0)
        with acting_as(owner):
            FollowUp.objects.create(user=owner, organization_id=org["id"], company_id=org["company_id"], kind=kind,
                                    title=title, due_at=due, assigned_to=owner)


def _contacts(rng, org, owner, index, area, number) -> list:
    people = []
    if index in FIXED_CONTACTS:
        first, last, role, email = FIXED_CONTACTS[index]
        people.append((first, last, role, email))
    for _ in range(rng.randint(1, 3) - len(people)):
        first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
        people.append((first, last, rng.choice(ROLES), f"{slug(first)}.{slug(last)}@{slug(org.name)}.example.org"))
    # Ticket 0.7: jede fuenfte Organisation schreibt Englisch - Textbausteine und Mails gehen dann englisch.
    language = "en" if index % 5 == 3 else ""
    return [Contact.objects.create(user=owner, organization=org, first_name=first, last_name=last, role=role,
                                   email=email, phone_area=area, phone_number=number, phone_extension=str(10 + n),
                                   language=language)
            for n, (first, last, role, email) in enumerate(people)]


def _history(rng, org, contacts, owner, steps, born, now) -> None:
    """Die Chronik: angelegt, Statuswechsel entlang `steps`, dazwischen Anrufe, Mails, Notizen."""
    labels = dict(Organization.STATUSES)
    Activity.objects.create(user=owner, organization=org, company_id=org.company_id, kind=Activity.CREATED, summary="Organisation angelegt",
                            occurred_at=born)
    for position, (before, after) in enumerate(zip(steps, steps[1:]), start=1):
        at = born + (now - born) * position / len(steps)
        Activity.objects.create(user=owner, organization=org, company_id=org.company_id, kind=Activity.CALL, contact=contacts[0], reached=True,
                                duration_seconds=rng.randint(120, 900), summary="Anruf",
                                notes=rng.choice(CALL_NOTES), occurred_at=at - timedelta(minutes=5))
        Activity.objects.create(user=owner, organization=org, company_id=org.company_id, kind=Activity.STATUS_CHANGE, status_from=before,
                                status_to=after, summary=f"Status: {labels[before]} → {labels[after]}", occurred_at=at)
    for _ in range(rng.randint(1, 3)):
        at = born + (now - born) * rng.random()
        if rng.random() < 0.5:
            Activity.objects.create(user=owner, organization=org, company_id=org.company_id, kind=Activity.EMAIL, contact=rng.choice(contacts),
                                    summary=rng.choice(MAIL_SUBJECTS), occurred_at=at)
        else:
            Activity.objects.create(user=owner, organization=org, company_id=org.company_id, kind=Activity.NOTE, summary="Notiz",
                                    notes=rng.choice(NOTES), occurred_at=at)


def clear(context) -> None:
    """Die Organisationen mit allem, was an ihnen haengt - Anruftypen und Einstellungen bleiben."""
    from core.backend.database.trash import deleting_for_real

    from .models import CrmSettings, LeadAlias, OrganizationState
    from . import states

    # Endgueltig, auch wenn jemand `clear` ohne den Core aufruft - nichts davon gehoert in den Papierkorb
    # (Core 1.3.8); `all_objects` nimmt mit, was schon darin liegt.
    with deleting_for_real():
        Activity.objects.all().delete()
        LeadAlias.objects.all().delete()
        OrganizationState.objects.all().delete()
        Organization.all_objects.update(contact=None)
        Contact.all_objects.all().delete()
        Organization.all_objects.all().delete()
        CrmSettings.objects.all().delete()
    states.forget()
