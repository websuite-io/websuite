# Kunden-Portal 0.5 — Kunden laden sich selbst ein und verwalten ihre Zugänge

**Status:** ✅ fertig (Beta, 28.10.2026) — Rechte, Zugänge, Kundenansicht, Einladung (26.10.2026), Anmelden
mit Code und je Unternehmen (27.10.2026); dazu aus [1.0](../v1-0/index.md) vorgezogen: zweiter Faktor,
Dokumente, Suche in Anliegen, eigene Daten als ZIP. Gewünscht am 25.10.2026 von Dustin. Braucht Core
[1.3.8](../../../../roadmap/v1-3-8/index.md#zweiter-faktor-für-portal-konten) und
[Kunden-Portal 0.4.1](../v0-4-1/index.md) (Seitenleiste).

Heute legt ein Administrator jeden Zugang im CRM an der Organisation an. Künftig reicht ein Link:
der erste Kunde einer Organisation registriert sich selbst, wird ihr **Portal-Admin** und legt so
viele weitere Zugänge an, wie er will. Er bestimmt, wer was sieht.

## Neu in dieser Version

- **Neu:** **Zweiter Faktor:** Ihre Kunden melden sich auf Wunsch zusätzlich mit einem Code aus einer Authenticator-App an; unter CRM → Einstellungen → Kunden-Portal machen Sie ihn je Unternehmen zur Pflicht.
- **Neu:** **Dokumente im Portal:** An der Organisation im CRM geben Sie Dateien frei – Verträge auf Wunsch nur für Portal-Admins –, Ihre Kunden laden sie unter „Dokumente“ herunter und, wenn Sie es erlauben, eigene hoch.
- **Neu:** **Anliegen suchen:** Ihre Kunden durchsuchen ihre Anliegen samt Ihren Antworten und filtern nach „Offen“ und „Erledigt“.
- **Neu:** **Eigene Daten herunterladen:** Unter „Konto“ laden Ihre Kunden ein ZIP mit Profil, Anliegen, Antworten und eigenen Dateien – ohne interne Notizen.
- **Neu:** **Zweiten Faktor zurücksetzen:** Verliert ein Kunde sein Handy, setzen Sie den zweiten Faktor am Zugang im CRM zurück.
- **Geändert:** **Rechnungen je Unternehmen:** Ihre Kunden sehen im Portal nur die Rechnungen des Unternehmens, bei dem sie angemeldet sind – auch wenn sie bei zwei Ihrer Unternehmen kaufen.
- **Neu:** **Anmelden mit E-Mail und Code:** Ihre Kunden geben zuerst ihre E-Mail-Adresse ein; hat ihr Zugang kein Passwort, kommt ein sechsstelliger Code per Mail, 30 Minuten gültig.
- **Neu:** **Code oder Passwort:** Unter CRM → Einstellungen → Kunden-Portal stellen Sie je Unternehmen ein, ob die Anmeldung per Code erlaubt ist oder jeder Zugang ein Passwort braucht.

## Im CRM: registriert ja oder nein

Gebaut am 26.10.2026 (Stufe 2).

| Punkt | Status |
|---|---|
| Spalte „Portal“ in der Liste der Organisationen (`listFields('crm.organizations')`): „Registriert“ / „Eingeladen“ / –, filterbar am Server; der Stand steht als Merkmal `kundenportal.portal` an der Organisation (nach jeder Änderung und stündlich, Zeitplan `kundenportal.portal_state`). Dafür im Core `ListField.options` (feste Werte mit Namen und Auswahlfilter) | ✅ |
| An der Organisation: Stand als Punkt, Knopf **„Einladungslink erstellen“** für jede Organisation — Adresse vorbelegt (Ansprechpartner, sonst Mail der Organisation), auf Wunsch per Mail, auf Wunsch Rechte vorgeben; nur Admins, frisch angemeldet | ✅ |
| Der Link wird kopiert (Toast); geht das nicht, zeigt ein Dialog ihn einmal. Nur in dieser Antwort steht er im Klartext | ✅ |
| Liste der offenen Einladungen: von, gültig bis, widerrufen | ✅ |

## Die Seite hinter dem Link

| Punkt | Status |
|---|---|
| `/kundenportal/registrieren#<geheimnis>` ohne Anmeldung (Geheimnis im Fragment: nicht in Protokollen und `Referer`): Name der Organisation nur bei gültigem Link, Felder Name, E-Mail (vorbelegt; nennt die Einladung eine Adresse, gilt nur diese — [Entscheidung](#entschieden-am-27102026-registrierung-und-adresse)), Passwort zweimal (Regeln von Django); ungültig, abgelaufen, widerrufen, verbraucht → dieselbe Meldung | ✅ |
| Nach dem Absenden angemeldet und im Portal; der Link ist verbraucht (ein Fehler im Formular verbraucht ihn nicht); Kontakt im CRM derselben Organisation verknüpft oder neu | ✅ |
| Wer sich als Erster einer Organisation registriert (kein aktiver Portal-Admin) und eine Einladung mit Adresse hat, ist ihr Portal-Admin; sonst gelten die Rechte aus der Einladung, ohne Vorgabe: alle Projekte, keine Rechnungen | ✅ |
| Ohne Anmeldung nur `POST /api/kundenportal/register/check` und `POST /api/kundenportal/register` — mit Grund in `ANONYMOUS`, Login-CSRF, Bremse je Adresse; Einladung nur als Hash, einmal gültig, 14 Tage, widerrufbar; Protokoll `kundenportal.invitation.created/.revoked/.redeemed` | ✅ |
| Im Portal „Einladung erneut senden“ (neuer Anmeldelink per Mail, frisch angemeldet, 5 Minuten Pause je Zugang) | ✅ |
| E-Mail ändern im Portal und frische Anmeldung für Zugänge, die nur einen Anmeldelink haben — verschoben nach [1.0](../v1-0/index.md#qualität-tests-sicherheit-sprachen-handy-doku); das Review der offenen Endpunkte steht dort als externes Review | → 1.0 |

## Zugänge verwalten (im Portal)

Gebaut am 26.10.2026 (Stufe 1). Die Rechte stehen in der Tabelle `PortalAccess` des Moduls (eine
Zeile je Portal-Konto, nicht im Core). Beim Update sehen bestehende Zugänge weiter alles; Portal-Admin
mit „Zugänge verwalten“ wird nur der älteste aktive Zugang je Organisation.

| Punkt | Status |
|---|---|
| Seite „Zugänge“ (`/kundenportal/zugaenge`) in der Seitenleiste, nur für Portal-Admins und „Zugänge verwalten“: Name, E-Mail, Rechte, zuletzt angemeldet | ✅ |
| Neuer Zugang: Name, E-Mail (Pflicht); Benutzername aus der Adresse; der Anmeldelink geht nur per Mail an die Person, der Admin sieht ihn nie; höchstens 10 neue Zugänge je Stunde und Organisation | ✅ |
| Jeder Zugang ist ein **Kontakt** der Organisation im CRM - vorhandener Kontakt derselben Organisation mit derselben Mail, sonst neu angelegt | ✅ |
| Rechte je Zugang: **Projekte** alle / ausgewählte (Leistungen und Anliegen folgen; das Projekt „Support“ ist ein normales Projekt) · **Rechnungen** keine / ihrer Projekte / alle · **nur lesen** · **Zugänge verwalten** — am Server bei jedem Endpunkt des Portals und seiner Erweiterungen; Fremdes und Unerlaubtes 404, Schreiben bei „nur lesen“ 403; Mails zu Antworten nur an Zugänge, die das Anliegen sehen | ✅ |
| Anlegen und Rechte ändern nur frisch angemeldet (im Portal und im CRM); Verwalter ohne Admin ernennen keine Admins, vergeben nie mehr, als sie haben, fassen Stärkere nicht an | ✅ |
| Sperren und Löschen; den letzten Portal-Admin kann man nicht herabstufen, sperren oder löschen (im CRM doch, wenn er der einzige Zugang ist) | ✅ |
| Das Team sieht und ändert dasselbe im CRM an der Organisation (`PortalAccounts`, ein Klick auf den Zugang öffnet die Rechte) | ✅ |
| Demo: `kundenportal_demo` legt `it-demo` an (nur ein Projekt, Rechnungen ihrer Projekte) | ✅ |
| Rechte schon beim Anlegen im CRM wählen, „Einladung erneut senden“ im Portal | ✅ |

## Ansprechpartner in der Seitenleiste

Gewünscht am 26.10.2026: Im Portal unten links in der Seitenleiste ein Widget mit Ansprechpartner,
Telefonnummer und einem Knopf für WhatsApp; eingestellt in den CRM-Einstellungen.

| Punkt | Status |
|---|---|
| Karte „Ihr Ansprechpartner“ unten in der Seitenleiste (am Handy am Ende der Seite; Platz `footer` in `AppSidebarLayout`): Name, Rolle, Foto aus dem Profilbild eines Team-Kontos, Telefon als `tel:`-Link (E.164), Knopf „WhatsApp“ (`https://wa.me/<Nummer>` mit optional vorbelegtem Text), optional E-Mail; die Links baut der Server | ✅ |
| Einstellung unter CRM → Einstellungen → Kunden-Portal (nur Admins, mit Vorschau): Vorgabe für alle Kunden, Schalter aus = keine Karte | ✅ |
| Je Organisation abweichend: Karte „Ansprechpartner im Portal“ an der Organisation im CRM (ändern mit Schreibrecht im CRM), ersetzt die Vorgabe | ✅ |

Erledigt: 26.10.2026.

## Kundenansicht aus dem CRM

Gewünscht am 25.10.2026: Wer im CRM eine Organisation öffnet, kann das Portal so ansehen, wie der
Kunde es sieht - als Verkäufer, **nur lesen**: kein Anliegen anlegen, nichts beantworten.
Vorgezogen und am 26.10.2026 gebaut.

| Punkt | Status |
|---|---|
| Knopf „Kundenansicht“ (Auge) an der Organisation (Beitrag `crm.organization.actions`), öffnet das Portal in einem neuen Tab | ✅ |
| Server: Vorschau in der Sitzung des Teams für genau diese Organisation ([Core 1.3.2](../../../../roadmap/v1-3-2/index.md#vorschau-eines-portals)), `POST/DELETE /api/kundenportal/preview`; jede schreibende Anfrage ans Portal 403; die Vorschau zeigt nur, was das Team ohnehin sehen darf (Tickets, Projekte, Leistungen nur mit Freigabe, Rechnungen nur mit `erpnext.invoices`); nach 2 Stunden vorbei | ✅ |
| Kein Seiteneffekt im Namen des Kunden: Öffnen eines Anliegens markiert nichts als gelesen, „neu“ wird in der Vorschau nicht gezeigt | ✅ |
| Oberfläche: Banner „Kundenansicht von … – nur lesen“ mit „Ansicht beenden“; Neues Anliegen, Antworten, Erledigt/Stornieren, Passwort und Profilbild ausgeblendet | ✅ |
| Protokoll: `kundenportal.preview.opened` / `.closed` im Ereignisspeicher (wer, wann, welche Organisation) | ✅ |

Erledigt: 26.10.2026.

## Anmelden mit E-Mail und Code

Gewünscht am 27.10.2026 (Portal seit heute online): Die Anmeldeseite des Portals fragt zuerst nur
die E-Mail-Adresse, dann das Passwort - oder, wenn der Zugang keines hat, einen Code per Mail.

| Punkt | Status |
|---|---|
| Schritt 1: Feld „E-Mail-Adresse“ und „Weiter“; Schritt 2 klappt darunter auf, die Adresse bleibt sichtbar („Ändern“) | ✅ |
| Zugang mit Passwort: Feld „Passwort“ mit „Passwort vergessen?“; Konten des Teams melden sich hier wie bisher mit Passwort an (Anmeldedienst über „Anmeldung für das Team“) | ✅ |
| Zugang ohne Passwort: sechsstelliger Code per Mail (Absender und Name des Unternehmens, Deutsch/Englisch), 30 Minuten, einmal, nach 5 Fehlversuchen ungültig; Eingabefeld für sechs Ziffern (Code-Vorschlag des Handys), „Code erneut senden“ nach 60 Sekunden; nach dem Anmelden auf die Kontoseite zum Passwort-Festlegen | ✅ |
| Einstellung je Unternehmen unter CRM → Einstellungen → Kunden-Portal: „Anmeldung per Code erlaubt“ (Vorgabe) oder „Jeder Zugang braucht ein Passwort“ — dann Hinweis auf „Passwort vergessen“, das jetzt auch Zugängen ohne Passwort ein erstes setzt | ✅ |
| Wann die Seite so anmeldet: unter der Portal-Adresse eines Unternehmens und unter `/login?portal` (dorthin schickt jede Seite des Portals ohne Anmeldung, auch das Abmelden); `/login` bleibt die Anmeldung des Teams | ✅ |

Erledigt: 27.10.2026.

### Backend

Im Core, weil die Anmeldung dem Core gehört ([Core 1.3.5](../../../../roadmap/v1-3-5/index.md#anmelden-im-portal-mit-code)):
`core/backend/accounts/portal_login.py`, `POST /api/auth/portal/start`, `/portal/password`,
`/portal/code`; die Einstellung ist das Feld `Company.portal_code_login`, damit der Core sie ohne
dieses Modul liest. Das Modul bringt nur den Abschnitt in den Einstellungen (`LoginSettings.svelte`).
Einzelheiten: [Portal-Konten](../../../../backend/portal-konten.md#anmelden-mit-code).

## Aus 1.0 vorgezogen

Gebaut am 28.10.2026 nach dem [Plan für 1.0](../v1-0/index.md):

| Punkt | Status |
|---|---|
| **Zweiter Faktor** (TOTP) für Portal-Zugänge, Pflicht je Unternehmen (Schalter unter CRM → Einstellungen → Kunden-Portal), Einrichten auf der Kontoseite mit QR-Code, Wiederherstellungscodes, Zurücksetzen am Zugang im CRM (Admins, frisch angemeldet) — Baustein aus [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#zweiter-faktor-für-portal-konten) | ✅ |
| **Dokumente** — Erweiterung `kundenportal.dokumente`: das Team gibt an der Organisation Dateien frei (je Projekt oder nur für Portal-Admins), Seite „Dokumente“ im Portal, Upload der Kunden je Unternehmen schaltbar | ✅ |
| **Anliegen suchen** — Betreff, Text, Nummer und öffentlicher Verlauf (nie interne Notizen), alle Wörter; Filter offen/erledigt; am Server, nach den Rechten des Zugangs | ✅ |
| **Eigene Daten als ZIP** (DSGVO Art. 15/20) — Profil, Anliegen mit öffentlichem Verlauf, eigene Uploads, Rechnungen (Liste) und Dokumente; frisch angemeldet, 3 je Stunde, im Ereignisspeicher | ✅ |

Erledigt: 28.10.2026.

### Backend

- **Zweiter Faktor im Core** (`core/backend/accounts/two_factor.py`, `/api/auth/2fa`): greift nach Passwort,
  Code per Mail und Anmeldelink; `Company.portal_two_factor`; das Modul bringt den Schalter
  (`LoginSettings.svelte`) und `DELETE /api/kundenportal/accounts/{id}/two-factor`.
- **Suche:** `GET /api/portal/tickets?q=&state=` über `customer_search` in `modules/tickets/public/`.
- **Eigene Daten:** `POST /api/portal/export` (`backend/export.py`); Erweiterungen tragen bei mit
  `register_export_part` (`public/`), etwa `kundenportal.rechnungen` und `kundenportal.dokumente`.
- **Dokumente:** `/api/portal/documents` (Portal), `/api/kundenportal-dokumente` (Team, nur Sitzung);
  Tabelle `PortalDocument`, Dateien unter `MEDIA_ROOT`, nie als Seite (`nosniff`, `sandbox`). Die Ablage im
  Nextcloud-Ordner der Organisation (`crm.nextcloud`) folgt, wenn der Core einen gemeinsamen WebDAV-Client
  hat ([Core 1.3.8, Große Dateien](../../../../roadmap/v1-3-8/index.md#große-dateien-hochladen)).

## Je Unternehmen

Gebaut am 27.10.2026 mit [Core 1.3.5, Stufe 4](../../../../roadmap/v1-3-5/index.md#stufe-4-kunden-portal-je-unternehmen).

| Punkt | Status |
|---|---|
| Ein Zugang gehört einem Unternehmen; Anliegen, Projekte, Leistungen, Rechnungen, Ansprechpartner und KI nur aus diesem; neue Anliegen gehören ihm. Eine Organisation, die Kunde bei zwei Unternehmen ist, hat dort je eigene Zugänge (mit eigenem Portal-Admin) | ✅ |
| Einladungen gehören einem Unternehmen; der Link steht unter dessen Portal-Adresse und gilt im Portal eines anderen nicht | ✅ |
| Im CRM: Zugänge mit Kurzzeichen des Unternehmens; anlegen und einladen im gewählten Unternehmen, unter „Alle“ mit Auswahl; das Team sieht nur Zugänge der Unternehmen, die es gerade sieht | ✅ |
| Ansprechpartner (Vorgabe und je Organisation) und „Antworten für Kunden“ der KI je Unternehmen | ✅ |
| Aussehen (Logo, Name, Farbe) im Portal, auf der Anmeldeseite seiner Adresse und auf der Seite der Einladung; Mails mit Link und Absender des Unternehmens | ✅ |
| Tests zur Grenze zwischen zwei Unternehmen (`backend/test_unternehmen.py`) | ✅ |
| Rechnungen nur aus der Company des Unternehmens des Zugangs in ERPNext ([Core 1.3.5 Stufe 5](../../../../roadmap/v1-3-5/index.md#stufe-5-erpnext-je-unternehmen), [Buchhaltung 0.1.1](../../../erpnext/roadmap/v0-1-1/index.md)): „alle“ heißt alle der Organisation in diesem Unternehmen – auch bei einem Customer, der bei zwei Companies kauft, und auch wenn eine fremde Nummer an einer Leistung stünde; die Übergangsregel „nur das erste Unternehmen sieht alle“ entfällt. Erledigt: 27.10.2026 | ✅ |

## Sicherheit

Nach [Sicherheit](../../../../konzept/sicherheit.md), vor dem Bau mit dem Sicherheits-Review prüfen:

- **Einladung:** zufälliges Geheimnis, in der Datenbank nur als Hash; einmal gültig, 14 Tage,
  widerrufbar; gebunden an Organisation und Kontakt. Die Seite verrät ohne gültiges Token nichts
  (auch nicht, ob es eine Organisation gibt).
- **Ohne Anmeldung** erreichbar sind nur Prüfen und Einlösen des Tokens - je mit Eintrag und Grund in
  `ANONYMOUS` (`test_security_contract.py`) und mit der Bremse gegen Raten (`throttle`).
- **Rechte am Server:** jeder Endpunkt des Portals prüft die Rechte des Zugangs, nicht nur die
  Oberfläche - „eigene Anliegen“ filtert die Liste, die Seite eines Anliegens und die Anhänge.
- **Portal-Admin ist kein Admin der WebSuite:** er verwaltet nur Zugänge seiner Organisation; ein
  Portal-Konto bleibt nie `is_staff` (`PortalAccount.save`).
- Ein Test je Weg, der ohne die Prüfung scheitert.

### Sicherheits-Review vom 27.10.2026

Behoben (je mit Test):

- **Registrierung an die Adresse der Einladung** — siehe die Entscheidung unten.
- **Verwalter ohne Adminrecht** machen einen neuen Zugang nie von selbst zum Portal-Admin, auch wenn
  die Organisation gerade keinen aktiven hat.
- **Einladung einlösen** prüft dieselbe Regel für die Portal-Adresse wie jede Anmeldung
  (`host_allows`).
- **Kundenansicht** nur für Organisationen des Unternehmens, in dem das Konto gerade arbeitet (bei
  getrennter Kundenkartei); auch nach einem Wechsel des Unternehmens.
- **KI im Portal:** Tageslimit atomar gezählt; Links in Antworten nur auf Adressen des Portals,
  Mail und Telefon.
- **Seiten des Portals** nie im Rahmen einer fremden Seite (Caddy im Container).


Nachgezogen am selben Tag: falsche Codes zählen zusätzlich je Zugang (10 in 24 Stunden, danach keine
Code-Anmeldung mehr, bis der Zugang sich mit Passwort oder Anmeldelink anmeldet); Code anlegen und Mail
senden laufen für jede Adresse erst nach der Antwort; IPv6-Adressen zählen je /64-Netz.

### Sicherheits-Review vom 28.10.2026

✅ Behoben (je mit Test):

- **Uploads** (Anhänge, Dokumente) scheitern an ihrer Größe, bevor der Server sie liest; Caddy im
  Container nimmt für `/api/portal/*` höchstens 210 MiB.
- **Kunden-Uploads freischalten** (Dokumente) nur frisch angemeldet.
- **Eigene Daten:** eine Grenze für alle Dateien im ZIP, auch die der Erweiterungen
  (`register_export_part`: `part(scope, budget)`); Dateien gehen in Stücken ins ZIP, das ZIP aus dem
  Zwischenspeicher als Datei-Antwort.
- **Zweiter Faktor:** siehe [Core 1.3.8](../../../../roadmap/v1-3-8/index.md#sicherheits-review-vom-28102026).

**Erledigt:** 28.10.2026.

## Entschieden am 27.10.2026: Registrierung und Adresse

| Frage | Entscheidung |
|---|---|
| Einladung mit E-Mail-Adresse | Sie gilt **nur für diese Adresse** (verglichen ohne Groß-/Kleinschreibung); das Formular zeigt sie fest. Das Team hat die Adresse gewählt, die Mail ging dorthin. |
| Einladung ohne E-Mail-Adresse | Die selbst gewählte Adresse ist **unbestätigt**: der Zugang wird nicht von selbst Portal-Admin und übernimmt keinen vorhandenen Kontakt im CRM (es entsteht ein neuer). Rechte wie vom Team vorgegeben, sonst die Vorgabe. Zum Portal-Admin macht ihn danach das Team. |
| Warum nicht Bestätigung per Anmeldelink | Wäre die gründlichere Lösung (Zugang erst nach Klick auf einen Link an die Adresse aktiv), ändert aber den Ablauf der Registrierung (heute: sofort angemeldet) und braucht einen Zwischenzustand des Zugangs. Für Einladungen ohne Adresse reicht es, dass sie nichts Vorhandenes übernehmen und keine Verwaltung bekommen; wer den Hauptkontakt einladen will, gibt die Adresse an. |

## Entschieden am 26.10.2026

| Frage | Entscheidung |
|---|---|
| Wer sieht Rechnungen | Der **Portal-Admin** (Hauptkontakt) sieht sie immer. Für weitere Zugänge stellt er es ein, in drei Stufen: **keine · nur die ihrer Projekte · alle**. Die eigene Seite „Rechnungen“ schaltet weiter das Team im CRM (Einstellungen → Kunden-Portal). |
| Projekte | **Einzelne Projekte**: der Portal-Admin wählt je Zugang, welche Projekte er sieht (oder alle). Leistungen und Anliegen folgen den Projekten - wer nur die IT-Projekte sieht, sieht nur deren Leistungen und Anliegen und legt Anliegen nur dort an. |
| Lesen oder schreiben | Je Zugang **„nur lesen“**: kein neues Anliegen, keine Antwort, kein Erledigt/Stornieren. |
| Zugänge verwalten | Je Zugang ja/nein; der Erste einer Organisation ist Portal-Admin und darf es immer. |
| Mehrere Organisationen | Nein - ein Zugang je Organisation. |
| Einladungslink | Für **jede Organisation**, nicht nur bei Status „Kunde“. |

Die Rechte stehen am Zugang (`PortalAccount`) und werden am Server bei jedem Endpunkt des Portals
und seiner Erweiterungen geprüft (Liste, Einzelseite, Anhänge, PDF, Anlegen) - nicht nur in der
Oberfläche. Das Team sieht und ändert dieselben Rechte im CRM an der Organisation.

## Offen

- **Erweiterung oder Modul:** Rechte und Zugänge gehören ins Modul (jedes Portal braucht sie); der
  Einladungslink aus dem CRM ebenso, weil das Portal ohnehin vom CRM abhängt.
