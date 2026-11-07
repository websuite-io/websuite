"""
Was eine Organisation aus mehreren Personen uebernimmt - die Regel aus dem Plan (CRM 0.7,
`docs/module/crm/roadmap/v0-7/organisationen.md`, „Zusammenführen“).

Reine Funktionen ohne Modelle und ohne Datenbank. Seit CRM 0.9 gibt es keine Leads mehr; die Regel
gilt weiter fuer alles, was je Person kommt und an der Organisation zusammengeht: die Migrationen
`0010`, `0012` und `0019` (aus `apps.get_model`), das Einlesen einer alten Sicherung mit Leads
(`backup_io.py`) und die Zeilen aus NocoDB, eine je Person (`crm.nocodb`, ueber `public/`). Jeder
„Lead“ unten ist ein `dict` - ein alter Lead oder eine NocoDB-Zeile.

- **Status:** der am weitesten gekommene. Kunde, Partner und Gekuendigt stehen vor der Pipeline,
  dann Closing … Quali-Call, dann Lead; Unqualifiziert, Doppelt und Defekt gewinnen nur, wenn
  alle Leads so stehen - das folgt aus der Rangfolge.
- **Ansprechpartner:** der Kontakt des gewinnenden Leads; bei Gleichstand gewinnt der zuletzt
  geaenderte.
- **Quelle, zustaendig:** vom gewinnenden Lead, sonst vom juengsten mit Wert.
- **Zuletzt kontaktiert:** der juengste Wert.
- **Merkmale anderer Module** (`attributes`, Stufe 2): je Schluessel der erste Wert - der gewinnende
  Lead zuerst, dann die uebrigen, zuletzt geaenderte zuerst. Abweichende Werte der anderen Leads
  stehen unter `attributes["merged"]` (`{schluessel: [wert, …]}`), damit sie mit dem Lead-Modell
  nicht verloren gehen. `merged` hat keinen Punkt und stoesst darum mit keinem `<modul>.<name>` zusammen.
- **NocoDB-Zeilen** (`external_data`): alle Zeilen der Leads als `{"rows": [...]}`, die des
  gewinnenden Leads zuerst - NocoDB fuehrt eine Zeile je Person, jede mit eigener `Id` (zum
  Zurueckschreiben) und eigener KontaktID. Wer einen Wert sucht, nimmt je Schluessel den ersten.
"""

#: Vom weitesten zum geringsten. Jeder Status des CRM steht genau einmal darin.
RANK = (
    "kunde", "partner", "gekuendigt",
    "closing_call_followup", "closing_call",
    "mehrwert_call_followup", "mehrwert_call",
    "quali_call_followup", "quali_call",
    "lead",
    "unqualifiziert", "doppelt", "defekt",
)
_SCORE = {status: len(RANK) - i for i, status in enumerate(RANK)}


def score(status: str) -> int:
    """Wie weit ein Status gekommen ist - unbekannte ganz hinten."""
    return _SCORE.get(status, 0)


def _newest(leads):
    """Juengste zuerst; ohne `updated_at` ganz hinten."""
    return sorted(leads, key=lambda lead: (lead.get("updated_at") is not None, lead.get("updated_at") or 0),
                  reverse=True)


def org_values(leads) -> dict | None:
    """
    Status, Ansprechpartner, Quelle, zustaendig und zuletzt kontaktiert einer Organisation aus
    ihren Leads. Jeder Lead ist ein `dict` mit `status`, `contact_id`, `source`, `assigned_to_id`,
    `last_contacted_at` und `updated_at`. `None` ohne Leads - dann bleibt, was an der Organisation steht.
    """
    leads = _newest(list(leads))
    if not leads:
        return None
    # `max` nimmt bei Gleichstand den ersten - nach der Sortierung den zuletzt geaenderten.
    winner = max(leads, key=lambda lead: score(lead.get("status") or ""))

    def picked(name):
        if winner.get(name):
            return winner[name]
        return next((lead[name] for lead in leads if lead.get(name)), None)

    contacted = [lead["last_contacted_at"] for lead in leads if lead.get("last_contacted_at")]
    return {
        "status": winner.get("status") or "lead",
        "contact_id": winner.get("contact_id"),
        "source": picked("source") or "",
        "assigned_to_id": picked("assigned_to_id"),
        "last_contacted_at": max(contacted) if contacted else None,
    }


#: Unter diesem Schluessel stehen in `Organization.attributes` die abweichenden Werte der Leads.
MERGED = "merged"


def _ordered(leads) -> list:
    """Der gewinnende Lead zuerst, dann die uebrigen, zuletzt geaenderte zuerst."""
    leads = _newest(list(leads))
    if not leads:
        return []
    winner = max(leads, key=lambda lead: score(lead.get("status") or ""))
    return [winner, *(lead for lead in leads if lead is not winner)]


def deviating(leads, attributes: dict, keys=None) -> dict:
    """
    Je Schluessel die Werte der Leads, die nicht an der Organisation stehen (`attributes`) - in der
    Reihenfolge von `_ordered`, jeder einmal. `keys`: nur diese Schluessel, sonst alle.
    """
    out: dict = {}
    for lead in _ordered(leads):
        for key, value in (lead.get("attributes") or {}).items():
            if key == MERGED or value in (None, "") or (keys is not None and key not in keys):
                continue
            value = str(value)
            if value != attributes.get(key) and value not in out.setdefault(key, []):
                out[key].append(value)
    return {key: values for key, values in out.items() if values}


def org_attributes(leads) -> dict:
    """
    Die Merkmale einer Organisation aus ihren Leads (`attributes`, je Schluessel `<modul>.<name>`),
    abweichende Werte unter `merged`. Jeder Lead ist ein `dict` mit `status`, `updated_at` und
    `attributes`. Leer ohne Leads.
    """
    leads = _ordered(leads)
    attributes: dict = {}
    for lead in leads:
        for key, value in (lead.get("attributes") or {}).items():
            if key != MERGED and value not in (None, ""):
                attributes.setdefault(key, value)
    other = deviating(leads, attributes)
    if other:
        attributes[MERGED] = other
    return attributes


def org_external_data(leads) -> dict:
    """
    Die NocoDB-Zeilen einer Organisation: `{"rows": [...]}`, die des gewinnenden Leads zuerst. Jeder
    Lead ist ein `dict` mit `status`, `updated_at` und `external_data`. Leer, wenn keiner eine hat.
    """
    rows = [dict(lead["external_data"]) for lead in _ordered(leads) if lead.get("external_data")]
    return {"rows": rows} if rows else {}


def external_rows(data) -> list[dict]:
    """Die Zeilen aus `Organization.external_data` - leer, wenn keine oder kaputt."""
    rows = (data or {}).get("rows") if isinstance(data, dict) else None
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def lead_note(title: str, notes: str) -> str:
    """Die Notiz eines alten Leads, wie sie beim Entfernen (CRM 0.9) an Kontakt oder Organisation geht:
    mit dem Titel des Leads davor, wenn er einen hatte. Leer ohne Notiz und Titel."""
    title, notes = (title or "").strip(), (notes or "").strip()
    if title and notes:
        return f"{title}:\n{notes}"
    return title or notes


def append_notes(existing: str, additions) -> str:
    """`additions` an `existing` haengen - jede einmal, keine, die schon darin steht; durch eine Leerzeile getrennt."""
    text = (existing or "").strip()
    for addition in additions:
        addition = (addition or "").strip()
        if addition and addition not in text:
            text = f"{text}\n\n{addition}" if text else addition
    return text
