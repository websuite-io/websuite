"""`frappe_connect`: die Verbindung `frappe` aus der Schluesseldatei der Instanz - angelegt, nachgezogen, idempotent."""

import json
from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from core.backend.platform.models import Connection

from .models import FrappeSettings

URL = "http://frappe-frontend:8080"


def schluessel(tmp_path, **werte):
    datei = tmp_path / "websuite.json"
    datei.write_text(json.dumps({"user": "websuite@websuite.local", "api_key": "k1", "api_secret": "s1", **werte}))
    return str(datei)


def verbinde(datei, url=URL, public_url="https://erp.example.org"):
    out = StringIO()
    call_command("frappe_connect", url=url, public_url=public_url, key_file=datei, stdout=out)
    return out.getvalue()


@pytest.mark.django_db
def test_legt_an_waehlt_und_bleibt_beim_zweiten_lauf(tmp_path):
    datei = schluessel(tmp_path)
    ausgabe = verbinde(datei)
    assert "angelegt" in ausgabe and "s1" not in ausgabe and "k1" not in ausgabe
    verbindung = Connection.objects.get(kind="frappe")
    assert (verbindung.url, verbindung.secret, verbindung.options) == (
        URL, "s1", {"api_key": "k1", "public_url": "https://erp.example.org"})
    assert FrappeSettings.load().connection_id == str(verbindung.id)

    gestempelt = verbindung.updated_at
    assert "unveraendert" in verbinde(datei)
    verbindung.refresh_from_db()
    assert verbindung.updated_at == gestempelt and Connection.objects.count() == 1


@pytest.mark.django_db
def test_neuer_schluessel_wird_nachgezogen_ohne_zweite_verbindung(tmp_path):
    verbinde(schluessel(tmp_path))
    verbindung = Connection.objects.get(kind="frappe")
    verbindung.options = {**verbindung.options, "eigenes": "bleibt"}
    verbindung.save()
    assert "aktualisiert" in verbinde(schluessel(tmp_path, api_key="k2", api_secret="s2"))
    verbindung.refresh_from_db()
    assert (verbindung.secret, verbindung.options["api_key"], verbindung.options["eigenes"]) == ("s2", "k2", "bleibt")
    assert Connection.objects.filter(kind="frappe").count() == 1


@pytest.mark.django_db
def test_vorhandene_verbindung_mit_derselben_adresse_wird_genommen(tmp_path):
    da = Connection.objects.create(kind="frappe", label="Von Hand", url=URL, secret="alt", options={"api_key": "alt"})
    verbinde(schluessel(tmp_path))
    da.refresh_from_db()
    assert da.secret == "s1" and da.label == "Von Hand"
    assert FrappeSettings.load().connection_id == str(da.id)


@pytest.mark.django_db
def test_fehlende_oder_kaputte_datei_aendert_nichts(tmp_path):
    with pytest.raises(CommandError, match="fehlt"):
        verbinde(str(tmp_path / "gibt-es-nicht.json"))
    kaputt = tmp_path / "kaputt.json"
    kaputt.write_text("geheim-aber-kein-json")
    with pytest.raises(CommandError) as fehler:
        verbinde(str(kaputt))
    assert "geheim" not in str(fehler.value)
    with pytest.raises(CommandError, match="api_secret"):
        verbinde(schluessel(tmp_path, api_secret=""))
    with pytest.raises(CommandError, match="--url"):
        verbinde(schluessel(tmp_path), url="ftp://x")
    assert not Connection.objects.exists()
