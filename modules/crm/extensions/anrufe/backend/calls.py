"""
Anrufe: Typen, Ergebnisse, was daraus fuer die Organisation folgt.

Die Ergebnis-Schluessel kommen aus dem Skript-Modul (`modules/scripts/public`,
`OUTCOMES`): eine Antwort im Skript traegt eine Bedeutung, das CRM macht daraus
den Status - je Anruftyp (`CallType.outcome_status`).
"""

from modules.crm.public import ORGANIZATION_STATUSES, CallType

#: Warum niemand dran war - die Knoepfe in der Anrufansicht.
NOT_REACHED = ("voicemail", "busy", "wrong_number", "call_later")

#: Die Typen, die es von Anfang an gibt, mit ihrer Vorgabe fuer die Ergebnisse.
DEFAULT_TYPES = (
    ("Kaltakquise", {
        "appointment": "quali_call", "interested": "quali_call", "callback": "lead",
        "not_interested": "unqualifiziert", "wrong_contact": "defekt", "won": "kunde",
    }),
    ("Setter Call", {
        "appointment": "closing_call", "interested": "mehrwert_call", "callback": "quali_call_followup",
        "not_interested": "unqualifiziert", "wrong_contact": "defekt", "won": "kunde",
    }),
    ("Closing Call", {
        "won": "kunde", "appointment": "closing_call_followup", "callback": "closing_call_followup",
        "interested": "closing_call_followup", "not_interested": "unqualifiziert", "wrong_contact": "defekt",
    }),
)


def status_for(call_type: CallType | None, outcomes: list[str]) -> str | None:
    """
    Der neue Status nach einem Gespraech - aus dem **letzten** Ergebnis, das der Typ
    zuordnet. Ohne Zuordnung: keiner (der Status bleibt).
    """
    if call_type is None:
        return None
    statuses = dict(ORGANIZATION_STATUSES)
    for outcome in reversed(outcomes):
        status = (call_type.outcome_status or {}).get(outcome)
        if status in statuses:
            return status
    return None


def appointment_in(outcomes: list[str]) -> bool:
    return "appointment" in outcomes
