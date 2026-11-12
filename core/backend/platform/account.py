"""
Das Konto als Ganzes sichern und zurueckspielen - `/api/account`.

Eigener Router, damit der Tabellen-Dialekt bei seiner einen Form bleibt
(`/db/<tabelle>` plus PostgREST-Filter); Export und Import passen in diese Form
nicht hinein. Den Passwortwechsel haelt `core/backend/accounts`.

Lag bis zum Umbau nach dem White Paper im Modul `scripts`, weil die
Groessenschaetzung dessen Modelle zaehlte. Die zaehlt jetzt jedes Modul selbst
(`file_stats` in seinem Sicherungsbeitrag), und eine Installation ohne
„Skript ueben" behaelt ihre Sicherung.
"""

import json
import os
import re
import shutil
import tempfile
import zipfile

from django.conf import settings
from django.http import FileResponse, StreamingHttpResponse
from django.utils import timezone
from ninja import File, Form, Router
from ninja.errors import HttpError
from ninja.files import UploadedFile
from core.backend.platform.uploads import MAX_REQUEST_BYTES, upload_limit
from ninja.security import django_auth

from core.backend.installer.manifest import ManifestError, check_archive
from core.backend.platform import backup as backup_io
from core.backend.platform.exports import log_export, require_export
from core.backend.i18n import tr

#: Eine Sicherung ist kein Plugin-Paket: mit Aufnahmen ist sie schnell Gigabytes
#: gross, und ihre Dateien sind schon komprimiert (WebM, DOCX), das Archiv selbst
#: ist `ZIP_STORED`. Die Grenzen hier fangen deshalb die Bombe ab - ein kleines
#: Archiv, das sich auf ein Vielfaches entpackt -, nicht die ehrliche grosse Datei.
MAX_BACKUP_UNPACKED_BYTES = 32 * 1024 * 1024 * 1024
MAX_BACKUP_ENTRIES = 200_000
MAX_BACKUP_RATIO = 200
#: Eine JSON-Sicherung (Version 1, mit Data-URLs) wird ganz in den Speicher gelesen.
MAX_JSON_BACKUP_BYTES = 256 * 1024 * 1024

#: Haengt an `/api/account`. Sicherung herunterladen und einlesen kommen hier
#: dazu.
account_router = Router()


# --- Sicherung -------------------------------------------------------------
#
# Vorher gab es serverseitig *keinen* Export. Im Browser lief einer, aber der
# las die ungenutzte IndexedDB und lieferte dreizehn leere Arrays - und die
# Oberfläche meldete „Sicherung heruntergeladen."


@account_router.get("/export/estimate", auth=django_auth)
def export_estimate(request):
    """
    Wie gross die Sicherung wird - **vor** dem Klick.

    Das ist der eigentliche Gewinn daran, den Export serverseitig zu machen: die
    Oberflaeche kann „Die Sicherung wird ungefaehr 1,4 GB gross" sagen, statt
    einen Download anzustossen, von dem niemand weiss, wie lange er laeuft.

    Nur mit dem Recht „Daten exportieren“ (`core.export`) - wie die Sicherung selbst.
    """
    require_export(request)
    rows = {
        name: queryset.count() for name, _table, queryset in backup_io.export_tables(request.user)
    }

    files, size = backup_io.export_file_stats(request.user)

    return {"rows": rows, "files": files, "bytes": size}


def _json_chunks(user):
    """
    Die Sicherung als JSON, von Hand zusammengesetzt.

    Von Hand, damit **nie ein vollstaendiges Dict entsteht**: bei zehntausend
    Versuchen ist der Unterschied zwischen `list()` und `.iterator()` der
    zwischen „laeuft" und „der Server schwillt auf ein Gigabyte an".
    """
    yield '{"format":%s,"version":%d,' % (json.dumps(backup_io.FORMAT), backup_io.VERSION)
    yield '"exportedAt":%s,"data":{' % json.dumps(timezone.now().isoformat())

    for index, (name, table, queryset) in enumerate(backup_io.export_tables(user)):
        yield ("" if index == 0 else ",") + json.dumps(name) + ":["
        first = True
        for row in queryset.iterator(chunk_size=200):
            yield ("" if first else ",") + json.dumps(backup_io.row_to_dict(row, table))
            first = False
        yield "]"

    # `files` bleibt leer: im JSON-Format gibt es die Bytes nicht. Der Schluessel
    # steht trotzdem da, damit `import_backup` dieselbe Form sieht wie bei
    # Version 1.
    yield '},"files":[]}'


@account_router.get("/export", auth=django_auth)
def export_backup(request, format: str = "zip"):
    """
    Die Sicherung herunterladen - als ZIP (Vorgabe) oder als JSON ohne Dateien.

    Zwei Formate, weil das Groessenproblem echt ist: 200 MB je Aufnahme sind
    erlaubt, und Base64 blaeht um 4/3. Eine JSON-Datei mit Data-URLs laesst sich
    nicht im Speicher bauen.

    - `?format=json` - nur Metadaten, gestroemt, nie ein ganzes Dict im Speicher.
    - `?format=zip` - `backup.json` plus die echten Dateien unter `media/<pfad>`.
      Keine Base64-Blaehung, und das Betriebssystem kann es oeffnen.

    Nur mit dem Recht „Daten exportieren“ (`core.export`, Admins immer): die Sicherung enthaelt
    die gemeinsamen Tabellen ganz (CRM, Tickets …), also alles, was das Team gemeinsam hat. Ohne
    Recht gibt es keine, auch keine verkleinerte - die Einstellungen des Kontos liegen auf dem
    Server und gehen ohne Sicherung nicht verloren. Jeder Export steht im Ereignisspeicher
    (`core.export`), mit der Zahl der Zeilen je Tabelle.
    """
    require_export(request)
    if format not in ("zip", "json"):
        raise HttpError(400, tr("Unbekanntes Format. Erlaubt sind 'zip' und 'json'."))
    stamp = timezone.now().date().isoformat()
    log_export(request.user, f"account.{format}",
               tables={name: queryset.count() for name, _table, queryset in backup_io.export_tables(request.user)})

    if format == "json":
        response = StreamingHttpResponse(
            _json_chunks(request.user), content_type="application/json"
        )
        response["Content-Disposition"] = f'attachment; filename="{export_name(stamp)}.json"'
        return response

    return _zip_response(request.user, stamp)


def export_name(stamp: str) -> str:
    """Der Name der Datei ohne Endung - nach dem Produkt (`websuite-2026-10-26`), nicht nach dem Core."""
    name = re.sub(r"[^a-z0-9]+", "-", str(getattr(settings.PRODUCT, "name", "") or "").lower()).strip("-")
    return f"{name or 'export'}-{stamp}"


def _zip_response(user, stamp: str):
    """
    Das ZIP in eine temporaere Datei und dann als `FileResponse`.

    `ZIP_STORED`, also ohne Komprimierung: WebM und DOCX sind schon komprimiert,
    ein zweiter Durchgang kostet nur Zeit. `allowZip64`, weil zwei Gigabyte
    schnell erreicht sind.

    Abwaegung: `zipstream-ngx` braechte echtes Stroemen ohne temporaere Datei.
    Ein Export ist eine Handlung von einmal im Monat; zwei Gigabyte temporaer
    fuer eine Minute sind billiger als eine staendige Abhaengigkeit.
    """
    _files, size = backup_io.export_file_stats(user)
    needed = size + 50 * 1024 * 1024

    try:
        free = shutil.disk_usage(tempfile.gettempdir()).free
    except OSError:
        free = None
    if free is not None and free < needed:
        raise HttpError(507, tr("Zu wenig Platz auf der Platte, um die Sicherung zu bauen."))

    #: Dateien, die in der Datenbank stehen, aber nicht auf der Platte liegen.
    #: Sie werden uebersprungen und gemeldet - ein Export, der an einer fehlenden
    #: Datei abbricht, liefert gar nichts.
    warnings: list[str] = []

    handle = tempfile.NamedTemporaryFile(suffix=".zip", delete=False)
    try:
        with zipfile.ZipFile(
            handle, "w", compression=zipfile.ZIP_STORED, allowZip64=True
        ) as archive:
            archive.writestr("backup.json", "".join(_json_chunks(user)))

            for path, field in backup_io.export_files(user):
                try:
                    with field.open("rb") as source:
                        archive.writestr(f"media/{path}", source.read())
                except (OSError, ValueError):
                    warnings.append(path)

            if warnings:
                archive.writestr(
                    "FEHLENDE-DATEIEN.txt",
                    "Diese Dateien stehen in der Datenbank, lagen aber nicht auf der "
                    "Platte und fehlen deshalb in dieser Sicherung:\n\n"
                    + "\n".join(warnings)
                    + "\n",
                )

        handle.close()
        response = FileResponse(
            open(handle.name, "rb"), content_type="application/zip", as_attachment=True,
            filename=f"{export_name(stamp)}.zip",
        )
        # Die temporäre Datei wird nicht mehr gebraucht, sobald sie offen ist:
        # unter POSIX bleibt der Inhalt gültig, bis das letzte Handle fällt.
        os.unlink(handle.name)
        return response
    except Exception:
        handle.close()
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise


@account_router.post("/import", auth=django_auth)
@upload_limit(MAX_REQUEST_BYTES)
def import_backup_endpoint(
    request,
    file: UploadedFile = File(...),
    mode: str = Form("merge"),
    confirm: str = Form(""),
):
    """
    Eine Sicherung einlesen. Destruktiv nur, wenn man es tippt.

    `mode="merge"` ist die Vorgabe und tut, was das Kommando tut:
    `update_or_create`, nichts wird geloescht. Das ist der sichere Weg und der,
    den die Oberflaeche zuerst anbietet.

    `mode="replace"` loescht zuerst die Zeilen dieses Benutzers, in derselben
    Transaktion, und verlangt dafuer `confirm == <benutzername>` - einen
    **getippten** Benutzernamen, kein Haekchen. Hier vernichtet ein Fehlklick
    alles.

    Dass die Destruktivitaet im Protokoll steht und nicht nur in einem Dialog,
    ist Absicht: ein Dialog ist weg, sobald man geklickt hat.
    """
    if mode not in ("merge", "replace"):
        raise HttpError(400, tr("Unbekannter Modus. Erlaubt sind 'merge' und 'replace'."))

    if mode == "replace" and confirm != request.user.get_username():
        raise HttpError(
            400,
            tr("Zum Ersetzen muss der Benutzername getippt werden, damit ein "
               "Fehlklick nicht alles vernichtet."),
        )

    try:
        data, open_file, closer = _read_upload(file)
    except ValueError as error:
        raise HttpError(400, str(error))

    try:
        written = backup_io.restore_atomically(
            request.user, data, open_file, replace=(mode == "replace")
        )
    except ValueError as error:
        raise HttpError(400, str(error))
    finally:
        closer()

    return {
        "written": written,
        "mode": mode,
        "warnings": [],
        # Nach einem Import sind `design-theme`, `accent` und `theme` im
        # localStorage veraltet. Wer das uebersieht, legt das alte Design ueber
        # die importierten Daten - und das sieht aus, als waere der Import
        # fehlgeschlagen.
        "reload": True,
    }


def _check_backup_archive(archive):
    """
    Das Inhaltsverzeichnis pruefen, bevor ein Eintrag gelesen wird.

    Dieselbe Pruefung wie fuer Plugin-Pakete (`installer/manifest.py`) - Pfade,
    die aus dem Archiv herauszeigen, symbolische Verknuepfungen, unplausible
    Kompression -, mit den Grenzen einer Sicherung. Bis 0.7 lag sie gebaut am
    anderen Tor, und hier wurde das ZIP ungeprueft geoeffnet.

    Dazu: was sich entpackt, muss auf die Platte passen, auf die es geschrieben wird.
    """
    import shutil

    from django.conf import settings

    report = check_archive(
        archive,
        max_archive_bytes=None,
        max_unpacked_bytes=MAX_BACKUP_UNPACKED_BYTES,
        max_entries=MAX_BACKUP_ENTRIES,
        max_ratio=MAX_BACKUP_RATIO,
        was=tr("Die Sicherung"),
    )
    try:
        frei = shutil.disk_usage(settings.MEDIA_ROOT).free
    except OSError:
        frei = None
    if frei is not None and report.unpacked_bytes > frei:
        raise ManifestError(tr("Für diese Sicherung ist auf dem Server nicht genug Platz."))


def _read_upload(upload):
    """
    Die hochgeladene Datei als `(data, open_file, closer)`.

    Zwei Formen: eine JSON-Datei mit Data-URLs (Version 1, was der Browser
    schrieb) und ein ZIP mit `backup.json` plus `media/<pfad>` (Version 2). Beide
    enden hier in derselben Form, und `restore` sieht den Unterschied nicht.
    """
    head = upload.read(4)
    upload.seek(0)

    if head[:2] == b"PK":
        try:
            archive = zipfile.ZipFile(upload)
        except zipfile.BadZipFile:
            raise ValueError(tr("Die Datei sieht wie ein ZIP aus, ist aber keines."))
        try:
            _check_backup_archive(archive)
        except ManifestError as error:
            archive.close()
            raise ValueError(str(error))
        try:
            # `backup.json` wird ganz gelesen - dieselbe Grenze wie fuer eine JSON-Sicherung, nach der Angabe im ZIP
            # und beim Lesen (die Angabe koennte luegen).
            if archive.getinfo("backup.json").file_size > MAX_JSON_BACKUP_BYTES:
                archive.close()
                raise ValueError(tr("backup.json darf höchstens {mb} MB gross sein.", mb=MAX_JSON_BACKUP_BYTES // (1024 * 1024)))
            with archive.open("backup.json") as handle:
                raw = handle.read(MAX_JSON_BACKUP_BYTES + 1)
            if len(raw) > MAX_JSON_BACKUP_BYTES:
                archive.close()
                raise ValueError(tr("backup.json darf höchstens {mb} MB gross sein.", mb=MAX_JSON_BACKUP_BYTES // (1024 * 1024)))
            backup = json.loads(raw)
        except KeyError:
            archive.close()
            raise ValueError(tr("In dem ZIP fehlt backup.json."))
        except json.JSONDecodeError as error:
            archive.close()
            raise ValueError(tr("backup.json ist nicht gültig: {error}", error=error))

        backup_io.check_header(backup)

        def open_file(path: str) -> bytes | None:
            try:
                with archive.open(f"media/{path}") as handle:
                    return handle.read()
            except KeyError:
                return None

        return backup.get("data") or {}, open_file, archive.close

    # Eine JSON-Sicherung wird ganz in den Speicher gelesen - Data-URLs blaehen
    # um 4/3, eine grosse Datei hier ist ein Weg, den Server auszuhungern.
    if (upload.size or 0) > MAX_JSON_BACKUP_BYTES:
        raise ValueError(
            tr("Eine JSON-Sicherung darf höchstens {mb} MB gross sein. Grössere Sicherungen bitte als ZIP.", mb=MAX_JSON_BACKUP_BYTES // (1024 * 1024))
        )
    try:
        backup = json.load(upload)
    except json.JSONDecodeError as error:
        raise ValueError(tr("Keine gültige JSON-Datei: {error}", error=error))

    backup_io.check_header(backup)
    return (
        backup.get("data") or {},
        backup_io.files_from_data_urls(backup.get("files") or []),
        lambda: None,
    )
