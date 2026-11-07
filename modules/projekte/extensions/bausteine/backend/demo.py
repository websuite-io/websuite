"""
Demo-Daten der Bausteine (Core 1.3.7) - nach den Projekten.

Je Unternehmen vier Bausteinarten (Marketing-Thesis in vier Bereichen mit zwölf Fragen, Zielgruppe &
Personas, Logo & CI, Zugänge - ohne Passwörter, die gehören ins Modul Zugänge). Je Kunde ein Teil davon: fertig, Entwurf, eine Thesis
„zu prüfen“. In den Projekten „Neue Webseite“ hat „Konzept“ den Baustein Thesis und „Gestaltung“ den
Baustein Logo & CI; die Vorlage „Neue Webseite“ traegt dasselbe. Geloescht wird mit der Vorgabe (alle Zeilen der App).
"""

from datetime import timedelta

from core.backend.database.actor import acting_as
from core.backend.i18n import tr_later

from .models import Asset, AssetType, MilestoneAsset
from .questions import answers_text

#: Die Marketing-Thesis in Bereichen - so sieht eine grosse Art aus.
THESIS_SECTIONS = [
    {"id": "zielgruppe", "label": "Zielgruppe", "help": "Für wen der Kunde arbeitet - aus Gesprächen, nicht ausgedacht."},
    {"id": "positionierung", "label": "Positionierung", "help": "Was ihn besonders macht und wogegen er antritt."},
    {"id": "botschaften", "label": "Botschaften", "help": "Was überall gleich klingen soll - Webseite, Anzeigen, Profil."},
    {"id": "kanaele", "label": "Kanäle", "help": "Wo die Zielgruppe ihn findet."},
]
THESIS_QUESTIONS = [
    {"id": "zielgruppe", "section": "zielgruppe", "label": "Wer ist die Zielgruppe?", "kind": "long", "required": True,
     "help": "Alter, Lage, Lebenssituation - so genau wie möglich."},
    {"id": "personas", "section": "zielgruppe", "label": "Personas", "kind": "list",
     "help": "Je Eintrag eine Person: Name, Alter, was sie sucht."},
    {"id": "problem", "section": "zielgruppe", "label": "Welches Problem hat sie?", "kind": "long", "required": True},
    {"id": "region", "section": "zielgruppe", "label": "Einzugsgebiet", "kind": "text"},
    {"id": "nutzen", "section": "positionierung", "label": "Nutzenversprechen", "kind": "long", "required": True,
     "help": "Was der Kunde davon hat - in einem Satz."},
    {"id": "wettbewerb", "section": "positionierung", "label": "Wettbewerb", "kind": "list",
     "help": "Je Eintrag ein Mitbewerber und was ihn ausmacht."},
    {"id": "abgrenzung", "section": "positionierung", "label": "Abgrenzung zum Wettbewerb", "kind": "long"},
    {"id": "kern", "section": "botschaften", "label": "Kernbotschaft", "kind": "long", "required": True,
     "help": "Ein Satz, den ein Kunde des Kunden sofort versteht."},
    {"id": "belege", "section": "botschaften", "label": "Belege", "kind": "list", "help": "Zahlen, Auszeichnungen, Stimmen."},
    {"id": "ton", "section": "botschaften", "label": "Tonalität", "kind": "choice", "choices": ["locker", "sachlich", "seriös"]},
    {"id": "kanaele", "section": "kanaele", "label": "Kanäle", "kind": "list", "required": True,
     "help": "Webseite, Google-Profil, Local Ads, Social Media …"},
    {"id": "budget", "section": "kanaele", "label": "Budget im Monat", "kind": "text"},
]

#: (Name, „So erstellst du das“, Fragen, gueltig fuer Monate, Bereiche)
TYPES = [
    ("Marketing-Thesis",
     "## So geht's\n\n1. Interview mit dem Kunden (30 Minuten): Was macht ihn besonders?\n"
     "2. Drei Mitbewerber ansehen - was sagen sie, was nicht?\n3. **Kernbotschaft** in einem Satz, den jeder versteht.\n\n"
     "Die Thesis gilt für Webseite, Local Ads und bezahlte Werbung.",
     THESIS_QUESTIONS, 12, THESIS_SECTIONS),
    ("Zielgruppe & Personas",
     "Zwei bis drei Personas: Alter, Lage, Anlass, was sie sucht. Aus Gesprächen mit dem Kunden, nicht ausgedacht.",
     [{"id": "wer", "label": "Wer kauft?", "kind": "long", "required": True},
      {"id": "region", "label": "Einzugsgebiet", "kind": "text"},
      {"id": "anlass", "label": "Anlass des Kaufs", "kind": "text"}], 24, []),
    ("Logo & CI",
     "Logo als Vektor (PDF) und PNG, Farben als Hex-Werte, Schriften. Fehlt ein Styleguide, mit dem Kunden festlegen.",
     [{"id": "logo", "label": "Logo-Dateien", "kind": "file", "required": True},
      {"id": "farben", "label": "Farben (Hex)", "kind": "text", "required": True},
      {"id": "schrift", "label": "Schriften", "kind": "text"},
      {"id": "styleguide", "label": "Styleguide (Link)", "kind": "link"}], None, []),
    ("Zugänge",
     "Welche Zugänge es gibt und wer sie hat - **keine Passwörter** hier, die gehören ins Modul Zugänge.",
     [{"id": "domain", "label": "Domain und Anbieter", "kind": "text", "required": True},
      {"id": "google", "label": "Google-Unternehmensprofil", "kind": "choice", "choices": ["vorhanden", "fehlt", "unklar"]},
      {"id": "wer", "label": "Wer hat die Zugänge?", "kind": "text"}], None, []),
]

ANSWERS = {
    "Marketing-Thesis": {
        "zielgruppe": "Eigentümer von Einfamilienhäusern, 40-65, im Umkreis von 30 km; planen eine Modernisierung.",
        "personas": ["Petra, 52, will das Bad barrierefrei umbauen", "Jens, 44, saniert das Elternhaus"],
        "problem": "Handwerker sind schwer zu bekommen, Termine platzen, niemand ruft zurück.",
        "nutzen": "Termin in 48 Stunden, fester Ansprechpartner, sauber hinterlassen.",
        "wettbewerb": ["Großbetrieb aus der Kreisstadt - günstig, aber lange Wartezeit"],
        "kern": "Handwerk vom Meister, pünktlich und sauber - aus der Region.",
        "ton": "sachlich",
        "kanaele": ["Webseite", "Google-Unternehmensprofil", "Local Ads"],
    },
    "Zielgruppe & Personas": {"wer": "Eigentümer von Einfamilienhäusern, 40-65, planen eine Modernisierung.",
                              "region": "30 km um den Firmensitz"},
    "Zugänge": {"domain": "IONOS, Vertrag läuft über den Kunden", "google": "vorhanden"},
}


def create(context) -> dict:
    from modules.projekte.public import Milestone, Project, ProjectTemplate

    rng = context.random("projekte.bausteine")
    customers = [o for o in context.results.get("crm", {}).get("organizations", []) if o["status"] == "kunde"]
    kinds_of: dict = {}
    assets = 0
    with acting_as(context.admin):
        for company_id in sorted({str(o["company_id"]) for o in customers} or {str(context.company.pk)}):
            kinds_of[company_id] = {
                name: AssetType.objects.create(user=context.admin, company_id=company_id, name=name, description=text,
                                               questions=questions, sections=sections, valid_months=months, position=n)
                for n, (name, text, questions, months, sections) in enumerate(TYPES)}
            for template in ProjectTemplate.objects.filter(company_id=company_id, name="Neue Webseite"):
                kinds = kinds_of[company_id]
                parts = {"Konzept": {"type": str(kinds["Marketing-Thesis"].pk)},
                         "Gestaltung": {"type": str(kinds["Logo & CI"].pk)}}
                template.items = [{**item, "ext": {"projekte.bausteine": parts[item["title"]]}} if item["title"] in parts
                                  else item for item in template.items]
                template.save()
    with acting_as(context.team):
        for index, org in enumerate(customers):
            kinds = kinds_of[str(org["company_id"])]
            projects = list(Project.objects.filter(organization_id=org["id"], company_id=org["company_id"],
                                                   name="Neue Webseite"))
            for name, answers in ANSWERS.items():
                if rng.random() < 0.3:
                    continue
                done = rng.random() < 0.6
                asset = Asset.objects.create(user=context.team, asset_type=kinds[name], organization_id=org["id"],
                                             answers=answers, status="done" if done else "draft",
                                             source_project=projects[0] if projects and name == "Marketing-Thesis" else None)
                assets += 1
                if done and name == "Marketing-Thesis" and index % 3 == 2:
                    # Eine abgelaufene Thesis - „zu prüfen“.
                    Asset.objects.filter(pk=asset.pk).update(valid_until=context.now.date() - timedelta(days=10))
            for project in projects:
                for milestone in Milestone.objects.filter(project=project):
                    if milestone.title == "Konzept":
                        MilestoneAsset.objects.create(user=context.team, milestone=milestone,
                                                      asset_type=kinds["Marketing-Thesis"])
                    elif milestone.title == "Gestaltung":
                        MilestoneAsset.objects.create(user=context.team, milestone=milestone,
                                                      asset_type=kinds["Logo & CI"])
    if getattr(context, "scale", 1) > 1:
        assets += bulk(context, kinds_of, BULK_PER_SCALE * context.scale)
    return {"summary": tr_later("{types} Bausteinarten, {assets} Bausteine",
                                types=sum(len(k) for k in kinds_of.values()), assets=assets)}


#: Je Faktor (`DemoContext.scale`, Core 1.3.8) so viele Bausteine mehr - `--scale 1000` gibt 40 000.
BULK_PER_SCALE = 40


def bulk(context, kinds_of: dict, count: int) -> int:
    """Masse fuer den Leistungstest - je Organisation der Masse des CRM bis zu vier Bausteine, mit `bulk_create`."""
    orgs = context.results.get("crm", {}).get("bulk") or []
    if not orgs:
        return 0
    rows, today = [], context.now.date()
    for index in range(count):
        org = orgs[(index // 4) % len(orgs)]
        kinds = kinds_of.get(str(org["company_id"]))
        if not kinds:
            continue
        name = list(kinds)[index % 4]
        if (index // 4) >= len(orgs):
            break
        answers = ANSWERS.get(name, {})
        rows.append(Asset(user=context.team, asset_type=kinds[name], organization_id=org["id"], company_id=org["company_id"],
                          answers=answers, answers_text=answers_text(answers),
                          status="done" if index % 3 else "draft", version=1 if index % 3 else 0,
                          valid_until=today + timedelta(days=365) if index % 3 else None))
    Asset.objects.bulk_create(rows, batch_size=2000)
    return len(rows)
