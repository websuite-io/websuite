# Kunden-Portal

**Aktuelle Version:** v0.6.0 (Beta)

**Status:** ✅ in Betrieb · **Art:** App (Portal) · **Code:** `modules/kundenportal/`

Ein Zugang für **Kunden**: sie sehen ihre eigenen Tickets und Projekte, legen Anfragen an und
lesen Antworten – nichts von anderen Kunden und nichts vom internen CRM.

## Was dazugehört

- **Zugänge für Kunden** — [Portal-Konten](../../backend/portal-konten.md) des Core, je an eine
  Organisation im CRM gebunden. Ein Admin legt sie auf der Seite der Organisation an (Karte
  „Portal-Zugänge“): Name, E-Mail, Benutzername; das Start-Passwort erzeugt der Server und zeigt
  es einmal. Dort auch neues Passwort, Sperren, Löschen.
- **Die Seiten für Kunden** unter `/kundenportal`: die Anliegen der Organisation (offene zuerst),
  ein neues Anliegen, ein Anliegen mit Verlauf und Antwort, das eigene Passwort
  (`/kundenportal/konto`). Kunden sehen: Nummer, Betreff, Beschreibung, Status, Antworten des
  Teams (mit Vornamen) — keine Zuteilung, Priorität oder interne Notizen.
- **Rechnungen** der eigenen Organisation — Erweiterung *Rechnungen im Portal* (`kundenportal.rechnungen`, braucht die Buchhaltung): nur gebuchte, mit offenem Betrag, Stand und PDF; oben steht, was insgesamt offen ist. Auf Wunsch (CRM → Einstellungen → Kunden-Portal) zusätzlich eine eigene Seite `/kundenportal/rechnungen` mit allen.
- **Projektstand** der eigenen Organisation ([Projekt](../projekte/index.md)) — seit dem 21.10.2026 die Erweiterung *Projekte im Portal* (`kundenportal.projekte`, braucht das Modul Projekte; [Grundsatz](../../konzept/erweiterungen.md)): Projekte, die das Team mit „Im Kunden-Portal zeigen“ freigibt, auf der Startseite über den Anliegen und unter `/kundenportal/projekt/<id>` – Status, Fortschritt, Termine, Meilensteine; keine Aufgaben, keine Namen aus dem Team.

- **Je Unternehmen** ([Core 1.3.5, Stufe 4](../../roadmap/v1-3-5/index.md#stufe-4-kunden-portal-je-unternehmen)):
  ein Zugang gehört einem Unternehmen und sieht nur dessen Anliegen, Projekte, Leistungen,
  Rechnungen und Ansprechpartner. Mit eigener Portal-Adresse zeigt das Portal Logo, Name und Farbe
  des Unternehmens, Mails kommen von dessen Absender — eingestellt unter Einstellungen →
  Organisation → Unternehmen.

- **Anmelden mit E-Mail und Code** ([0.5](roadmap/v0-5/index.md#anmelden-mit-e-mail-und-code)):
  die Anmeldeseite des Portals fragt zuerst die E-Mail-Adresse, dann das Passwort — oder, wenn der
  Zugang keines hat, einen sechsstelligen Code per Mail (30 Minuten). Ob der Code erlaubt ist oder
  jeder Zugang ein Passwort braucht, stellt man je Unternehmen unter CRM → Einstellungen →
  Kunden-Portal ein.

- **Zweiter Faktor** ([0.5.0](roadmap/v0-5/index.md#aus-10-vorgezogen), [Core 1.3.8](../../backend/portal-konten.md#zweiter-faktor)):
  auf der Kontoseite mit einer Authenticator-App einrichten (QR-Code, zehn Wiederherstellungscodes);
  danach fragt die Anmeldung nach Passwort oder Code per Mail zusätzlich den Code aus der App. Je
  Unternehmen zur Pflicht machen unter CRM → Einstellungen → Kunden-Portal; zurücksetzen am Zugang im CRM.

- **Anliegen suchen** (0.5.0): Suchfeld und „Alle · Offen · Erledigt“ auf der Seite „Anliegen“ - gesucht
  wird am Server in Betreff, Beschreibung, Nummer und den Antworten, die der Kunde sieht; seit 0.6.0
  dazu ein Filter nach Projekt (nur Projekte, die der Zugang sieht; mit `kundenportal.projekte`).

- **Eigene Daten** (0.5.0): auf der Kontoseite ein ZIP mit Profil, Anliegen samt öffentlichem Verlauf,
  eigenen Dateien, Rechnungen (Liste) und Dokumenten - ohne interne Notizen; frisch angemeldet,
  höchstens dreimal je Stunde.

- **Fragen für Sie** — Erweiterung *Bausteine im Portal* (`kundenportal.bausteine`, 0.1.0 Beta, braucht
  Projekte mit der Erweiterung [Bausteine](../projekte/roadmap/v1-0/bausteine.md)): am Baustein gibt das
  Team alle oder bestimmte Fragen frei („Im Portal freigeben“, Stand *wartet auf Kunde*). Der Kunde sieht
  sie auf der Startseite und unter `/kundenportal/fragen`, beantwortet sie mit denselben Feldern wie das
  Team (Bereiche, große Felder, Fortschritt, speichert von selbst, Dateien) und schickt sie mit **An das
  Team senden** — danach liest er nur, das Team bekommt eine Meldung in der Glocke und setzt den Baustein
  selbst fertig. Antworten des Teams in nicht freigegebenen Fragen sieht der Kunde nie. Sichtbar für
  Zugänge, die das Projekt des Bausteins sehen (ohne Projekt: wer alle Projekte sieht); schreiben nur ohne
  „nur lesen“.

- **Dokumente** — Erweiterung *Dokumente im Portal* (`kundenportal.dokumente`, 0.5.0): an der
  Organisation im CRM gibt das Team Dateien frei (auf Wunsch nur für ein Projekt oder nur für
  Portal-Admins), Kunden laden sie unter `/kundenportal/dokumente`; ob Kunden selbst hochladen dürfen,
  stellt ein Admin je Unternehmen unter CRM → Einstellungen → Kunden-Portal ein. Höchstens 25 MB je
  Datei, nie als Seite ausgeliefert. Abgelegt unter `MEDIA_ROOT`.
  **Aus dem Nextcloud-Ordner** (0.2 der Erweiterung, für 1.0): hat die Organisation einen Kundenordner
  (`crm.nextcloud`) und hat ein Admin es je Unternehmen eingeschaltet, zeigt das Portal dazu die Dateien
  im Unterordner „Freigegeben“ (eine Stufe, keine Unterordner) und in „Vom Kunden“; beide Namen
  einstellbar, nie leer, nie mit `..`. Heruntergeladen wird durch den Server – nur, was in der Liste des
  Ordners steht, höchstens 500 MB, `nosniff`, `sandbox`; Uploads der Kunden gehen dann nach „Vom Kunden“
  (ohne Überschreiben). Die Liste gilt 60 Sekunden (Zwischenspeicher je Unternehmen und Organisation).
  Diese Dateien sieht jeder Zugang der Organisation; löschen geht nur in Nextcloud. Antwortet Nextcloud
  nicht, zeigt das Portal den Rest und sagt es. Über den
  [WebDAV-Client des Core](../../backend/verbindungen.md#dateien-über-webdav).

- **Konto des Kunden** ([0.6.0](roadmap/v0-6/index.md)): unter `/kundenportal/konto` zusätzlich die
  **E-Mail-Adresse ändern** (frisch angemeldet, Link zur Bestätigung an die neue Adresse, die alte wird
  informiert, der Kontakt im CRM bleibt verknüpft, der zweite Faktor bleibt), **Benachrichtigungen**
  je Zugang (neue Antwort, neuer Stand, Frage nach der Zufriedenheit) und die **letzten Anmeldungen**
  (Zeit, Browser und System, gekürzte Adresse - nie die volle IP) mit „Überall sonst abmelden“.

- **Hilfe im Portal** (0.6.0): `/kundenportal/hilfe` - Anmelden, Anliegen, Rechnungen, Konto; das „?“ oben
  rechts führt von jeder Seite dorthin. Die Anleitung fürs Team: [So geht’s](hilfe.md).

- **„Fragen Sie uns“** — Erweiterung *KI im Portal* (`kundenportal.ki`, braucht die [KI](../ki/index.md), ab Werk aus): ein Chat unten rechts auf jeder Seite des Portals. Die KI antwortet nur aus dem, was der Zugang im Portal sieht, und aus den „Antworten für Kunden“ des Teams; sie führt nichts aus. „Daraus ein Anliegen machen“ füllt das Formular vor. Tageslimit je Zugang und je Organisation; einstellen unter CRM → Einstellungen → Kunden-Portal – [KI 0.3](../ki/roadmap/v0-3/index.md).

## Schnittstellen

| Wer | Adresse | Was |
|---|---|---|
| Kunde | `GET /api/portal/me` | Organisation und Name |
| Kunde | `GET/POST /api/portal/tickets` | Anliegen lesen (mit `unread` je Anliegen und der Zahl; `?q=` sucht, `?state=open/done` filtert), anlegen |
| Kunde | `POST /api/portal/export` | eigene Daten als ZIP (frisch angemeldet, 3 je Stunde) |
| Kunde | `GET /api/portal/profile`, `PUT …/notifications` | Adresse, offene Änderung, Benachrichtigungen (0.6, nur Sitzung) |
| Kunde | `GET /api/portal/profile/activity`, `POST …/activity/others`, `DELETE …/activity/{id}` | letzte Anmeldungen; andere Sitzungen beenden (frisch angemeldet, gebremst) |
| Kunde | `POST /api/portal/profile/email`, `POST …/email/confirm`, `DELETE …/email` | neue Adresse anfordern (frisch, 3 je Stunde), Link einlösen (nur derselbe Zugang), verwerfen |
| Kunde (Erweiterung `kundenportal.dokumente`) | `GET/POST /api/portal/documents`, `GET …/{id}/file`, `DELETE …/{id}` | Dokumente der Organisation, Datei, eigene hochladen und löschen |
| Team (Erweiterung `kundenportal.dokumente`) | `GET/POST /api/kundenportal-dokumente/organizations/{id}`, `DELETE/GET /api/kundenportal-dokumente/documents/{id}[/file]`, `GET/PUT …/settings` | Dokumente an der Organisation (CRM lesen/schreiben); Upload der Kunden und Nextcloud-Ordner (`nextcloud`, `nextcloud_folder`, `nextcloud_upload_folder`) stellen Admins frisch angemeldet ein |
| Admin | `DELETE /api/kundenportal/accounts/{id}/two-factor` | zweiten Faktor eines Zugangs zurücksetzen (frisch angemeldet) |
| Kunde | `GET /api/portal/tickets/{id}`, `POST …/replies` | ein Anliegen mit Verlauf (Öffnen heißt gelesen), antworten |
| Kunde | `POST /api/portal/tickets/{id}/resolve`, `POST …/cancel` | als erledigt markieren, stornieren |
| Kunde (Erweiterung `kundenportal.bausteine`) | `GET /api/portal/bausteine`, `GET/PUT …/{id}`, `POST …/{id}/send`, `POST …/{id}/files`, `GET/DELETE …/{id}/files/{datei}` | freigegebene Bausteine der Organisation; nur freigegebene Fragen lesen und beantworten, an das Team senden, Dateien (nur eigene entfernen) |
| Team (Erweiterung `kundenportal.bausteine`) | `GET/PUT/DELETE /api/kundenportal-bausteine/assets/{id}` | Freigabe am Baustein (`question_ids`: alle oder Auswahl) - wer den Baustein ändern darf, nur mit Sitzung |
| Kunde (Erweiterung `kundenportal.projekte`) | `GET /api/portal/projects`, `GET /api/portal/projects/{id}` | freigegebene Projekte der Organisation, eines mit Meilensteinen |
| Kunde (Erweiterung `kundenportal.rechnungen`) | `GET /api/portal/invoices`, `GET /api/portal/invoices/{nummer}/pdf` | gebuchte Rechnungen der Organisation aus der Buchhaltung, PDF als Datei |
| Kunde (Erweiterung `kundenportal.rechnungen`) | `GET /api/portal/invoices/settings` | ob es die eigene Seite Rechnungen gibt |
| Admin (Erweiterung `kundenportal.rechnungen`) | `GET/PUT /api/kundenportal-rechnungen/settings` | eigene Seite Rechnungen ein/aus, nur mit Sitzung |
| Kunde (Erweiterung `kundenportal.ki`) | `GET /api/portal/ki/status`, `POST /api/portal/ki/ask` | ob es den Chat gibt; eine Frage mit Verlauf, Antwort als Strom (nur Sitzung) |
| Admin (Erweiterung `kundenportal.ki`) | `GET/PUT /api/kundenportal-ki/settings` | an/aus, „Antworten für Kunden“, Tageslimits, nur mit Sitzung |
| Admin | `GET/POST /api/kundenportal/accounts` | Zugänge einer Organisation (`organization_id`) |
| Admin | `POST …/accounts/{id}/password`, `PUT`, `DELETE` | neues Passwort, sperren, löschen |

Ein fremdes Anliegen oder Projekt ergibt 404.

**Plätze für Erweiterungen:** `kundenportal.portal.top` (oben auf der Startseite),
`kundenportal.portal.newRequest` (Felder im Formular für ein neues Anliegen; sie schreiben in
`values`, das mit dem Anliegen an den Server geht), `kundenportal.portal.assist` (unten rechts
auf jeder Seite, nicht in der Kundenansicht) und `kundenportal.help` (eigene Abschnitte der Hilfeseite vor
„Fragen?“). `openNewRequest` (`public/index.ts`) öffnet das
Formular vorbelegt; `register_portal_summary` (`public/`) meldet einen Bereich in Worten für die KI. Am Server meldet das Portal ein neues Anliegen
mit `customer_ticket_created` (`modules/kundenportal/public/`); ein Empfänger, der `ValueError`
wirft, verhindert es (400). Eine Erweiterung des Portals darf eigene Router fürs Portal freigeben
(`portal=True`, Berechtigung `portal` in ihrer `extension.json`). Das Portal-Konto erfährt über
`/api/modules/enabled`, was für sein Portal an ist. Zugänge stehen **nicht** in der Sicherung (Passwörter) —
[nach dem Rückspielen](#nach-dem-rückspielen-einer-sicherung).

`register_done_mail_part` (`public/`, 0.6) hängt einen Teil an die Mail „erledigt“ (so der Link zur
Bewertung von `tickets.zufriedenheit`); `done_mail_addresses` sagt einer Erweiterung, wer diese Mail
bekommt, `mail_wanted`, ob ein Zugang eine Art Mail abgeschaltet hat. Eine Erweiterung mit eigener Mail an
Kunden meldet ihre Art an (`register_mail_kind`, 30.10.2026 – jeder Zugang bekommt dafür einen Schalter unter
**Konto → Benachrichtigungen**, Text `<kennung>.mail` aus der Erweiterung) und schickt mit `mail_customers`:
aktive Zugänge des Unternehmens, die die Art nicht abgeschaltet haben und (mit `sees(scope)`) sehen, worum es
geht – einzeln, in ihrer Sprache, mit Absender und Portal-Adresse des Unternehmens. Die Bremse setzt die
Erweiterung (so `kundenportal.bausteine` bei „Im Portal freigeben“).

## Nach dem Rückspielen einer Sicherung

Entschieden am 29.10.2026: Portal-Zugänge, ihre Rechte, Einladungen und Anmeldungen stehen bewusst
**nicht** in der Sicherung — darin stünden sonst Passwort-Hashes, zweite Faktoren und Anmeldelinks
fremder Menschen. Was das heißt:

- **Rückspielen auf demselben Server** (etwa nach einem Fehler in den Daten): die Zugänge bleiben, wie
  sie sind — „Alles ersetzen“ löscht keine Konten. Kunden melden sich weiter an.
- **Rückspielen auf einem neuen Server:** es gibt keine Zugänge. Anliegen, Antworten und Dateien sind
  da (ohne den Namen des Kunden-Kontos), ebenso die Ansprechpartner. Kunden kommen über eine **neue
  Einladung** herein: CRM → Organisation → Portal → „Einladungslink erstellen“, per Mail an die
  bisherige Adresse. Wer sich zuerst einlöst, ist wieder Portal-Admin und legt die übrigen Zugänge
  seiner Organisation selbst an. Ein Anmeldelink je Zugang (Karte „Portal-Zugänge“) geht ebenso.
- Welche Organisationen ein Portal hatten, zeigt bis zum nächsten Abgleich (stündlich) noch die Spalte
  „Portal“ der Liste — danach nicht mehr. Wer viele Kunden hat, exportiert die Liste vor dem Umzug.

## Mails

Nur mit SMTP-Server (`MODULSTACK_SMTP_*`):

| Wann | An wen | Inhalt |
|---|---|---|
| Team antwortet „an den Kunden“, Status „wartet“ oder „erledigt“ | alle aktiven Zugänge der Organisation mit E-Mail, einzeln, die das Anliegen sehen und die Mail nicht abgeschaltet haben (0.6) | Nummer, Betreff, Link — nicht der Text; bei „erledigt“ mit `tickets.zufriedenheit` dazu der Link zur Bewertung (eine Mail statt zwei) |
| Neue Adresse anfordern (0.6) | die neue Adresse | Link zur Bestätigung (einmal, 24 Stunden) |
| Neue Adresse bestätigt (0.6) | die alte Adresse | dass sie geändert wurde, die neue nur gekürzt |
| Kunde eröffnet ein Anliegen oder antwortet | zugeteilte Person, sonst alle Admins mit E-Mail | mit Text und Link |
| Zugang anlegen mit „Einladung per E-Mail“ | der Kunde | Link zum Festlegen des Passworts (3 Tage) |
| „Passwort vergessen?“ | der Kunde | Link zum neuen Passwort (3 Tage) |
| `POST /api/kundenportal/accounts/{id}/invite` | der Kunde | Einladung erneut |


## Demo

`manage.py kundenportal_demo --user <team>` legt die Demo-Organisationen des CRM an, an der
„Bäckerei Sonnenschein“ den Zugang **`kunde-demo`** (Passwort `Portal-Demo-2026`, mit
`--password` ein anderes) und drei Anliegen mit Verlauf: in Arbeit (mit interner Notiz), wartet
auf den Kunden, erledigt. Ist das Modul Projekte da, dazu ein Projekt im Portal (mit Meilensteinen
und Fortschritt) und ein internes, das der Kunde nicht sieht (`projekte_demo`). Ein zweiter Lauf legt nichts doppelt an. Nur für Entwicklung und
Vorführung — nie auf einem Server mit echten Kunden.

## Offen

- Entschieden (19.10.2026): Kunden bekommen **Portal-Konten** im Core
  ([Core 1.3](../../roadmap/v1-3/index.md#portal-konten)) — alles ist zu, ausser dem, was das
  Portal freigibt. Rollen, die gemeinsame Tabellen je Organisation filtern, braucht es dafür nicht.
- Eigene Adresse und eigenes Aussehen: je **Unternehmen** gebaut (27.10.2026), nicht je Kunde.

Was geplant ist: [Roadmap](roadmap/index.md).
