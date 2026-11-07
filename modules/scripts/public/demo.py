"""Die Demo-Skripte: ein Telefonskript mit Verzweigung (fuer die Demo-Daten des CRM) und ein
Videoskript fuer eine lokale Werbeanzeige (`manage.py scripts_demo`)."""

from django.db import transaction

from modules.scripts.backend.models import Script, ScriptBranch, ScriptSection

TITLE = "Demo: Erstanruf"

# (Titel, Text, Bedeutung beim Anruf) - die Bedeutung ist ein Schluessel aus
# `frontend/lib/outcomes.ts`; das CRM macht daraus Status und Termin.
PASSAGES = [
    ("Begrüßung", "Guten Tag, hier ist {name} von der Muster GmbH. Spreche ich mit der richtigen Person "
                  "für Ihre Vertriebsprozesse?", ""),
    ("Bedarf", "Wie organisieren Sie heute Ihre Anrufe und Gesprächsnotizen?", ""),
    ("Kein Interesse", "Verstehe. Darf ich Ihnen eine kurze Zusammenfassung per E-Mail schicken?", "not_interested"),
    ("Termin", "Dann schlage ich einen kurzen Termin vor - passt Ihnen Donnerstag um 10 Uhr?", ""),
    ("Abschluss", "Vielen Dank für das Gespräch. Ich melde mich wie besprochen.", ""),
]

# (von, nach, Antwort, Bedeutung beim Anruf) als Indizes in PASSAGES
BRANCHES = [
    (0, 1, "Ja, das bin ich", ""),
    # Was in "Kein Interesse" muendet, bedeutet das schon ueber den Abschnitt.
    (0, 2, "Kein Interesse", ""),
    (1, 3, "Klingt interessant", "interested"),
    (1, 2, "Läuft gut so", ""),
    (2, 4, "Ja, gern", "callback"),
    (3, 4, "Termin passt", "appointment"),
]


@transaction.atomic
def create_demo_phone_script(user) -> Script:
    """Das Demo-Skript fuer `user` - einmal; ein zweiter Aufruf liefert das vorhandene."""
    existing = Script.objects.filter(user=user, title=TITLE).first()
    if existing:
        return existing
    script = Script.objects.create(user=user, title=TITLE, kind=Script.PHONE,
                                   description="Angelegt von den CRM-Demo-Daten.")
    sections = [
        ScriptSection.objects.create(
            user=user, script=script, section_order=i, title=title,
            section_text=text.format(name=user.get_username()), outcome=outcome,
        )
        for i, (title, text, outcome) in enumerate(PASSAGES)
    ]
    for position, (a, b, label, outcome) in enumerate(BRANCHES):
        ScriptBranch.objects.create(
            user=user, script=script, from_section=sections[a], to_section=sections[b],
            label=label, position=position, outcome=outcome,
        )
    script.root_section = sections[0]
    script.save(update_fields=["root_section"])
    return script


VIDEO_TITLE = "Demo: Video für lokale Werbeanzeigen"

#: Ein Videoskript laeuft ohne Verzweigung von oben nach unten - eine Passage je Satzgruppe.
VIDEO_PASSAGES = [
    "Du hast ein Unternehmen hier in der Region? Dann kennst du das sicher: Du machst einen guten "
    "Job, deine Kunden sind zufrieden. Aber neue Kunden kommen fast nur über Empfehlungen.",
    "Und wenn doch mal jemand Neues auf dich stößt, schaut er sich zuerst deine Webseite an. Und die "
    "von zwei, drei anderen aus deiner Branche.",
    "Da entscheidet sich, ob er bei dir anruft oder bei jemand anderem.",
    "Sieht er auf deiner Seite nicht sofort, warum er bei dir richtig ist, ist er weg. Nicht weil du "
    "schlechter bist, sondern weil er nicht sieht, was du kannst.",
    "Dafür gibt es eine einfache Methode in vier Schritten.",
    "Erstens: Was muss ein Kunde auf deiner Seite sehen, damit er sich meldet?",
    "Zweitens: Was bekommt er bei dir, was er woanders nicht bekommt?",
    "Drittens: Die Seite beantwortet die Fragen, die er dir sonst im Erstgespräch stellt.",
    "Viertens: Der Einstieg ist so, dass ein Besucher in den ersten Sekunden denkt: Das ist genau "
    "meine Situation.",
    "Wie das für dich aussehen kann, besprechen wir am besten persönlich.",
    "Klick unten auf den Link und hinterlass deine Telefonnummer für ein kostenloses Erstgespräch. "
    "Viele Grüße, {name}",
]


@transaction.atomic
def create_demo_video_script(user) -> Script:
    """Das Demo-Videoskript fuer `user` - einmal; ein zweiter Aufruf liefert das vorhandene."""
    existing = Script.objects.filter(user=user, title=VIDEO_TITLE).first()
    if existing:
        return existing
    script = Script.objects.create(user=user, title=VIDEO_TITLE, kind=Script.VIDEO,
                                   description="Beispiel: Text für ein kurzes Werbevideo.")
    sections = [
        ScriptSection.objects.create(user=user, script=script, section_order=i,
                                     section_text=text.format(name=user.get_username()))
        for i, text in enumerate(VIDEO_PASSAGES)
    ]
    script.root_section = sections[0]
    script.save(update_fields=["root_section"])
    return script
