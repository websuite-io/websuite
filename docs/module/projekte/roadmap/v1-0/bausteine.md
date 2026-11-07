# Bausteine — was zum Kunden gehört und worauf Projekte aufbauen

**Status:** ✅ gebaut am 30.10.2026 als Erweiterung **`projekte.bausteine`** 0.1.0 (Beta) — geplant und gebaut am selben Tag;
✅ 0.2.0 (Beta) am selben Tag: Bereiche und eigene Seiten (unten); ✅ 0.3.0 (Beta) am selben Tag: nur noch
„Baustein“ am Meilenstein (unten); ✅ 0.4.0 (Beta) am selben Tag: [Fragen im Kunden-Portal](#040--fragen-im-kunden-portal). Braucht
Core 1.3.8 (Verlauf, Papierkorb, Suche) und Projekt 0.9. Gehört zu [Projekt 1.0](index.md#erweiterungen-optional-je-kunde).

Gewünscht am 30.10.2026 (sinngemäß): Projekte hängen zusammen. Für eine Webseite wird eine
Marketing-Thesis erstellt — sie gehört aber nicht zur Webseite, sondern zum Kunden und wird auch für
Local Ads und bezahlte Werbung gebraucht. Bestimmte Meilensteine sollen als **Bausteine** gelten, die
dem Kunden gehören und auf denen man aufbaut: startet man Local Ads, ist der Meilenstein schon
erreicht, weil die Thesis existiert — oder sie ist Vorbedingung. Welche Bausteine es gibt, was dazu
gehört, wie man sie erstellt und welche Fragen zu beantworten sind, legt der Nutzer selbst an.

**Warum 1.0 und keine eigene Version:** 1.0 ist die laufende Version der Projekte, und Bausteine sind
eine Erweiterung mit eigener Nummer (0.1.0) wie `projekte.gantt`. Das Modul selbst bekommt nur Plätze
(siehe unten) — dafür braucht es keine neue Version.

**Warum eine Erweiterung:** nicht jeder Kunde arbeitet mit wiederkehrenden Bausteinen
([Grundsatz](../../../../konzept/erweiterungen.md)). Abgeschaltet sind Seite, Karten, Hinweise an
Meilensteinen, „+ Baustein“, Router, Tabellen in `/api/db`, Suche, Sicherung, MCP, Demo-Daten und das Nachführen
der Meilensteine weg; die Daten bleiben, auch die Bausteine in Vorlagen.

## Begriffe

| Begriff | Was es ist |
|---|---|
| **Bausteinart** (engl. *asset type*) | Die Vorlage: Name, „So erstellst du das“ (Markdown), Bereiche mit Fragen (Text, langer Text, Auswahl, Link, Liste, Datei; Pflicht ja/nein), optional „gültig für N Monate“. Je Unternehmen. Anlegen und ändern nur mit dem Recht `projekte.bausteine.arten` (Administratoren haben es). |
| **Baustein** (engl. *asset*) | Eine Bausteinart für einen Kunden (Organisation aus dem CRM): Antworten, Dateien, Status, Version, entstanden in Projekt X. Höchstens einer je Art und Kunde (und Unternehmen). |
| **Status** | *Entwurf* → *fertig* (Pflichtfragen beantwortet; Version zählt hoch) → *zu prüfen*, wenn die Gültigkeit abgelaufen ist. Erneut „fertig“ setzen bestätigt ihn (neue Version). |
| **Baustein am Meilenstein** | Höchstens einer je Meilenstein (seit 0.3.0; bis 0.2.0 „liefert“ oder „braucht“). Ist er beim Kunden fertig, gilt der Meilenstein als erreicht; am Meilenstein steht „… ausfüllen“, „… vorhanden“, „– Entwurf“ oder „– zu prüfen“. |

## Plätze im Modul (Projekte bleibt ohne die Erweiterung lauffähig)

| Platz | Wofür |
|---|---|
| `projekte.milestone` (Frontend) | Je Meilenstein in der Liste der Baustein als Knopf: „… ausfüllen“, „… vorhanden“, „– Entwurf“, „– zu prüfen“ (0.3.0) |
| `projekte.milestones.add` (Frontend, 0.3.0) | Neben „Meilenstein hinzufügen“ im Projekt: „+ Baustein“ |
| `projekte.template.milestone` (Frontend) | Je Meilenstein einer Vorlage das Feld „Baustein“ (0.3.0; vorher liefert/braucht) |
| `projekte.template.items` (Frontend, 0.3.0) | Neben „Meilenstein“ in der Vorlage: „+ Baustein“ |
| `ext` an Meilensteinen in Vorlagen (Backend) | `register_template_part(key, clean, apply, collect, module)` in `projekte/public`: `clean_items` prüft den Teil, `apply_template` und „Als Vorlage speichern“ geben ihn an die Erweiterung — nur, solange sie an ist |
| `/projekte/einstellungen` | Einstellungsseite der Projekte mit `ModuleExtensions` (bisher fehlte sie) und Platz `projekte.settings` |
| `crm.organization` (gibt es) | Karte „Bausteine“ an der Organisation |

## Punkte

| Punkt | Aufwand | Status |
|---|---|---|
| **Modelle und Rechte:** `projekte_asset_types`, `projekte_assets` (Verlauf, Papierkorb), `projekte_asset_files` (nur lesbar), `projekte_milestone_assets`; je Unternehmen; Bausteinarten schreiben nur mit Recht (`Table.access`); Prüfungen im Modell (Fragen, Antworten, Pflicht bei „fertig“, Kunde und Art im selben Unternehmen) | 1 Tag | ✅ Erledigt: 30.10.2026 — dazu `answers_text` für die Suche (JSON maskiert Umlaute) |
| **Endpunkte** `/api/projekte/bausteine`: Stand an einer Organisation, Stand an einem Projekt, Dateien hochladen/ausliefern/entfernen (Typ am Inhalt, Grenzen, nie als Seite) | ½ Tag | ✅ Erledigt: 30.10.2026 |
| **Meilensteine:** liefert/braucht am Meilenstein und in Vorlagen; beim Anlegen aus der Vorlage und wenn ein Baustein fertig wird, gelten liefernde Meilensteine in allen Projekten des Kunden als erreicht; „braucht“ zeigt „wartet auf …“ | 1 Tag | ✅ Erledigt: 30.10.2026 — nur laufende Projekte (nicht abgeschlossen/abgebrochen) |
| **Oberfläche:** Seite „Bausteine“ in der Seitenleiste der Projekte (Arten mit Fragen-Editor, alle Bausteine), Karte an der Organisation und am Projekt, Hinweise an Meilensteinen, Formular zum Ausfüllen mit „So erstellst du das“ (Markdown ohne `{@html}`) | 1½ Tage | ✅ Erledigt: 30.10.2026 — Bildschirmfotos hell/dunkel 390/1280 im Browser-Test (`bausteine.browser.mjs`) |
| **Suche, Sicherung, Demo, Leistungstest, MCP** (`projekte_bausteine`, `projekte_baustein_speichern`) | 1 Tag | ✅ Erledigt: 30.10.2026 — Messpunkte grün (Faktor 20: Karte an der Organisation 8 ms, 13 Abfragen) |
| **Sicherheitsreview**: Rechte, Unternehmen, Organisationen, Dateien, Markdown, Sicherung, Suche, Vorlagen, Automatik an Meilensteinen, aus heißt aus | ½ Tag | ✅ Erledigt: 30.10.2026 — Funde behoben, je mit Test (Sicherung) |
| **Kunden-Portal:** der Kunde beantwortet die Fragen eines Bausteins selbst (Freigabe je Baustein, nur Antworten, keine internen Notizen) | 1 Tag | ✅ Erledigt: 30.10.2026 — in 0.4.0, [unten](#040--fragen-im-kunden-portal) |
| **Doku:** Modulseite, So geht’s, `testen.md` | ¼ Tag | ✅ Erledigt: 30.10.2026 |

Erledigt: 30.10.2026 (`projekte.bausteine` 0.1.0, Beta). Tests: 15 in `test_bausteine.py` (Rechte,
Unternehmen, Pflicht, Version, Gültigkeit, Dateien, Meilensteine, Vorlagen, Suche, MCP, Sicherung, aus
heißt aus), 9 in Vitest (`logic.test.ts`, `aus.test.ts`), Browser-Test `bausteine.browser.mjs`.

## 0.2.0 — Bereiche und eigene Seiten

Gewünscht am 30.10.2026 (sinngemäß): Das Anlegen in der Seitenleiste (Sheet) passt nicht. Eine
Marketing-Thesis hat viele Bereiche, Frage 1 bis 8 und mehr müssen anlegbar und ausfüllbar sein – etwa
eine Zielgruppe definieren. Das soll den ganzen Bildschirm füllen, wie das Modul Skript, und schlicht sein.

| Punkt | Status |
|---|---|
| **Bereiche:** `sections` an der Bausteinart (`[{id, label, help}]`), jede Frage mit `section`; Fragen ohne passenden Bereich kommen in den ersten, ältere Arten bekommen einen Bereich ohne Namen (Migration `0003_bereiche` und Leselogik `with_sections`); gespeichert nach Bereichen geordnet; höchstens 20 Bereiche | ✅ Erledigt: 30.10.2026 |
| **Fragenart „Liste“:** mehrere Einträge (höchstens 50, je 2000 Zeichen); Text an einer Listenfrage wird Zeile für Zeile eine Liste, eine Liste an einer Textfrage bleibt als Zeilen erhalten | ✅ Erledigt: 30.10.2026 |
| **Bausteinart bearbeiten** als eigene Seite `/projekte/bausteine/art/<id>` (neu: `/art/neu`): Name als Titel, Gültigkeit klein darunter, links „So erstellst du das“ (Schreiben/Vorschau) und die Bereiche, in der Mitte der gewählte Bereich mit seinen Fragen als Liste (Ziehen, ⋯-Menü: Hinweis, nach oben/unten, in anderen Bereich, entfernen); speichert von selbst | ✅ Erledigt: 30.10.2026 |
| **Baustein ausfüllen** als eigene Seite `/projekte/bausteine/<id>` (neu: `/neu?art=…&organisation=…`): Bereiche links, große Felder, Fortschritt der Pflichtfragen, Entwurf speichert von selbst, Fertig/Version/Bestätigen, Verlauf, Dateien, „Weiter“ zum nächsten Bereich, „Zurück“ dorthin, woher man kam (`?von=`, nur Wege in der App) | ✅ Erledigt: 30.10.2026 |
| **Einstieg** von der Seite „Bausteine“, der Organisation und dem Projekt als Links; die Sheets sind weg; alte Adressen `?art=`/`?baustein=` leiten weiter; Suche und Verweise zeigen auf die neuen Seiten | ✅ Erledigt: 30.10.2026 |
| **Sicherung, MCP, Suche, Demo:** Bereiche im Rundlauf (ältere Sicherungen ohne Bereiche gehen), MCP liefert `sections` und nimmt Listen, Suche findet Listeneinträge; Demo-Thesis in vier Bereichen mit zwölf Fragen | ✅ Erledigt: 30.10.2026 |

Erledigt: 30.10.2026 (`projekte.bausteine` 0.2.0, Beta). Tests: 9 in `test_bereiche.py`, 5 neue in
`logic.test.ts`, Browser-Test `bausteine.browser.mjs` (ausfüllen über Bereiche mit Liste; neue Art mit
Bereich und Frage, speichert von selbst).

## 0.3.0 — nur noch „Baustein“

Gewünscht am 30.10.2026 (sinngemäß): liefert/braucht und das kleine Zeichen am Meilenstein sind zu
kompliziert. Am Meilenstein soll einfach „Baustein: Marketing-Thesis“ stehen und deutlich „ausfüllen“ oder
„vorhanden“ zeigen; in der Vorlage ein Knopf „+ Baustein“.

| Punkt | Status |
|---|---|
| **Nur „Baustein“:** „braucht“ entfällt in Oberfläche, API, MCP und Vorlagen; höchstens ein Baustein je Meilenstein (Eindeutigkeit in der Datenbank, Meldung „Dieser Meilenstein hat schon einen Baustein.“). Migration `0004_nur_baustein`: Verknüpfungen „braucht“ gelöscht, bei mehreren je Meilenstein bleibt die älteste; Vorlagen von `{delivers, needs}` auf `{type}` (die erste gelieferte Art). Ältere Vorlagen (`clean_part`) und Sicherungen bleiben lesbar, Zeilen „braucht“ fallen weg | ✅ Erledigt: 30.10.2026 |
| **Deutlich am Meilenstein:** Knopf „Marketing-Thesis ausfüllen“ (öffnet die Ausfüllseite für den Kunden des Projekts; der Baustein entsteht beim ersten Speichern, entstanden in diesem Projekt), „Marketing-Thesis vorhanden“ (öffnet ihn), „– Entwurf“, „– zu prüfen“; bei 390 px unter dem Titel; ohne Kunden am Projekt nur der Name | ✅ Erledigt: 30.10.2026 |
| **„+ Baustein“** in der Vorlage (neben „Meilenstein“) und im Projekt (neben „Meilenstein hinzufügen“): Menü mit den Arten des Unternehmens, legt einen Meilenstein mit dem Namen der Art und ihr als Baustein an; im Projekt gleich erreicht, wenn der Baustein beim Kunden fertig ist. An Meilensteinen der Vorlage ein Feld „Baustein“ statt liefert/braucht | ✅ Erledigt: 30.10.2026 |
| **Karte „Bausteine“ am Projekt** entfällt (durch Knopf und „+ Baustein“ überflüssig); die Karte an der Organisation bleibt, ohne „liefert/braucht“ | ✅ Erledigt: 30.10.2026 |
| **Automatik bleibt:** Baustein fertig → Meilensteine mit ihm in laufenden Projekten des Kunden erreicht; neues Projekt aus Vorlage bei fertigem Baustein → Meilenstein sofort erreicht | ✅ Erledigt: 30.10.2026 |

Erledigt: 30.10.2026 (`projekte.bausteine` 0.3.0, Beta). Tests: `test_bausteine.py` angepasst (ein Baustein
je Meilenstein, Vorlagen aus 0.2 lesbar, Sicherung mit „braucht“-Zeile), `aus.test.ts` mit den neuen Plätzen,
Browser-Test `bausteine.browser.mjs` nach dem Beispiel Webseite/Local Ads.

## Seitenleiste der Bereiche

Gewünscht am 30.10.2026: Bereiche direkt in der Seitenleiste umbenennen, verschieben und löschen – nicht nur
über den Kopf in der Mitte.

| Punkt | Status |
|---|---|
| **Bereiche in der Leiste:** ⋯ je Bereich (Umbenennen in der Zeile, Nach oben/unten, Hinweis zum Bereich, Neuer Bereich danach, Bereich entfernen), Ziehen und Alt + Pfeil zum Sortieren, am Handy langes Tippen; das ⋯ am Kopf des Bereichs bleibt. Braucht Core 1.3.8 ([Menü je Eintrag](../../../../roadmap/v1-3-8/index.md#menü-je-eintrag-der-seitenleiste)) | ✅ Erledigt: 30.10.2026 |

Erledigt: 30.10.2026 (`projekte.bausteine` 0.3.0, ohne neue Nummer – nur Oberfläche). Tests: Browser-Test
`bausteine.browser.mjs` „Bereiche in der Seitenleiste …“ (mit axe).

## 0.4.0 — Fragen im Kunden-Portal

Gewünscht am 30.10.2026: Der Kunde beantwortet die Fragen eines Bausteins selbst im Kunden-Portal. Im Team
am Baustein „Im Portal freigeben“ (je Baustein, auf Wunsch nur bestimmte Bereiche oder Fragen), Stand „wartet
auf Kunde“; im Portal „Fragen für Sie“ mit derselben Bedienung. Fertig setzt nur das Team.

**Wie es gebaut ist:** als Erweiterung des Portals, **`kundenportal.bausteine`** 0.1.0 (Beta, `depends_on`
Projekte) – nach dem Muster von `kundenportal.projekte`. Die Bausteine kennen das Portal nicht: sie melden
in `projekte/public` einen Anbieter an (`register_asset_portal`, `portal.py`), der allein entscheidet, was
ein Kunde von einem Baustein lesen und ändern darf, und bieten auf der Seite eines Bausteins den Platz
`projekte.bausteine.asset` an. Die Freigabe selbst (welche Fragen, wartet/gesendet) hält die Erweiterung des
Portals (`kundenportal_bausteine_assetrelease`). Das Feld zu einer Frage (`AnswerField`) und die Rechnung
(Fortschritt, Pflicht, `withSections`) stehen seither in `projekte/public` – Team und Portal nutzen dasselbe.

| Punkt | Status |
|---|---|
| **Anbieter in `projekte/public`:** `register_asset_portal`/`asset_portal()` (aus, wenn `projekte.bausteine` aus ist), `AssetNotFound`; `portal.py`: nur Bausteine der Organisation **und** des Unternehmens, nicht im Papierkorb; nur freigegebene Fragen, ihre Antworten und Dateien; speichern nur freigegebene Felder, die übrigen bleiben; ein fertiger Baustein, den der Kunde ändert, wird ein Entwurf (die Version zählt nicht hoch, keine Meilensteine); Dateien nur an freigegebenen Dateifragen, entfernen nur eigene | ✅ Erledigt: 30.10.2026 |
| **Team:** „Im Portal freigeben“ links unter dem Stand – Dialog „Alle Fragen“ / „Nur diese Fragen“ (Bereiche und Fragen zum Anhaken); danach „Im Portal: wartet auf Kunde“ bzw. „vom Kunden gesendet am …“ mit „Freigabe ändern“/„Erneut freigeben“ und „Freigabe beenden“. Freigeben darf, wer den Baustein ändern darf (`base_queryset` wie `/api/db`), nur mit Sitzung | ✅ Erledigt: 30.10.2026 |
| **Portal:** „Fragen für Sie“ in der Seitenleiste (nur mit Fragen, Zahl der wartenden), Karte auf der Übersicht (wartende), Seite je Baustein: Bereiche untereinander, große Felder, Fortschritt, speichert von selbst, „An das Team senden“ (verlangt die freigegebenen Pflichtfragen); danach nur lesen; Abschnitt in der Hilfe des Portals (Platz `kundenportal.help`) | ✅ Erledigt: 30.10.2026 |
| **Rechte:** nur Zugänge der Organisation im Unternehmen des Bausteins; sichtbar, wenn der Zugang das Projekt sieht, in dem der Baustein entstand (ohne Projekt: alle Projekte – wie Anliegen ohne Projekt); schreiben, senden, hochladen nur ohne „nur lesen“ und nicht in der Kundenansicht; alles andere 404 | ✅ Erledigt: 30.10.2026 |
| **Glocke:** „{Organisation} hat „{Baustein}“ im Portal beantwortet“ für den, der freigab; Ereignisse `kundenportal.bausteine.released`/`.sent`/`.uploaded` im Ereignisspeicher | ✅ Erledigt: 30.10.2026 |
| **Dateien mit den Grenzen des Portals:** Bytes je Tag (`register_upload_bytes`, gezählt aus dem Ereignisspeicher – auch Gelöschtes), Downloads je Stunde (`limit_downloads`), 20 MB je Datei und 30 je Baustein wie im Team, Typ am Inhalt, nie als Seite | ✅ Erledigt: 30.10.2026 |
| **Eigene Daten mitnehmen:** `fragen/fragen.json` im ZIP – nur freigegebene Fragen mit Antworten | ✅ Erledigt: 30.10.2026 |
| **Aus heißt aus:** `kundenportal.bausteine` aus → Router, Seiten, Karte, Knopf am Baustein, Teil im ZIP weg; `projekte.bausteine` aus → kein Anbieter, Portal liefert nichts (404/leer); Portal aus → auch der Router fürs Team. Die Freigaben bleiben | ✅ Erledigt: 30.10.2026 |
| **Sicherheitsvertrag:** neue Endpunkte in `products/websuite/security_contract.py` (`TEAM`: Freigabe nur mit Schreibrecht am Baustein; Upload: Eingabe zuerst, dann nur Portal-Konten) | ✅ Erledigt: 30.10.2026 |
| **Sicherheitsreview** des Portal-Teils und des Anbieters: Rechte (Zugang, Projekt, Organisation, Unternehmen), nur freigegebene Felder auf allen Wegen (Dateien, ZIP), Fertigsetzen, Dateien, Glocke, Team nur mit Sitzung, aus heißt aus | ✅ Erledigt: 30.10.2026 — ein Fund behoben, mit Test |
| **Stand in der Liste und im CRM:** in Projekte → Bausteine und an der Karte „Bausteine“ der Organisation ein hohler Punkt mit Tooltip – gelb „Im Portal: wartet auf Kunde“, grün „vom Kunden gesendet am …“. Die Bausteine bieten den Platz `projekte.bausteine.asset.state` (Prop `assetId`), die Erweiterung trägt `ReleaseDot.svelte` bei und fragt alle Punkte einer Seite in einer Anfrage (`GET /api/kundenportal-bausteine/states?ids=…`, höchstens 500, nur Bausteine, die das Konto im Team sieht – `team_visible` im Anbieter, `base_queryset` wie `/api/db`). Aus heißt aus: ohne die Erweiterung kein Punkt, der Endpunkt antwortet 404 | ✅ Erledigt: 30.10.2026 |
| **Mail an den Kunden bei einer Freigabe:** an die aktiven Zugänge der Organisation im Unternehmen des Bausteins, die ihn sehen (Projekt-Rechte wie im Portal), je Mail einzeln, in ihrer Sprache, mit Absender und Portal-Adresse des Unternehmens; nur Name und Link, keine Fragen, keine Antworten. Über den Mail-Baustein des Portals (`mail_customers`, `register_mail_kind` in `kundenportal/public`), abschaltbar je Zugang unter **Konto → Benachrichtigungen** („Neue Fragen für Sie“, gespeichert in `notify_more`, Migration `kundenportal.0008`). Bremse: je Baustein eine Runde je Stunde, je Konto im Team 30. Der Toast nennt die Zahl der Zugänge | ✅ Erledigt: 30.10.2026 |

Erledigt: 30.10.2026 (`projekte.bausteine` 0.4.0, `kundenportal.bausteine` 0.1.0, Beta). Nachtrag am selben Tag:
Stand in Liste und CRM, Mail bei einer Freigabe – 8 Tests in `test_mail_stand.py` (Empfänger nach Rechten,
nichts Internes in der Mail, Bremse, Schalter je Zugang, ohne Mailserver, aus heißt aus, Stand nur für
sichtbare Bausteine, Grenze 500), Vitest `releaseStates.test.ts`, zweiter Browser-Test in `fragen.browser.mjs`
(Punkt mit Tooltip, axe in Liste, an der Organisation und auf der Kontoseite). Tests: 17 in
`kundenportal/extensions/bausteine/backend/test_api.py` (nur freigegebene Fragen, Kunde schreibt nur
freigegebene Felder, kann nicht fertig setzen, Senden mit Pflicht und Glocke, danach nur lesen, fremde
Organisation und fremdes Unternehmen, Rechte je Zugang und Projekt, Dateien und Grenze je Tag, Freigabe nur
mit Recht, Papierkorb, ZIP, aus heißt aus dreimal), Vitest `aus.test.ts` der Erweiterung, Browser-Test
`kundenportal/frontend/browser/fragen.browser.mjs` (mit axe, Bildschirmfotos hell/dunkel 390/1280 mit
`PORTAL_FOTOS`).

## Was gebaut ist

| Wo | Was |
|---|---|
| `/projekte/bausteine` | Seitenleiste „Bausteine“: Bausteinarten (anlegen, ändern, löschen nur mit Recht); alle Bausteine aller Kunden mit Stand, Filter und Suche; `?art=`/`?baustein=` leiten auf die eigenen Seiten weiter |
| `/projekte/bausteine/art/<id>` | Bausteinart über den ganzen Bildschirm: Name, Gültigkeit, „So erstellst du das“, Bereiche mit Fragen (0.2.0) |
| `/projekte/bausteine/<id>` | Baustein ausfüllen: „So erstellst du das“ (Markdown als Elemente, nie rohes HTML; Links über `safeHref`), Bereiche, je Frage ein Feld (auch Liste), Dateien (20 MB, 30 je Baustein, Typ am Inhalt, `nosniff`, `sandbox`), Entwurf/Fertig/Bestätigen, Verlauf |
| CRM-Organisation | Karte „Bausteine (n von m fertig)“: Stand je Art, Projekte mit Meilensteinen dazu |
| Projekt | an jedem Meilenstein mit Baustein ein Knopf „… ausfüllen“/„… vorhanden“/„– Entwurf“/„– zu prüfen“ (ausfüllen – entstanden in diesem Projekt); „+ Baustein“ neben „Meilenstein hinzufügen“ (0.3.0) |
| Vorlagen | je Meilenstein das Feld „Baustein“ (`ext` `{type}` über `register_template_part`), „+ Baustein“ (0.3.0) |
| `/projekte/einstellungen` | neue Einstellungsseite der Projekte mit `ModuleExtensions` |
| Tabellen | `projekte_asset_types` (Recht über `Table.access`), `projekte_assets` (Verlauf, Papierkorb), `projekte_asset_files` (nur lesbar), `projekte_milestone_assets` |
| `/api/projekte/bausteine` | `GET organizations/{id}`, `GET projects/{id}`, `GET|POST assets/{id}/files`, `GET|DELETE files/{id}` |
| Kunden-Portal (0.4.0) | Anbieter `register_asset_portal` (`portal.py`), Platz `projekte.bausteine.asset`; Freigabe und Seiten in der Erweiterung `kundenportal.bausteine` (`/kundenportal/fragen`) |
| Suche, MCP, Sicherung, Demo, Leistung | Bausteine nach Art, Kunde, Antworten; `projekte_bausteine`, `projekte_baustein_speichern`; Rundlauf (Arten nur mit Recht); vier Beispielarten; drei Messpunkte |

## Offen

- **Glocke**, wenn ein Baustein fertig wird und dadurch Meilensteine erreicht sind.
- **Dateien über MCP** und eine Vorschau der Antworten in der Karte an der Organisation.

## Entscheidungen (vom Nutzer zu bestätigen)

| Frage | Vorschlag |
|---|---|
| Name | „Bausteine“ (engl. „Assets“) |
| Einer je Art und Kunde? | Ja — sonst wäre unklar, welche Thesis gilt. Neue Fassungen zählen als Version am selben Baustein, der Verlauf hält die Änderungen fest. |
| Zählt ein Baustein „zu prüfen“ als vorhanden? | Nein — nach Ablauf der Gültigkeit erreicht er keine Meilensteine mehr, bis ihn jemand erneut „fertig“ setzt. Schon erreichte Meilensteine bleiben erreicht. |
| Wo werden Bausteinarten gepflegt? | Auf einer eigenen Seite „Bausteine“ in der Seitenleiste der Projekte, nicht in den Einstellungen — pflegen dürfen auch Konten mit Recht, nicht nur Administratoren, und die Seite zeigt zugleich alle Bausteine. Die Einstellungsseite der Projekte schaltet die Erweiterung. |
| Abgeschlossene Projekte | Ein fertiger Baustein hakt nur Meilensteine in laufenden Projekten ab — abgeschlossene und abgebrochene bleiben, wie sie sind. |
| „Liefert“ und „braucht“? | Bestätigt am 30.10.2026: nein — seit 0.3.0 nur „Baustein“ am Meilenstein, höchstens einer. |
| Wird ein Meilenstein abgehakt, wird der Baustein fertig? | Nein — fertig ist ein Baustein, wenn seine Pflichtfragen beantwortet sind und jemand ihn fertig setzt. Umgekehrt (Baustein fertig → Meilenstein erreicht) schon. |
| Zugangsdaten | keine Passwörter in Bausteinen — die Beispiel-Art „Zugänge“ hält nur fest, *welche* es gibt; Passwörter gehören ins Modul Zugänge. |
| Welches Portal-Recht braucht ein Zugang für „Fragen für Sie“? (0.4.0) | Kein neues Recht: die Projekte des Zugangs. Er sieht einen Baustein, wenn er das Projekt sieht, in dem der Baustein entstand; ohne Projekt nur, wer alle Projekte sieht (wie Anliegen ohne Projekt). Antworten nur ohne „nur lesen“. |
| Ändert der Kunde einen fertigen Baustein? (0.4.0) | Dann wird er wieder ein Entwurf – die Version zählt nicht hoch, und kein Meilenstein wird erreicht, bis das Team ihn fertig setzt. |
| Nach „An das Team senden“? (0.4.0) | Der Kunde liest nur noch; braucht das Team mehr, gibt es erneut frei (wartet wieder auf den Kunden). Die Freigabe endet nicht von selbst, wenn das Team fertig setzt – „Freigabe beenden“ nimmt sie zurück. |
| Sieht der Kunde „So erstellst du das“? (0.4.0) | Nein – das ist die Anleitung fürs Team. Er sieht Namen, Bereiche und Hinweise der freigegebenen Fragen. |
| Wer bekommt die Glocke? (0.4.0) | Wer zuletzt freigegeben hat. |
