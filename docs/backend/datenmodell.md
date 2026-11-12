# Datenmodell

![Das Datenmodell](diagrams/3-datenmodell.drawio.svg)

Eine Datenbank für alle Module, getrennt über Djangos App-Label. Heute SQLite
(`core/data/db.sqlite3`), PostgreSQL ist geplant und nicht gebaut.

## `Owned` — die Zusage der Plattform

Jede fachliche Zeile erbt [`core.Owned`](../../core/backend/platform/models.py): UUID als
Primärschlüssel, Eigentümer, Entstehungszeit. Die UUID, weil der Browser eine Zeile
anlegt, bevor der Server sie sieht, und eine Sicherung ihre eigenen mitbringt.
`OwnedQuerySet.for_user()` ist die **eine** Eigentumsprüfung — sie ersetzt die
fünfundvierzig Row-Level-Security-Regeln der alten Cloud, und
[`test_ownership.py`](../../modules/scripts/backend/test_ownership.py) prüft sie parametrisiert
über jedes Modell. Weil `Owned` abstrakt ist, kostete der Umzug von `scripts` nach
`core` keine einzige Datenmigration.

## `/api/db/<tabelle>` — eine Schicht, die kein Modell kennt

[`core/backend/database/db_api.py`](../../core/backend/database/db_api.py) weiss über eine Tabelle nur, was in
ihrer [`Table`](../../core/backend/database/tables.py) steht:

```python
Table(model, columns, readonly, fixed, owned_via, column_source, upsert_on,
      scope, read_only, search)
```

Die letzten vier Felder sind die Sonderfälle, die früher als
`isinstance(row, Recording)` mitten im generischen Layer standen — erst seit sie
Felder sind, ist `/api/db` wirklich modulneutral. `fixed` macht aus einem Modell
`Recording` zwei Tabellennamen (`audio_recordings`, `video_recordings`);
`column_source` übersetzt `storage_path` auf `file.name`; `upsert_on` lässt den
zweiten Schritt eines Uploads die Zeile des ersten wiederfinden, statt eine zweite
Aufnahme daraus zu machen.

**Gemeinsame Tabellen** (`scope="shared"`, seit dem CRM): jedes angemeldete Konto liest,
ändert und löscht alle Zeilen. `user` bleibt am Modell und heisst „angelegt von“; ein
`user_id`-Filter wirkt dort wirklich, statt übersprungen zu werden. In der Sicherung
werden gemeinsame Tabellen ganz exportiert. **`read_only`** beantwortet Schreiben mit 405
— so liest jedes Modul die Konten (`team_members`: id und Namen, sonst nichts), die nur
der Admin anlegt. Ein **Fremdschlüssel** auf eine Zeile einer eigenen (`owner`) Tabelle
wird abgelehnt, wenn sie nicht dem Aufrufer gehört. Wer gerade schreibt, steht für
Signale in [`current_actor()`](../../core/backend/database/actor.py).

**Abfragen.** Filter: `eq`, `neq`, `in`, `gt`, `gte`, `lt`, `lte` und `ilike` (Teilstring
ohne Gross/Klein), mehrere auf derselben Spalte gelten alle. `q=` sucht über die
`search`-Spalten der Tabelle (ODER), `order=spalte.asc|desc`, `limit` und `offset`
blättern, `count=exact` schickt die Gesamtzahl im Kopf `X-Total-Count`. Abgeleitete
Spalten (`column_source`) sind weder filter- noch sortierbar.

Zwei Dinge sind bewusst **nicht** erreichbar: Was kein Modul angemeldet hat, gibt es
für den Browser nicht (`Http404`, keine stille Leerliste). Und `ai_provider_settings`
stand einmal in dieser Liste und gab damit `api_key` im Klartext an jeden Browser,
der danach fragte. Seit 0.7 ist das Modell ganz gelöscht: kein Code rief je einen
solchen Dienst auf, und ein totes Geheimnisfeld wartet nur darauf, gefüllt zu werden.

## Andere Wege zu denselben Zeilen

Wer außerhalb von `/api/db` Zeilen einer angemeldeten Tabelle liest — Suche über alle Module
(`register_search`), MCP-Werkzeuge, Exporte, Widgets, Teilen, Endpunkte eines Moduls —, nimmt
dieselben Helfer aus [`db_api.py`](../../core/backend/database/db_api.py), keine eigene Abfrage
am Modell:

| Frage | Helfer | Ohne Recht |
|---|---|---|
| Welche Zeilen erreicht das Konto? | `base_queryset(table, user, write=…)` — Eigentum, Teilen, Unternehmen, Papierkorb, `Table.access` und `Table.read_right` | keine Zeile |
| Welche Spalten darf es sehen? | `hidden_columns(table, user)` und `visible(row, hidden)` — `Table.read_rights` | Spalte leer; `hidden_columns` wirft 403/404 für die ganze Tabelle |
| Darf es diese Spalten setzen? | `missing_write_rights(table, user, row)` | Liste der Spalten |
| Ist das Modul (oder die Erweiterung) für das Konto da? | `module_gate.module_usable(user, modul)` | — |
| Darf es die Tabelle lesen (ja/nein)? | `custom_fields.readable(name, user)` — Modul, Gruppen, `read_right` | `False` |

`base_queryset` kann Spalten nicht ausblenden: wer Werte ausgibt (Titel eines Treffers, Antwort eines
Werkzeugs), lässt Spalten aus `hidden_columns` weg. Die Suche über alle Module ruft Anbieter nur für
Module und Erweiterungen, die `module_usable` erlaubt ([`platform/search.py`](../../core/backend/platform/search.py)).
Test: `core/backend/database/test_read_right_paths.py`.

## Dateien

Bilder, Video, Audio und Dateien in Inhalten (Blockdokumente) legen Module in der Ablage des Core ab – siehe
[Medien](medien.md).

Aufnahmen und Word-Vorlagen gehen über [`modules/scripts/backend/media.py`](../../modules/scripts/backend/media.py):
Datei und Metadaten in **einem** Request und einer Transaktion. Gelesen wird nie über
einen öffentlichen Pfad — eine Ansicht prüft, wer fragt, und übergibt die Auslieferung
dann per `X-Accel-Redirect` an den Proxy, damit Django die Bytes nicht selbst streamt.

Welche Tabellen das Skript-Modul anmeldet, steht beim Modul: [Skript](../module/skript/index.md#tabellen).
