# Verlauf und Papierkorb

Seit Core 1.3.8 weiß jeder Datensatz, **wer was wann auf welchem Weg geändert hat** (Verlauf je
Feld), und Löschen legt eine Zeile in den **Papierkorb**, statt sie zu vernichten. Beides schaltet
ein Modul je Tabelle ein; der Core erfasst, blendet aus und räumt auf — kein Modul baut es selbst.

## Teile

| Wo | Was |
|---|---|
| `core/backend/database/tables.py` | `Table(history=True, history_exclude=…, trash=True)` |
| `core/backend/database/history.py` | Erfassen am Modell (`pre_save`/`post_save`, `TrackedQuerySet.update`, Zusatzfelder), Weg, Aufbewahrung |
| `core/backend/database/trash.py` | `Trashable` (`deleted_at`, `deleted_by`, `objects`/`all_objects`), `TRASH_WITH`, `restore`, `purge`, `deleting_for_real`, Frist, Signale `trashed`/`restored` |
| `core/backend/database/actor.py` | `acting_as(user, via=…)`, `writing_via(…)` — der Weg für den Verlauf |
| `core/backend/platform/records_api.py` | `/api/history`, `/api/trash` |
| `core/backend/platform/models.py` | `FieldChange` (ein Eintrag je Feld), `RecordSettings` (Fristen) |
| `core/frontend/design/ChangeHistory.svelte` | Baustein „Änderungen“ für die Detailseite |
| `core/frontend/platform/TrashSettings.svelte` | Einstellungen → Daten → Papierkorb |

## Eine Tabelle einschalten

```python
class Organization(Trashable, Shared, CompanyOwned):   # Trashable vorn: dann ist `objects` dessen Manager
    TRASH_WITH = ("contacts",)                         # Rückbeziehungen im selben Modul, die mitgehen

TABLES = {"crm_organizations": Table(Organization, COLUMNS, history=True, trash=True, label_columns=("name",))}
```

`history=True` verlangt einen `TrackedQuerySet` als Manager (`Trashable` bringt ihn mit), sonst
liefe `QuerySet.update` am Verlauf vorbei — `Table` weigert sich dann beim Start. `trash=True`
verlangt ein Modell, das `Trashable` erbt; die Felder kommen mit einer Migration im Modul.

## Verlauf je Feld

Erfasst wird **am Modell**, nicht am Endpunkt — so geht kein Weg daran vorbei:

- `save()` (jede API, MCP, Import, Sicherung, Automation, Code eines Moduls): vorher der alte Stand
  der verfolgten Spalten, nachher der Vergleich; je geändertem Feld ein `FieldChange`.
- `QuerySet.update()` und `bulk_update` (Massenänderung, Abgleiche): `TrackedQuerySet` liest vorher
  und nachher.
- Zusatzfelder (`x_…`): `custom_fields.write_values` meldet alt und neu.
- „angelegt“, „in den Papierkorb“, „wiederhergestellt“ als Einträge ohne Feld.

**Nicht erfasst:** `bulk_create` (eine eingespielte Sicherung schreibt kein „angelegt“), was der
Server setzt (`readonly`), berechnete und abgeleitete Spalten (`computed`, `column_source` — der
Stand je Unternehmen gehört nicht an die gemeinsame Zeile), Spalten mit Namen wie Passwort, Token,
Geheimnis, Schlüssel, und `Table.history_exclude`. Werte werden auf 500 Zeichen gekürzt, Verweise
als Name gespeichert.

**Der Weg** (`via`): `acting_as(user, via="mcp")` im MCP-Server, `"automation"` in den Regeln,
`"import"` im Import, `writing_via("restore")` beim Einspielen einer Sicherung; sonst die Anfrage —
mit Schlüssel `api`, mit Sitzung `ui`; ohne Anfrage `system`. Die Signale hängen nur an Modellen mit
Verlauf (`history.watch`), damit Django alle anderen weiter schnell löscht.

**Lesen** `GET /api/history/<tabelle>/<id>?limit=&before=`: neueste zuerst, höchstens 200 je Abruf.
Nur Tabellen mit Verlauf, nur wenn das Modul an ist und das Konto es nutzt, nur Zeilen, die
`base_queryset` liefert (Unternehmen, Besitz, Teilen — eine fremde ist 404, auch mit bekannter
Kennung), ohne Spalten ohne Leserecht (`hidden_columns`). Lesen geht auch mit Schlüssel: es ist,
was `/api/db` von der Zeile zeigt, nur früher.

**Aufbewahrung:** `RecordSettings.history_days` (730 Tage, 30 bis 3650), Zeitplan
`core.history.cleanup`. Geht eine Zeile endgültig, geht ihr Verlauf mit.

## Papierkorb

- **Ausgeblendet überall:** `Model.objects` sieht Gelöschtes nicht — `/api/db`, MCP, Suche, Export,
  Sicherung, Portal, Zählungen, Rückbeziehungen (`org.contacts`) und jeder Code eines Moduls, der
  `objects` nimmt. `all_objects` sieht alles (Papierkorb, Nummernvergabe, Abgleiche). Verweise von
  Zeilen anderer Module (`ticket.organization`) gehen über den Basis-Manager und zeigen weiter auf
  die Zeile — sie kommt vielleicht zurück. Ein **neuer** Verweis auf eine Zeile im Papierkorb geht
  nicht (`/api/db` prüft Verweise gegen `base_queryset`).
- **Löschen** (`row.delete()`, `QuerySet.delete()`, `DELETE /api/db`) setzt `deleted_at` und
  `deleted_by`, mit `TRASH_WITH`. Djangos `pre_delete`/`post_delete` feuern **nicht** — Kaskaden und
  „Organisation weg“ anderer Module laufen erst beim endgültigen Löschen, dann wie vorher. Wer es
  vorher wissen muss, hört auf `trashed` und `restored` (das CRM meldet damit seine Spiegel).
- **Wiederherstellen** holt die Zeile und, was zur selben Zeit mit ihr ging. Liegt ein Elternteil
  (Fremdschlüssel mit `CASCADE`) noch im Papierkorb, geht es nicht (409, `TrashConflict`); ein
  loser Verweis (`SET_NULL`) hält nichts auf.
- **Endgültig** (`purge`, nach der Frist `purge_expired`, Zeitplan `core.trash.purge`) löscht mit
  allen Kaskaden und Signalen. `deleting_for_real()` macht jedes Löschen darin endgültig — Demo
  zurücksetzen und Zusammenführen nehmen es (bzw. `hard_delete`).
- **Eindeutigkeit:** Eine Zeile im Papierkorb behält ihre Werte, auch Nummern und Kennungen. Wer
  Nummern vergibt oder auf Eindeutiges prüft, fragt `all_objects` — Wiederherstellen stößt so nie
  auf eine vergebene Nummer. Ein Abgleich, der eine Kennung von außen im Papierkorb findet, holt sie
  nicht neu herein.
- **Sicherung:** Die Sicherung als Datei enthält, was `objects` sieht — Gelöschtes nicht (die
  Server-Sicherung der Datenbank enthält alles). Spielt man eine Sicherung ein, deren Zeilen hier im
  Papierkorb liegen, holt sie das Einspielen zurück („Aus dem Papierkorb geholt“), statt eine zweite
  mit derselben Kennung anzulegen.

**Endpunkte** — nur mit Sitzung (`SESSION_ONLY`):

| Endpunkt | Wer |
|---|---|
| `GET /api/trash` | Tabellen mit Papierkorb, in die das Konto schreiben darf, mit Anzahl; die Fristen |
| `GET /api/trash/<tabelle>` | die Zeilen (`base_queryset(trashed=True, write=True)`) |
| `POST /api/trash/<tabelle>/restore` `{"ids"}` | mit Schreibrecht |
| `POST /api/trash/<tabelle>/purge` `{"ids"}` | Administrator |
| `POST /api/trash/empty` `{"table"?}` | Administrator, frisch angemeldet |
| `PUT /api/trash/settings` `{"trash_days", "history_days"}` | Administrator, frisch angemeldet (kürzere Fristen löschen) |

`trash_days` 30 (1 bis 365). Alle Wege grenzen nach Unternehmen, Besitz und Teilen ein wie `/api/db`:
ein Konto sieht und holt nur Gelöschtes, das es vorher hätte ändern dürfen.

## Oberfläche

`ChangeHistory` setzt ein Modul neben „Bearbeiten“ auf die Detailseite — ein Symbolknopf, dahinter
ein Sheet mit jeder Änderung (wer · wann · Weg, Feld alt → neu). Namen der Felder und die Anzeige
von Werten (Status, Priorität) gibt das Modul mit (`labels`, `format`); `version` hochzählen, wenn
die Seite neu lädt. Der Papierkorb liegt unter Einstellungen → Daten → Papierkorb.

## Tests

`modules/crm/backend/test_verlauf_papierkorb.py` (alle Schreibwege, Rechte je Spalte, Unternehmen,
Aufbewahrung, ausgeblendet überall, wiederherstellen, endgültig, Frist, Nummern, Zusammenführen,
Demo), `modules/tickets/backend/test_verlauf_papierkorb.py`, `modules/automationen/backend/test_verlauf.py`,
`modules/kundenportal/backend/test_papierkorb.py`; der Sicherheitsvertrag kennt `/api/history` und
`/api/trash`.
