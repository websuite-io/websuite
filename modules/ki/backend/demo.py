"""
Demo-Daten der KI (KI 1.0, Core 1.3.7) - einige Unterhaltungen der Demo-Konten, damit man beim ersten
Öffnen des Chats sieht, wofür er da ist. Ohne Verbindung zu einem Dienst: auf einer Demo geht nichts
nach außen, Antworten gibt es erst, wenn ein Administrator eine Verbindung wählt.

Im Leistungstest (Faktor über 1, `npm run leistung`) bekommt der Administrator dazu 1 000 Unterhaltungen
mit je 20 Nachrichten und eine lange mit 400 - so viel, wie ein Vielnutzer in einem Jahr ansammelt.

Die Zeiten liegen in der Vergangenheit: die Bremse zählt Fragen der letzten Stunde (`api._asked`), und
eine frisch angelegte Demo soll niemanden bremsen.
"""

from __future__ import annotations

from datetime import timedelta

from core.backend.i18n import tr_later

from .models import Conversation, Message

#: Titel, dann Paare (Frage, Antwort) - so, wie ein Team die KI im Alltag fragt.
DEMO = {
    "admin": [
        ("Antwort an einen Kunden kürzen", [
            ("Kannst du diese Antwort freundlicher und kürzer machen? „Ihr Drucker ist nicht von uns, bitte wenden "
             "Sie sich an den Hersteller.“",
             "Gern - ein Vorschlag:\n\n> Danke für Ihre Nachricht! Der Drucker stammt nicht aus unserem Angebot. "
             "Am schnellsten hilft Ihnen der Hersteller weiter - die Nummer steht auf dem Typenschild."),
        ]),
        ("Ideen für den Newsletter im Mai", [
            ("Drei Themen für unseren Kunden-Newsletter im Mai, wir sind ein IT-Dienstleister.",
             "1. **Passwort-Manager im Team** - warum und wie einführen\n2. **Backup-Check vor dem Urlaub**\n"
             "3. **Neue Funktionen im Kunden-Portal** - Anliegen suchen, Dokumente laden"),
            ("Mach aus Punkt 2 eine Betreffzeile.", "„Urlaub ja - Datenverlust nein: Ihr Backup-Check in 5 Minuten“"),
        ]),
    ],
    "team": [
        ("Excel-Formel für Fälligkeiten", [
            ("Wie rechne ich in Excel ein Datum plus 14 Tage, aber nur Werktage?",
             "Mit `ARBEITSTAG`:\n\n```\n=ARBEITSTAG(A2; 14)\n```\n\nFeiertage als dritten Bereich angeben, etwa "
             "`=ARBEITSTAG(A2; 14; Feiertage!A:A)`."),
        ]),
    ],
}

#: Leistungstest: so viele Unterhaltungen mit so vielen Nachrichten bekommt der Administrator.
BULK_CONVERSATIONS = 1000
BULK_MESSAGES = 20
LONG_MESSAGES = 400
LONG_TITLE = "Lange Unterhaltung (Leistungstest)"
BATCH = 500


def _add(user, title: str, pairs, *, start) -> Conversation:
    conversation = Conversation.objects.create(user=user, title=title)
    moment = start
    for question, answer in pairs:
        for role, text in ((Message.USER, question), (Message.ASSISTANT, answer)):
            message = Message.objects.create(conversation=conversation, user=user, role=role, content=text)
            # `auto_now_add` setzt beim Anlegen „jetzt“ - die Zeit danach eigens.
            Message.objects.filter(pk=message.pk).update(created_at=moment)
            moment += timedelta(seconds=40)
    Conversation.objects.filter(pk=conversation.pk).update(created_at=start, updated_at=moment)
    return conversation


def create(context) -> dict:
    users = {"admin": context.admin, "team": context.team}
    count = 0
    for role, entries in DEMO.items():
        for days, (title, pairs) in enumerate(entries, start=1):
            _add(users[role], title, pairs, start=context.now - timedelta(days=days, hours=2))
            count += 1
    if getattr(context, "scale", 1) > 1:
        count += bulk(context)
    return {"summary": tr_later("{count} Unterhaltungen mit der KI", count=count)}


def _bulk_messages(conversations, per, user, base, rng) -> None:
    """`per` Nachrichten je Unterhaltung im Wechsel Frage/Antwort - Zeiten über `update`, je Stelle eine Abfrage."""
    questions = ("Fasse das Ticket kurz zusammen.", "Schreib eine freundliche Antwort.", "Was bedeutet SLA?",
                 "Formuliere eine Erinnerung an die offene Rechnung.", "Übersetze das ins Englische.")
    answer = "Hier ein Vorschlag. " * 20
    by_position: dict[int, list] = {}
    rows = []
    for conversation in conversations:
        for position in range(per):
            role = Message.USER if position % 2 == 0 else Message.ASSISTANT
            message = Message(conversation=conversation, user=user, role=role,
                              content=rng.choice(questions) if role == Message.USER else answer)
            rows.append(message)
            by_position.setdefault(position, []).append(message.pk)
    Message.objects.bulk_create(rows, batch_size=BATCH)
    for position, ids in by_position.items():
        for offset in range(0, len(ids), BATCH):
            Message.objects.filter(pk__in=ids[offset:offset + BATCH]).update(
                created_at=base + timedelta(seconds=30 * position))


def bulk(context) -> int:
    user = context.admin
    rng = context.random("ki.bulk")
    base = context.now - timedelta(days=400)
    titles = ("Antwort an Kunden", "Zusammenfassung", "Idee für Angebot", "Übersetzung", "Formel", "Mail an Lieferant")
    conversations = [Conversation(user=user, title=f"{titles[i % len(titles)]} {i + 1}") for i in range(BULK_CONVERSATIONS)]
    Conversation.objects.bulk_create(conversations, batch_size=BATCH)
    _bulk_messages(conversations, BULK_MESSAGES, user, base, rng)
    long = Conversation.objects.create(user=user, title=LONG_TITLE)
    _bulk_messages([long], LONG_MESSAGES, user, base, rng)
    # Die Liste sortiert nach `updated_at` - gestreut über ein Jahr, die lange zuletzt.
    for index, conversation in enumerate(conversations):
        if index % 50 == 0:
            ids = [c.pk for c in conversations[index:index + 50]]
            Conversation.objects.filter(pk__in=ids).update(created_at=base, updated_at=base + timedelta(days=index // 50 * 18))
    Conversation.objects.filter(pk=long.pk).update(created_at=base, updated_at=context.now - timedelta(days=1))
    return BULK_CONVERSATIONS + 1
