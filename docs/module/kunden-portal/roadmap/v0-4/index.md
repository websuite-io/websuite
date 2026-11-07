# Kunden-Portal 0.4 — Anhänge, Ungelesen, Rechnungen, Mail im Test

**Status:** ✅ fertig als Beta (25.10.2026) — Mail im Test, Anhänge, Ungelesen, Rechnungen. Beta, bis die Rechnungen gegen ein echtes ERPNext auf dem Server geprüft sind. Gewünscht am 20.10.2026 nach dem ersten Ausprobieren auf `ms-lw-test`.
Braucht Core 1.3, [Ticket 0.3](../../../tickets/roadmap/v0-3/index.md) und für die Rechnungen
die Buchhaltung — schon [0.1](../../../erpnext/roadmap/v0-1/index.md) reicht (Zwischenspeicher der
Rechnungen und PDF), nicht erst 0.2 wie zuerst geplant.

## Neu in dieser Version

- **Neu:** Rechnungen im Portal: Ihre Kunden sehen ihre gebuchten Rechnungen mit Betrag, Fälligkeit und Stand – und was insgesamt noch offen ist – und laden jede als PDF.
- **Neu:** Neues auf einen Blick: Anliegen, auf die Ihr Team geantwortet oder deren Stand es geändert hat, tragen einen blauen Punkt, oben steht die Zahl. Beim Öffnen verschwindet der Punkt.
- **Neu:** Dateien anhängen: Kunden hängen Bildschirmfotos und Dokumente an neue Anliegen und Antworten, Ihr Team ebenso.
- **Geändert:** Am Handy stehen Betreff und Stand untereinander statt abgeschnitten nebeneinander; mit Projekten heißt die Startseite „Übersicht“.

Reihenfolge wie unten.

## Mail im Test

Ohne SMTP geht heute keine Mail hinaus: keine Einladung, kein „Passwort vergessen“, keine
Nachricht bei einer Antwort. Für Test und Entwicklung ein **Mail-Fänger** (Mailpit) statt eines
echten Kontos: er nimmt jede Mail an und zeigt sie im Browser, verschickt aber nichts.

| Punkt | Status |
|---|---|
| Mailpit im Docker des Macs (SMTP `1025`, Ansicht `http://localhost:8025`); `ms-lw-test` schickt dorthin (`MODULSTACK_SMTP_*`) | ✅ |
| Durchspielen: Passwort vergessen (Link auf die richtige Adresse), Mail bei einer Antwort des Teams | ✅ |
| Doku: wie man für den Betrieb ein echtes Konto einträgt ([Betrieb](../../../../backend/betrieb.md#e-mail)) | ✅ |

## Anhänge

Kunde und Team hängen Dateien an Anliegen und Antworten – vor allem Bildschirmfotos.

| Punkt | Status |
|---|---|
| Tickets: Anhänge an Ticket und Verlaufseintrag (Datei im Medienordner, höchstens 20 MB und 10 je Eintrag, Typ am Inhalt erkannt), in der Sicherung | ✅ |
| Portal: beim neuen Anliegen und bei der Antwort Dateien anhängen, im Verlauf ansehen und laden | ✅ |
| Team: dasselbe in der Ticketseite der WebSuite; interne Notizen behalten ihre Anhänge für sich; Entfernen durch den, der hochlud, oder einen Admin | ✅ |
| Frappe Helpdesk: Anhänge in beide Richtungen (Datei an der *Communication*, beim Anlegen am Ticket) | ✅ |
| Liste mit `ui/attachment` ([Designrichtlinie](../../../../frontend/designrichtlinie.md)); Bausteine `FileAttachments` und `FilePicker` im Core | ✅ |

**Sicherheit:** Angezeigt werden nur Bilder (PNG, JPEG, GIF, WebP) und PDF, erkannt an den ersten
Bytes; alles andere kommt nur als Download mit `nosniff` - eine hochgeladene HTML- oder SVG-Datei
läuft nie als Seite unserer Adresse. Kunden laden nur über `/api/portal/attachments/…`, geprüft nach
Organisation und Sichtbarkeit des Eintrags.

## Ungelesen

| Punkt | Status |
|---|---|
| Je Portal-Konto und Anliegen: zuletzt gesehen; neu ist eine Antwort des Teams oder ein Statuswechsel danach | ✅ |
| Portal: Punkt an Anliegen mit Neuem, Zahl in der Überschrift; gelesen beim Öffnen | ✅ |

✅ **Erledigt** (25.10.2026): Die Tickets liefern je Anliegen `team_activity_at` — die letzte
Antwort, den letzten Statuswechsel oder das Anlegen durch das Team, nichts Internes und nichts vom
Kunden selbst (`modules/tickets/public/`). Das Portal merkt sich je Zugang „zuletzt gesehen“ in den
Modul-Einstellungen des Core (`backend/seen.py`, keine eigene Tabelle); nie geöffnet zählt ab dem
Anlegen des Zugangs. `GET /api/portal/tickets` gibt `unread` je Anliegen und die Zahl, das Öffnen
eines Anliegens markiert es gelesen. Tests: `test_unread.py`.

## Rechnungen im Portal

| Punkt | Status |
|---|---|
| Der Kunde sieht die Rechnungen seiner Organisation: Nummer, Datum, Betrag, offen, Stand; PDF zum Laden – aus dem Zwischenspeicher der Buchhaltung, gefiltert am Server nach seiner Organisation | ✅ |
| Die Buchhaltung gibt dafür `public/customer_invoices` heraus; das Portal kennt ERPNext nicht | ✅ |
| Ohne Buchhaltung (Modul aus) kein Bereich „Rechnungen“ | ✅ |

✅ **Erledigt** (25.10.2026): Erweiterung `kundenportal.rechnungen` (`depends_on: ["erpnext"]`,
`modules/kundenportal/extensions/rechnungen/`): `GET /api/portal/invoices` und
`GET /api/portal/invoices/{nummer}/pdf` (Portal-Konten, `portal=True`), Liste auf der Startseite
(Platz `kundenportal.portal.top`) mit offenem Betrag, Stand und PDF. Die Buchhaltung gibt über
`modules/erpnext/public/` nur **gebuchte** Rechnungen der Organisation heraus (keine Entwürfe, keine
stornierten); das PDF fragt ERPNext erst nach der Prüfung, geht nur hinaus, wenn es mit `%PDF-`
beginnt, mit `nosniff` und `sandbox`, und Fehler von ERPNext erreichen den Kunden ohne
Einzelheiten. Demo: `erpnext_demo` (aus `kundenportal_demo`). Tests: `test_public.py`
(Buchhaltung), `test_api.py` (Erweiterung, auch „aus heißt aus“).

## Funktionen als Erweiterungen

Gewünscht am 21. Oktober 2026 ([Grundsatz](../../../../konzept/erweiterungen.md)): Was nicht jeder Kunde braucht, wird eine Erweiterung, die man in den Einstellungen des Moduls abschaltet. Geprüft am selben Tag; die Core-Voraussetzungen (eigene Seiten, `depends_on` für Erweiterungen) stehen seit [Core 1.3](../../../../roadmap/v1-3/index.md#erweiterungen-im-modul).

| Punkt | Status |
|---|---|
| **`kundenportal.projekte`**: Projektstand im Portal (`/kundenportal/projekt/…`, Wahl des Projekts beim Anliegen); `depends_on: ["projekte"]` in der Erweiterung - dann braucht das Portal Projekte nicht mehr | ✅ 21.10.2026 |
| Die Rechnungen dieser Version als Erweiterung `kundenportal.rechnungen` (braucht die Buchhaltung) | ✅ 25.10.2026 |
