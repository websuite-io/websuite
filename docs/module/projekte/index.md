# Projekt

**Aktuelle Version:** v0.9.0 (Beta)

**Status:** ✅ in Betrieb · **Art:** App · **Code:** `modules/projekte/` (eigenes Repository folgt)

Arbeit für einen Kunden planen und verfolgen: Projekte an einer Organisation aus dem
[CRM](../crm/index.md), mit Aufgaben, Meilensteinen und Stand.

## Was dazugehört

- **Projekte** an einer Organisation, mit Status, Zeitraum, Verantwortlichem
- **Aufgaben** mit Status (Liste und Board), Zuständigem aus dem Team, Beginn, Frist, Beschreibung und
  Kommentaren; **Meine Aufgaben** über alle Projekte (seit 0.8); **Anhänge** (seit 0.9); **Import** aus CSV
  oder Excel (seit 0.9)
- **Meilensteine** und **Vorlagen** für Projekte (seit 0.8); Einträge bearbeiten, Vorlage je Produkt (seit 0.9)
- **Verlauf und Papierkorb** für Projekte, Meilensteine und Aufgaben (seit 0.8, Core 1.3.8)
- **Bezug zu Tickets** – ein Ticket gehört zu höchstens einem Projekt (seit 0.3); seit dem 21.10.2026 die Erweiterung *Tickets an Projekten* (`projekte.tickets`, braucht das Modul Tickets — die Projekte selbst nicht mehr)
- **Ansicht für den Kunden** im [Kunden-Portal](../kunden-portal/index.md) (seit 0.2), mit freigegebenen Meilensteinen und Aufgaben (seit 0.8)
- Anleitung für Nutzer: [So geht’s](hilfe.md) (das „?“ in der App)
- **Zeitplan** (Erweiterung `projekte.gantt`, seit 30.10.2026): Aufgaben als Balken, Meilensteine als Raute
- **Bausteine** (Erweiterung `projekte.bausteine`, seit 30.10.2026): was zum Kunden gehört und worauf
  Projekte aufbauen (Marketing-Thesis, Zielgruppe, Logo & CI) – eigene Arten mit Fragen; ein Meilenstein
  hat einen Baustein („… ausfüllen“/„… vorhanden“), seit 0.3.0 ohne „liefert/braucht“
  ([Plan und Stand](roadmap/v1-0/bausteine.md))
- **Einstellungen** mit den Schaltern der Erweiterungen (`/projekte/einstellungen`, seit 30.10.2026)
- **Projektseite mit Meilensteinen in der Mitte** und **Verbindungen** an der Seite (seit 30.10.2026):
  aufklappen, Status ändern, Aufgaben abhaken; Kunde, Ordner, Tickets, Bausteine, Produkt, Deck-Board
- **Nextcloud Deck** (Erweiterung `projekte.deck`, seit 30.10.2026): je Projekt ein Board, „In Deck
  öffnen“ an Meilenstein und Aufgabe; auf Wunsch (Schalter, 0.2) Aufgaben als Karten abgeglichen
- später: Zeiten (`projekte.zeiten`), Abhängigkeiten im Zeitplan, ERPNext (`projekte.erpnext`)

!!! warning "Annahme, vom Nutzer zu bestätigen"
    Seit 0.8 führt die WebSuite die Projekte selbst; ERPNext soll als Erweiterung dazukommen
    ([1.0](roadmap/v1-0/index.md)). Entschieden ist das noch nicht.

## Was es heute gibt (0.9)

| Wo | Was |
|---|---|
| `/projekte` | Liste (Datentabelle): Kennung, Name, Organisation, Status, Fortschritt (erledigte/alle Aufgaben), verantwortlich, fällig (rot, wenn vorbei); Filter Status, verantwortlich, fällig; „Neues Projekt“ mit Suche nach der Organisation und Wahl einer Vorlage |
| `/projekte/projekt/<id>` | In der Mitte die **Meilensteine** (Standard, seit 30.10.2026): je Zeile Stand als Punkt (offen, in Arbeit, überfällig, erreicht – `milestoneState`), Name, erledigte/alle Aufgaben, Frist, Platz `projekte.milestone` (Baustein); aufgeklappt Status (offen/erreicht) und Frist ändern, Aufgaben abhaken (offene zuerst) und anlegen, im Portal ein/aus, löschen, Platz `projekte.milestone.open` („In Deck öffnen“); „Ohne Meilenstein“ als eigener Eintrag. Umschalter (gemerkt je Browser, `projekte.ansicht`) auf **Liste** (nach Meilenstein, alles offen), **Board** (Spalten je Status, Karten ziehen) und **Zeitplan**. Rechts (am Handy darunter) **Verbindungen**: Kunde, Nextcloud-Ordner der Organisation (`GET /api/projekte/projects/{id}/folder` aus `crm/public` `organization_folder`, ohne Netz; nur bei sichtbarer Organisation) und der Platz `projekte.project.links` für Erweiterungen (je ein `LinkSection` aus `public/index.ts`; ohne einen Abschnitt keine Karte); darunter Status, verantwortlich, Beginn, fällig. Ein Klick auf eine Aufgabe öffnet sie (Status, Zuständig, Beginn, Frist, Meilenstein, Beschreibung, im Portal zeigen, Kommentare, Verlauf, Platz `projekte.task.open`); Verlauf des Projekts; „Als Vorlage speichern“; „Abschliessen“ bzw. „Wieder aufnehmen“. `?aufgabe=<id>` öffnet eine Aufgabe (Glocke, Suche) |
| `/projekte/aufgaben` | **Meine Aufgaben:** überfällig, heute, nächste 7 Tage, später, ohne Frist; abhaken; zuletzt erledigte |
| `/projekte/vorlagen` | Vorlagen neu anlegen, umbenennen, beschreiben, löschen; Meilensteine und Aufgaben anlegen, ändern, sortieren, löschen (Tage ab Beginn); Produkt (mit `projekte.leistungen`) – beim Anlegen eines Projekts mit diesem Produkt vorgeschlagen |
| `/projekte/import` | Aufgaben aus CSV oder Excel (Import des Core, Ziel `projekte.tasks`): Projekt nach Kennung oder Name (nur, was das Konto beschreiben darf), zuständig nur aus dem Team des Unternehmens des Projekts, fehlende Meilensteine entstehen; Dublette = gleicher Titel im Projekt |
| Anhänge | an jeder Aufgabe, 20 MB je Datei, 20 je Aufgabe; Typ am Inhalt (Bilder, PDF angezeigt, sonst Download), `nosniff`, `sandbox`; entfernen nur, wer hochlud, oder ein Administrator; im Papierkorb mit der Aufgabe |
| Seite der Organisation im CRM | Beitrag „Projekte“ (Platz `crm.organization`): laufende Projekte mit Fortschritt, abgeschlossene auf Wunsch, neues Projekt an dieser Organisation |
| Tabellen | `projekte_projects`, `projekte_milestones`, `projekte_tasks` (Verlauf und Papierkorb), `projekte_task_comments` und `projekte_task_attachments` (nur lesbar), `projekte_templates` – gemeinsam (`scope="shared"`) je Unternehmen, über `/api/db` |
| `/api/projekte` | `POST tasks/{id}/comments`, `DELETE comments/{id}` (nur der Schreibende oder ein Administrator), `POST projects/{id}/template` (Vorlage anwenden, nur aus dem Unternehmen des Projekts), `POST projects/{id}/save-template`; seit 0.9 `GET|POST tasks/{id}/attachments`, `GET|PATCH|DELETE attachments/{id}`, `GET|PUT notifications` (eigenes Konto) |
| Glocke | zugeteilt, kommentiert, Frist erreicht (Zeitplan `projekte.due`, stündlich, je Frist einmal) – nur an das Team; je Konto abschaltbar (Glocken-Symbol auf „Meine Aufgaben“, seit 0.9) |
| Suche | Projekte (Name, Kennung, Organisation) und Aufgaben (Titel) |
| MCP | `projekte_list`, `projekte_get`, `projekte_create` (mit `template_id`), `projekte_add_task`, `projekte_update_task`, `projekte_complete_task`, `projekte_my_tasks`, `projekte_comment_task`, `projekte_templates` |
| Sicherung | alle sechs Tabellen mit den Dateien der Anhänge; einlesen nur, was fehlt; Zuständige und Verantwortliche nur aus dem Team |
| Tickets (Erweiterung `projekte.tickets`) | ein Ticket gehört zu höchstens einem Projekt: Auswahl auf der Ticket-Seite (Platz `tickets.ticket`), Liste unter „Verbindungen“ auf der Projektseite (Platz `projekte.project.links`, offene zuerst, Status als Punkt), Tabelle `projekte_ticket_links` (in der Datenbank `projekte_ticketlink`) — [0.3](roadmap/v0-3/index.md), [0.4](roadmap/v0-4/index.md); beim Aufteilen eines Tickets kommt das neue in das Projekt, in dem das alte jetzt steht (`ticket_split`, 30.10.2026) |
| Zeitplan (Erweiterung `projekte.gantt`) | dritte Ansicht „Zeitplan“ an der Projektseite (Platz `projekte.project.timeline`, ohne Erweiterung keine): je Aufgabe ein Balken von Beginn bis Frist (fehlt eines, ein Tag; rot, wenn überfällig), Meilensteine als Raute, Linie für heute, Wochen oder Monate als Achse; ziehen oder Pfeiltasten verschieben Beginn und Frist um ganze Tage (über `/api/db`, dieselben Rechte); Aufgaben ohne Termin nur gezählt |
| Bausteine (Erweiterung `projekte.bausteine`) | Seite `/projekte/bausteine` (Bausteinarten – anlegen nur mit Recht `projekte.bausteine.arten` –, alle Bausteine mit Stand), je eine eigene Seite über den ganzen Bildschirm zum Bearbeiten einer Art (`/projekte/bausteine/art/<id>`: Bereiche mit Fragen) und zum Ausfüllen eines Bausteins (`/projekte/bausteine/<id>`), Karte an der Organisation (Platz `crm.organization`), Baustein am Meilenstein als Knopf „… ausfüllen“/„… vorhanden“ (`projekte.milestone`), „+ Baustein“ im Projekt (`projekte.milestones.add`) und in Vorlagen (`projekte.template.items`), Feld „Baustein“ an Meilensteinen einer Vorlage (`projekte.template.milestone`, `ext` `{type}` über `register_template_part`); höchstens ein Baustein je Meilenstein; ein fertiger Baustein hakt Meilensteine mit ihm in allen laufenden Projekten des Kunden ab; Tabellen `projekte_asset_types`, `projekte_assets`, `projekte_asset_files`, `projekte_milestone_assets`; Suche, Sicherung, Demo, MCP (`projekte_bausteine`, `projekte_baustein_speichern`); seit 0.4.0 Platz `projekte.bausteine.asset` auf der Seite eines Bausteins und Anbieter fürs Kunden-Portal (`register_asset_portal` in `public/`) – der Kunde beantwortet freigegebene Fragen selbst ([`kundenportal.bausteine`](../kunden-portal/index.md)); das Feld zu einer Frage (`AnswerField`) und die Rechnung dazu (`answers.ts`) stehen in `public/` — [Plan und Stand](roadmap/v1-0/bausteine.md) |
| Nextcloud Deck (Erweiterung `projekte.deck`, 0.2.0 Beta) | je Projekt ein Board in Deck (Tabelle `projekte_deck_boards`, nur lesbar über `/api/db`, je Unternehmen des Projekts): unter „Verbindungen“ als Link ↗, wählen nur Administratoren mit Schreibrecht am Projekt (Verbindung der Art `nextcloud`, Board aus `GET /boards` der Deck-API; nur was Deck gerade nennt); „In Deck öffnen“ an aufgeklappten Meilensteinen (`projekte.milestone.open`) und in der Aufgabe (`projekte.task.open`); Adresse `…/index.php/apps/deck/board/{id}` baut der Server aus der Verbindung. `/api/projekte/deck` (`GET|PUT projects/{id}`, `GET boards`) nur mit Sitzung; Sicherung (einlesen nur, was fehlt, nur an beschreibbaren Projekten). **Abgleich (0.2)**, Schalter „Aufgaben mit Karten abgleichen“ unter Projekte → Einstellungen (Platz `projekte.settings`, Vorgabe aus, einschalten nur Administratoren mit frischer Anmeldung, `GET|PUT settings`, `POST settings/sync`): je Meilenstein ein Stack (Name = Meilenstein, vorhandener Stack gleichen Namens wird genommen, umbenannt folgt er; ohne Meilenstein „Ohne Meilenstein“), je Aufgabe eine Karte mit Titel, Beschreibung, Frist; erledigt über `done` (Deck ab 1.12) oder archiviert (ältere). WebSuite → Deck sofort (`post_save`, Papierkorb `trashed`/`restored`, Warteschlange `projekte_deck_outbox`, im Request höchstens 10 Aufgaben mit 8 s Zeitgrenze), Deck → WebSuite (Titel, Erledigt) im Zeitplan `projekte.deck.sync` (5 Min., jede Minute, solange etwas wartet; je Lauf höchstens 200 Aufgaben). Konflikt: die spätere Änderung gewinnt (`lastModified` gegen `updated_at`). Gelöschte Aufgabe → Karte archiviert, nie gelöscht; Karte in Deck weg → Zuordnung `gone`, Aufgabe bleibt. Fehler als Satz ohne Interna am Schalter (Punkt mit Tooltip), Wiederholung mit wachsendem Abstand (bis 1 Std.), nach einem Fehler 5 Min. nichts im Request. Zuordnungen `projekte_deck_cards` und `projekte_deck_stacks` (nur lesbar, in der Sicherung); „In Deck öffnen“ an der Aufgabe direkt auf `…/board/{b}/card/{c}` (`cards` in `GET projects/{id}`); Messpunkt `projekte.deck.project` |
| `/projekte/einstellungen` | Erweiterungen ein- und ausschalten (`ModuleExtensions`, nur Administratoren), Platz `projekte.settings` |
| Kunden-Portal | Schalter „Im Kunden-Portal zeigen“ (Vorgabe aus); `modules/projekte/public/` gibt Kunden nur Stand, Termine, Fortschritt, die freigegebenen Meilensteine (Vorgabe an) und Aufgaben (Vorgabe aus; nur Titel, Status, Frist), deren Anhänge nur mit eigenem Schalter je Anhang (seit 0.9) – nie Kommentare, nie Personen, nichts aus dem Papierkorb – [Kunden-Portal 0.3](../kunden-portal/roadmap/v0-3/index.md) |

**Zuständig und verantwortlich** ist nur, wer zum Team des Unternehmens des Projekts gehört
(`companies.is_team_member`) – nie ein Portal-Konto, geprüft am Modell, also auf jedem Weg (Oberfläche,
`/api/db`, MCP, Import); eine Sicherung lässt Fremde leer.

**Kennung** nach dem ID-Schema des CRM: `O{id}PR{n}` – die Organisation, dann die Nummer des
Projekts an ihr (ohne Organisation `PR{n}`). Das Schema sieht dazwischen das Produkt vor
(`O{id}P{id}PR{id}`); Produkte gibt es noch nicht. Kommen sie, wird das Schema erweitert,
vergebene Kennungen bleiben.

Status: geplant, läuft, pausiert, abgeschlossen, abgebrochen. Abschliessen setzt `closed_at`,
abhaken `done_at`. Eine gelöschte Organisation lässt ihre Projekte stehen.

## Offen

- Was heißt „Projekt soll erweitert werden“ genau – gibt es ein bestehendes Projekt-System
  (z. B. in NocoDB), das hier aufgeht? Ein Import aus NocoDB ist in 0.1 nicht dabei.
- **Vorläufig entschieden (19.10.2026):** Aufgaben im Modul selbst;
  [Nextcloud Deck](../tickets/index.md#erweiterungen) später als Erweiterung, die Aufgaben spiegelt. Seit
  30.10.2026 verknüpft `projekte.deck` je Projekt ein Board und öffnet es; mit dem Schalter des Abgleichs
  (0.2) werden die Aufgaben Karten in Deck.

Was geplant ist: [Roadmap](roadmap/index.md).
