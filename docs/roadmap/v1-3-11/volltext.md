# Volltext als Baustein

**Status:** ○ Plan, Fassung 2 (8.11.2026) – nach der Prüfung mit dem Elephant-Goldfish Model überarbeitet; gebaut
wird mit [Learn 0.2](../../module/learn/roadmap/v0-2/index.md) · **Gehört zu:** [Core 1.3.11](index.md#für-wissen-in-learn)

## Warum

Heute sucht der Core mit `icontains` (`core/backend/platform/search.py`, `db_api.apply_search`): Teilwörter ja, aber
keine Wortformen („Rechnungen“ findet nicht „Rechnung“), keine Rangfolge, kein Index. Für die Artikel und Dokumente
der Wissensdatenbank ([Wissen in Learn](../../module/learn/wissen.md)) reicht das nicht. Für Kunden, Anliegen und
Projekte schon eher – dort zählen Nummern, Telefon und Ort mehr als Wortformen.

## Ziel und Nicht-Ziele

**Ziel:** Ein Baustein im Core, mit dem eine Tabelle Volltext bekommt – zuerst die Abschnitte von Learn
(`learn_chunk`) –, ohne dass irgendeine Suche etwas verliert, was sie heute findet, und mit derselben Rechteprüfung
wie heute.

**Nicht-Ziele:** keine Umstellung von CRM, Tickets, Projekten in dieser Stufe (später, wenn es dort jemand braucht);
kein Volltext unter SQLite (dort bleibt `icontains`); keine Tippfehler-Suche (`pg_trgm`) und keine Vektoren in dieser
Stufe; kein Index für Felder mit eigenem Leserecht, für Zusatzfelder (`x_…`) oder JSON; keine gemeinsame Rangfolge
über mehrere Tabellen.

## Entwurf

### Gespeicherte Spalte statt Ausdrucksindex

Die Prüfung hat gezeigt, dass ein Index auf einen Ausdruck nicht trägt: er kann keine Texte aus Beziehungen
aufnehmen, der Rang rechnet jeden Treffer neu, und die Sprache stünde fest in der Migration. Darum:

- Die Tabelle hat eine Spalte **`search_vector`** (unter PostgreSQL `tsvector`, unter SQLite leer und ungenutzt) und
  eine Spalte **`search_language`** (`regconfig`: `german`, `english` oder `simple`; unter SQLite Text).
- Der Baustein füllt beide **beim Speichern** – mit Gewichten (`setweight`, A für Titel, B für Text) und aus Texten,
  die das Modul angibt, auch aus Beziehungen (etwa der Name der Organisation). Das Modul ruft dafür
  `fulltext.update(instance)` auf; für viele Zeilen gibt es `fulltext.rebuild(model)` (auch als Befehl).
- Index: GIN auf `search_vector`, angelegt von einer **eigenen Migrationsoperation des Core**
  (`fulltext.AddSearchIndex`), die nur unter PostgreSQL wirkt und mit `CONCURRENTLY` läuft (keine Schreibsperre).
- `django.contrib.postgres` kommt in `INSTALLED_APPS` (für `SearchQuery`, `SearchRank`, `SearchHeadline`).

### Anmelden

```python
Table(Chunk, COLUMNS, search=("title", "text"),
      fulltext=Fulltext(weights={"title": "A", "text": "B"}, language="language"))
```

- `weights`: welche Texte mit welchem Gewicht – eine Quelle für Füllen und Abfragen. `Table.__post_init__` wirft
  `ValueError`, wenn ein Feld in `read_rights` steht, ein Zusatzfeld ist oder JSON (Muster wie `rule_columns`,
  `tables.py`).
- `language`: der Name des Feldes mit der Sprache je Zeile, oder ein fester Wert. Die Sprache des Kontos spielt für
  den Index keine Rolle.

### Suchen – ergänzen, nicht ersetzen

`fulltext.search(queryset, table, text, *, language)` nimmt ein **schon gefiltertes** Queryset (aus
`base_queryset`; baut nie selbst eines) und gibt eines mit `_rank` zurück (Alias über `computed_alias`):

- **Treffer** = Volltext (`websearch_to_tsquery` in der Sprache des Kontos **und** in `simple`) **oder** das
  letzte Wort als Präfix (`to_tsquery(… ':*')`, aus bereinigten Wörtern, als Parameter) **oder** die bisherigen
  Bedingungen von `apply_search` (Teilwörter, Nummern mit Strichen, JSON, Zusatzfelder). So findet „Rech“ beim Tippen
  weiter, „O3305-PR1“ weiter, und „Rechnungen“ neu auch „Rechnung“.
- Ergibt die Eingabe keine Wörter (nur Stoppwörter), gilt nur der bisherige Weg.
- **Rangfolge** nur, wenn kein `?order=` gesetzt ist: `ts_rank` mit den Gewichten. `ts_rank` nutzt keine Statistik
  über alle Zeilen – die Rangfolge verrät nichts über Zeilen, die das Konto nicht sieht. Das bleibt so (kein BM25
  über alle Zeilen).
- Unter SQLite: genau das heutige Verhalten, ohne Rang.
- Länge der Eingabe: 2–100 Zeichen wie `/api/search` (`MIN_LENGTH`, `MAX_LENGTH` in `search.py`), künftig auch in
  `apply_search`.

### Auszüge

`fulltext.snippet(row, text)` mit `ts_headline` (`MaxFragments`, `MaxWords`) nur für die angezeigten Treffer;
Marken sind Steuerzeichen, die vorher aus dem Text entfernt werden, und werden serverseitig zu Bereichen:
`{"snippet": "…", "marks": [[start, end], …]}`. Die Oberfläche hebt die Bereiche hervor – nie als HTML.

## Alternativen

| Weg | Warum nicht |
|---|---|
| Index auf einen Ausdruck (Fassung 1) | keine Texte aus Beziehungen, Rang und Auszug rechnen je Treffer neu, Sprache fest in der Migration |
| Meilisearch, Typesense, OpenSearch | weiterer Dienst mit eigenen Daten und Rechten – widerspricht „eine Prüfung über `base_queryset`“ |
| ParadeDB / BM25 | BM25 nutzt Statistik über alle Zeilen (könnte über fremde Zeilen etwas verraten), weitere Erweiterung |
| SQLite FTS5 | nur für die Entwicklung, eigener Weg mit eigenen Fehlern – SQLite bleibt beim heutigen Verhalten |
| Volltext ersetzt `icontains` | verlöre Präfixe, Nummern, Zusatzfelder – darum Ergänzen |

## Risiken und Grenzen

| Risiko | Gegenmittel |
|---|---|
| Deutsche Komposita („Rechnungsadresse“) zerlegt `tsvector` nicht | der bisherige Teilwort-Weg bleibt dabei |
| Treffer unter SQLite und PostgreSQL verschieden | Tests des Volltexts laufen auf PostgreSQL (`npm run test:postgres`), SQLite prüft nur „wie heute“ |
| `search_vector` veraltet (Text in einer Beziehung ändert sich) | das Modul ruft `update` auch dort; `rebuild` als Befehl, im Leistungstest geprüft |
| Index auf großen Tabellen beim Update | `CREATE INDEX CONCURRENTLY` |
| `ts_headline` teuer | nur für die angezeigten Treffer, mit Grenzen |

## Vektoren

Für die semantische Suche in Learn 0.3 – ein **eigener Plan**, wenn Learn 0.3 ansteht. Festgehalten aus der Prüfung:
eigene Tabelle mit eigener Migration, die nur läuft, wenn `vector` da ist (anlegen tut das Deploy als Superuser, nicht
die Migration); Embeddings außerhalb der Transaktion mit Version und Nachrechnen per Zeitplan; Rechte vor der Ausgabe
(bei HNSW mit `iterative_scan`, sonst exakte Suche); Daten gehen nach außen, wenn die KI-Verbindung extern ist –
Vorgabe lokal, Zustimmung je Quelle; kein Feld mit eigenem Leserecht in einen Vektor.

## Dateien

| Datei | Was |
|---|---|
| `core/backend/database/fulltext.py` (neu) | `Fulltext`, `update`, `rebuild`, `search`, `snippet`, `AddSearchIndex`, Felder `SearchVectorColumn`/`LanguageColumn` (je Datenbank) |
| `core/backend/database/tables.py` | Feld `fulltext`, Prüfungen in `__post_init__` |
| `core/backend/database/db_api.py` | `apply_search` nutzt `fulltext.search`, wenn die Tabelle einen hat; Längengrenze; Rang nur ohne `order` |
| `core/backend/platform/search.py` | Docstring, Auszüge im Treffer (`snippet`, `marks`) |
| `core/backend/config/settings.py` | `django.contrib.postgres` in `INSTALLED_APPS` |
| `core/backend/platform/list_export.py`, `core/backend/database/custom_tables.py` | rufen `apply_search` mit – Verhalten prüfen |
| `core/tools/pg-test.sh`, `core/tools/leistung.sh` | Messung des Volltexts auf PostgreSQL |
| `modules/learn/…` | `learn_chunk` mit den beiden Spalten, `update` beim Speichern (mit Learn 0.2) |
| `docs/backend/…` | der Baustein für Entwickler |

## Stufen

| Punkt | Für | Aufwand | Status |
|---|---|---|---|
| Baustein: Spalten, Füllen, Index (nur PostgreSQL), `search` als Ergänzung, Rang ohne `order` | Learn 0.2 | 2 Tage | ○ |
| Auszüge mit Bereichen in ⌘K und auf der Seite „Wissen“ | Learn 0.2 | ½ Tag | ○ |
| Tests (unten) und Messung auf PostgreSQL | Learn 0.2 | 1 Tag | ○ |
| Weitere Tabellen (CRM, Tickets, Projekte) – nur bei Bedarf, mit denselben Tests | Module | je ½ Tag | ○ später |
| Tippfehler (`pg_trgm`, eigener Trigramm-Index, Schwelle) – nach echten Suchanfragen | alle | ½ Tag | ○ später |
| Vektoren – eigener Plan | Learn 0.3 | – | ○ später |

**Tests:** „Rechnungen“ findet „Rechnung“; „Rech“ und „O3305-PR1“ finden wie heute; Titel vor Text; `"…"` und `-wort`;
nur Stoppwörter ohne Fehler; fremde und nicht geteilte Zeilen erscheinen nicht; `Table` lehnt ein Feld mit eigenem
Leserecht ab; ein verstecktes Feld beeinflusst den Rang nicht; `?order=` gewinnt; `migrate` auf SQLite und
`pg-test.sh leer upgrade`; `EXPLAIN` zeigt den GIN-Index; unter SQLite alles wie heute.

**Fertig, wenn** alles, was heute gefunden wird, weiter gefunden wird, Wortformen dazukommen, die besten Treffer oben
stehen, die Suche über 100 000 Abschnitte auf PostgreSQL unter 100 ms bleibt (gemessen) und niemand über die Suche
etwas erfährt, das er in `/api/db` nicht sähe.
