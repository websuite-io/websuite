# Medien

Bilder, Video, Audio und Dateien in **Inhalten** – etwa in einem Dokument des [Blockeditors](../frontend/blockeditor.md)
– legt jedes Modul in der Ablage des Core ab ([`core/backend/platform/media.py`](../../core/backend/platform/media.py)).
Der Core speichert, erkennt den Typ, liefert aus und räumt auf; **wer lesen und schreiben darf, sagt das Modul**. Plan
und Begründung: [Roadmap – Medien im Core](../roadmap/v1-3-11/medien.md). Anhänge an Datensätzen (Tickets, Projekte,
Mail) haben weiter eigene Tabellen.

## Begriffe

- **Ort** (im Code `place`): wem eine Datei gehört – `<modul>[.<erweiterung>].<art>:<kennung>`, etwa
  `learn.lesson:42`, höchstens 128 Zeichen. Das Modul wird aus dem Ort abgeleitet, nie vom Browser genannt.
- **Kennung** einer Datei: 32 Hexzeichen (UUID). Sie steht im Dokument (`attrs.media`), ist aber **keine
  Berechtigung** – jede Anfrage fragt das Modul.

## Einbinden

**Am Server**, in `ready()`:

```python
from core.backend.registry import register_media_access

register_media_access(
    "learn",
    read=can_read_lesson,      # (user, place) -> bool
    write=can_edit_lesson,     # (user, place) -> bool
    model=Lesson,              # endgültig gelöscht -> Medien weg (auch bei abgeschaltetem Modul)
    place_of=lambda row: f"learn.lesson:{row.pk}",
)
```

Beim **Speichern** eines Dokuments, in derselben Transaktion:

```python
from core.backend.platform import blockdoc, media

doc = blockdoc.validate(payload.content)
media.sync(request.user, f"learn.lesson:{lesson.pk}", doc, lesson.published)   # alle lebenden Dokumente des Orts
```

`sync` lehnt Kennungen anderer Orte ab (`DataRuleError`, bitte neu hochladen) und merkt sich, welche Dateien kein
Dokument mehr nennt. Gibt das Modul Entwurf und veröffentlichte Fassung mit, verschwindet nichts aus der
veröffentlichten, nur weil der Entwurf es nicht mehr nennt.

**Im Browser:**

```svelte
<BlockEditor bind:doc media={coreMedia(`learn.lesson:${lesson.id}`)} />
```

Ein neuer Datensatz wird angelegt, bevor der Editor `media` bekommt – ohne Ort kein Hochladen.

## Was der Core tut

| | |
|---|---|
| **Hochladen** | `PUT /api/core-media?place=…&name=…`, die Datei als Körper. Ort, `module_usable`, `write` und Länge werden geprüft, bevor ein Byte gelesen wird; gelesen wird in Blöcken |
| **Typ** | an den ersten 64 Bytes (`files.detect_media`): Bild (PNG, JPEG, GIF, WebP), PDF, Video (MP4, WebM, MOV), Audio (MP3, M4A, Ogg, WAV), WebVTT. Alles andere, auch SVG und HTML, nur als Download |
| **Grenzen** | Bild und Untertitel 20 MB, Video 500 MB, sonst 100 MB |
| **Ausliefern** | `GET /api/core-media/<id>` – `module_usable` und `read`, sonst immer dasselbe 404. `nosniff`, `sandbox`, `private, no-cache`; im Betrieb Caddy mit Byte-Ranges, ohne Caddy `Range` in Django |
| **Aufräumen** | täglich (`core.media.cleanup`): unbenutzt seit 30 Tagen, nie gespeichert seit 2 Tagen; ruht, solange das Modul aus ist |
| **Löschen** | mit dem Datensatz (über `model`/`place_of`, nicht beim Verschieben in den Papierkorb); beim Deinstallieren mit „Tabellen löschen“ alle des Moduls (`manage.py medien_entfernen <modul>`) |
| **Sicherung** | je Modul ein Beitrag: hinaus nur Dateien, die das Konto lesen darf; herein nur wie beim Hochladen (`write`, Typ, Grenzen), die Kennung bleibt |

Mit API-Schlüssel geht beides (Medien sind Inhalte); ein Schlüssel nur zum Lesen bekommt beim Hochladen 403. Aus dem
Kundenportal gibt es keinen Zugriff.

## Prüfen

- `.venv/bin/pytest core/backend/platform/test_media.py core/backend/platform/test_files.py`
- `npm run test:browser -- --nur core` – die Prüfseite `/dev/editor` nutzt die echte Ablage (Ort `core.dev:<konto>`,
  nur bei `DEBUG`).
