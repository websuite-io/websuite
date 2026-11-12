"""Medien im Core (Core 1.3.11): Rechte vor dem Lesen, Typ am Inhalt, gleiches 404, Zuordnen beim Speichern."""

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from core.backend import registry
from core.backend.database.errors import DataRuleError
from core.backend.platform import media
from core.backend.platform.access import digest, new_secret
from core.backend.platform.models import ApiKey, Media
from core.backend.registry import MediaAccess, RegistryError, register_media_access

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
URL = "/api/core-media"
ORT = "crm.note:1"


@pytest.fixture
def zugriff(monkeypatch):
    """`crm` meldet Medien an: lesen darf, wer in `leser` steht, schreiben, wer in `schreiber` steht."""
    rechte = {"leser": {"anna"}, "schreiber": {"anna"}}
    access = MediaAccess(
        "crm",
        read=lambda user, place: user.username in rechte["leser"] and place.startswith("crm.note:"),
        write=lambda user, place: user.username in rechte["schreiber"] and place.startswith("crm.note:"),
    )
    monkeypatch.setitem(registry.MEDIA_ACCESS, "crm", access)
    return rechte


@pytest.fixture
def anna(db):
    return get_user_model().objects.create_user("anna", password="geheim123")


@pytest.fixture
def ben(db):
    return get_user_model().objects.create_user("ben", password="geheim123")


def als(user, client=None) -> Client:
    client = client or Client()
    assert client.login(username=user.username, password="geheim123")
    return client


def hoch(client, inhalt=PNG, place=ORT, name="plan.png", **extra):
    return client.put(f"{URL}?place={place}&name={name}", data=inhalt, content_type="application/octet-stream", **extra)


# --- Hochladen -------------------------------------------------------------------------------------------------

def test_hochladen_und_lesen(anna, zugriff, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    antwort = hoch(als(anna))
    assert antwort.status_code == 201, antwort.content
    data = antwort.json()
    assert data["content_type"] == "image/png" and data["name"] == "plan.png" and data["size"] == len(PNG)
    row = Media.objects.get(pk=data["id"])
    assert (row.module, row.place, row.owner) == ("crm", ORT, anna)
    assert row.unused_since is not None and row.used_at is None
    # Auf der Platte heisst sie nach der Kennung, nie nach dem Namen.
    assert row.file.name.startswith("core/") and row.file.name.endswith(row.id.hex)

    gelesen = als(anna).get(f"{URL}/{data['id']}")
    assert gelesen.status_code == 200 and b"".join(gelesen.streaming_content) == PNG
    assert gelesen["Content-Type"] == "image/png" and gelesen["Content-Disposition"].startswith("inline;")
    assert gelesen["Content-Security-Policy"] == "sandbox" and gelesen["X-Content-Type-Options"] == "nosniff"
    assert gelesen["Cache-Control"] == "private, no-cache"
    assert als(anna).get(f"{URL}/{data['id']}?download=1")["Content-Disposition"].startswith("attachment;")


def test_im_betrieb_liefert_caddy(anna, zugriff, settings):
    settings.USE_X_ACCEL_REDIRECT = True
    media_id = hoch(als(anna)).json()["id"]
    antwort = als(anna).get(f"{URL}/{media_id}", HTTP_RANGE="bytes=0-3")
    row = Media.objects.get(pk=media_id)
    assert antwort["X-Accel-Redirect"] == "/protected-media/" + row.file.name


def test_video_spulen_ohne_caddy(anna, zugriff, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    video = b"\x00\x00\x00\x20ftypisom" + bytes(range(200))
    media_id = hoch(als(anna), video, name="film.mp4").json()["id"]
    antwort = als(anna).get(f"{URL}/{media_id}", HTTP_RANGE="bytes=4-11")
    assert antwort.status_code == 206 and b"".join(antwort.streaming_content) == b"ftypisom"
    assert antwort["Content-Type"] == "video/mp4" and antwort["Accept-Ranges"] == "bytes"


@pytest.mark.parametrize("inhalt,typ", [
    (b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", "application/octet-stream"),
    (b"<!doctype html><script>alert(1)</script>", "application/octet-stream"),
    (b"WEBVTT\n\n00:00.000 --> 00:01.000\nHallo", "text/vtt; charset=utf-8"),
])
def test_typ_am_inhalt_nie_als_seite(anna, zugriff, settings, inhalt, typ):
    settings.USE_X_ACCEL_REDIRECT = False
    media_id = hoch(als(anna), inhalt, name="bild.png").json()["id"]
    antwort = als(anna).get(f"{URL}/{media_id}")
    assert antwort["Content-Type"] == typ
    if typ == "application/octet-stream":
        assert antwort["Content-Disposition"].startswith("attachment;")


def test_rechte_vor_dem_lesen(anna, ben, zugriff, monkeypatch):
    gelesen = []
    monkeypatch.setattr(media, "store", lambda *a, **k: gelesen.append(1))
    assert hoch(als(ben)).status_code == 403  # ben darf nicht schreiben
    assert hoch(als(anna), place="crm.note:1:x").status_code == 400  # Ort falsch geformt
    assert hoch(als(anna), place="tickets.ticket:1").status_code == 403  # Modul ohne Medien
    assert hoch(als(anna), place="crm.note.sub:1").status_code == 403  # kein Modul `crm.note`
    assert gelesen == []


def test_zu_gross_vor_dem_lesen_und_nach_typ(anna, zugriff, monkeypatch):
    gelesen = []
    echt = media.store
    monkeypatch.setattr(media, "store", lambda *a, **k: (gelesen.append(1), echt(*a, **k))[1])
    zu_lang = als(anna).put(f"{URL}?place={ORT}", data=PNG, content_type="application/octet-stream",
                            CONTENT_LENGTH=str(media.MAX_BYTES + 1))
    assert zu_lang.status_code == 413 and gelesen == []
    monkeypatch.setattr(media, "IMAGE_BYTES", 50)
    assert hoch(als(anna)).status_code == 413
    assert not Media.objects.exists()


def test_leer_wird_abgelehnt(anna, zugriff):
    assert hoch(als(anna), b"").status_code in (400, 411)


def test_modul_aus_und_nicht_frei(anna, zugriff, monkeypatch, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    media_id = hoch(als(anna)).json()["id"]
    monkeypatch.setattr("core.backend.platform.module_gate.is_enabled", lambda name: name != "crm")
    assert als(anna).get(f"{URL}/{media_id}").status_code == 404
    assert hoch(als(anna)).status_code == 404


def test_gleiches_404_fuer_alles(anna, ben, zugriff, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    media_id = hoch(als(anna)).json()["id"]
    fremd = als(ben).get(f"{URL}/{media_id}")
    unbekannt = als(anna).get(f"{URL}/{'0' * 32}")
    kaputt = als(anna).get(f"{URL}/nicht-hex")
    assert fremd.status_code == unbekannt.status_code == kaputt.status_code == 404
    assert fremd.content == unbekannt.content == kaputt.content
    assert Client().get(f"{URL}/{media_id}").status_code == 401


def test_pruefung_mit_ausnahme_ist_nein(anna, monkeypatch, settings):
    def kaputt(user, place):
        raise RuntimeError("Fehler im Modul")

    monkeypatch.setitem(registry.MEDIA_ACCESS, "crm", MediaAccess("crm", read=kaputt, write=kaputt))
    assert hoch(als(anna)).status_code == 403


def test_csrf_und_schluessel(anna, zugriff):
    client = als(anna, Client(enforce_csrf_checks=True))
    assert hoch(client).status_code == 403  # Sitzung ohne CSRF-Zeichen
    # Schluessel gelten nur mit dem Recht „Daten exportieren“ (`access.find_key`) - Administratoren haben es.
    anna.is_staff = True
    anna.save()
    lesen = new_secret()
    ApiKey.objects.create(user=anna, name="n", scope=ApiKey.READ, prefix=lesen[:10], key_hash=digest(lesen))
    assert hoch(Client(), HTTP_AUTHORIZATION=f"Bearer {lesen}").status_code == 403
    schreiben = new_secret()
    ApiKey.objects.create(user=anna, name="w", scope=ApiKey.WRITE, prefix=schreiben[:10], key_hash=digest(schreiben))
    assert hoch(Client(), HTTP_AUTHORIZATION=f"Bearer {schreiben}").status_code == 201


# --- Zuordnen beim Speichern ------------------------------------------------------------------------------------

def _doc(*ids, extra=()):
    return {"schemaVersion": 1, "content": [
        *({"id": f"b{i}", "type": "image", "attrs": {"media": media_id, "alt": "x"}} for i, media_id in enumerate(ids)),
        *extra,
    ]}


def test_sync_ordnet_zu_und_markiert_unbenutzt(anna, zugriff):
    eins, zwei = (hoch(als(anna)).json()["id"] for _ in range(2))
    media.sync(anna, ORT, _doc(eins, zwei))
    assert Media.objects.filter(unused_since=None, used_at__isnull=False).count() == 2
    media.sync(anna, ORT, _doc(eins))
    assert Media.objects.get(pk=zwei).unused_since is not None
    assert Media.objects.get(pk=eins).unused_since is None


def test_sync_ueber_alle_lebenden_dokumente(anna, zugriff):
    eins, zwei = (hoch(als(anna)).json()["id"] for _ in range(2))
    # Entwurf ohne `zwei`, veroeffentlicht mit - `zwei` bleibt benutzt.
    media.sync(anna, ORT, _doc(eins), _doc(zwei))
    assert not Media.objects.exclude(unused_since=None).exists()


def test_sync_lehnt_fremde_kennungen_ab(anna, zugriff):
    fremd = hoch(als(anna), place="crm.note:2").json()["id"]
    for kennung in (fremd, "0" * 32, "kein-hex"):
        with pytest.raises(DataRuleError):
            media.sync(anna, ORT, _doc(kennung))


def test_sync_mit_unbekanntem_block_markiert_nichts(anna, zugriff):
    eins = hoch(als(anna)).json()["id"]
    media.sync(anna, ORT, _doc(eins))
    media.sync(anna, ORT, _doc(extra=[{"id": "u", "type": "weg.quiz", "attrs": {"bild": eins}}]))
    assert Media.objects.get(pk=eins).unused_since is None


def test_drop_loescht_zeilen_und_dateien_nach_dem_commit(anna, zugriff, django_capture_on_commit_callbacks):
    row = Media.objects.get(pk=hoch(als(anna)).json()["id"])
    storage, name = row.file.storage, row.file.name
    with django_capture_on_commit_callbacks(execute=True):
        assert media.drop(ORT) == 1
    assert not Media.objects.exists() and not storage.exists(name)


# --- Anmelden -------------------------------------------------------------------------------------------------

def test_anmelden_laut_bei_fehlern(monkeypatch, settings):
    monkeypatch.setattr(registry, "MEDIA_ACCESS", {})
    monkeypatch.setattr(registry, "BACKUPS", list(registry.BACKUPS))
    ok = lambda user, place: True  # noqa: E731
    register_media_access("probe", read=ok, write=ok)
    with pytest.raises(RegistryError):
        register_media_access("probe", read=ok, write=ok)
    with pytest.raises(RegistryError):
        register_media_access("andere", read=ok, write="nein")
    with pytest.raises(RegistryError):
        register_media_access("dritte", read=ok, write=ok, model=Media)
    settings.DEBUG = False
    with pytest.raises(RegistryError):
        register_media_access("core", read=ok, write=ok)


# --- Aufraeumen und endgueltiges Loeschen -------------------------------------------------------------------------

def _alt(media_id, **felder):
    Media.objects.filter(pk=media_id).update(**felder)


def test_aufraeumen_nach_fristen(anna, zugriff, django_capture_on_commit_callbacks):
    from datetime import timedelta

    from django.utils import timezone

    jetzt = timezone.now()
    unbenutzt_31, unbenutzt_29, nie_3, nie_1, benutzt = (hoch(als(anna)).json()["id"] for _ in range(5))
    _alt(unbenutzt_31, used_at=jetzt, unused_since=jetzt - timedelta(days=31))
    _alt(unbenutzt_29, used_at=jetzt, unused_since=jetzt - timedelta(days=29))
    _alt(nie_3, created_at=jetzt - timedelta(days=3))
    _alt(nie_1, created_at=jetzt - timedelta(days=1))
    _alt(benutzt, used_at=jetzt - timedelta(days=90), unused_since=None, created_at=jetzt - timedelta(days=90))
    with django_capture_on_commit_callbacks(execute=True):
        media.cleanup(now=jetzt)
    assert set(Media.objects.values_list("pk", flat=True)) == {
        Media.objects.get(pk=k).pk for k in (unbenutzt_29, nie_1, benutzt)
    }


def test_aufraeumen_ruht_bei_abgeschaltetem_modul(anna, zugriff, monkeypatch):
    from datetime import timedelta

    from django.utils import timezone

    alt = hoch(als(anna)).json()["id"]
    _alt(alt, created_at=timezone.now() - timedelta(days=10))
    monkeypatch.setattr("core.backend.registry.state.is_enabled", lambda name: name != "crm")
    media.cleanup()
    assert Media.objects.filter(pk=alt).exists()


def test_endgueltig_geloescht_nimmt_medien_mit(anna, monkeypatch, django_capture_on_commit_callbacks):
    """`register_media_access(model=…)`: geht die Zeile endgueltig, gehen ihre Medien - auch bei abgeschaltetem Modul."""
    from django.db.models.signals import post_delete

    from core.backend.platform.models import BugReport

    monkeypatch.setattr(registry, "MEDIA_ACCESS", {})
    monkeypatch.setattr(registry, "BACKUPS", list(registry.BACKUPS))
    ja = lambda user, place: True  # noqa: E731
    register_media_access("crm", read=ja, write=ja, model=BugReport, place_of=lambda row: f"crm.bug:{row.pk}")
    try:
        meldung = BugReport.objects.create(user=anna, what="x")
        andere = BugReport.objects.create(user=anna, what="y")
        hoch(als(anna), place=f"crm.bug:{meldung.pk}")
        hoch(als(anna), place=f"crm.bug:{andere.pk}")
        monkeypatch.setattr("core.backend.registry.state.is_enabled", lambda name: name != "crm")
        with django_capture_on_commit_callbacks(execute=True):
            meldung.delete()
        assert list(Media.objects.values_list("place", flat=True)) == [f"crm.bug:{andere.pk}"]
    finally:
        post_delete.disconnect(dispatch_uid="core.media.drop.crm")


def test_deinstallieren_entfernt_medien_des_moduls(anna, zugriff, monkeypatch):
    hoch(als(anna))
    monkeypatch.setitem(registry.MEDIA_ACCESS, "crm.notizen", MediaAccess("crm.notizen", read=lambda u, p: True,
                                                                          write=lambda u, p: True))
    monkeypatch.setattr(media, "_usable", lambda user, module: True)  # die Erweiterung gibt es im Produkt nicht
    assert hoch(als(anna), place="crm.notizen.note:1").status_code == 201
    assert Media.objects.count() == 2
    from django.core.management import call_command

    call_command("medien_entfernen", "crm")
    assert not Media.objects.exists()


# --- Sicherung ----------------------------------------------------------------------------------------------------

def _sicherung(user, beitrag):
    from core.backend.platform.backup import row_to_dict

    daten = {}
    for name, table, queryset in beitrag.export(user):
        daten[name] = [row_to_dict(row, table) for row in queryset]
    dateien = {pfad: feld.open("rb").read() for pfad, feld in beitrag.files(user)}
    return daten, dateien


def test_sicherung_nur_was_das_konto_lesen_darf(anna, ben, zugriff):
    hoch(als(anna))
    beitrag = media.MediaBackup("crm")
    daten, dateien = _sicherung(anna, beitrag)
    assert len(daten["core_media.crm"]) == 1 and len(dateien) == 1
    assert beitrag.file_stats(anna) == (1, len(PNG))
    leer, keine = _sicherung(ben, beitrag)
    assert leer["core_media.crm"] == [] and keine == {} and beitrag.file_stats(ben) == (0, 0)


def test_wiederherstellen_wie_hochladen(anna, ben, zugriff, django_capture_on_commit_callbacks):
    eins = hoch(als(anna)).json()["id"]
    media.sync(anna, ORT, _doc(eins))
    beitrag = media.MediaBackup("crm")
    daten, dateien = _sicherung(anna, beitrag)
    with django_capture_on_commit_callbacks(execute=True):
        Media.objects.all().delete()

    # Ohne `write` am Ort kommt nichts herein.
    zugriff["schreiber"] = set()
    assert beitrag.restore(anna, daten, dateien.get, []) == {}
    zugriff["schreiber"] = {"anna"}

    pfade = []
    assert beitrag.restore(anna, daten, dateien.get, pfade) == {"core_media.crm": 1}
    row = Media.objects.get()
    assert row.id.hex == eins and row.in_use and row.content_type == "image/png" and pfade == [row.file.name]
    # Die Kennung ist belegt: die vorhandene bleibt, nichts wird ueberschrieben.
    assert beitrag.restore(anna, daten, dateien.get, []) == {}


def test_wiederherstellen_traut_der_datei_nicht(anna, zugriff):
    beitrag = media.MediaBackup("crm")
    daten = {"core_media.crm": [
        {"id": "1" * 32, "place": ORT, "name": "x.png", "content_type": "image/png", "file": "a", "in_use": True},
        {"id": "2" * 32, "place": "tickets.ticket:1", "name": "y", "file": "a", "in_use": True},
        {"id": "kaputt", "place": ORT, "file": "a"},
    ]}
    assert beitrag.restore(anna, daten, {"a": b"<svg onload=alert(1)>"}.get, []) == {"core_media.crm": 1}
    row = Media.objects.get()
    # Der Typ kommt aus dem Inhalt, nie aus der Datei.
    assert row.content_type == "application/octet-stream" and row.place == ORT
