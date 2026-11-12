# Learn 0.1 – Bauplan

**Status:** ✅ gebaut (11.11.2026); Plan Fassung 2 (11.11.2026) – nach der Prüfung mit dem Elephant-Goldfish Model überarbeitet ·
**Gehört zu:** [Learn 0.1](index.md) · **Braucht:** den Core mit [Blockeditor](../../../../roadmap/v1-3-2/blockeditor.md)
(Schritte 1–4 ✅) und [Medien im Core](../../../../roadmap/v1-3-11/medien.md) (✅) – beides liegt im Code des Core
(`core/core.json` 1.3.2) und erscheint mit dessen nächster Freigabe; Learn wird im selben Repository ausgeliefert.
**Entschieden am 11.11.2026:** Gliederung Akademie → Kurs → Modul → Lektion, Freigabe je Kurs an Gruppen, Medien im
Core.

Wie das MVP aus [Learn 0.1](index.md) gebaut wird: Daten, Rechte, API, Seiten, Schritte. Was Learn insgesamt werden
soll, steht auf der [Seite des Moduls](../../index.md).

**Begriffe:** *Learn* ist das Modul der WebSuite; ein *Modul* (im Code `LearnModule`) ist immer ein Kapitel eines
Kurses. *Stufe* ist eine der vier Ebenen. *Status* ist Entwurf oder veröffentlicht; die *Fassung des Servers* ist der
gespeicherte Inhalt mit seiner `revision`.

## Ziel und Nicht-Ziele

**Ziel (aus der Definition of Done):** Ein Autor legt eine Akademie mit Kursen, Modulen und Lektionen an, ordnet sie
durch Ziehen, schreibt Lektionen im Blockeditor (mit `/` und Palette, Bild, hochgeladenes Video, Datei) und
veröffentlicht sie. Lernende sehen nur veröffentlichte Lektionen der Kurse, die für ihre Gruppen freigegeben sind,
arbeiten sie durch und haken sie ab. Der Inhalt übersteht ein Neuladen, Fehler und Konflikte beim Speichern werden
verständlich gemeldet.

**Nicht-Ziele in 0.1:**

- **eingebettetes Video** (YouTube, Vimeo) – kommt mit Blockeditor Schritt 5 in Learn 0.2; die Definition of Done in
  [Learn 0.1](index.md) ist entsprechend angepasst;
- Verschieben zwischen Kursen (nur innerhalb eines Kurses), Lektion duplizieren (braucht Kopieren von Medien);
- Quiz und eigene Blöcke, Wissensdatenbank, Volltext (0.2/0.3), veröffentlichen zu einem Zeitpunkt, getrennte
  veröffentlichte Fassung, Zertifikate, Kundenportal, Import aus Frappe;
- eine Sicht für Administratoren auf alle Kurse (siehe Rechte).

## Entschieden

| Frage | Entscheidung |
|---|---|
| Wer sieht einen Kurs? | **Teilen mit Gruppen des Core** (`core.Share`): `learn_course` ist `sharable`, `learn_module` und `learn_lesson` hängen direkt am Kurs (`shared_with="course"`). Freigabe **lesen** = lernen, **bearbeiten** = mitschreiben. Kein eigenes Rechtesystem |
| Besitzer | Kurs, Modul und Lektion sind `Owned` (UUID, `user`); `user` von Modul und Lektion ist **immer der Besitzer des Kurses** – `/api/learn` setzt ihn beim Anlegen (ein Mitschreiber legt also im Kurs des Besitzers an, die Zeile fehlt nach Ende der Freigabe nicht in dessen Sicherung). `updated_by` ist ein eigenes Feld |
| Wer legt an? | Akademien und Kurse: wer das Recht **`learn.author`** hat (`register_right`). Module und Lektionen: wer den Kurs bearbeiten darf (Besitzer oder Freigabe „bearbeiten“) – ein Mitschreiber braucht `learn.author` nicht |
| Administratoren | wie überall im Core: sie sehen eigene und geteilte Kurse; teilen und löschen darf nur der Besitzer. Haben alle Rechte, also auch `learn.author` |
| `/api/db` | alle Learn-Tabellen mit `read_right="learn.author"` – ohne das Recht ist auf **jedem** Weg ab `base_queryset` (`/api/db`, Suche, MCP, Export, Verlauf) nichts zu sehen; Lernende lesen nur über `/api/learn/`. Spalten außer `title`/`summary` sind `readonly`. `learn_progress` steht nicht in `/api/db` |
| Status | je Lektion `draft`/`published` und **ein** Inhalt; Veröffentlichen verlangt Alt-Text an jedem Bild (`DataRuleError`, der Editor zeigt den Block). Änderungen an einer veröffentlichten Lektion sind nach dem Speichern sofort sichtbar – **hingenommen** für 0.1 (siehe Risiken) |
| Inhalt | JSON des Blockeditors in `learn_lesson.content`; gespeichert nur über `PUT /api/learn/lessons/<id>/content` (siehe API) mit `blockdoc.validate` und `media.sync` |
| Reihenfolge | `position` ohne Unique-Constraint, sortiert nach (`position`, `created_at`); `move` sperrt die Elternzeile (`select_for_update`) und schreibt die Positionen der Geschwister lückenlos neu. Was aus dem Papierkorb zurückkommt, steht am Ende (Empfänger auf `restored`) |
| Papierkorb | `trash=True`, Modelle erben `Trashable`; `LearnCourse.TRASH_WITH = ("modules", "lessons")`, `LearnModule.TRASH_WITH = ("lessons",)` – eine Stufe genügt, weil beide direkt am Kurs hängen. `access.py` und die Medienprüfung schließen Lektionen aus, deren Modul oder Kurs im Papierkorb liegt. Kein Verlauf je Feld in 0.1 |
| Medien | Ablage des Core, Ort `learn.lesson:<id>` (Helfer `lesson_place(id)` / `lessonPlace(id)`); `register_media_access("learn", read=access.media_read, write=access.media_write, model=LearnLesson, place_of=lambda row: lesson_place(row.pk))`. Medien gehen beim **endgültigen** Löschen (Papierkorb leeren, Frist) mit, nicht beim Verschieben in den Papierkorb |
| Fortschritt | `learn_progress` (Konto, Lektion, `done_at`), eindeutig je Konto und Lektion; nur über `/api/learn/`. Fortschritt zu zurückgezogenen oder gelöschten Lektionen bleibt, zählt aber nicht |
| Eigene API statt `/api/db` für Änderungen | Reihenfolge, Besitzer der Kinder, Papierkorb über Stufen, Alt-Text-Prüfung und Inhalt mit `validate`/`sync` brauchen eigene Endpunkte; `/api/db` bleibt für Papierkorb, Sicherung und Lesen durch Autoren |

## Daten

| Tabelle | Felder | Papierkorb |
|---|---|---|
| `learn_academy` | `id` UUID, `title` (200), `position`, `created_by` (FK, `SET_NULL`) – kein Besitzer, `scope="shared"` | nein |
| `learn_course` | `Owned` (`id` UUID, `user`, `created_at`), `academy` (FK `PROTECT`), `title` (200), `summary` (500), `position` | ja |
| `learn_module` | `Owned`, `course` (FK `CASCADE`), `title` (200), `position` | ja |
| `learn_lesson` | `Owned`, `course` (FK `CASCADE`, vom Server = Kurs des Moduls), `module` (FK `CASCADE`), `title` (200), `summary` (500), `status` (`draft`/`published`), `position`, `content` (JSON), `revision` (Ganzzahl, ab 1), `updated_at`, `updated_by` (FK `SET_NULL`) | ja |
| `learn_progress` | `id`, `user` (FK `CASCADE`), `lesson` (FK `CASCADE`), `done_at`; eindeutig (`user`, `lesson`) | nein |

**Konto gelöscht:** Kurse des Kontos gehen mit (`Owned.user` ist `CASCADE`) – vorher Besitz übertragen (Risiken).
Eine Akademie wird nur gelöscht, wenn sie keinen Kurs mehr hat, auch keinen im Papierkorb (sonst 409).

## Rechte im Einzelnen

- **sichtbar (Kurs)** = eigener Kurs oder Freigabe für eine Gruppe des Kontos (`sharing.condition`), nicht im Papierkorb.
- **bearbeitbar (Kurs)** = eigener Kurs oder Freigabe „bearbeiten“.
- **sichtbar (Lektion)** = Kurs sichtbar und (veröffentlicht oder Kurs bearbeitbar), Modul und Kurs nicht im Papierkorb.
- **sichtbar (Modul)** = Kurs bearbeitbar, oder Kurs sichtbar und mindestens eine veröffentlichte Lektion darin.
- **sichtbar (Akademie)** = mindestens ein sichtbarer Kurs darin, oder `learn.author`.
- Learn selbst muss für die Gruppe freigegeben sein (Einstellungen → Module), sonst ist alles 404.

| Wer | Akademie | Kurs | Modul, Lektion | Fortschritt |
|---|---|---|---|---|
| `learn.author` (auch Administratoren) | anlegen, umbenennen, löschen (leer) | anlegen; bearbeitbare ändern; **eigene** löschen und teilen | in bearbeitbaren Kursen alles | eigener |
| Mitschreiber (Freigabe „bearbeiten“) | sehen | ändern, nicht löschen, nicht teilen | alles | eigener |
| Lernender (Freigabe „lesen“) | sehen | sehen | veröffentlichte sehen | eigener |
| ohne Freigabe | – | – | – | – |

**Antworten:** fehlt `learn.author` beim Anlegen einer Akademie oder eines Kurses → 403; unsichtbar → 404; sichtbar,
aber nur „lesen“, bei einem Schreibzugriff → 404. Jede Frage hat **eine** Funktion in `access.py`
(`courses_visible`, `courses_editable`, `lessons_visible`, `media_read`, `media_write`), die API und Medien nutzen.

**Teilen:** über den Dialog des Core (`shares_api`) – nur der Besitzer, nur mit Sitzung; wer kein Administrator ist,
gibt nur für Gruppen frei, in denen er selbst ist (Risiken).

## API (`/api/learn/`, Router des Moduls)

| Endpunkt | Was | Wer |
|---|---|---|
| `GET /academies` | sichtbare Akademien mit sichtbaren Kursen, Zahl der veröffentlichten Lektionen und eigenem Fortschritt | angemeldet |
| `POST /academies`, `PATCH /academies/<id>`, `DELETE /academies/<id>` | anlegen, umbenennen, löschen (leer, sonst 409) | `learn.author` |
| `POST /courses` | `{ academy, title }` | `learn.author` |
| `PATCH /courses/<id>` | Titel, Kurztext | bearbeitbar |
| `DELETE /courses/<id>` | in den Papierkorb (mit Modulen und Lektionen) | Besitzer |
| `GET /courses/<id>/tree` | Module und Lektionen ohne Inhalt, Status, eigener Fortschritt – Lernende nur Sichtbares | sichtbar |
| `POST /modules`, `POST /lessons` | `{ course \| module, title }` – Besitzer = Kursbesitzer | bearbeitbar |
| `PATCH/DELETE /modules/<id>`, `/lessons/<id>` | Titel, Kurztext, Status; in den Papierkorb | bearbeitbar |
| `POST /courses/<id>/move`, `/modules/<id>/move`, `/lessons/<id>/move` | `{ index }`, bei Lektionen auch `{ module }` (desselben Kurses); `index` zählt nach dem Entfernen, auf 0..n geklemmt; Antwort: neue Reihenfolge der Geschwister | bearbeitbar (Kurse: `learn.author`) |
| `GET /lessons/<id>` | Lektion mit Inhalt, `revision`, vorige/nächste Lektion im Kurs und voriges/nächstes Modul (nur sichtbare) | sichtbar |
| `PUT /lessons/<id>/content` | `{ content, revision }` – siehe unten | bearbeitbar |
| `PUT/DELETE /lessons/<id>/progress` | abhaken, zurücknehmen; idempotent, 204 | sichtbar |

**Inhalt speichern** (in `transaction.atomic()`): `doc = blockdoc.validate(content)`; dann
`filter(pk=id, revision=r).update(content=doc, revision=r+1, updated_at=…, updated_by=…)`; ändert das keine Zeile →
**409** mit `{ content, revision, updated_at, updated_by_name }`; sonst `media.sync(user, lesson_place(id), doc)`. Ein
`DataRuleError` (zu groß, fremde Datei) → 400 mit dem Satz. Titel, Kurztext und Status ändern `revision` nicht.

Alle Routen mit Grund in `TEAM` (`products/websuite/security_contract.py`); nichts in `ANONYMOUS`, Router nicht
`session_only`.

## Seiten

`AppSidebarLayout` (`modules/learn/routes/+layout.svelte`), Seitenleiste mit den sichtbaren Akademien und ihren
Kursen. Texte über `messages` in `register()`. Löschen immer mit Rückfrage (Dialog).

| Adresse | Was |
|---|---|
| `/learn` | Akademien mit ihren Kursen als Karten, Fortschritt je Kurs; leer: Hinweis „Noch keine Kurse für dich“. Autoren: primärer Knopf „Neuer Kurs“ (mit Wahl der Akademie), „Neue Akademie“ im Menü |
| `/learn/kurs/<id>` | **Autoren:** Kurs-Manager – je Modul eine Liste der Lektionen, Ziehen mit Maus, Alt + Pfeil und Knöpfen am Handy (`design/reorder.ts`, je Liste), „Verschieben nach …“-Menü für Lektionen in ein anderes Modul, Status als Punkt mit Tooltip, Teilen (Dialog des Core), Suche (filtert Titel). **Lernende:** dieselbe Seite als Inhaltsverzeichnis mit Haken, ohne Bearbeiten |
| `/learn/lektion/<id>/bearbeiten` | **Editor** (Lernende: 404): Titel, Kurztext, `BlockEditor` und `BlockPalette` mit `coreMedia(lessonPlace(id))` und derselben Liste `blocks` (Text, Überschriften, Listen, Checkliste, Zitat, Hinweis, Trennlinie, Knopf, Bild, Video, Audio, Datei); die Palette rechts, am Handy als Sheet. Status mit „Veröffentlichen“; Speicherstand als Punkt („Gespeichert“, „Speichert …“, „Nicht gespeichert“) |
| `/learn/lektion/<id>` | **Lernen** nach dem [Wireframe](../../index.md#lektion-lernen): Inhalt links (`BlockView` mit `media`), rechts das Modul mit Lektionskarten (Vorschaubild = erstes Bild der Lektion, sonst Platzhalter), voriges/nächstes Modul, „Als erledigt markieren“; am Handy darunter |

**Automatisch speichern:** 1,5 s nach der letzten Änderung, höchstens ein Speichern gleichzeitig; vor einem Wechsel
der Seite (`beforeNavigate`) wird gewartet; beim Schließen (`pagehide`) `fetch(…, { keepalive: true })` mit
`X-CSRFToken`, wenn das Dokument unter 60 KB ist, sonst Rückfrage über `beforeunload`. Bei **409** ein Dialog:
„Meine Fassung behalten“ (erneutes `PUT` mit der `revision` des Servers – überschreibt bewusst) oder „Neu laden“
(verwirft die lokale Fassung). Bei **400** ein Toast mit dem Satz des Servers, die lokale Fassung bleibt. Das Muster
liegt heute im Desktop-Modul (`Saver`); Learn bekommt eine eigene kleine Fassung (`frontend/lib/saver.ts`) – ein
gemeinsamer Baustein wird ein Punkt in der Core-Roadmap, wenn ein drittes Modul es braucht.

## Sicherung

Je Konto die eigenen Kurse mit Modulen und Lektionen, ihre Akademien und der eigene Fortschritt (`backup_io.py`,
Muster `modules/leistungen/backend/backup_io.py`). Beim Einspielen: `content` mit `blockdoc.validate` (ohne `sync` –
die Medien kommen danach, `MediaBackup` hat `order` 995), `revision = 1`; belegte Positionen ans Ende; Akademien
anlegen, wenn sie fehlen; Fortschritt nur zu vorhandenen Lektionen. `restore_checked=("content", "position",
"status", "revision")`. Die Medien sichert der Core (`register_media_access` meldet ihren Beitrag an).
`backupLabels` in `register()`.

## Sicherheit

- Jede Antwort, jedes Medium über dieselben Funktionen in `access.py`; auf `/api/db` und allen Wegen ab
  `base_queryset` sieht nur `learn.author` etwas (`read_right`).
- Inhalt nur über `validate` + `sync`; `content`, `status`, `position`, Eltern-Spalten in `/api/db` schreibgeschützt.
- Kein HTML: Inhalt nur als Blockdokument, gezeichnet von `BlockView`.

## Erweiterungen

0.1 hat keine: Gliederung, Editor, Lernen, Status und Fortschritt sind der Kern, Teilen ist der Core. Später als
Erweiterung (`modules/learn/extensions/<name>/`): `learn.quiz` (eigener Block), `learn.zertifikate`,
`learn.statistik`, `learn.frappe` (Import), je Wissensquelle eine (BookStack, Nextcloud, ERPNext, Helpdesk, Forgejo).
Plätze (`<Contributions>`), `settingsHref` und `<ModuleExtensions module="learn" />` kommen mit der ersten davon.

## Alternativen

| Weg | Warum nicht |
|---|---|
| Eigene Tabelle für Kursfreigaben | zweites Rechtesystem neben `core.Share` (CLAUDE.md) |
| Lektion nur am Modul (`shared_with="module__course"`) | Besitzer der Kinder und Papierkorb gingen nur über zwei Stufen; mit `course` an der Lektion reicht eine |
| Getrennte veröffentlichte Fassung je Lektion | doppelte Inhalte und Medienpflege – für 0.1 nicht nötig; `media.sync` nimmt später beide Dokumente |
| Gliederung über `/api/db` | Reihenfolge, Besitzer der Kinder, Papierkorb über Stufen, Alt-Text-Prüfung, Inhalt mit `validate`/`sync` |
| Sicht für Administratoren auf alle Kurse | wäre eine Ausnahme nur in Learn, `/api/db`, Papierkorb und Teilen sähen anders – bei Bedarf ein Punkt in der Core-Roadmap |
| Unique-Constraint auf `position` | scheitert an Papierkorb (Zeilen behalten Werte) und Umnummerieren unter SQLite |

## Risiken

| Risiko | Gegenmittel |
|---|---|
| Lernende sehen Zwischenstände einer veröffentlichten Lektion (Autospeichern) | hingenommen in 0.1; größere Änderungen: Lektion zurück in den Entwurf. Eine getrennte Fassung kommt, wenn sie gebraucht wird |
| Autoren geben nur für eigene Gruppen frei | Autoren gehören in die Gruppen ihrer Lernenden, sonst teilt ein Administrator seine eigenen Kurse; steht in der Hilfe |
| Konto eines Kursbesitzers wird gelöscht | Kurse gehen mit (`CASCADE`) – vorher Besitz übertragen; steht in der Hilfe |
| Autospeichern erzeugt viele Speicherungen | 1,5 s Pause, nur bei Änderung; `sync` braucht wenige Abfragen |

## Dateien

| Datei | Neu/geändert | Was |
|---|---|---|
| `modules/learn/module.json` | neu | `label`, `label_en`, `version` 0.1.0, `stage: beta`, `kind: app`, `requires_core` wie die übrigen Module, `permissions: ["db", "media"]`, `npm_dependencies` (`@lucide/svelte`, `svelte-sonner`), `a11y_pages` |
| `modules/learn/backend/` | neu | `__init__.py`, `apps.py`, `models.py`, `migrations/0001_initial.py`, `tables.py`, `access.py`, `api.py`, `backup_io.py`, `messages.py`, Tests `test_access.py`, `test_api.py`, `test_content.py`, `test_backup.py` |
| `modules/learn/frontend/` | neu | `module.ts`, `messages.ts`, `api.ts`, `lib/saver.ts`, `lib/place.ts`, Seiten, Komponenten, `learn.browser.mjs` |
| `modules/learn/routes/` | neu | `+layout.svelte`, `+page.svelte`, `kurs/[id]/`, `lektion/[id]/`, `lektion/[id]/bearbeiten/` |
| `products/websuite/product.json`, `security_contract.py` | geändert | Learn eingetragen, Routen in `TEAM` |
| `docs/module/learn/` | geändert, neu | `index.md` (Aktuelle Version), `hilfe.md`, Roadmap |
| `docs/konzept/sicherheit.md` | geändert | „Teilen einzelner Zeilen gibt es nicht“ ist seit Core 1.3.8 veraltet |

## Schritte

| # | Schritt | Prüfpunkt | Aufwand | Status |
|---|---|---|---|---|
| 1 | Modul, Tabellen, `access.py`, API der Gliederung (anlegen, ändern, verschieben, Papierkorb), Recht `learn.author`, Sicherheitsvertrag | `test_access.py`: jede Zeile der Matrix, `/api/db` ohne Recht leer, Freigabe entzogen; `test_api.py`: Positionen, Verschieben in ein anderes Modul, Papierkorb über Stufen, Wiederherstellen ans Ende, Akademie nur leer löschen, Learn aus = 404 | 2½ Tage | ✅ |
| 2 | Inhalt: `GET lesson`, `PUT content` mit Revision, `validate`, `sync`, Medienzugriff, Alt-Text beim Veröffentlichen, Fortschritt | `test_content.py`: 409 mit Fassung des Servers, 400 bei fremder Datei, Lernender sieht Entwurf und dessen Medien nicht (404), Medien gehen beim endgültigen Löschen, Kurs im Papierkorb → Lektion und Medien 404, Fortschritt idempotent | 1½ Tage | ✅ |
| 3 | Seiten: Übersicht, Kurs-Manager mit Ziehen je Liste, Editor mit Palette, Autospeichern und 409-Dialog | `learn.browser.mjs`: anlegen, ordnen, schreiben, Bild hochladen, neu laden, 409 zwischen zwei Fenstern | 3 Tage | ✅ |
| 4 | Lernen nach Wireframe, Fortschritt, Sicherung, Texte DE/EN, Hilfe-Doku | `learn.browser.mjs` als Lernender (nur Veröffentlichtes, Navigation, Haken); `test_backup.py` hin und zurück; Fotos hell/dunkel 390/1280 | 2 Tage | ✅ |
| | **Zusammen** | | **≈ 9 Tage** | |

**Erledigt:** Schritt 1 (11.11.2026) – `modules/learn/` mit Tabellen (`learn_academy`, `learn_course`,
`learn_module`, `learn_lesson`, `learn_progress`), `access.py`, `/api/learn/` für die Gliederung (anlegen, ändern,
verschieben, Papierkorb über Stufen, zurück ans Ende), Recht `learn.author`, Medienzugriff, Sicherheitsvertrag,
`/api/db` nur mit `learn.author`; Tests `test_access.py` (Rechte-Matrix, Freigabe entzogen, Positionen, Papierkorb).
Dazu eine erste Übersicht unter `/learn` (Akademien und Kurse, ohne Bearbeiten).

**Erledigt:** Schritt 2 (11.11.2026) – `GET /lessons/<id>` mit Nachbarn über Module hinweg, `PUT …/content` atomar
mit Revision (409 mit der Fassung des Servers und wer gespeichert hat), `blockdoc.validate` und `media.sync` in einer
Transaktion, Fortschritt (`PUT`/`DELETE …/progress`, idempotent); Tests `test_content.py` (Konflikt, böser Inhalt,
fremde Datei, Medien für Lernende nur veröffentlicht, Medien erst beim endgültigen Löschen, Fortschritt, Navigation).

**Erledigt:** Schritt 3 (11.11.2026) – Seitenleiste mit Akademien und Kursen (Kurse ordnen durch Ziehen), Übersicht
mit „Neuer Kurs“/„Neue Akademie“, Kurs-Manager (Module und Lektionen, Ziehen, Alt + Pfeil, Knöpfe am Handy, in ein
anderes Modul, Status als Punkt, Suche, Teilen, Löschen mit Rückfrage; Lernende sehen ein Inhaltsverzeichnis mit
Haken), Editor mit Palette (am Handy als Sheet), automatischem Speichern (`lib/saver.ts`, Vitest) und Dialog bei
Konflikt; eine neue Lektion beginnt mit einem leeren Absatz. Browsertest `learn.browser.mjs` (anlegen, schreiben,
neu laden, Alt-Text vor dem Veröffentlichen, ordnen, Konflikt zwischen zwei Fenstern). Dabei im Core behoben: die
Seitenleiste stürzte bei zwei gleich benannten Gruppen ab.

**Erledigt:** Schritt 4 (11.11.2026) – Lektion lernen nach dem Wireframe (Inhalt links, Karten des Moduls rechts mit
Vorschaubild = erstes Bild, am Handy darunter; „Als erledigt markieren“, vorige/nächste Lektion, voriges/nächstes
Modul zur ersten Lektion), Sicherung (`backup_io.py`, Tests `test_backup.py`), Hilfe [So geht’s](../../hilfe.md),
Browsertest als Lernender, Fotos hell/dunkel bei 390 und 1280 px.

## Abnahme

Die Definition of Done aus [Learn 0.1](index.md) (ohne eingebettetes Video), dazu: jede Zeile der Rechte-Matrix ist ein
Test; ein Konto ohne Freigabe bekommt auf jedem Endpunkt und für jedes Medium dasselbe 404, Hochladen ohne
Bearbeitungsrecht 403; `/api/db` und Suche zeigen Lernenden keine Lektion.
