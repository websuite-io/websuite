"""
Kleine Geheimnisse verschlüsselt in der Datenbank (Core 1.3.8) - zuerst das des zweiten Faktors.

Ein Geheimnis, das der Server später im Klartext braucht (das TOTP-Geheimnis prüft jeden Code),
kann nicht gehasht werden. Damit ein Abzug der Datenbank allein es nicht verrät, steht es mit
AES-GCM verschlüsselt da; der Schlüssel entsteht mit HKDF aus `SECRET_KEY` und einem Zweck
(`purpose`), steht also nie in der Datenbank. Die Bibliothek ist `cryptography` (wie die
Voll-Sicherung, `fullbackup/crypto.py`) - keine eigene Kryptografie.

Der Zweck geht als zusätzliche Daten in die Prüfung ein: ein Wert für den einen Zweck lässt sich
nicht als Wert für einen anderen ausgeben. Wechselt `SECRET_KEY`, gelten die alten Schlüssel weiter,
solange sie in `SECRET_KEY_FALLBACKS` stehen (wie bei Djangos Signaturen) - sonst ist der Wert
verloren (`SealError`); beim zweiten Faktor helfen dann die Wiederherstellungscodes.

Format: `v1.` + Base64 (URL) von Nonce (12 Byte) und Geheimtext.
"""

from __future__ import annotations

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
import logging

from django.conf import settings
from django.db import models

VERSION = "v1."
log = logging.getLogger(__name__)


class SealError(ValueError):
    """Ein Wert lässt sich nicht öffnen - falscher Schlüssel, falscher Zweck oder verändert."""


def _key(secret_key: str, purpose: str) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"modulstack.sealed",
                info=purpose.encode()).derive(secret_key.encode())


def seal(text: str, purpose: str) -> str:
    nonce = os.urandom(12)
    data = AESGCM(_key(settings.SECRET_KEY, purpose)).encrypt(nonce, text.encode(), purpose.encode())
    return VERSION + base64.urlsafe_b64encode(nonce + data).decode()


def unseal(value: str, purpose: str) -> str:
    if not isinstance(value, str) or not value.startswith(VERSION):
        raise SealError("unbekanntes Format")
    try:
        raw = base64.urlsafe_b64decode(value[len(VERSION):].encode())
    except (ValueError, TypeError) as error:
        raise SealError("kaputt") from error
    nonce, data = raw[:12], raw[12:]
    for secret_key in (settings.SECRET_KEY, *getattr(settings, "SECRET_KEY_FALLBACKS", ())):
        try:
            return AESGCM(_key(secret_key, purpose)).decrypt(nonce, data, purpose.encode()).decode()
        except InvalidTag:
            continue
    raise SealError("Schlüssel passt nicht")



class SealedTextField(models.TextField):
    """
    Ein Text, der verschluesselt in der Datenbank steht (`seal` mit `purpose`) und im Code als Klartext erscheint -
    fuer Zugangsdaten der Verbindungen (Core 1.3.11). Leer bleibt leer. Ein alter Klartext (vor der Umstellung) wird
    noch gelesen und beim naechsten Speichern verschluesselt. Passt der Schluessel nicht (`SECRET_KEY` gewechselt,
    ohne `SECRET_KEY_FALLBACKS`), ist der Wert leer statt eines Absturzes - die Verbindung braucht dann ein neues
    Geheimnis.
    """

    def __init__(self, *args, purpose: str = "", **kwargs):
        self.purpose = purpose
        super().__init__(*args, **kwargs)

    def deconstruct(self):
        name, path, args, kwargs = super().deconstruct()
        kwargs["purpose"] = self.purpose
        return name, path, args, kwargs

    def from_db_value(self, value, expression, connection):
        if not value:
            return value or ""
        if not value.startswith(VERSION):
            return value  # alter Klartext
        try:
            return unseal(value, self.purpose)
        except SealError:
            log.warning("Ein verschluesselter Wert (%s) laesst sich mit diesem SECRET_KEY nicht oeffnen.", self.purpose)
            return ""

    def get_prep_value(self, value):
        value = super().get_prep_value(value)
        if not value:
            return value
        return seal(str(value), self.purpose)
