"""Ein Gedanke fuer den Tag - derselbe fuer alle, bis Mitternacht."""

from datetime import date

from ninja import Router
from ninja.security import django_auth

router = Router(auth=django_auth)

ZITATE = [
    ("Einfachheit ist die höchste Stufe der Vollendung.", "Leonardo da Vinci"),
    ("Wer aufhört, besser zu werden, hat aufgehört, gut zu sein.", "Philip Rosenthal"),
    ("Das Geheimnis des Vorankommens ist der Anfang.", "Mark Twain"),
    ("Qualität ist kein Zufall; sie ist immer das Ergebnis angestrengten Denkens.", "John Ruskin"),
    ("Man muss das Unmögliche versuchen, um das Mögliche zu erreichen.", "Hermann Hesse"),
    ("Kleine Schritte sind besser als keine Schritte.", "Willy Brandt"),
    ("Nichts ist so beständig wie der Wandel.", "Heraklit"),
]


def fuer(tag: date) -> dict:
    text, wer = ZITATE[tag.toordinal() % len(ZITATE)]
    return {"text": text, "author": wer, "date": tag.isoformat()}


@router.get("/heute")
def heute(request):
    return fuer(date.today())
