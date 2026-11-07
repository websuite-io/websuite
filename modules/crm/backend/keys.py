"""
Die Schluessel fuer Dubletten (CRM 0.8) - normalisiert, ohne Datenbank. Gespeichert an Organisation
und Kontakt (`name_key`, `phone_key`, `domain_key`, `email_domain`, indiziert), damit der Hinweis beim
Anlegen und die Dubletten einer Organisation gezielt fragen statt alle zu laden (`duplicates.py`).
"""

from __future__ import annotations

import re
import unicodedata

#: Rechtsformen und Fuellwoerter, die beim Vergleich der Namen wegfallen (als einzelne Woerter).
LEGAL_WORDS = {
    "gmbh", "ggmbh", "mbh", "ag", "kg", "ohg", "gbr", "ug", "haftungsbeschraenkt", "eg", "se", "kgaa", "ltd",
    "llc", "inc", "co", "sarl", "bv", "nv", "ab", "oy", "srl", "spa", "sa", "plc", "partg", "mbb", "und", "and",
}
FREEMAIL = {
    "gmail.com", "googlemail.com", "web.de", "gmx.de", "gmx.net", "gmx.at", "gmx.ch", "t-online.de", "outlook.com",
    "outlook.de", "hotmail.com", "hotmail.de", "live.com", "live.de", "yahoo.com", "yahoo.de", "icloud.com",
    "me.com", "mac.com", "aol.com", "freenet.de", "posteo.de", "mailbox.org", "protonmail.com", "proton.me",
    "arcor.de", "online.de", "1und1.de", "email.de", "kabelmail.de", "example.org", "example.com",
}


def _ascii(text: str) -> str:
    text = (text or "").lower().replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def name_key(name: str) -> str:
    """`Müller GmbH & Co. KG` und `Mueller GmbH` -> `mueller`: ohne Rechtsform, nur Buchstaben und Ziffern."""
    text = _ascii(name)
    text = re.sub(r"\be\s*\.?\s*v\b\.?", " ", text)  # e.V.
    words = [w for w in re.split(r"[^a-z0-9]+", text) if w and w not in LEGAL_WORDS]
    key = "".join(words)
    return key if len(key) >= 3 else ""


def domain_of(text: str) -> str:
    """Die Domain einer Website oder E-Mail - `www.` und Freemailer fallen weg."""
    text = (text or "").strip().lower()
    if not text:
        return ""
    if "@" in text:
        text = text.rsplit("@", 1)[1]
    else:
        text = re.sub(r"^[a-z][a-z0-9+.-]*://", "", text)
        text = text.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    text = text.split(":", 1)[0].strip(".")
    if text.startswith("www."):
        text = text[4:]
    if "." not in text or text in FREEMAIL:
        return ""
    return text


def email_key(text: str) -> str:
    text = (text or "").strip().lower()
    return text if "@" in text and "." in text.rsplit("@", 1)[1] else ""


def phone_key(country: str, area: str, number: str) -> str:
    digits = re.sub(r"\D", "", f"{country}{area}{number}")
    return digits if len(re.sub(r"\D", "", number or "")) >= 4 else ""




def organization_keys(org) -> dict[str, str]:
    """Was an einer Organisation gespeichert wird - aus ihren Feldern."""
    return {"name_key": name_key(org.name)[:200],
            "phone_key": phone_key(org.phone_country, org.phone_area, org.phone_number)[:40],
            "domain_key": domain_of(org.website)[:200], "email_domain": domain_of(org.email)[:200]}


def contact_keys(contact) -> dict[str, str]:
    return {"phone_key": phone_key(contact.phone_country, contact.phone_area, contact.phone_number)[:40],
            "email_domain": domain_of(contact.email)[:200]}


#: Aus welchen Feldern die Schluessel entstehen - speichert jemand nur einige (`update_fields`), kommen
#: die Schluessel dazu.
ORGANIZATION_SOURCES = {"name", "website", "email", "phone_country", "phone_area", "phone_number"}
CONTACT_SOURCES = {"email", "phone_country", "phone_area", "phone_number"}


def fill(instance, keys: dict, sources: set, kwargs: dict) -> None:
    for name, value in keys.items():
        setattr(instance, name, value)
    fields = kwargs.get("update_fields")
    if fields is not None and set(fields) & sources:
        kwargs["update_fields"] = sorted(set(fields) | set(keys))
