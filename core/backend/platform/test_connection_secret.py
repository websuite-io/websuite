"""
Zugangsdaten der Verbindungen stehen verschluesselt in der Datenbank (Core 1.3.11, `sealed.py`): ein Abzug der
Datenbank allein verraet kein Token. Im Code bleibt `connection.secret` der Klartext - Module merken nichts.
"""

import pytest
from django.db import connection as db

from core.backend.platform.models import Connection


def roh(pk) -> str:
    with db.cursor() as cursor:
        cursor.execute("SELECT secret FROM core_connection WHERE id = %s", [pk.hex if db.vendor == "sqlite" else pk])
        return cursor.fetchone()[0]


@pytest.mark.django_db
def test_geheimnis_steht_verschluesselt_und_kommt_im_klartext_zurueck():
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example",
                                           secret="app-passwort-123")
    gespeichert = roh(verbindung.pk)
    assert gespeichert.startswith("v1.") and "app-passwort-123" not in gespeichert
    assert Connection.objects.get(pk=verbindung.pk).secret == "app-passwort-123"
    # Leer bleibt leer - `has_secret` sagt nichts Falsches.
    leer = Connection.objects.create(kind="nextcloud", label="Ohne", url="https://cloud.example")
    assert roh(leer.pk) == "" and Connection.objects.get(pk=leer.pk).secret == ""


@pytest.mark.django_db
def test_alter_klartext_wird_noch_gelesen_und_beim_naechsten_speichern_verschluesselt():
    verbindung = Connection.objects.create(kind="nextcloud", label="Alt", url="https://cloud.example")
    Connection.objects.filter(pk=verbindung.pk).update(secret="klartext-von-frueher")
    with db.cursor() as cursor:
        cursor.execute("UPDATE core_connection SET secret = %s WHERE id = %s",
                       ["klartext-von-frueher", verbindung.pk.hex if db.vendor == "sqlite" else verbindung.pk])
    alt = Connection.objects.get(pk=verbindung.pk)
    assert alt.secret == "klartext-von-frueher"
    alt.save()
    assert roh(verbindung.pk).startswith("v1.")


@pytest.mark.django_db
def test_mit_anderem_schluessel_leer_statt_absturz(settings):
    verbindung = Connection.objects.create(kind="nextcloud", label="Cloud", url="https://cloud.example", secret="x-1")
    settings.SECRET_KEY = "ein-ganz-anderer-schluessel-" * 3
    settings.SECRET_KEY_FALLBACKS = []
    assert Connection.objects.get(pk=verbindung.pk).secret == ""
