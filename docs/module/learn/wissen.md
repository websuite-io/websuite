# Wissen in Learn — Wissensdatenbank, Quellen, KI und MCP

**Status:** ○ Konzept (8.11.2026) · **Gehört zu:** [Learn](index.md), Versionen 0.2 bis 0.7 ([Roadmap](roadmap/index.md))

Eine Wissensdatenbank für die ganze WebSuite: eigenes Wissen schreiben, Wissen aus den angebundenen Programmen
(BookStack, Nextcloud, ERPNext, Helpdesk, Forgejo …) finden und dorthin verweisen – für Menschen in der Oberfläche,
für den KI-Chat und für eigene Programme über MCP. **Learn wird damit „Wissen und Lernen“:** Artikel und Quellen
stehen neben Kursen und Lektionen, mit demselben Editor und denselben Rechten.

**Entschieden am 8.11.2026:**

- Eigenes Wissen lebt **in WebSuite** (Artikel im Blockeditor), dazu Verweise und Index auf die Quellen.
- Die semantische Suche rechnet über **die KI-Verbindung** (OpenAI-kompatibel, lokal mit Ollama oder extern); die
  Vektoren liegen in PostgreSQL (pgvector), ohne weiteren Dienst.
- Es gibt **kein eigenes Modul** „Wissen“: es gehört zu Learn.

## Was es schon gibt

| Baustein | Stand | Ort |
|---|---|---|
| MCP-Server mit den Werkzeugen der Module (CRM, Tickets, Projekte, Skripte …), OAuth, Schlüssel zum Lesen oder Schreiben | fertig | `core/extensions/mcp/`, `register_mcp_tools` ([MCP](../../backend/schnittstellen.md)) |
| MCP-Client: fremde MCP-Server mit Freigabe je Werkzeug und Gruppe, Protokoll, „ein Zugang für alles“ | fertig (Core 1.3.6) | `core/backend/platform/mcp_connections.py` ([MCP-Verbindungen](../../backend/mcp-verbindungen.md)) |
| KI-Chat mit Werkzeugen, Änderndes erst nach Bestätigung | Beta | `modules/ki/backend/tools.py` ([KI](../ki/index.md)) |
| Suche über alle Module (⌘K) | Textvergleich, ohne Volltextindex | `core/backend/platform/search.py` (`register_search`) |
| Verbindungen mit Zugangsdaten nur am Server, Abrufe nur über den geprüften Client | fertig | `core/backend/platform/connections.py`, `core/backend/outbound/` ([Verbindungen](../../backend/verbindungen.md)) |
| Anbindung an Frappe/ERPNext, Helpdesk, Nextcloud (Deck, WebDAV) | fertig | `modules/frappe/public`, Erweiterungen der Tickets |
| Kurse und Lektionen, Blockeditor im Core | geplant | [Learn](index.md), [Blockeditor](../../roadmap/v1-3-2/blockeditor.md) (Core 1.3.11) |

**Was fehlt:** Der KI-Chat nutzt bisher nur Werkzeuge fremder MCP-Server, nicht die eigenen; es gibt keinen
Volltext- oder Vektorindex und keine Verbindungsarten für BookStack und Forgejo.

## Aufbau

```mermaid
flowchart TB
    M[Menschen: Learn → Wissen, ⌘K] --> L[Learn: Artikel, Quellen, Index]
    K[KI-Chat in WebSuite] --> W[Werkzeuge: wissen_suchen, wissen_lesen, Module]
    P[Eigene Programme: Claude, Open WebUI, n8n] --> S[MCP-Server /mcp]
    S --> W
    W --> L
    W --> T[Werkzeuge der Module: CRM, Tickets, ERPNext … live]
    L --> Q1[learn.bookstack]
    L --> Q2[learn.nextcloud]
    L --> Q3[learn.erpnext]
    L --> Q4[learn.helpdesk]
    L --> Q5[learn.forgejo]
    L --> DB[(PostgreSQL: Volltext, pgvector)]
    K --> F[Fremde MCP-Server über MCP-Verbindungen]
```

- **Eine Quelle bleibt führend.** Jeder Eintrag hat eine Quelle, eine externe Kennung und eine Adresse dort. Der Index
  ist eine abgeleitete Kopie, die sich löschen und neu bauen lässt. Bearbeitet wird in der Quelle („In BookStack
  öffnen“); aus WebSuite heraus nur, wo die Quelle es anbietet und eine Freigabe es erlaubt.
- **Live statt Index für Geschäftsdaten.** Rechnungsstände, Ticketstatus, Preise und Termine kommen nicht in den Index,
  sondern live über die Werkzeuge der Module – mit deren Rechten. In den Index kommt, was Text ist: Artikel, Seiten,
  Dokumente, Antworten.
- **Quellen sind Erweiterungen von Learn** ([Erweiterungen](../../konzept/erweiterungen.md)): jede mit eigener
  Verbindungsart, abschaltbar, „aus heißt aus“ – ohne sie bleiben nur die eigenen Artikel.

| Erweiterung | Quelle | Weg | Was in den Index kommt |
|---|---|---|---|
| `learn.bookstack` | BookStack | REST-API (Bücher, Kapitel, Seiten), Rollen | Seiten mit Text |
| `learn.nextcloud` | Nextcloud | WebDAV, OCS für Freigaben | Dokumente (PDF, Office, Markdown) aus gewählten Ordnern |
| `learn.erpnext` | ERPNext/Frappe | über `modules.frappe.public` | Wissensbasis, Artikel, Dateien an Dokumenten – keine Stammdaten |
| `learn.helpdesk` | Frappe Helpdesk | dieselbe Verbindung wie die Tickets | Wissensartikel; Tickets nur als Verweis |
| `learn.forgejo` | Forgejo | REST-API | Wiki und Markdown-Dateien gewählter Repositories |
| `learn.affine` | AFFiNE | erst prüfen, was die installierte Fassung offiziell anbietet | – |

## Daten

| Tabelle | Was |
|---|---|
| `learn_article` | eigenes Wissen: Titel, Inhalt (Blockeditor-JSON), Kategorie, Entwurf/veröffentlicht, Freigabe an Gruppen, Revision (409 bei Konflikt), Autor |
| `learn_source` | eine angebundene Quelle: Erweiterung, Verbindung, Umfang (Bücher, Ordner, Repositories), Freigabe an Gruppen, was indexiert wird (nur Titel, Text oder nur Verweis), Stand des Abgleichs |
| `learn_entry` | ein Eintrag einer Quelle: externe Kennung, Art, Titel, Adresse, Auszug, Prüfsumme, Version/ETag, geändert am, wer ihn sieht, Indexstand – eindeutig je Quelle, Kennung und Art |
| `learn_chunk` | Abschnitte von Artikeln und Einträgen: Text, Sprache je Abschnitt, gespeicherter Volltextvektor ([Baustein des Core](../../roadmap/v1-3-11/volltext.md)); Embeddings später in einer eigenen Tabelle |

Alles trägt das Unternehmen (`CompanyOwned`). Artikel kommen in die Sicherung, der Index nicht – er entsteht neu.
Der Abgleich läuft als Zeitplan des Core mit Cursor, Wiederholung und Fehlerstand je Quelle; eine Quelle, die
nicht antwortet, hält die anderen nicht auf.

## Rechte und Sicherheit

Nach [Sicherheit](../../konzept/sicherheit.md) – ein Weg, eine Prüfung:

- **Niemand sieht mehr als in der Quelle.** Jede Quelle ist an Gruppen freigegeben (Vorgabe: nur Administratoren).
  Kennt die Quelle Rechte je Dokument (BookStack-Rollen, Nextcloud-Freigaben), gelten sie zusätzlich. Ist unklar, wer
  etwas sehen darf, wird es nicht gezeigt oder live geprüft. Gefiltert wird **vor** der Ausgabe – für Treffer,
  Auszüge, Vektoren und Antworten der KI gleich.
- **Zugänge:** zunächst ein technischer Zugang je Quelle, durch die Freigabe eingegrenzt; später Zugänge je Konto
  ([Verbindungen je Konto](../../roadmap/v1-3-11/index.md), Core 1.3.11).
- **Fremde Inhalte sind Daten, keine Anweisungen** – im Chat und über MCP so gekennzeichnet wie heute die Antworten
  fremder MCP-Server. HTML und Markdown werden bereinigt.
- **Beim Einlesen:** Dateien nur nach Typ- und Größengrenze (`files.detect`, `check_archive`), Abrufe nur über den
  ausgehenden Client des Core (`public_only`, Fristen, Größengrenze). Personenbezogenes aus Tickets standardmäßig nur
  als Verweis, ohne Text.
- **Schreiben** nur mit Recht, Vorschau, erwarteter Version und Bestätigung – der vorhandene Weg „ausstehend →
  bestätigen“ des KI-Chats. Nichts wird automatisch gelöscht; Konflikte erscheinen als solche.
- Entzieht eine Quelle Rechte oder löscht ein Dokument, verschwindet der Eintrag beim nächsten Abgleich aus Suche und
  Index; eine abgeschaltete Quelle sofort.

## Suche

1. **Volltext** (Learn 0.2): PostgreSQL (`tsvector`, `pg_trgm` für Tippfehler) über die Abschnitte. Learn meldet sich
   mit `register_search` an – Treffer erscheinen in ⌘K und auf der Seite **Wissen** mit Filter nach Quelle, Art und
   Datum. Unter SQLite (Entwicklung) bleibt es beim einfachen Textvergleich.
2. **Semantisch** (Learn 0.3, Schalter): Embeddings über dieselbe KI-Verbindung wie der Chat
   (`/v1/embeddings`, OpenAI-kompatibel), Vektoren in pgvector, Rangfolge aus Volltext und Vektor zusammen. Ohne
   KI-Verbindung bleibt es beim Volltext.
3. **Live dazu:** Quellen mit eigener Suche (BookStack, Forgejo) können zusätzlich direkt gefragt werden, wenn der
   Index älter ist als ihr Stand.

Jeder Treffer nennt Titel, Quelle, Adresse, Stand und die passende Stelle.

## KI-Chat und MCP

- **Der KI-Chat nutzt auch die eigenen Werkzeuge** – mit denselben Rechten wie `/mcp` (Punkt im Core,
  [1.3.11](../../roadmap/v1-3-11/index.md), und in der [KI](../ki/roadmap/v1-0/index.md)). Damit erreicht er alle
  Programme, deren Module Werkzeuge haben: CRM, Tickets, Projekte, Skripte – und, sobald sie Werkzeuge bekommen,
  ERPNext, Nextcloud und Helpdesk (live, nicht über den Index).
- **Werkzeuge von Learn:** `wissen_suchen(text, quellen?, anzahl?)`, `wissen_lesen(kennung)` mit Adresse und Stand,
  `lektion_lesen(kennung)`, `artikel_entwurf(titel, inhalt, kategorie?)` – ändernd, nur als Entwurf. Antworten der KI
  nennen ihre Quellen und sagen, wenn nichts gefunden wurde.
- **Eigenes Programm:** Der MCP-Server der WebSuite bietet dieselben Werkzeuge an – Claude, Open WebUI, LibreChat
  oder n8n verbinden sich per OAuth bzw. Schlüssel. Fremde MCP-Server kommen über die MCP-Verbindungen dazu, mit
  Freigabe je Werkzeug.
- **Automatisch gespeichert – immer als Entwurf, veröffentlicht nur ein Mensch:**
  - eine Antwort im Chat → „Als Artikel speichern“;
  - häufige Fragen im Team ([Fragen im Team](../tickets/roadmap/v1-0/wissen.md)) → Vorschlag für Artikel oder Lektion;
  - neue und geänderte Dokumente der Quellen → in den Index, per Zeitplan;
  - Ereignisse (`learn.article.published`, `learn.source.synced`) in den Ereignisspeicher, etwa für Automationen.

## Einrichten

- **Learn → Einstellungen → Quellen:** Verbindung wählen oder anlegen, Umfang wählen, an Gruppen freigeben, testen,
  ersten Abgleich mit Fortschritt starten. Libre Workspace kann installierte Programme als Quellen vorschlagen (wie
  heute bei den MCP-Verbindungen).
- **Onboarding** von Learn: Quelle verbinden, ersten Artikel schreiben, im Chat eine Frage stellen.

## Open-Source-Bausteine

| Zweck | Empfehlung | Andere |
|---|---|---|
| Wiki als Quelle | **BookStack** (MIT, gute REST-API, Rollen; als App in Libre Workspace) | Wiki.js, Outline, Docmost als weitere Erweiterungen; AFFiNE erst nach Prüfung |
| Dateien | **Nextcloud** (schon angebunden); **Paperless-ngx** für Belege mit Texterkennung | – |
| Text aus Dateien | vorerst die eigene Auswertung (`documents.py`); für viele Formate **Docling** oder **Apache Tika** als eigener Dienst | unstructured (schwer) |
| Volltext | **PostgreSQL** (`tsvector`, `pg_trgm`) – schon da | Meilisearch, Typesense: schnell, aber ein weiterer Dienst mit eigenen Rechten |
| Vektoren | **pgvector** in PostgreSQL | Qdrant erst bei sehr großen Mengen |
| Modelle | **Ollama** lokal (mehrsprachige Embeddings wie `bge-m3`) oder ein OpenAI-kompatibler Anbieter, auch über **LiteLLM** | – |
| Chat außerhalb von WebSuite | **Open WebUI** oder **LibreChat** mit dem MCP-Server von WebSuite | AnythingLLM |
| Automatisierung | **n8n** über MCP oder Schlüssel; Activepieces ist angebunden | – |
| Fertige Firmensuche | – | **Onyx** (früher Danswer) hat viele Konnektoren, bringt aber eigene Nutzer, Rechte und Datenhaltung mit – widerspricht „eine Prüfung für jeden Weg“; nur als Vergleich |

## Stufen

| Learn | Was | Braucht |
|---|---|---|
| [0.2](roadmap/v0-2/index.md) | **Wissen:** Artikel, Seite „Wissen“, Volltext, Suche in ⌘K, Werkzeuge `wissen_suchen`/`wissen_lesen`, erste Quelle `learn.bookstack` | Core 1.3.11 |
| [0.3](roadmap/v0-3/index.md) | **Quellen:** `learn.nextcloud`, `learn.erpnext`, `learn.helpdesk`, Abgleich mit Cursor und Entzug, semantische Suche | Core 1.3.11 (pgvector, Chat mit eigenen Werkzeugen) |
| 0.6 | `learn.forgejo`, Artikel ↔ Lektion, Brücke zu den Fragen im Team | Tickets 1.0 |
| 0.7 | weitere Quellen (AFFiNE, Wiki.js, Outline) nach Prüfung; Schreiben in Quellen, wo unterstützt | – |

Was der Core dafür baut, steht in [1.3.11](../../roadmap/v1-3-11/index.md): Chat mit eigenen Werkzeugen, Volltext
und pgvector als Baustein, versiegelte Zugangsdaten der Verbindungen.

## Offen

- Kategorien der Artikel: frei oder an die Gliederung der Kurse angelehnt?
- Welche Quellen dürfen schreiben, und welche Aktionen brauchen immer eine Bestätigung durch einen Menschen?
- Embeddings bei externen Anbietern: nur mit ausdrücklicher Zustimmung je Quelle (Datenschutz)?
- Ersetzt Wissen in Learn die geplante [Software-Dokumentation](../software-doku/index.md) mit AFFiNE, oder wird
  AFFiNE eine Quelle?
