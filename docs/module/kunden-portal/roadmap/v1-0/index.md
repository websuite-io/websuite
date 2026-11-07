# Kunden-Portal 1.0 — sicher und vollständig für den Kunden

**Status:** 🚧 in Arbeit. Geplant am 28.10.2026 im [Weg zu 1.0](../../../weg-zu-1-0.md). Braucht Core
[1.3.8](../../../../roadmap/v1-3-8/index.md) (zweiter Faktor für Portal-Konten ✅, Prüfung der
Sprachen ✅) + Ticket 0.5. Zweiter Faktor, Dokumente, Suche und eigene Daten sind in
[0.5.0](../v0-5/index.md#aus-10-vorgezogen) vorgezogen (28.10.2026).

**0.6.0** (29.10.2026, [Seite](../v0-6/index.md)): Benachrichtigungen, Aktivität, E-Mail ändern, Projektfilter,
Hilfe, Leistungstest, axe und das Rückspielen sind fertig. **Bis 1.0 fehlen:** das externe Review (das interne
vom 30.10.2026 ist durch, seine offenen Punkte sind am selben Tag behoben), die Mails mit Mailpit geprüft. Der Nextcloud-Ordner
bei den Dokumenten ist fertig (29.10.2026), der Leistungstest mit 1 000 Rechnungen seit 30.10.2026.

**Stand 0.5.0:** Konten je Organisation und Unternehmen, Anmeldung mit Passwort oder Code und
zweitem Faktor, Einladung und Selbstregistrierung, Rechte der Kunden selbst verwaltet, Anliegen mit
Anhängen und Suche, Projekte, Rechnungen, Leistungen, Dokumente, eigene Daten als ZIP, „Fragen Sie
uns“ (KI), Kundenansicht fürs Team; 250 Tests im Backend. Das am besten geprüfte Modul — es fehlen Dinge, die ein Kunde von einem Portal
erwartet, und die Härtung, weil hier Fremde angemeldet sind.

## Funktionen

| Punkt | Aufwand | Status |
|---|---|---|
| **Anliegen suchen und filtern** (offen, erledigt, Projekt, Text) — Text und offen/erledigt ✅ in 0.5.0, Projekt ✅ in 0.6.0 | ½ Tag | ✅ |
| **Dokumente:** Bereich mit Dateien, die das Team für die Organisation freigibt (Verträge, Anleitungen), aus Nextcloud oder hochgeladen — hochgeladen ✅ in 0.5.0 (`kundenportal.dokumente`); aus dem Nextcloud-Ordner ✅ (29.10.2026, Erweiterung 0.2, über den WebDAV-Client aus [Core 1.3.8 „Große Dateien“](../../../../roadmap/v1-3-8/index.md#große-dateien-hochladen)): Unterordner „Freigegeben“ im Portal, Uploads der Kunden nach „Vom Kunden“, je Unternehmen eingeschaltet. **Erledigt:** 29.10.2026 — [So geht’s](../../hilfe.md#dokumente-freigeben), [Modulseite](../../index.md) | 2 Tage | ✅ |
| **Hilfe zu Dokumenten und Bremse für Downloads:** Abschnitt „Dokumente“ auf der Hilfeseite des Portals (nur mit der Erweiterung); Downloads von Dokumenten und Anhängen je Zugang auf 300 je Stunde begrenzt, mit verständlicher Meldung. **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Benachrichtigungen einstellen:** welche Mails der Kunde bekommt — Antwort, Stand, Zufriedenheit je Zugang ✅ in 0.6.0, dazu eine Mail beim Erledigen; Mails zu Rechnung und Projektstand gibt es noch nicht | ½ Tag | ✅ |
| **Aktivität des Kontos:** letzte Anmeldungen und Geräte, „überall abmelden“ — ✅ in 0.6.0 (gekürzte Adresse, frisch angemeldet) | 1 Tag | ✅ |
| **Eigene Daten mitnehmen:** Anliegen mit Verlauf und Rechnungen als ZIP (DSGVO Art. 20) — in 0.5.0 (Rechnungen als Liste, ohne PDF) | 1 Tag | ✅ |
| **Weitere Leistungen** (0.7, Werbeflächen je Kundengruppe) — bleibt nach 1.0, wenn nicht vorher fertig | — | ○ |

## Erweiterungen (optional je Kunde)

| Punkt | Aufwand | Status |
|---|---|---|
| **`kundenportal.bausteine`** (0.1.0, Beta): Fragen eines Bausteins ([Projekte](../../../projekte/roadmap/v1-0/bausteine.md#040--fragen-im-kunden-portal)) beantwortet der Kunde selbst unter „Fragen für Sie“ — das Team gibt am Baustein alle oder bestimmte Fragen frei, der Kunde füllt sie mit denselben Feldern aus und schickt sie an das Team (Glocke); fertig setzt nur das Team. Nur Zugänge der Organisation, die das Projekt des Bausteins sehen (ohne Projekt: alle Projekte), schreiben nur ohne „nur lesen“; Dateien mit den Grenzen des Portals. **Erledigt:** 30.10.2026 — [So geht’s](../../hilfe.md#fragen-eines-bausteins-an-den-kunden), [Modulseite](../../index.md) | 1 Tag | ✅ |
| **`kundenportal.angebote`**: Angebot ansehen und online annehmen — kommt mit dem Modul [Angebote](../../../angebote/index.md) | 2 Tage | ○ |
| **`kundenportal.zahlen`**: offene Rechnung online bezahlen (Zahlungslink aus ERPNext, Stripe/Mollie dort) | 1½ Tage | ○ |
| **`kundenportal.termine`**: Termin mit dem Ansprechpartner buchen ([CRM 0.7](../../../crm/roadmap/v0-7/index.md)) | 1 Tag | ○ |

## Qualität (Tests, Sicherheit, Sprachen, Handy, Doku)

| Punkt | Aufwand | Status |
|---|---|---|
| **Zweiter Faktor** (TOTP) für Portal-Konten, auf Wunsch je Unternehmen Pflicht — Baustein aus Core 1.3.8, in 0.5.0 | 1 Tag | ✅ |
| **E-Mail ändern** im Portal — ✅ in 0.6.0 (Bestätigung an die neue Adresse, Bremse, frisch angemeldet; ein Zugang nur mit Anmeldelink wird frisch, indem er sich neu anmeldet, etwa mit Code) | ½ Tag | ✅ |
| **Sicherheit:** externes Review des Portals (öffentliche Wege, Einladung, Registrierung, Bremsen), jeder Weg im Sicherheitsvertrag mit Grund — internes Review in diesem Umfang am 30.10.2026: Rechnungs-PDFs gebremst (je Minute und mit den Downloads), eine Mail-Adresse an zwei Organisationen ordnet keine Mail mehr zu. Offen: das externe Review durch Dritte | 1 Tag | 🚧 |
| **Unbestätigte Adressen aus dem Portal:** legt ein Verwalter des Kunden einen Zugang an (oder wählt jemand seine Adresse bei einer Einladung ohne Adresse selbst), steht der neue Kontakt im CRM als „unbestätigt“ (`email_unconfirmed`, CRM-Migration `0020`) – gelber Punkt mit Tooltip an Kontakt und Organisation. Eine solche Adresse ordnet keine Mail und kein Formular zu (`crm.public.contact_by_email`, `organization_from_form`, Tickets per Mail); das Team bestätigt sie mit einem Klick am Kontakt. Was das Team einträgt, gilt als bestätigt. Tests: `test_fremde_adresse_vom_verwalter_ordnet_keine_mail_zu`, `test_unbestaetigte_adresse_aus_dem_portal_ordnet_nichts_zu`. **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Tagesgrenze in Bytes auch für Dokumente:** Uploads unter Dokumente (auch nach Nextcloud) zählen mit den Anhängen der Anliegen zu derselben Grenze je Zugang und Tag (`UPLOAD_BYTES_PER_DAY`, 500 MB); Löschen setzt sie nicht zurück. Ein Bereich mit Uploads meldet seine Zählung an (`register_upload_bytes` in `public/`). Test: `test_uploads_mit_tagesgrenze_in_bytes`. **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Gleichzeitige Downloads aus Nextcloud:** je Arbeitsprozess höchstens zwei, je Zugang einer; darüber die Meldung „Gerade laufen zu viele Downloads“. Der Platz wird frei, wenn der Download endet oder abbricht. Test: `test_gleichzeitige_downloads_begrenzt`. **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Nie in fremden Rahmen, auch auf Debian:** das Modul meldet `/kundenportal` in `module.json` (`never_embedded`), `install.sh` schreibt daraus die Rahmen-Regel in den Caddy-Block ([Core 1.3.8](../../../../roadmap/v1-3-8/index.md#seiten-die-nie-eingebettet-werden)); im Container galt sie schon. **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Zugänge nach dem Rückspielen:** Portal-Konten stehen bewusst nicht in der Sicherung — entschieden und [beschrieben](../../index.md#nach-dem-rückspielen-einer-sicherung) in 0.6.0: neue Einladung | ½ Tag | ✅ |
| **Mails:** alle Vorlagen auf Deutsch und Englisch, nach der Sprache des Kunden, mit Marke des Unternehmens; Test mit Mailpit | ½ Tag | ○ |
| **Handy und Barrierefreiheit:** jede Seite bei 390 px, Tastatur, Kontrast, Formulare mit Labels — das Portal sehen Menschen, die WebSuite nicht kennen. Die neuen Seiten (Anmelden mit zweitem Faktor, Dokumente, Suche, Konto) geprüft bei 390/1280 px hell und dunkel, mit Labels und `aria-*`; offen: axe für alle Seiten ([Core 1.3.8](../../../../roadmap/v1-3-8/index.md#barrierefreiheit-prüfen)) ✅ in 0.6.0 (10 Seiten, keine schweren Funde) | 1 Tag | ✅ |
| **Leistung:** Organisation mit 5 000 Anliegen und 1 000 Rechnungen blättert flüssig — 5 000 Anliegen ✅ in 0.6.0 (Liste 135 ms); 1 000 Rechnungen im Zwischenspeicher der Buchhaltung (`kundenportal.rechnungen`, Liste 14 ms, auch für einen Zugang mit nur seinen Projekten). **Erledigt:** 30.10.2026 | ½ Tag | ✅ |
| **Suche über alle Module:** Portal-Zugänge nach Name, E-Mail und Benutzername in der Suche der Kopfzeile, der Treffer öffnet die Organisation im CRM — nur für Administratoren (wie die Verwaltung der Zugänge), nur aus der Sitzung, nur Zugänge der sichtbaren Unternehmen an Organisationen, die das CRM zeigt (`backend/search.py`, Tests `test_search_alle.py`). **Erledigt:** 30.10.2026 | ¼ Tag | ✅ |
| **Doku für Kunden:** kurze Hilfe im Portal selbst (Anmelden, Anliegen, Rechnungen) ✅ in 0.6.0, [So geht’s](../../hilfe.md) fürs Team | ½ Tag | ✅ |

**Aufwand bis 1.0:** etwa 1½ Wochen nach 0.5.0 (ohne die Erweiterungen).

**Fertig, wenn** ein Kunde sich mit zweitem Faktor anmeldet, Anliegen findet, Dokumente lädt
und seine Daten mitnimmt, das Review keine offenen Punkte hat und die
[Kriterien](../../../weg-zu-1-0.md#kriterien-für-10) erfüllt sind.
