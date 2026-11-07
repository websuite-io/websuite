# Datentabelle

Jede Liste sieht gleich aus: Titel mit Anzahl, Leiste mit Suche, **Filter (n)** und
Spaltenwahl, die Tabelle, Blättern. Der Baustein liegt im Core
(`core/frontend/design/data-table/`), die Liste liefert nur, was sie besonders macht.

| Datei | Was |
|---|---|
| `dataTable.ts` | Zustand, Adresse, Schritte für `/api/db`, Filtern im Browser — ohne Markup, getestet in `dataTable.test.ts` |
| `DataTable.svelte` | Die Komponente |

## Benutzen

```svelte
<DataTable
  title={t('crm.organizations.title')}
  {config}                     <!-- Filter, Sortierspalten, Vorgabe, Seitengröße -->
  {columns}                    <!-- [{ id, label, sort?, class? }] -->
  load={(state) => loadPage('crm_organizations', state, config)}
  key={(row) => row.id}
  storageKey="crm-organizations"
  onrowclick={(row) => goto(`/crm/organisation/${row.id}`)}
>
  {#snippet actions()}<Button>…</Button>{/snippet}      <!-- der eine primäre Knopf -->
  {#snippet cell(row, column)}…{/snippet}               <!-- eine Zelle -->
</DataTable>
```

Optional: `selectable` mit `bulk(ids, done)` für Massenänderungen, `hint` (Tooltip am
Titel), `defaultHidden` (Spalten, die anfangs aus sind), `searchPlaceholder`.

## Export und Import

Mit `exportTable="crm_organizations"` bekommt die Leiste **Exportieren** (Excel, CSV) — nur mit dem
Recht „Daten exportieren“ (`$canExport`). Exportiert wird am Server (`GET /api/export/<tabelle>`,
Core 1.3.8): dieselbe Abfrage wie die Liste ohne Blättern, also genau die Zeilen, die Suche und
Filter treffen, mit denselben Rechten wie `/api/db`. `exportColumns` (`[{ column, label }]`) legt
Spalten und Überschriften fest, `exportName` den Dateinamen.

Den Rückweg bringt `#core/design/import/ImportWizard.svelte` mit `name` eines Ziels, das ein Modul
mit `register_import` anmeldet (Datei, Spalten zuordnen, Dubletten, Probe-Lauf, Bericht je Zeile) —
[Core 1.3.8](../roadmap/v1-3-8/index.md#import-aus-csv-und-excel).

## Filter

Beschrieben, nicht gezeichnet — die Komponente baut daraus das Popover:

| Art | Bedienung | Am Server |
|---|---|---|
| `choice` | Häkchen je Option | `in.(…)` |
| `select` | Auswahl; `nullValue` heißt „leer“ | `eq` / `eq.null` |
| `text` | Eingabe | `ilike` (enthält) |
| `number`, `date` | von / bis, beide eingeschlossen | `gte`, `lte` (Datum bis Tagesende) |
| `boolean` | ja / nein | `eq.true` / `eq.false` |
| `empty` | gefüllt / leer (`labels` benennt beides) | `neq.null` / `eq.null` |

**Filter aus einem Link** (`chip: true`, Core 1.3.8): steht nicht im Popover, sondern, solange er
gilt, als Chip über der Liste („Organisation: Muster GmbH ×“); das Kreuz entfernt ihn, „Filter
zurücksetzen“ und die Zahl am Knopf „Filter“ lassen ihn aus. Der Chip zeigt das `label` der passenden
Option, sonst den Wert. Beispiel: die Tickets einer Organisation (`/tickets?organisation=<id>`, Link von
der Karte im CRM). Ein Wert, der nicht zur Spalte passt (keine UUID), gibt am Server 400 statt 500.

Der Zustand steht in der Adresse (`q`, `sort`, `seite`, je Filter sein `key`): Zurück,
Neuladen und Teilen behalten ihn. Welche Spalten man sieht, merkt sich der Browser je
`storageKey`.

## Woher die Zeilen kommen

- **Am Server** (der Normalfall): `toSteps(state, config)` und `applySteps(query, steps)` auf
  `db.from(tabelle).select('*', { count: 'exact' })` — gefiltert, sortiert und geblättert wird
  dort, im Browser liegt eine Seite.
- **Im Browser**: `memoryQuery(rows, state, config, get, text)` für Listen, die ganz geladen sind.

## Felder in JSON

Für Spiegel fremder Tabellen, deren Felder erst zur Laufzeit feststehen, gibt eine Tabelle ihr
JSON-Feld frei: `Table(..., json_filter=("data",))`. Dann gilt in `/api/db`:

- `data.<Feld>=op.wert` mit allen Operatoren; Zahlen werden als Zahlen verglichen, `eq.null`
  heißt „Feld fehlt“.
- `order=data.<Feld>.desc`, Leeres am Ende.
- `q=` durchsucht das ganze JSON als Text.

Ein Feldname mit `__` wird abgewiesen — sonst führte er in Beziehungen, die niemand freigab.
Nicht freigegebene JSON-Felder bleiben, wie jede unbekannte Spalte, ein 400.
