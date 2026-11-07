"""
Moegliche Dubletten finden (CRM 0.8) - Vorschlaege mit Punktzahl, Hinweis beim Anlegen.

Verglichen wird, was zwei Eintraege derselben Firma fast immer teilen, jedes normalisiert:

| Schluessel | Normalisiert | Punkte |
|---|---|---|
| E-Mail | klein, ohne Leerzeichen; von Organisation und Kontakten | 50 |
| Name | klein, ohne Rechtsform (GmbH, AG, e.V. …), Umlaute ausgeschrieben, nur Buchstaben und Ziffern | 50 |
| Telefon | Land, Vorwahl und Nummer als Ziffern; von Organisation und Kontakten | 40 |
| Domain | aus Website und E-Mail, ohne `www.`; ohne Freemailer (gmail.com, web.de …) | 40 |

Die Punkte je Paar addieren sich (hoechstens 100); vorgeschlagen wird ab `THRESHOLD`. Ein Name allein
(ohne Rechtsform gleich) reicht also, eine Domain allein nicht - zwei Filialen einer Kette teilen sie.

Nur unter dem, was das Konto sieht (`base_queryset` wie `/api/db`), und ohne Paare, die jemand als
„keine Dublette“ markiert hat (`DuplicateDismissal`).

**Gespeicherte Schluessel.** Die normalisierten Schluessel stehen an Organisation und Kontakt
(`keys.py`, indiziert, beim Speichern gefuellt). Der Hinweis beim Anlegen (`check`) und die Dubletten
**einer** Organisation (`candidates(organization_id=…)`) fragen gezielt nach ihren Schluesseln - ein
paar Abfragen, gleich wie viele Organisationen es gibt. Nur die ganze Liste (`candidates()` ohne
Organisation) geht alle durch, und auch sie nur ueber die gespeicherten Schluessel (`values_list`).
"""

from __future__ import annotations

from collections import defaultdict
from itertools import combinations

from django.db.models import Q

from core.backend.database.db_api import base_queryset
from core.backend.registry import TABLES

from .keys import FREEMAIL, LEGAL_WORDS, domain_of, email_key, name_key, phone_key  # noqa: F401 - auch fuer Aufrufer
from .models import Contact, DuplicateDismissal

THRESHOLD = 40
#: Gruppen mit mehr Treffern je Schluessel sind kein Hinweis, sondern ein Sammelbecken („info@“ eines
#: Verbands, die Zentrale einer Kette) - sie werden uebersprungen.
MAX_GROUP = 8
#: So viele Organisationen holt eine gezielte Frage hoechstens - mehr ist ein Sammelbecken.
MAX_MATCH = 200
POINTS = {"email": 50, "name": 50, "phone": 40, "domain": 40}


def keys_of(org: dict, contacts: list[dict]) -> dict[str, set[str]]:
    """Alle Schluessel einer Organisation (Werte wie im Formular) samt ihrer Kontakte - berechnet."""
    keys: dict[str, set[str]] = {"email": set(), "name": set(), "phone": set(), "domain": set()}
    if name := name_key(org.get("name", "")):
        keys["name"].add(name)
    for email in [org.get("email", "")] + [c.get("email", "") for c in contacts]:
        if key := email_key(email):
            keys["email"].add(key)
        if key := domain_of(email):
            keys["domain"].add(key)
    if key := domain_of(org.get("website", "")):
        keys["domain"].add(key)
    for row in [org, *contacts]:
        if key := phone_key(row.get("phone_country", ""), row.get("phone_area", ""), row.get("phone_number", "")):
            keys["phone"].add(key)
    return keys


def stored_keys(row: dict, contacts: list[dict]) -> dict[str, set[str]]:
    """Dieselben Schluessel aus den gespeicherten Spalten (`keys.py`) - ohne neu zu rechnen."""
    keys: dict[str, set[str]] = {"email": set(), "name": set(), "phone": set(), "domain": set()}
    if row.get("name_key"):
        keys["name"].add(row["name_key"])
    for item in (row, *contacts):
        if key := email_key(item.get("email", "")):
            keys["email"].add(key)
        if item.get("email_domain"):
            keys["domain"].add(item["email_domain"])
        if item.get("phone_key"):
            keys["phone"].add(item["phone_key"])
    if row.get("domain_key"):
        keys["domain"].add(row["domain_key"])
    return keys


ORG_FIELDS = ("id", "name", "display_id", "city", "email", "website", "status", "company_id", "updated_at",
              "name_key", "phone_key", "domain_key", "email_domain")
CONTACT_FIELDS = ("organization_id", "email", "phone_key", "email_domain")


def visible(user):
    return base_queryset(TABLES["crm_organizations"], user)


def _index(user, ids=None):
    queryset = visible(user)
    if ids is not None:
        queryset = queryset.filter(pk__in=list(ids))
    orgs = {str(row["id"]): row for row in queryset.values(*ORG_FIELDS)}
    contacts: dict[str, list[dict]] = defaultdict(list)
    for row in Contact.objects.filter(organization_id__in=list(orgs)).values(*CONTACT_FIELDS).iterator():
        contacts[str(row["organization_id"])].append(row)
    return orgs, contacts


def _matching(user, wanted: dict[str, set[str]]) -> list:
    """Die sichtbaren Organisationen, die einen dieser Schluessel teilen - gezielt ueber die Indizes."""
    org_q, contact_q = Q(), Q()
    if wanted["name"]:
        org_q |= Q(name_key__in=wanted["name"])
    if wanted["phone"]:
        org_q |= Q(phone_key__in=wanted["phone"])
        contact_q |= Q(phone_key__in=wanted["phone"])
    if wanted["domain"]:
        org_q |= Q(domain_key__in=wanted["domain"]) | Q(email_domain__in=wanted["domain"])
        contact_q |= Q(email_domain__in=wanted["domain"])
    for email in wanted["email"]:
        org_q |= Q(email__iexact=email)
        contact_q |= Q(email__iexact=email)
    if not org_q and not contact_q:
        return []
    condition = org_q
    if contact_q:
        condition |= Q(pk__in=Contact.objects.filter(contact_q).values("organization_id"))
    return list(visible(user).filter(condition).values_list("pk", flat=True)[:MAX_MATCH])


def dismissed_pairs(ids=None) -> set[tuple[str, str]]:
    rows = DuplicateDismissal.objects.values_list("first_id", "second_id")
    if ids is not None:
        ids = list(ids)
        rows = rows.filter(Q(first_id__in=ids) | Q(second_id__in=ids))
    return {tuple(sorted((str(a), str(b)))) for a, b in rows}


def summary(row: dict) -> dict:
    return {"id": str(row["id"]), "name": row["name"], "display_id": row["display_id"], "city": row["city"],
            "email": row["email"], "website": row["website"], "status": row["status"],
            "company_id": str(row["company_id"]) if row.get("company_id") else None}


def _pairs(orgs: dict, contacts: dict, only: str | None = None) -> dict[tuple[str, str], set[str]]:
    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    for pk, row in orgs.items():
        for kind, values in stored_keys(row, contacts.get(pk, [])).items():
            for value in values:
                groups[(kind, value)].append(pk)
    pairs: dict[tuple[str, str], set[str]] = defaultdict(set)
    for (kind, _), members in groups.items():
        members = sorted(set(members))
        if len(members) < 2 or len(members) > MAX_GROUP or (only and only not in members):
            continue
        for a, b in combinations(members, 2):
            if not only or only in (a, b):
                pairs[(a, b)].add(kind)
    return pairs


def candidates(user, *, limit: int = 200, organization_id: str | None = None) -> list[dict]:
    """Paare moeglicher Dubletten, beste zuerst: `{score, reasons, a, b}`. Mit `organization_id` nur die einer."""
    if organization_id:
        own, own_contacts = _index(user, [organization_id])
        if not own:
            return []
        row = next(iter(own.values()))
        found = _matching(user, stored_keys(row, own_contacts.get(str(row["id"]), [])))
        orgs, contacts = _index(user, {*found, row["id"]})
        gone = dismissed_pairs([row["id"]])
        pairs = _pairs(orgs, contacts, only=str(row["id"]))
    else:
        orgs, contacts = _index(user)
        gone = dismissed_pairs()
        pairs = _pairs(orgs, contacts)
    out = []
    for (a, b), kinds in pairs.items():
        if (a, b) in gone:
            continue
        score = min(100, sum(POINTS[k] for k in kinds))
        if score < THRESHOLD:
            continue
        out.append({"score": score, "reasons": sorted(kinds, key=lambda k: -POINTS[k]),
                    "a": summary(orgs[a]), "b": summary(orgs[b])})
    out.sort(key=lambda p: (-p["score"], p["a"]["name"].lower(), p["b"]["name"].lower()))
    return out[:limit]


def check(user, values: dict, *, exclude: str | None = None, limit: int = 5) -> list[dict]:
    """Der Hinweis beim Anlegen: welche sichtbaren Organisationen zu diesen Werten passen (mit Punkten)."""
    probe = {"name": values.get("name", ""), "email": values.get("email", ""), "website": values.get("website", ""),
             "phone_country": values.get("phone_country", "+49"), "phone_area": values.get("phone_area", ""),
             "phone_number": values.get("phone_number", "")}
    extra = [{"email": values.get("contact_email", ""), "phone_country": "", "phone_area": "", "phone_number": ""}]
    wanted = keys_of(probe, extra)
    if not any(wanted.values()):
        return []
    orgs, contacts = _index(user, _matching(user, wanted))
    found = []
    for pk, row in orgs.items():
        if pk == exclude:
            continue
        have = stored_keys(row, contacts.get(pk, []))
        kinds = [k for k in wanted if wanted[k] & have[k]]
        score = min(100, sum(POINTS[k] for k in kinds))
        if score >= THRESHOLD:
            found.append({"score": score, "reasons": sorted(kinds, key=lambda k: -POINTS[k]), **summary(row)})
    found.sort(key=lambda f: (-f["score"], f["name"].lower()))
    return found[:limit]


def dismiss(user, first, second) -> None:
    a, b = sorted((str(first), str(second)))
    DuplicateDismissal.objects.get_or_create(first_id=a, second_id=b, defaults={"user": user})
