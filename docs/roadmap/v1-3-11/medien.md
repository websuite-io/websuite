# Medien im Core

**Status:** ✅ gebaut (11.11.2026), Plan Fassung 2 nach der Prüfung mit dem Elephant-Goldfish Model ·
**Gehört zu:** [Core 1.3.11](index.md) · **Gebraucht von:** [Learn 0.1](../../module/learn/roadmap/v0-1/index.md)
(Bilder, Videos, Dateien in Lektionen), dem [Blockeditor](../v1-3-2/blockeditor.md) (`MediaAdapter`, die
Schnittstelle, über die der Editor hochlädt und Adressen bildet), später Skript (Aufnahmen) · **Entschieden am
11.11.2026:** Learn beginnt nicht mit einer eigenen Ablage, diese kommt zuerst.

Eine Ablage für Bilder, Video, Audio und Dateien in **Inhalten** (Blockdokumenten), die jedes Modul nutzen kann –
ohne dass der Core weiß, wem was gehört. Der Core speichert, erkennt den Typ, liefert aus und räumt auf; **wer lesen
und schreiben darf, sagt das Modul**, dem der Inhalt gehört.

## Ziel und Nicht-Ziele

**Ziel:** Ein Modul bindet den Blockeditor mit `media={coreMedia(ort)}` ein, meldet zwei Prüfungen an und ruft beim
Speichern `media.sync` – mehr muss es über Dateien nicht wissen. Hochladen prüft Rechte **vor** dem ersten gelesenen
Byte, Ausliefern lässt Video spulen, Aufräumen läuft auf jedem Weg des Löschens.

**Nicht-Ziele im ersten Wurf:**

- kein **Kopieren** zwischen Orten (eine Datei aus einer anderen Lektion wird abgelehnt: „bitte neu hochladen“) –
  kommt mit „Lektion duplizieren“;
- keine **Grenze für die ganze Installation** und keine Anzeige des belegten Platzes – später, wenn Speicher knapp
  wird; bis dahin feste Grenzen je Datei;
- keine S3-Ablage, keine Umwandlung von Video (HLS), keine Vorschaubilder, keine Mediathek;
- kein Umzug von Skript (eigener Punkt in dessen Roadmap) und von Gespräche (nutzt danach die Erkennung des Core);
- **kein Zugriff aus dem Kundenportal** und ohne Anmeldung (`/api/core-media` ist für Portal-Konten gesperrt,
  `portal_gate.py`) – Learn für Kunden wird eigens entschieden;
- Anhänge von Tickets, Projekten, Mail bleiben, wie sie sind (eigene Tabellen am Datensatz, eigene Typenliste).

## Was es schon gibt

| Baustein | Was er kann | Hier |
|---|---|---|
| `core/backend/platform/files.py` | Typ am Inhalt für Bilder und PDF (`detect`), sicherer Name (`safe_name`), Ausliefern mit `nosniff` und `sandbox`, im Betrieb über Caddy (`X-Accel-Redirect`) | genutzt; Video, Audio, WebVTT und `Range` kommen dazu – **als eigene Liste**, Anhänge ändern sich nicht |
| `modules/crm/extensions/gespraeche/backend/files.py` | Erkennung MP4/M4A (Marke nach `ftyp`), WebM, MP3, WebVTT; `serve_local` mit `Range` (206, 416) ohne Caddy | Erkennung und `Range` ziehen nach `files.py`, Gespräche nutzt danach die Fassung des Core |
| `core/backend/platform/uploads.py` | Größe der Anfrage vor dem Lesen | `check_request_size` gegen `Content-Length` |
| Caddy (`core/deploy/linux/Caddyfile.snippet`) | `/protected-media/` nur über Django, Byte-Ranges, `sandbox`; Wurzel `DATA_DIR/media` | unverändert |
| `module_gate.module_usable(user, modul)` | Modul an und für die Gruppen des Kontos frei | vor jeder Prüfung des Moduls |
| `connect_receiver(..., cleanup=True)` | Empfänger, der auch bei abgeschaltetem Modul aufräumt | Löschen der Medien eines endgültig gelöschten Datensatzes |
| `blockdoc.media_ids(doc)` | alle Kennungen in einem Dokument | Grundlage von `sync` |

## Begriffe

- **Ort** (im Code `place`): wem eine Datei gehört – ein Datensatz eines Moduls und, falls er mehrere Dokumente hat,
  welches. Form: `<modul>[.<erweiterung>].<art>:<kennung>`, etwa `learn.lesson:42`; höchstens 128 Zeichen, Kennung
  `[A-Za-z0-9_-]{1,64}`. Das **Modul wird aus dem Ort abgeleitet** (der längste angemeldete Name, wie bei Routern),
  nie vom Browser genannt.
- **Ein Ort hat seine lebenden Dokumente:** hat ein Datensatz Entwurf und veröffentlichte Fassung, gibt das Modul
  beim Speichern **beide** an `sync` (siehe unten) – so verschwindet nichts aus der veröffentlichten Lektion, weil
  der Entwurf es nicht mehr nennt.
- **Unbenutzt:** eine Datei, die kein lebendes Dokument ihres Orts nennt.

## Entschieden

| Frage | Entscheidung |
|---|---|
| Wer darf lesen und schreiben? | das Modul: `register_media_access(module, *, read, write)` mit `read(user, place) -> bool`, `write(user, place) -> bool`. Davor immer `module_usable(user, modul)`. Eine Ausnahme in `read`/`write` zählt als „nein“ und wird protokolliert |
| Wann wird zugeordnet? | **beim Hochladen** – der Ort steht in der Anfrage, der Core fragt `write`. Beim Speichern prüft `sync`, dass jede Kennung zu diesem Ort gehört |
| Neuer Datensatz ohne Ort | das Modul legt den Datensatz an, bevor der Editor `media` bekommt (Learn: „Neue Lektion“ legt sie an und öffnet dann den Editor) |
| Fremde Kennung im Dokument | `DataRuleError` mit **einem** Text für alle Fälle (unbekannt, fremder Ort, gelöscht, Modul aus): „Eine Datei gehört nicht zu diesem Inhalt – bitte neu hochladen.“ |
| Aufräumen | eigener Zeitplan des Core `core.media.cleanup` (täglich): unbenutzt seit **30 Tagen** (fest, `UNUSED_DAYS`) → weg; **nie gespeichert** seit 2 Tagen → weg. Nur Dateien eingeschalteter Module. **Nicht** über `register_retention` (dort ist die Frist einstellbar und löscht für `core` auch Dateien abgeschalteter Module) |
| Endgültig gelöscht | `register_media_access(..., model=Lesson, place_of=lambda row: f"learn.lesson:{row.pk}")` verbindet `post_delete` mit `connect_receiver(cleanup=True)`: geht der Datensatz endgültig (Papierkorb geleert, Kaskade, Frist, Demo zurücksetzen), gehen seine Medien – auch bei abgeschaltetem Modul. Der Papierkorb selbst (`deleted_at`) löscht nichts |
| Typen | erkannt an den ersten 64 Bytes: Bild (PNG, JPEG, GIF, WebP), PDF, Video (MP4, WebM, MOV vom iPhone), Audio (MP3, M4A, Ogg, WAV), Untertitel (WebVTT, `text/vtt; charset=utf-8`). **Jede Datei wird angenommen**; was keiner dieser Typen ist (auch SVG, HTML, HEIC), kommt nur als Download |
| Größen | Bild und Untertitel 20 MB, Video **500 MB**, alles andere 100 MB – feste Konstanten. Ein Video darf in Learn auch eingebettet sein (Blockeditor, Schritt 5) |
| Hochladen | `PUT /api/core-media?place=…&name=…` mit der Datei als **rohem Körper** (kein Formular): Django liest dann für CSRF nichts (Token im Header), die View prüft Anmeldung, Ort, `module_usable`, `write` und `Content-Length` **bevor** sie liest, und schreibt in Blöcken – nie die ganze Datei im Speicher |
| Ausliefern | `GET /api/core-media/<id>` (optional `?download=1`): `module_usable`, `read`, dann `files.serve` – im Betrieb Caddy mit Byte-Ranges, sonst `Range` in Django. `Cache-Control: private, no-cache` (nach Entzug des Rechts oder Abmelden nicht mehr aus dem Zwischenspeicher; Caddy antwortet günstig mit 304) |
| Kennung | `UUIDField(primary_key=True, default=uuid4)`; nach außen immer `.hex` (32 Zeichen, passt zu `blockdoc._ID`). Nicht erratbar, aber **keine Berechtigung** |
| Pfad | `/api/core-media` – `/api/media` gehört dem Skript-Modul (`register_router("/media", …, module="scripts")`), bis es umzieht |
| Berechtigung `media` | ein Modul aus dem Store braucht `media` in `permissions` von `module.json`; `register_media_access` lehnt ein installiertes Modul ohne sie ab |

## Daten

`core_media` (Label `core`, Migration `0036_media`), **nicht** in `platform_tables.TABLES` (kein Weg über `/api/db`):

| Feld | Was |
|---|---|
| `id` | UUID, Primärschlüssel |
| `module` | aus dem Ort abgeleitet (`learn`), mit Index |
| `place` | Ort, 128 Zeichen, Index `(module, place)` |
| `owner` | Konto, das hochgeladen hat – `on_delete=SET_NULL`, nur zur Anzeige, **nicht** für Rechte |
| `name` | `safe_name`, 255 Zeichen |
| `content_type` | aus der Erkennung, 100 Zeichen |
| `size` | `BigIntegerField` |
| `file` | `upload_to="core/%Y/%m/"`, Dateiname auf der Platte = Kennung (unter `MEDIA_ROOT` = `DATA_DIR/media`, X-Accel-Pfad `/protected-media/core/…`) |
| `created_at` | Zeitpunkt |
| `used_at`, `unused_since` | `used_at` gesetzt beim ersten `sync`, der sie nennt (sonst „nie gespeichert“); `unused_since` gesetzt, solange kein lebendes Dokument sie nennt, Index |

`post_delete` an `Media` löscht die Datei in `transaction.on_commit` (wie die Anhänge der Projekte).

## Ablauf

1. **Hochladen** – `PUT /api/core-media?place=learn.lesson:42&name=Plan.pdf`:
   Ort prüfen (Form, angemeldetes Modul) → `module_usable` → `write` → `Content-Length` gegen die größte Grenze →
   Körper in Blöcken in eine Datei unter `DATA_DIR` schreiben, höchstens Grenze + 1 Byte → Typ aus den ersten
   64 Bytes, Grenze des Typs → speichern (`Media.file.save(name, File(tmp))`, streamt), `unused_since` gesetzt →
   `201 { id, name, content_type, size }`.
2. **Speichern eines Dokuments** (im Modul, in seiner Transaktion):
   ```python
   doc = blockdoc.validate(payload.content)
   media.sync(request.user, f"learn.lesson:{lesson.id}", doc, published_doc)   # alle lebenden Dokumente des Orts
   ```
   `sync` sammelt die Kennungen aller Dokumente, prüft, dass jede zu diesem Ort gehört (sonst `DataRuleError`),
   setzt `used_at`/leert `unused_since` für genannte und setzt `unused_since` für die übrigen des Orts –
   **außer** ein Dokument enthält einen Block, den der Server nicht kennt (Modul oder Erweiterung aus): dann markiert
   `sync` nichts als unbenutzt, denn dessen Medien kennt er nicht. Das Dokument ändert sich nicht.
3. **Lesen** – `GET /api/core-media/<id>`: Kennung falsch geformt, unbekannt, Modul aus oder nicht frei, `read`
   nein → **dasselbe 404** (keine Kopfzeilen von `module_gate`, kein 403).
4. **Aufräumen** – Zeitplan täglich; endgültiges Löschen über den Empfänger; Deinstallieren eines Moduls löscht
   seine Zeilen (`module=…`) mit den Dateien.

| Fall | Status |
|---|---|
| Ort falsch geformt, leere Datei | 400 |
| kein `register_media_access` für das Modul des Orts, `write` nein | 403 |
| Modul aus oder nicht frei (beim Hochladen) | 404 |
| zu groß (vor oder beim Lesen) | 413 |
| API-Schlüssel nur zum Lesen, beim Hochladen | 403 (wie überall, `access.py`) |
| Erfolg | 201 `{ id, name, content_type, size }` |
| Lesen: jeder Fehler | 404 |

## Schnittstelle für Module

```python
# modules/learn/backend/apps.py, ready()
from core.backend.registry import register_media_access
register_media_access(
    "learn",
    read=can_read_lesson,          # (user, place) -> bool
    write=can_edit_lesson,         # (user, place) -> bool
    model=Lesson,                  # optional: endgültig gelöscht -> Medien weg
    place_of=lambda row: f"learn.lesson:{row.pk}",
)
```

- Doppelt angemeldet, `read`/`write` nicht aufrufbar, Name ohne Modul → `RegistryError` beim Start.
- Erweiterungen melden sich mit ihrem Namen an (`tickets.wissen`); ein Ort `tickets.wissen.article:7` gehört dann
  der Erweiterung, nicht dem Modul – „aus heißt aus“ gilt für sie eigens.
- **Regel für Python-Code:** ein Modul nennt nur eigene Orte; der Core kann das im selben Prozess nicht erzwingen,
  `test_layers.py` und das Review prüfen es.
- Hat ein Modul eine Tabelle für `/api/db` mit der Spalte des Dokuments, ist die Spalte dort **schreibgeschützt**
  – gespeichert wird nur über den Endpunkt des Moduls mit `validate` und `sync`.

Im Browser (`core/frontend/editor/media.ts`): `coreMedia(place)` baut den `MediaAdapter` mit `apiFetch` (CSRF im
Header): `upload(file)` → `PUT /api/core-media?place=…&name=…`, `url(id)` → `/api/core-media/<id>`. Learn schreibt
`<BlockEditor bind:doc media={coreMedia(place)} />` mit `place = "learn.lesson:" + lesson.id`.

## Sicherung

Je angemeldetem Modul ein Beitrag mit `module=<modul>` (Muster: Gespräche, `backup_io.py`) – so greift der Filter je
Modul der Sicherung (`backup.contributions`), und jede Datei zusätzlich nur mit `read(user, place)`. Reihenfolge nach
den Zeilen des Moduls (`order` 995). **Wiederherstellen** nimmt eine Datei nur wie `upload`: `module_usable`,
`write` am Ort, Erkennung, Grenzen; die Kennung bleibt, wenn sie frei ist – ist sie belegt, wird die Datei
übersprungen (dieselbe Datei). `clear` löscht nichts (Medien gehen mit ihrem Datensatz). Mit `file_stats` für die
Schätzung der Größe.

## Sicherheit

- **Ein Weg:** in `core_media` schreiben nur `media.upload` (auch von der Wiederherstellung genutzt) und
  `media.sync`. Künftige Wege (MCP, Import) nehmen dieselben Funktionen und prüfen die Grenze selbst.
- **Rechte vor dem Lesen:** `PUT` mit rohem Körper; ein Konto ohne `write` bringt den Server nicht dazu, Bytes zu
  schreiben.
- **Keine Seite unserer Adresse:** `nosniff`, `Content-Security-Policy: sandbox`, Typ nur aus der Erkennung, SVG und
  HTML nur als Download.
- **Keine Aufzählung:** jeder Fehler beim Lesen ist dasselbe 404; dieselbe Meldung in `sync`.
- **API-Schlüssel:** Lesen und Hochladen ja (Medien sind Inhalte, keine Geheimnisse); Schlüssel nur zum Lesen
  bekommen beim Hochladen 403. Vertrag (`test_security_contract.py`, Liste `TEAM`):
  `("PUT", "/api/core-media")` – „Eingabe zuerst; module_usable und write des Moduls, Grenze vor dem Lesen“;
  `("GET", "/api/core-media/{media_id}")` – „module_usable und read des Moduls, sonst dasselbe 404“. Kein Eintrag in
  `DOWNLOADS` nötig, solange nur `files.serve` ausliefert.
- **`core` nie im Betrieb:** einen Zugriff für den Core selbst gibt es nur bei `DEBUG` (Prüfseite), ein Test zeigt,
  dass er im Betrieb fehlt (`module_usable` ist für `core` immer wahr).

## Alternativen

| Weg | Warum nicht |
|---|---|
| Learn mit eigener Ablage, später umziehen | doppelte Arbeit, zwei Sicherheitsstellen (am 11.11.2026 verworfen) |
| Rechte an der Datei selbst | ein zweites Rechtesystem neben dem des Moduls; die Datei soll sehen, wer die Lektion sieht |
| Hochladen ohne Ort, zuordnen beim Speichern | jeder könnte Platz füllen, ohne irgendwo schreiben zu dürfen |
| `POST` mit Formular | Django liest für CSRF das ganze Formular, bevor Rechte geprüft sind – bis zur größten Grenze |
| Kopieren fremder Dateien beim Speichern | für Learn 0.1 nicht nötig; synchron in der Transaktion teuer (Video), bei Rollback bleiben Dateien liegen. Später mit „duplizieren“, dann vor der Transaktion |
| `register_retention` zum Aufräumen | Frist einstellbar und abschaltbar; für `core` eingetragen, löschte es auch Dateien abgeschalteter Module; löscht nur Zeilen |

## Risiken

| Risiko | Gegenmittel |
|---|---|
| Ein Modul vergisst `sync` beim Speichern | Dateien bleiben „nie gespeichert“ und verschwinden nach 2 Tagen – der Test je Modul (Inhalt mit Bild übersteht Speichern, Laden und das Aufräumen) fällt sofort |
| Ein Modul vergisst `model`/`place_of` | Medien endgültig gelöschter Datensätze bleiben „benutzt“ – Test je Modul: Datensatz endgültig löschen, Medien weg |
| Lange Uploads belegen Worker (gunicorn: 3 × 4 Plätze, 120 s) | Grenze Video 500 MB; Hinweis in der Doku; bei Bedarf eigene Zeitgrenze für den Pfad |
| `read` des Moduls ist langsam (jedes Bild, jede Range eines Videos) | Prüfungen über Index; der Browser fragt mit `no-cache` nur nach, Caddy antwortet 304 |
| Ohne Caddy (Entwicklung, Container) | `Range` in `files.serve` aus Gespräche übernommen |

## Dateien

| Datei | Neu/geändert | Was |
|---|---|---|
| `core/backend/platform/media.py`, `test_media.py` | neu | `upload`, `sync`, `serve`, Aufräumen, Router |
| `core/backend/platform/models.py`, `migrations/0036_media.py` | geändert, neu | `Media` |
| `core/backend/platform/files.py`, `test_files.py` | geändert | `MEDIA`-Typen (eigene Liste), `HEAD_BYTES` 64 für Medien, `serve(..., request=None, shown=…)` mit `Range` |
| `modules/crm/extensions/gespraeche/backend/files.py` | geändert | nutzt Erkennung und `Range` des Core |
| `core/backend/platform/api.py`, `apps.py` | geändert | Router `/core-media`, Zeitplan, Sicherungsbeiträge |
| `core/backend/registry/__init__.py` | geändert | `register_media_access`, `MEDIA_ACCESS` |
| `core/backend/platform/test_security_contract.py` | geändert | zwei Einträge in `TEAM` |
| `core/frontend/editor/media.ts` | geändert | `coreMedia(place)` |
| `core/frontend/editor/EditorTestPage.svelte` | geändert | „echte Ablage“ nur in der Entwicklung (Ort je Konto) |
| `core/frontend/i18n/messages/`, Meldungen des Backends | geändert | Fehlertexte, Name des Zeitplans |
| `docs/backend/medien.md` | neu | Einbinden für Entwickler; in `core/mkdocs.yml` und `products/websuite/mkdocs.yml`, verlinkt aus `docs/backend/datenmodell.md` („Dateien“) |

## Schritte

| # | Schritt | Prüfpunkt | Aufwand | Status |
|---|---|---|---|---|
| 1 | `files.py`: Typen und `Range` aus Gespräche in den Core (Gespräche umgestellt); `Media`, `register_media_access`, `PUT`/`GET /api/core-media` | `test_files.py`: jeder Typ, SVG als Download, Range 206/416/mehrere; `test_media.py`: Rechte vor dem Lesen, 413, 403, gleiches 404 (fremd, unbekannt, aus, nicht frei), Schlüssel nur Lesen, `?download=1`, X-Accel | 1½ Tage | ✅ |
| 2a | `sync`, endgültiges Löschen über `post_delete`, Zeitplan, Deinstallieren | `test_media.py`: zuordnen, fremde Kennung, mehrere Dokumente, unbekannte Blöcke, 29/31 Tage (verschobene Uhr), nie gespeichert, Modul aus, Kaskade | 1 Tag | ✅ |
| 2b | Sicherung und Wiederherstellung | `test_media.py`: Filter nach `read`, Wiederherstellen ohne Überschreiben, `write` nötig | ½ Tag | ✅ |
| 3 | `coreMedia`, Prüfseite mit echter Ablage, Doku | Browsertest: Bild hochladen, neu laden, Video spulen (Range); `core` im Betrieb ohne Zugriff | ½–1 Tag | ✅ |
| | **Zusammen** | | **≈ 3½–4 Tage** | |

**Erledigt:** 11.11.2026 – `core/backend/platform/media.py` (Hochladen per `PUT` mit Rechten vor dem Lesen, gleiches
404, `sync`, `drop`, Zeitplan `core.media.cleanup`, `MediaBackup` je Modul), `core_media` (Migration `0036`),
`register_media_access` in der Registry, Typen und `Range` in `files.py` (Gespräche nutzt sie), `manage.py
medien_entfernen` beim Deinstallieren, `coreMedia(ort)` im Browser, Prüfseite `/dev/editor` mit echter Ablage,
Doku [Medien](../../backend/medien.md). Offen: die Prüfung am iPhone (MOV spulen) von Hand; die Berechtigung `media`
aus `module.json` prüft `register_media_access` noch nicht – kommt mit dem ersten Modul aus dem Store, das Medien nutzt.

## Abnahme

- Ein Bild in die Prüfseite ziehen, neu laden: es ist da; ein anderes Konto ohne `read` bekommt 404.
- Ein Video lässt sich spulen (automatisch geprüft über `Range`; am iPhone von Hand, auch MOV).
- Eine HTML- oder SVG-Datei kommt nur als Download mit `sandbox`.
- Ein Konto ohne `write` lädt nichts hoch, und der Server liest dabei den Körper nicht.
- Aus dem Dokument entfernt und 30 Tage später: weg; nie gespeichert: nach 2 Tagen weg; Datensatz endgültig
  gelöscht: sofort weg, auch bei abgeschaltetem Modul; im Papierkorb: bleibt.
- Modul aus: keine Auslieferung, kein Hochladen, die 30-Tage-Frist ruht.
