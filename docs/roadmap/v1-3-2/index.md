# Version 1.3.2 — Editionen, Onboarding, signierte Releases

**Status:** ✅ Release v1.3.2 (11.11.2026) – der erste Core allein, öffentlich in `websuite-io/modulstack`.
Am 11.11.2026 nach [1.3.11](../v1-3-11/index.md) verschoben: der Rest der Voll-Sicherung (Stufen 2–5), das
Signieren des Core-Pakets (Einzel-Updates) und Stufe 4 von „Core und WebSuite trennen“ ohne das Rechtliche.
Vorher: die nächste Version nach [1.3.1](../v1-3-1/index.md); `core/core.json` steht seit 7.11.2026
auf 1.3.2. Sie bringt, was seit 1.3.1 in [1.3](../v1-3/editionen.md) (Editionen, vier Stränge, Testserver),
[1.3.8](../v1-3-8/onboarding.md) (Onboarding) und [1.3.10](../v1-3-10/rust.md) gebaut wurde, dazu die Prüfung vor
der Veröffentlichung vom 8.11.2026 (signierte Releases, Härtung). Blockeditor, Medien und die übrigen offenen
Punkte sind am 8.11.2026 nach [1.3.11](../v1-3-11/index.md) gewandert. Setzt
[1.3](../v1-3/index.md) voraus (Sprachen, Rollen und Gruppen).
Dazu kommen die großen Vorhaben, die bei 1.3 noch offen waren (Abschluss von 1.3 am 22.10.2026).
Braucht den Server aus [1.1](../v1-1/index.md) nicht, wohl aber für Videos auf dem Handy
(Byte-Ranges über Caddy).

## Neu in dieser Version

- **Neu:** **Erste Schritte je Modul:** Im CRM, in Tickets, Projekten, Leistungen und Skripten steht unten rechts „Erste Schritte“ – eine Checkliste mit dem, was Sie zuerst tun; Sie sehen nur, was Ihre Rechte erlauben.
- **Neu:** **Üben, ohne zu speichern:** In der Checkliste startet „Üben“ den Übungsmodus – Sie legen an wie sonst, aber nichts wird gespeichert und nichts geht nach außen; „Beenden“ im Streifen oben führt zurück.
- **Neu:** **KI-Chat mit der WebSuite:** Im Chat lässt sich „WebSuite“ als Quelle wählen – die KI fragt dann CRM, Tickets, Projekte und Skripte mit Ihren Rechten ab; Änderungen erst nach „Ausführen“.
- **Neu:** **Beispieldaten auf Knopf:** Administratoren legen in der Checkliste eines leeren Moduls Beispieldaten an – etwa Kunden im CRM – und entfernen genau diese später wieder; dabei geht nichts nach außen und die Kennzahlen bleiben echt.
- **Neu:** **Onboarding neu starten:** Unter Einstellungen → Mein Konto → Onboarding sehen Sie Ihren Stand je Modul und starten ihn neu; Administratoren schalten es dort je Modul für alle ab.
- **Neu:** **Vier Update-Kanäle:** Community (14 Tage nach Business), Business (sofort), Beta (die nächste Version vorab) und Alpha (nur intern).
- **Neu:** **Testserver und Produktion:** Mit Business-Schlüssel bekommt der Testserver die Beta; der Produktivserver zeigt, was dort läuft, und übernimmt es mit einem Klick.
- **Neu:** **Sicherheits- und Funktionsupdates getrennt:** Auf dem Produktivserver stellen Sie für beide ein, ob sie direkt kommen oder erst über den Testserver.
- **Neu:** **Vorab-Funktionen:** Mit Business-Schlüssel schalten Sie neue Funktionen eines Moduls schon vorab ein – unter den Einstellungen des Moduls → Erweiterungen, Abzeichen „Vorab“.
- **Neu:** **Signierte Releases:** Der Server spielt ein Update erst ein, wenn die Signatur des Herstellers stimmt.
- **Neu:** **Dienstkonten:** Unter Einstellungen → Organisation → Konten legen Administratoren Konten für Programme an – ohne Menschen, nur mit Schlüssel; n8n und Activepieces nutzen so ein eigenes Konto statt Ihres.
- **Neu:** **Aufbewahrung:** Unter Einstellungen → Daten → Aufbewahrung sehen Administratoren, nach wie vielen Tagen alte Daten gehen – etwa Unterhaltungen der KI –, und ändern es, auch auf „nie“.
- **Neu:** **Beta sichtbar:** Solange WebSuite in der Beta ist, steht das in der Kopfzeile neben der Edition („Community · Beta“).
- **Geändert:** **Bestätigen mit Code:** Wer einen zweiten Faktor eingerichtet hat, gibt vor heiklen Aktionen neben dem Passwort auch den Code aus der App ein.
- **Geändert:** **Einbetten nur durch eigene Seiten:** WebSuite lässt sich nur noch in sich selbst und im eigenen Libre Workspace einrahmen.
- **Behoben:** **Sicherheit vor der öffentlichen Beta:** Öffentliche Formulare und Mail-Regeln sind gebremst, Sicherungen prüfen Unternehmen und Größe, die Anmeldung über verbundene Dienste prüft wie der normale Login.
- **Geändert:** **Community-Abzeichen:** Ein Klick auf „Community“ in der Kopfzeile öffnet die Webseite der WebSuite.

### Backend

- **Neu:** **Übungsmodus im Core:** `X-Modulstack-Practice: 1` rollt die Anfrage zurück, Ereignisse stumm, HTTP und Mail angehalten; Module melden Wege mit `register_practice` an.
- **Neu:** **Beispieldaten im Betrieb:** `platform/samples.py` legt die Demo eines Moduls nur in dessen eigenen Tabellen an (Prüfung jeder schreibenden Abfrage), unter dem Dienstkonto „Beispieldaten“, und entfernt genau das; `/api/onboarding/samples`.
- **Neu:** **Core allein:** `websuite-io/modulstack` (Community) und ein privates Repository (Business) bekommen mit jeder Version den Core ohne Module, mit dem Starter-Produkt.
- **Neu:** **Rechtstexte des Core:** Die Kopie des Core hat eigene Texte ohne die Marke WebSuite (`COPYRIGHT.md`, Zusätze nach §7 nur für Vermerke und Kennzeichnung) und `CONTRIBUTING.md` mit DCO; die Lizenzseite zeigt nur die Texte, die das Produkt unter `legal` nennt.
- **Neu:** **Installation geprüft:** `get.sh` braucht keinen Token mehr und prüft Prüfsumme, Signatur und den Code des Tags (`release.txt`), bevor es etwas entpackt; `update.sh` prüft den Code ebenso.
- **Neu:** **Python-Pakete mit Hashes:** `requirements.in` als Quelle, `requirements.txt` mit allen Fassungen und Hashes (`npm run pip:lock`); Server und Images installieren mit `--require-hashes`, pytest nur in `requirements-dev.txt`.
- **Geändert:** **Härtung:** Abrufe nach außen nie zu Metadaten der Cloud oder Link-Local; `/api/db` ändert und löscht höchstens 1000 Zeilen je Anfrage und sucht nie in versteckten Spalten; der Import prüft Lese- und Schreibrechte der Felder wie `/api/db`.
- **Neu:** **Zugangsdaten verschlüsselt:** Geheimnisse der Verbindungen stehen mit AES-GCM in der Datenbank (Schlüssel aus `SECRET_KEY`, Migration `0035`); `SECRET_KEY` nur mit `SECRET_KEY_FALLBACKS` wechseln.
- **Neu:** **Doku als Webseite:** Image `websuite-io/docs` mit docs.websuite.io und docs.modulstack.app aus jeder Community-Version.
- **Neu:** **Freigeben:** `npm run release -- alpha|beta|business|community`, mit `--security` für Sicherheitsupdates; der Lizenzserver gibt Betas nur gemeldeten Servern.

Was der Core für das Modul [Learn](../../module/learn/index.md) bauen muss. Laut der
„Verbindlichen Aktualisierung ModulStack Core + Learn" vom 18. Oktober 2026 gehört der Editor
**in den Core** und nicht in Learn: Jedes Modul soll ihn nutzen können, ohne dass Learn
installiert ist.

| Punkt | Aufwand | Für | Status |
|---|---|---|---|
| [Core und WebSuite trennen](core-und-websuite.md) — modulstack.app als Unterbau für eigene Apps (Sicherheit, Verbindungen); Core mit Erweiterungen wie ein Modul; WebSuite als Erweiterungen und Module mit eigener Version ab 0.8. Das eigene Repository für den Core ist verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md) | 2½–3 Wochen | alle | ✅ Stufen 1–3a, 5, 10 und das Rechtliche aus 4 (11.11.2026); 6–9 verworfen; Rest von 4 → [1.3.11](../v1-3-11/index.md) |
| [Voll-Sicherung](voll-sicherung.md) — der ganze Server (WebSuite, wahlweise Libre Workspace) als eine verschlüsselte Datei; einspielen bei der Neuinstallation mit Code | 1–1½ Wochen | alle, libreworkspace | ✅ Stufe 1 (Format); Stufen 2–5 → [1.3.11](../v1-3-11/index.md) |
| [Einzel-Updates](einzel-updates.md) — Core, Module und Erweiterungen aktualisieren sich je für sich, mit Kanal (Alpha, Beta, Release) und „getestet mit Core“ | 1½–2 Wochen | store, alle Module | ✅ Stufen 1–7 (Katalog signiert); Core-Paket signieren → [1.3.11](../v1-3-11/index.md) |
| [Module aus eigenen Repositories](../v1-3/repositories.md) | 1½–2 Wochen | alle Produkte | ✗ verworfen am 30.10.2026 – siehe [1.3.9](../v1-3-9/index.md) |
| [Offenes aus dem Sicherheits-Review](#offenes-aus-dem-sicherheits-review) | 2–3 Tage | alle | ✅ Rahmen-Regel (8.11.2026), Rest → [1.3.11](../v1-3-11/index.md) |
| [Exporte nur mit Recht](#exporte-nur-mit-recht) — Dateien mit vielen Daten (Sicherung des Kontos, CSV, Excel, Word …) und API-Schlüssel nur für Admins und wem es freigegeben ist | 1 Tag | alle | ✅ |
| [Sicherheits-Review vom 26.10.2026](#sicherheits-review-vom-26102026) — nach Organisationen statt Leads, Kundenansicht, Nummern und Übernahme aus NocoDB | ½ Tag | alle | ✅ |
| [Sicherheits-Review vom 25.10.2026](#sicherheits-review-vom-25102026) — vor dem Beta-Release mit Kunden-Portal 0.4.1 | 1 Tag | alle | ✅ |
| [Kennzahlen und „Alle anzeigen“ in Widgets](#kennzahlen-und-alle-anzeigen-in-widgets) — aus einem fremden Dashboard (25.10.2026) | ½–1 Tag | dashboard, kpi, crm, tickets | ✅ |
| [Profilbild und Konto im Menü](#profilbild-und-konto-im-menü) — für jedes Konto, auch im Portal | ½ Tag | alle, kundenportal | ✅ |
| [Vorschau eines Portals](#vorschau-eines-portals) — das Team sieht ein Portal so, wie der Kunde es sieht, nur lesen | ½ Tag | kundenportal | ✅ |
| Frische Anmeldung auch für Portal-Konten (`/api/auth/reauth` im Portal erreichbar, Dialog auch für Konten ohne Passwort) — für die Zugänge im [Kunden-Portal 0.5](../../module/kunden-portal/roadmap/v0-5/index.md) | Stunden | kundenportal | ✅ |
| Einstellungen → Module: Link „Einstellungen“ bei jedem eingeschalteten Modul mit `settingsHref`, auch ohne Erweiterungen (für Frappe) | Stunden | frappe | ✅ |
| Steckplatz `floating` unten rechts (nur Team, nicht im Portal) und Modulnamen ab 2 Zeichen — für den Chat der [KI](../../module/ki/roadmap/v0-1/index.md) | Stunden | ki | ✅ |
| [Widgets mit Detailansicht](#widgets-mit-detailansicht) — ein Klick öffnet ein Widget groß (Idee aus `openMoto-webdesk`) | Stunden | dashboard, alle Module mit Widgets | ✅ |
| [Beschreibungen im Manifest in zwei Sprachen](#beschreibungen-im-manifest-in-zwei-sprachen) | ½ Tag | Store, Einstellungen → Module, alle Module | ✅ |
| [Meldungen des Servers in zwei Sprachen](#meldungen-des-servers-in-zwei-sprachen) | 2–3 Tage | alle | ✅ |
| [Seitenleiste für Erweiterungen](#seitenleiste-für-erweiterungen) | ½–1 Tag | crm (NocoDB-Tabellen), alle Module mit Erweiterungen | ✅ |
| [Signale nur für eingeschaltete Erweiterungen](#signale-nur-für-eingeschaltete-erweiterungen) | Stunden | alle Erweiterungen | ✅ |
| [SvelteKit 3](#sveltekit-3) | ein bis zwei Tage | alle Oberflächen, Sicherheitsupdates | ✅ |

## Offenes aus dem Sicherheits-Review

Aus dem [Sicherheits-Review vom 21.10.2026](../v1-3/index.md#sicherheits-review-vom-21102026),
beim Abschluss von 1.3 hierher verschoben — keine Lücken, sondern zusätzliche Schichten:

| Punkt | Status |
|---|---|
| Weitere Härtung im Browser und bei gespeicherten Verbindungen (Einzelheiten im lokalen Bericht des Reviews) | ✅ Rahmen-Regel für alle Seiten (8.11.2026); der Rest → [1.3.11](../v1-3-11/index.md#weitere-härtung) |

## Exporte nur mit Recht

Gewünscht am 26.10.2026: Exporte (Word, CSV, Excel …) soll von Haus aus nur der Admin können,
einzelnen Benutzern wird es freigegeben — sonst können Angestellte Daten einfach mitnehmen.

Ein Recht des Core **„Daten exportieren“** (`core.export`), wie die anderen Rechte für Konten und
Gruppen vergeben; Admins haben es immer. Geprüft am Server, an einer Stelle (Baustein), von jedem Weg:

| Weg | Heute | Künftig |
|---|---|---|
| Sicherung des Kontos (`/api/account/export`) — enthält die gemeinsamen Tabellen ganz (CRM …) | jedes Konto | nur mit Recht; ohne Recht höchstens die eigenen Einstellungen |
| Exporte als Datei in Modulen (Skripte als Word/Markdown, CSV aus Tabellen, später Insights) | jedes Konto mit dem Modul | nur mit Recht; Knöpfe ohne Recht ausgeblendet |
| API-Schlüssel und Zugänge für MCP anlegen — damit lässt sich alles per Programm lesen | jedes Konto | nur mit Recht |
| Einzelne Dateien bei der Arbeit (Anhang eines Tickets, eine Rechnung als PDF) | jedes Konto mit dem Modul | bleibt — das ist kein Massen-Export |

Ein Modul meldet seine Exportwege an (Baustein `require_export`), der Sicherheitsvertrag prüft, dass
kein Endpunkt mit Dateiausgabe ohne ihn auskommt. Jeder Export wird im Ereignisspeicher protokolliert
(wer, was, wie viele Zeilen).

✅ **Erledigt** (26.10.2026, Commits „Sicherheit: …“): Baustein in `core/backend/platform/exports.py`
(`can_export`, `require_export`, `log_export` → Ereignis `core.export` mit Art, Tabellen, Zeilen, ohne
Inhalt); `/api/auth/me` nennt `can_export`. Sicherung des Kontos und `POST /api/api-keys` ohne Recht 403,
MCP-Freigabe (OAuth) ebenso. **Vorhandene API-Schlüssel und MCP-Verbindungen von Konten ohne Recht
ruhen** (gelten wieder, sobald das Recht da ist) — sonst stoppte das Entziehen keinen schon
ausgestellten Zugang; Anmeldelinks des Portals und Schlüssel der Automationen sind nicht betroffen.
Der Export der Skripte (Word, Markdown) entsteht im Browser aus Daten, die das Konto ohnehin sieht:
dort ist das Ausblenden Ordnung, kein harter Schutz. Echte CSV-/Excel-Exporte gibt es heute keine.
Der Sicherheitsvertrag (`test_dateien_nur_mit_recht_oder_als_einzeldatei`) findet jede Dateiausgabe
im Quelltext; sie braucht `require_export` oder einen Eintrag mit Grund in `DOWNLOADS`.

## Sicherheits-Review vom 26.10.2026

Über die Änderungen der Nacht zum 26.10.2026 (Organisationen statt Leads, Kundenansicht, Nummern
Stufe 1–4, Übernahme aus NocoDB), nach dem Ablauf des Sicherheits-Reviews; jeder Fund mit Test
behoben (Commits „Sicherheit: …“). `npm run security` ohne Befund, Tests auf SQLite und
PostgreSQL 17 grün.

| Behoben | Schwere |
|---|---|
| JSON-Filter in `/api/db` nehmen keine Feldnamen, die Django als Lookup kennt | mittel |
| Übernommene Leistungen kommen nicht freigegeben ins Kunden-Portal | mittel |
| Einspielen einer Sicherung: nur lesbare Spalten nur durch Admins (`Table.restore_checked` nennt, was ein Modul selbst prüft); `external_id` eindeutig | niedrig |
| Projekte aus einer Sicherung: Kennung und Produkt passend zur Zeile | niedrig |
| Ein gewähltes Projekt am Ticket nur mit Freigabe für Projekte | niedrig |
| MCP und `/api/db` geben keine Texte der Datenbank heraus (`integrity_message`) | niedrig |
| Zugangsdaten in Adressen werden bei der Übernahme entfernt | niedrig |

**Zweite Runde am 26.10.2026** (nach Kunden-Portal 0.5, Exporten, KI, Dashboard-Widgets, Nextcloud-Ordner):

| Behoben | Schwere |
|---|---|
| KI-Chat zeigt keine Bilder aus Antworten (auch keine „relativen“ Adressen) | mittel |
| Abrufe der Dashboard-Widgets mit Gesamtfrist, Bremse je Konto, nur mit Sitzung; Verbindungen immer geschlossen (Baustein `throttle.too_often`, `outbound.stream` mit `Body.close`) | mittel |
| Deck-Boards und Kalender der Nextcloud-Verbindung sehen nur Admins, außer ein Admin gibt sie frei | mittel |
| Bestehende Portal-Zugänge werden beim Update nicht alle Portal-Admins (nur der älteste je Organisation) | mittel |
| Portal: Bremse für neue Zugänge über die Zeit; Namen in Mails gekürzt und ohne Adressen (`mail_name`); Entsperren nur frisch angemeldet, Sperren des Teams hebt nur das Team auf; Admin-Änderungen und Einladungen je Organisation nacheinander | niedrig–mittel |
| KI: nur Modelle, die der Dienst anbietet; Aufräumen auch bei abgebrochener Antwort | mittel |
| Nextcloud-Ordner setzen nur Admins, unter einem Wurzelordner; Abfrage nur des gespeicherten Pfads | niedrig |

**Dritte Runde am 26.10.2026** (Zusatzfelder, Regeln, eigene Tabellen, Ansichten, Ansprechpartner, Docker):

| Behoben | Schwere |
|---|---|
| Docker und Debian hinter einem Proxy: die echte Adresse des Browsers kommt an (`client_ip_headers`, `trusted_proxies_strict`, `header_up X-Forwarded-For {client_ip}`), live mit Caddy 2.11 geprüft | mittel |
| Riesige Zahlen in Zahl-Zusatzfeldern ergeben 400 statt 500 | niedrig |
| Sicherung zeigt Gruppen eigener Tabellen nur Admins | niedrig |
| Registry threadsicher beim Anlegen und Löschen eigener Tabellen | niedrig |
| E-Mail des Ansprechpartners ohne Zeichen mit Bedeutung im Link; Ansichten nur zu lesbaren Listen; Container mit `no-new-privileges` und `cap_drop: ALL`; Prüfprogramm ohne Zugangsdaten in Adressen | Hinweis |

**Offen, zu entscheiden:** ob die Merkmale der Kampagnen an der Organisation nur mit
`kampagnen.analytics` lesbar sein sollen (heute für jedes CRM-Konto, wie vorher am Lead).

## Sicherheits-Review vom 25.10.2026

Vor dem Beta-Release mit Anmeldelink, Profilbild, Leistungen und Kunden-Portal 0.4.1, nach
dem Ablauf des Sicherheits-Reviews: vier Bereiche, jeder Fund nachgeprüft, jeder mit einem Test
behoben, der vorher scheiterte (Commits „Sicherheit: …“).

| Behoben | Schwere |
|---|---|
| Erstes Passwort ohne altes nur für Portal-Konten, nie für Konten aus dem Anmeldedienst | mittel |
| Anmeldelink, Einladung und Start-Passwort nur frisch angemeldet und nur mit Sitzung | mittel |
| Anmeldelink gilt nur bis zum eigenen Passwort und meldet erst auf Klick an | mittel |
| Eine Prüfung für Pfade der App (`appPath`) - Backslash und Steuerzeichen | niedrig |
| Ticketnummer aus einer Sicherung nur passend zur Organisation; Suche nach Nummer genau | niedrig |
| Tickettitel einzeilig (Mails an Kunden scheiterten sonst still) | niedrig |
| Profilbild mit `sandbox`, und es geht mit dem Konto | niedrig |
| Keine Demo mit bekanntem Passwort im Echtbetrieb | niedrig |

Weiter offen, schon geplant: das Core-Paket signieren ([Einzel-Updates](einzel-updates.md)) – seit 11.11.2026 in [1.3.11](../v1-3-11/index.md).
Ohne Befund: Geheimnisse im Repository, Migrationen, Host-Header in Mails, Übersetzung (`tr`),
Leistungen, Caddy (`/login/link`).

## Beschreibungen im Manifest in zwei Sprachen

Seit dem 25.10.2026 läuft die ganze Oberfläche der Module über `t()` (Deutsch und Englisch). Was der
Server aus den Manifesten liest – `label`, `summary`, `description` in `module.json` und
`extension.json` –, gibt es nur auf Deutsch; Einstellungen → Module und der Store zeigen es so.

| Punkt | Status |
|---|---|
| Manifeste nennen Englisch daneben: `label_en`, `summary_en`, `description_en`; ohne gilt der deutsche Text (alte Manifeste bleiben gültig) | ✅ |
| `/api/modules`, `/api/info` und der Store reichen beides durch; die Oberfläche wählt mit `inLanguage(item, 'label')` (`pickLanguage` in `translate.ts`), Rückfall Deutsch | ✅ |
| Die Manifeste der mitgelieferten Module und Erweiterungen haben Englisch; `module:release` trägt es in den Katalog | ✅ |

✅ **Erledigt** (25.10.2026). Getrennte Felder statt eines Objekts, damit jeder ältere Leser eines
Manifests weiter einen Text findet.

## Meldungen des Servers in zwei Sprachen

Die Oberfläche ist seit dem 25.10.2026 in Deutsch und Englisch vollständig; was der Server selbst
sagt, nicht: Fehlermeldungen der Endpunkte (`HttpError(400, "…")`), Schritte und Einzelheiten des
Installers, Meldungen der Module („Die Verbindung zu Libre Workspace ist nicht eingerichtet.“),
Mails. Auf Englisch steht dann ein deutscher Satz mitten in der Seite.

| Punkt | Status |
|---|---|
| Sprache je Anfrage als Djangos aktive Sprache: `Accept-Language` (die Seite schickt ihre), mit API-Schlüssel und MCP die des Kontos (`core/backend/i18n/`) | ✅ |
| Entschieden: der Server übersetzt selbst, mit `tr("deutscher Satz")` und `messages.py` je App (kein gettext, keine Schlüssel im Rumpf) — [Sprachen](../../frontend/sprachen.md#meldungen-des-servers) | ✅ |
| Meldungen der Endpunkte des Core und der Core-Erweiterungen | ✅ |
| Meldungen, die im Core entstehen und durchgereicht werden: Paketprüfung, Installer (der Auftrag läuft in der Sprache dessen, der ihn startet), Sicherung, Abrufe nach außen, Ereignisse, OIDC | ✅ |
| Meldungen, die in den Modulen entstehen und durchgereicht werden: Anbindungen (Frappe, Helpdesk, Deck, n8n, Activepieces, Umami, WordPress, ERPNext, Libre Workspace), Store-Katalog, Regeln, MCP-Werkzeuge, Datenregeln | ✅ |
| Befehle für die Kommandozeile (`manage.py …`) und Meldungen für Entwickler (Registry, Start) bleiben deutsch | — |
| Meldungen der Module und ihrer Erweiterungen (Endpunkte) | ✅ |
| Mails (Kunden-Portal, Passwort) in der Sprache des Empfängers: die seines Kontos, sonst die der Anfrage (`recipient_language`) | ✅ |

Die Schritte des Installers übersetzt die Oberfläche nach ihrer Kennung
(`modules.job.step.<art>.<schritt>`), ihre Fehler kommen vom Server in der Sprache dessen, der
den Auftrag gestartet hat.

✅ **Erledigt** (25.10.2026): `core/backend/i18n/` — `tr("deutscher Satz", name=…)`, Kataloge
`messages.py` je App, Sprache je Anfrage aus `Accept-Language` (die Seite schickt ihre), mit
API-Schlüssel und MCP die des Kontos; Djangos eigene Meldungen folgen. Rund 600 Stellen in Core
und Modulen; zwei Tests lesen den Quelltext und melden jeden Satz ohne Englisch
([Sprachen](../../frontend/sprachen.md#meldungen-des-servers)). Gespeicherte Fehler (etwa der
letzte Fehler eines Abgleichs) bleiben in der Sprache, in der sie entstanden.

## Kennzahlen und „Alle anzeigen“ in Widgets

Gelernt am 25.10.2026 aus dem Dashboard von „Kaufsignale“ (Bildschirmfoto von Dustin):
Kennzahlen sind dort ohne Lesen verständlich, und jede Karte führt mit einem Klick zur ganzen Liste.

| Punkt | Status |
|---|---|
| Baustein **Kennzahl** in `ui/`: Symbol auf getönter Fläche, große Zahl, Trend als Chip (steigt/fällt, Farbe über Tokens), Zeitraum klein darunter; Widgets und KPI nutzen ihn statt eigener Kacheln | ✅ |
| **„Alle anzeigen →“** im Kopf eines Widgets: optionales Feld `href` in `WidgetDefinition` (`core/frontend/shell/widgets.ts`), der Rahmen im [Dashboard](../../module/dashboard/index.md) zeigt es rechts neben dem Titel | ✅ |
| Zahl als Badge neben dem Titel eines Widgets — erst, wenn ein Widget es braucht | ○ |

✅ **Erledigt** (25.10.2026): [`ui/stat`](../../core/frontend/design/ui/stat/stat.svelte) mit
`change()`, `tone()`, `formatDelta()` (`stat.ts`, getestet) - Webseiten, KPI und das Widget „Leads“
im CRM nutzen ihn. `href` in `WidgetDefinition` (fest oder aus den Einstellungen, nur Pfade der App:
`widgetHref`), gesetzt bei Leads, Fällige Übung, Webseiten, Aufgaben (Libre Workspace) und
Auswertungen (KPI); deren Inhalt ist kein eigener Link mehr. Am Handy weicht das Symbol vor dem Titel,
wenn Knöpfe daneben stehen. Regeln in der [Designrichtlinie](../../frontend/designrichtlinie.md#flächen).

Nicht übernommen: Banner mit Werbetext (Erklärabsatz), zwei gleich starke Knöpfe, Rot als
Fläche, farbige Chips als Status, Karte in der Karte. Zähler in der Seitenleiste kann der Core
schon (`count` in `SideItem`); die Module füllen ihn ([Tickets 0.5](../../module/tickets/roadmap/v0-5/index.md)).

## Profilbild und Konto im Menü

Gewünscht am 25.10.2026: das Konto gehört ins Menü oben rechts, mit Profilbild - in der WebSuite
und im Kunden-Portal.

✅ **Erledigt** (25.10.2026):

- `/api/auth/avatar` (`core/backend/accounts/avatar_api.py`): eigenes Bild laden, hochladen,
  entfernen; PNG, JPEG, WebP bis 2 MB, am Inhalt erkannt (kein SVG); Dateien in
  `DATA_DIR/avatars/`, nie über einen öffentlichen Pfad; nur mit Sitzung (`/api/auth/` in
  `SESSION_ONLY`), für Portal-Konten freigegeben; im Sicherheitsvertrag (`TEAM`) mit Grund.
- `/api/auth/me` nennt `avatar` (Adresse mit Stand). `UserAvatar` zeigt Bild oder Initialen (aus
  Vor- und Nachname), `AvatarSettings` unter Einstellungen → Konto und auf der Kontoseite des Portals.
- Ein Portal nennt seine Kontoseite mit `accountHref` im Eintrag; der oberste Eintrag im Menü führt
  dorthin (`modules.portalAccount`), beim Team zu Einstellungen → Konto.

**Offen:** das Bild in der Sicherung des Kontos; Bilder anderer Konten (an Tickets, Zuteilungen).

## Vorschau eines Portals

Gewünscht am 25.10.2026 für die Kundenansicht des [Kunden-Portals](../../module/kunden-portal/roadmap/v0-5/index.md#kundenansicht-aus-dem-crm):
ein Teammitglied öffnet das Portal einer Organisation und sieht, was der Kunde sieht.

✅ **Erledigt** (26.10.2026), in `core/backend/platform/portal.py`, ohne ein Modul zu kennen:

- `start_preview(request, module, subject)` / `end_preview` legen die Vorschau in der Sitzung ab
  (nie mit API-Schlüssel, nie für Portal-Konten), sie endet nach `PREVIEW_HOURS` (2 Stunden).
- `require_subject(..., preview_modules=…, preview_rights=…)`: Ein Team-Konto in der Vorschau
  bekommt das Subjekt nur, wenn es dieselben Daten auch sonst sehen darf (Module eingeschaltet und
  freigegeben, Rechte über `rights_of`). Ein Endpunkt ohne Angabe ist in der Vorschau zu.
  Jede schreibende Anfrage (alles außer GET, HEAD, OPTIONS) bekommt 403.
- `/api/auth/me` nennt `preview` (Module mit Vorschau). Die Hülle zeigt den Portal-Rahmen nur
  auf Adressen des Portals (`previewHome`), andere Tabs derselben Sitzung bleiben im Team-Rahmen.

## Widgets mit Detailansicht

Aus dem Prototyp `openMoto-webdesk` (ausgewertet am 23.10.2026): ein Widget zeigt klein eine
Übersicht und öffnet beim Klick eine große Ansicht. Im Vertrag der Widgets
(`core/frontend/shell/widgets.ts`) kommt dafür ein optionales Feld für die Detailansicht dazu; was
darin steht, liefert das Modul. Ohne das Feld bleibt alles wie heute.

✅ **Erledigt** (25.10.2026): `detail` in `WidgetDefinition` (`WidgetDetailProps`: `config`,
`close`); der Rahmen des Dashboards (`WidgetShell.svelte`) zeigt „Vergrößern“ und öffnet sie in
einem Dialog. Erstes Widget: „Leads“ im CRM (alle Phasen mit Zahl). Dabei die festen deutschen
Texte des Rahmens nach `t()` (`modules/dashboard/frontend/messages.ts`) — [Modul anmelden](../../frontend/module.md).

## Medien im Core

Heute hat nur Skript eine Ablage für Dateien: `modules/scripts/backend/media.py`. Sie liefert
nie über einen öffentlichen Pfad aus, sondern prüft, wer fragt, und gibt die Auslieferung mit
`X-Accel-Redirect` an den Proxy. Learn braucht dasselbe für Bilder, Dateien, Video und Audio,
und der Blockeditor braucht einen Vertrag dafür, ohne Learn zu kennen.

- **Ablage im Core:**
  - Tabelle `core_media` mit Kennung (UUID, nicht erratbar), Besitzer, Modul, Typ, Größe und
    Datei;
  - Hochladen mit Prüfung von Typ und Größe;
  - Auslieferung nur nach Prüfung, mit Byte-Ranges über den Proxy (Spulen im Video).
- **Wer darf lesen**, entscheidet das Modul, dem die Datei gehört. Es meldet dafür eine
  Prüfung an (`register_media_access`), so wie es Tabellen und Router anmeldet.
- **Berechtigung** `media` in `module.json`; es gibt sie schon (`KNOWN_PERMISSIONS`).
- **Später:** S3-kompatible Ablage über Djangos Storage, Umwandlung großer Videos (HLS) und
  Vorschaubilder als Hintergrundauftrag.
- **Skript** kann danach umziehen. Das ist ein Punkt in seiner eigenen Roadmap, nicht hier.

**Entschieden am 11.11.2026:** diese Ablage kommt zuerst, Learn nutzt sie von Anfang an. Der Plan steht jetzt
unter [Core 1.3.11 – Medien im Core](../v1-3-11/medien.md).

## SvelteKit 3

✅ **Erledigt:** am 21.10.2026 vorgezogen — SvelteKit 3.1, `@sveltejs/adapter-static` 4.

Gewünscht am 21. Oktober 2026, nach der Prüfung der Versionen. Für die 2er-Reihe kamen noch
Sicherheitsfixes, ein Ende war nicht angekündigt; der Umstieg war klein genug, ihn gleich zu machen.

- **Einstellungen:** `svelte.config.js` gibt es nicht mehr; Adapter, Aliase und `version` stehen
  am Plugin `sveltekit()` in `vite.config.ts`, mit der Begründung für die Einzelseitenanwendung.
  `tsconfig.json` erweitert `$app/tsconfig`.
- **Code:** `$app/stores` → `$app/state` (36 Dateien, `$page` → `page`), `$app/environment` →
  `$app/env` (auch im Ersatz für vitest), `goto`-Optionen `replace` und `reset: false`.
  `page.url.searchParams` ist schreibgeschützt; `fromSearchParams` liest nur noch.
- **Pakete:** `@sveltejs/kit` steht bei den `devDependencies` (wie der Adapter); das direkte
  `cookie` 0.6 ist weg, SvelteKit bringt `cookie` 2 mit — `npm audit` meldet danach 0 Lücken.
  `runed` (über `bits-ui`) verlangt noch SvelteKit 2 als optionalen Peer und nutzt davon nur
  `useSearchParams`, das wir nicht verwenden; `overrides` lässt es auf SvelteKit 3.
- **Server:** Bauen braucht Node 22.17, Debian 13 hat 20 — `install.sh`/`update.sh` brachen
  ohne `--prebuilt` mit Hinweis ab. Seit 22.10.2026 bringt `node.sh` ein passendes Node mit
  ([Betrieb → Node](../../backend/betrieb.md#node)).
- **Geprüft:** `npm run check`, 545 vitest, Bau, im Browser Anmeldung und 15 Seiten, Suche in der
  Tabelle (Adresse ändert sich, Fokus bleibt, kein Neuladen), Reiter und Zurück.
- **Aliase:** ✅ 21.10.2026 — `$core`/`$modules` (von SvelteKit 3 abgekündigt) sind
  Subpath-Imports `#core/…`/`#modules/…` aus `package.json`, mit Dateiendung: 1906 Angaben in 578
  Dateien, `alias` aus `vite.config.ts` und `vitest.config.ts` entfernt, `components.json`
  nachgezogen. `check-layers.mjs` löst die neuen Namen auf und meldet die alten.

## Seitenleiste für Erweiterungen

✅ **Erledigt:** 21.10.2026 — `sideGroups` im Registry-Eintrag (`{ crm: () => SideGroup[] }`),
gesammelt mit `modules.sideGroups('crm')`, nur von eingeschalteten Einträgen; `activeItemId` markiert
den passenden Eintrag. Erste Nutzung: die NocoDB-Tabellen im CRM (`lib/nocodbNav.svelte.ts`), noch
vom Modul selbst angemeldet - so, wie es die Erweiterung `crm.nocodb` später tut.

Gewünscht am 21. Oktober 2026 mit dem Grundsatz [Funktionen als Erweiterungen](../../konzept/erweiterungen.md).
Eine Erweiterung kann Seiten haben ([Core 1.3](../v1-3/index.md#erweiterungen-im-modul)), aber keinen
Eintrag in der Seitenleiste ihres Moduls. Die Leiste ist heute Daten des Moduls (`SideGroup` in
`AppSidebarLayout`), keine Beiträge.

- **Plätze für Einträge:** `navGroups` im Registry-Eintrag einer Erweiterung, gesammelt je Modul wie
  `listFields` (`modules.navGroups('crm')`); das Layout des Moduls hängt sie an seine Gruppen an. Nur
  sichtbar, solange die Erweiterung an ist.
- **Zuerst gebraucht** von `crm.nocodb` (die gespiegelten Tabellen, [CRM 0.7](../../module/crm/roadmap/v0-7/index.md#funktionen-als-erweiterungen)),
  danach von `crm.anrufe` und `crm.handy`.

## Signale nur für eingeschaltete Erweiterungen

✅ **Erledigt:** 21.10.2026 — `connect_receiver` in `core/backend/registry/`; alle acht
Verbindungen umgestellt (Frappe CRM, Helpdesk, Nextcloud Deck, Kunden-Portal, NocoDB im CRM);
`test_receivers.py` prüft das Ruhen und verbietet `.connect(` in `apps.py`.

Django-Signale verbindet eine Erweiterung in `ready()` immer; heute prüft jeder Empfänger selbst
`is_enabled` (etwa die Hooks von Nextcloud Deck). Vergisst einer das, läuft er trotz „aus“.

- **Helfer im Core:** `connect_for(signal, receiver, module="<modul>.<name>")` verbindet einen
  Empfänger, der nur läuft, solange die Erweiterung an ist. Die bestehenden Hooks ziehen um.
- **Test:** ein Signal einer abgeschalteten Erweiterung ruft nichts auf.

