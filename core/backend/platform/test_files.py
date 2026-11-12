"""Anhaenge als Baustein (Core 1.3.8): Typ am Inhalt, sicherer Name, Ausliefern nie als Seite."""

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage

from core.backend.platform import files


@pytest.mark.parametrize("head,erwartet", [
    (b"\x89PNG\r\n\x1a\n....", "image/png"),
    (b"\xff\xd8\xff\xe0", "image/jpeg"),
    (b"GIF89a", "image/gif"),
    (b"%PDF-1.7", "application/pdf"),
    (b"RIFF\x00\x00\x00\x00WEBPVP8", "image/webp"),
    (b"<html><script>", "application/octet-stream"),
    (b"<svg xmlns=", "application/octet-stream"),
    (b"", "application/octet-stream"),
])
def test_typ_am_inhalt(head, erwartet):
    assert files.detect(head) == erwartet


@pytest.mark.parametrize("name,erwartet", [
    ("../../etc/passwd", "passwd"), ("C:\\Users\\x\\bild.png", "bild.png"), ("a\nb\r.txt", "ab.txt"),
    ("", "datei"), ("...", "datei"), ("x" * 300 + ".pdf", "x" * 255),
])
def test_sicherer_name(name, erwartet):
    assert files.safe_name(name) == erwartet


def _fieldfile(tmp_path, inhalt: bytes):
    storage = FileSystemStorage(location=tmp_path)
    name = storage.save("probe.bin", ContentFile(inhalt))

    class Feld:
        def __init__(self):
            self.name = name

        def open(self, mode="rb"):
            return storage.open(name, mode)

        @property
        def size(self):
            return storage.size(name)

    return Feld()


def test_ausliefern_nie_als_seite(tmp_path, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    antwort = files.serve(_fieldfile(tmp_path, b"<html>"), "seite.html", "text/html")
    # Ein Typ, der nicht aus `detect` kommt, wird Download - auch wenn ihn jemand hineinschreibt.
    assert antwort["Content-Type"] == "application/octet-stream"
    assert antwort["Content-Disposition"].startswith("attachment;")
    assert antwort["X-Content-Type-Options"] == "nosniff" and antwort["Content-Security-Policy"] == "sandbox"


def test_bild_angezeigt_oder_als_download(tmp_path, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    feld = _fieldfile(tmp_path, b"\x89PNG\r\n\x1a\n")
    assert files.serve(feld, "a b.png", "image/png")["Content-Disposition"] == "inline; filename*=UTF-8''a%20b.png"
    assert files.serve(feld, "a.png", "image/png", download=True)["Content-Disposition"].startswith("attachment;")


def test_im_betrieb_liefert_caddy(tmp_path, settings):
    settings.USE_X_ACCEL_REDIRECT = True
    antwort = files.serve(_fieldfile(tmp_path, b"%PDF-"), "x.pdf", "application/pdf")
    assert antwort["X-Accel-Redirect"] == "/protected-media/probe.bin" and antwort["Content-Type"] == "application/pdf"


# --- Medien (Core 1.3.11): eigene Liste, Anhaenge unveraendert --------------------------------------------------

@pytest.mark.parametrize("head,erwartet", [
    (b"\x00\x00\x00\x20ftypisom\x00\x00", "video/mp4"),
    (b"\x00\x00\x00\x14ftypqt  \x00\x00", "video/quicktime"),
    (b"\x00\x00\x00\x20ftypM4A \x00\x00", "audio/mp4"),
    (b"\x00\x00\x00\x18ftypheic\x00\x00", "application/octet-stream"),
    (b"\x1a\x45\xdf\xa3\x9f\x42\x86\x81", "video/webm"),
    (b"ID3\x04\x00", "audio/mpeg"),
    (b"\xff\xfb\x90\x00", "audio/mpeg"),
    (b"OggS\x00\x02", "audio/ogg"),
    (b"RIFF\x24\x08\x00\x00WAVEfmt ", "audio/wav"),
    (b"WEBVTT\n\n00:00.000 --> 00:01.000", files.VTT),
    (b"\xef\xbb\xbfWEBVTT - Titel", files.VTT),
    (b"WEBVTTX", "application/octet-stream"),
    (b"\x89PNG\r\n\x1a\n....", "image/png"),
    (b"<svg xmlns=", "application/octet-stream"),
    (b"<!doctype html>", "application/octet-stream"),
])
def test_medien_typ_am_inhalt(head, erwartet):
    assert files.detect_media(head) == erwartet


def test_anhaenge_zeigen_weiter_nur_bilder_und_pdf(tmp_path, settings):
    settings.USE_X_ACCEL_REDIRECT = False
    feld = _fieldfile(tmp_path, b"\x00\x00\x00\x20ftypisom")
    # Anhaenge (Tickets, Projekte, Mail) bleiben, wie sie waren: ein Video ist dort ein Download.
    assert files.serve(feld, "a.mp4", "video/mp4")["Content-Disposition"].startswith("attachment;")
    assert files.serve(feld, "a.mp4", "video/mp4", shown=files.MEDIA_SHOWN)["Content-Disposition"].startswith("inline;")
    assert files.serve(feld, "a.svg", "image/svg+xml", shown=files.MEDIA_SHOWN)["Content-Type"] == "application/octet-stream"


def _range(tmp_path, settings, header):
    from django.test import RequestFactory

    settings.USE_X_ACCEL_REDIRECT = False
    feld = _fieldfile(tmp_path, b"0123456789")
    request = RequestFactory().get("/", HTTP_RANGE=header) if header else RequestFactory().get("/")
    return files.serve(feld, "v.mp4", "video/mp4", request=request, shown=files.MEDIA_SHOWN)


def test_range_ein_bereich(tmp_path, settings):
    antwort = _range(tmp_path, settings, "bytes=2-5")
    assert antwort.status_code == 206 and b"".join(antwort.streaming_content) == b"2345"
    assert antwort["Content-Range"] == "bytes 2-5/10" and antwort["Accept-Ranges"] == "bytes"
    assert antwort["Content-Security-Policy"] == "sandbox"
    assert b"".join(_range(tmp_path, settings, "bytes=7-").streaming_content) == b"789"
    assert b"".join(_range(tmp_path, settings, "bytes=-3").streaming_content) == b"789"
    assert b"".join(_range(tmp_path, settings, "bytes=8-99").streaming_content) == b"89"


def test_range_ausserhalb_und_mehrere(tmp_path, settings):
    ausserhalb = _range(tmp_path, settings, "bytes=10-")
    assert ausserhalb.status_code == 416 and ausserhalb["Content-Range"] == "bytes */10"
    ganz = _range(tmp_path, settings, "bytes=0-1,4-5")
    assert ganz.status_code == 200 and b"".join(ganz.streaming_content) == b"0123456789"
    assert _range(tmp_path, settings, None).status_code == 200


def test_range_im_betrieb_macht_caddy(tmp_path, settings):
    settings.USE_X_ACCEL_REDIRECT = True
    from django.test import RequestFactory

    feld = _fieldfile(tmp_path, b"0123456789")
    antwort = files.serve(feld, "v.mp4", "video/mp4", request=RequestFactory().get("/", HTTP_RANGE="bytes=2-5"), shown=files.MEDIA_SHOWN)
    assert antwort.status_code == 200 and antwort["X-Accel-Redirect"] == "/protected-media/" + feld.name
