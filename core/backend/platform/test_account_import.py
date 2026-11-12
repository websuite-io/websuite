"""Was eine hochgeladene Sicherung erfuellen muss, bevor ein Eintrag gelesen wird."""

import io
import json
import zipfile

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile

from core.backend.platform import account

KOPF = {"format": "modulstack-backup", "version": 2, "data": {}}


@pytest.fixture
def signed_in(client, db, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    settings.MEDIA_ROOT.mkdir()
    get_user_model().objects.create_user("dustin", password="geheim123")
    assert client.login(username="dustin", password="geheim123")


def _zip(eintraege, compression=zipfile.ZIP_STORED):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=compression) as z:
        for name, inhalt in eintraege:
            if isinstance(name, zipfile.ZipInfo):
                z.writestr(name, inhalt)
            else:
                z.writestr(name, inhalt)
    return buffer.getvalue()


def _hochladen(client, inhalt, name="sicherung.zip"):
    return client.post(
        "/api/account/import",
        {"file": SimpleUploadedFile(name, inhalt), "mode": "merge"},
    )


def test_eine_ordentliche_sicherung_geht_durch(client, signed_in):
    response = _hochladen(client, _zip([("backup.json", json.dumps(KOPF))]))
    assert response.status_code == 200, response.content


def test_ein_pfad_aus_dem_archiv_heraus_wird_abgelehnt(client, signed_in):
    response = _hochladen(
        client, _zip([("backup.json", json.dumps(KOPF)), ("../../etc/passwd", "x")])
    )
    assert response.status_code == 400
    assert "herauszeigt" in response.json()["detail"]


def test_eine_symbolische_verknuepfung_wird_abgelehnt(client, signed_in):
    link = zipfile.ZipInfo("media/link")
    link.external_attr = (0o120777 << 16)
    response = _hochladen(client, _zip([("backup.json", json.dumps(KOPF)), (link, "/etc/passwd")]))
    assert response.status_code == 400
    assert "symbolische Verknüpfung" in response.json()["detail"]


def test_eine_zip_bombe_wird_vor_dem_lesen_abgelehnt(client, signed_in):
    bombe = _zip(
        [("backup.json", json.dumps(KOPF)), ("media/leer.bin", b"\0" * (20 * 1024 * 1024))],
        compression=zipfile.ZIP_DEFLATED,
    )
    response = _hochladen(client, bombe)
    assert response.status_code == 400
    assert "komprimiert unplausibel stark" in response.json()["detail"]


def test_eine_zu_grosse_json_sicherung_wird_nicht_in_den_speicher_gelesen(client, signed_in, monkeypatch):
    monkeypatch.setattr(account, "MAX_JSON_BACKUP_BYTES", 100)
    response = _hochladen(client, json.dumps(KOPF).encode() + b" " * 200, name="sicherung.json")
    assert response.status_code == 400
    assert "höchstens" in response.json()["detail"]


def test_eine_zu_grosse_backup_json_im_zip_wird_nicht_in_den_speicher_gelesen(client, signed_in, monkeypatch):
    """Im ZIP gilt fuer `backup.json` dieselbe Grenze wie fuer eine JSON-Sicherung - nie alles in den Speicher."""
    monkeypatch.setattr(account, "MAX_JSON_BACKUP_BYTES", 100)
    paket = _zip([("backup.json", json.dumps(KOPF).encode() + b" " * 200)])
    response = _hochladen(client, paket)
    assert response.status_code == 400
    assert "höchstens" in response.json()["detail"]


def test_ein_kaputtes_zip_ist_ein_satz_und_kein_absturz(client, signed_in):
    response = _hochladen(client, b"PK\x03\x04das ist kein zip")
    assert response.status_code == 400
    assert "ZIP" in response.json()["detail"]
