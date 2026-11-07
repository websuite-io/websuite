# Kampagnen

**Aktuelle Version:** v0.4.2 (Beta)

**Status:** ✅ in Betrieb (Kampagne je Lead, Besucher und Leads je Kampagne, Weg des Leads; Werbe-Kennzahlen folgen) · **Art:** App · **Code:** `modules/kampagnen/` (eigenes Repository folgt)

Alle Kennzahlen der **Werbeanzeigen** (Meta, Google Ads, LinkedIn) und der **Webseiten**
(Umami) an einem Ort — und verbunden mit dem, was keine der Plattformen weiss: welche Kampagne
welche Leads, Termine und Kunden im [CRM](../crm/index.md) gebracht hat und was ein Kunde
gekostet hat.

## Was dazugehört

- **Kampagne je Lead:** Quelle, Medium, Kampagne, Anzeigengruppe, Anzeige (UTM) und
  Klick-Kennungen am Lead. Leads aus den OpnForm-Formularen auf der WordPress-Seite kommen per
  Webhook ins CRM.
- **Kennzahlen der Werbeanzeigen** je Plattform, Kampagne, Anzeigengruppe, Anzeige und Tag —
  [Werbe-Kennzahlen](roadmap/v0-2/index.md#welche-kennzahlen).
- **Kennzahlen der Webseiten** aus Umami kommen aus dem Modul [Webseiten](../webseiten/index.md)
  ([welche](../webseiten/roadmap/v0-2/index.md#welche-kennzahlen)); hier werden sie je Kampagne
  mit Leads und Kunden zusammengeführt.
- **Zusammengeführt mit dem CRM:** Leads, Termine, Kunden je Kampagne; Kosten je Lead, je Termin,
  je Kunde; Anteil Besucher → Lead je Kampagne; mit Auftragswert auch Umsatz und ROAS.
- **Weg des Leads:** jeder Besuch vor der Anfrage als Zeitleiste am Lead (über Umami).
- **Besucher und Weg des Leads** sind seit dem 21.10.2026 die Erweiterung *Besucher aus Umami*
  (`kampagnen.umami`, braucht das Modul Webseiten; [Grundsatz](../../konzept/erweiterungen.md)).
  Ohne sie zählen die Kampagnen Leads, Termine und Kunden, ohne Besucher-Spalten; das Modul selbst
  braucht die Webseiten nicht mehr. Plätze: `kampagnen.lead` (am Lead), Besucherquelle über
  `register_visitor_source` (`modules/kampagnen/public/`).
- **Ansichten:** eine App „Kampagnen“ mit Übersicht, Tabellen und Verläufen, Widgets fürs
  [Dashboard](../dashboard/index.md).

## Woher die Zahlen kommen

| Quelle | Wie | Was es braucht |
|---|---|---|
| Meta (Facebook, Instagram) | Marketing API, Insights | System-User-Token des eigenen Werbekontos |
| Google Ads | Google Ads API (GAQL) | freigegebenes Developer Token (Tage bis Wochen), OAuth |
| LinkedIn | Marketing API, Ad Analytics | Antrag auf die Marketing API, OAuth |
| Umami | über das Modul [Webseiten](../webseiten/index.md) | dort die Verbindung `umami` |
| WordPress + OpnForm | Webhook von OpnForm beim Absenden; das Plugin „WebSuite für WordPress“ gibt UTM und Besucher-Kennung ans Formular | versteckte Felder im Formular, das Plugin auf der Seite |

Die Zugänge sind [Verbindungen](../../backend/verbindungen.md) des Core (Arten `meta_ads`,
`google_ads`, `linkedin_ads`; `umami` bringt das Modul Webseiten mit), gepflegt unter
Einstellungen → Verbindungen.

## Webseite und Formulare

Die Seiten laufen in **WordPress**, die Formulare sind **OpnForm** (selbst gehostet, entschieden
am 19.10.2026 — die Einsendungen bleiben auf dem eigenen Server), eingebettet als iFrame. Ein
iFrame sieht die Adresse der Seite nicht; deshalb hat das Plugin **„WebSuite für WordPress“**
(aus dem Modul [Webseiten](../webseiten/index.md)) einen Teil für die Kampagnen. Er

1. liest beim ersten Besuch UTM und Klick-Kennungen aus der Adresse und merkt sie sich (erster
   Kontakt) — nur nach Zustimmung im Cookie-Banner;
2. vergibt eine zufällige **Besucher-Kennung** und meldet sie an Umami (`umami.identify`);
3. hängt UTM, Klick-Kennungen und Besucher-Kennung an die Adresse des OpnForm-iFrames — OpnForm
   füllt damit **versteckte Felder** vor.

Beim Absenden schickt OpnForm alle Felder per **Webhook** an die WebSuite. Daraus werden
Organisation und Kontakt, mit Kampagne und Besucher-Kennung — und über die Kennung findet
das CRM später den Weg des Besuchers in Umami.

## „Alle“ Kennzahlen

Die Plattformen kennen Hunderte Kennzahlen. Geholt wird ein fester Satz, der für alle gleich
heisst und sich vergleichen lässt. Die **ganze Antwort** der Plattform wird je Tag und Eintrag
mit gespeichert — so lässt sich jede weitere Kennzahl später als Spalte zuschalten, ohne die
Vergangenheit neu zu holen.

## Was es heute gibt (0.4.2)

| Wo | Was |
|---|---|
| `/kampagnen` | **Übersicht** je Kampagne oder Quelle, Zeitraum 7/30/90/365 Tage: Besucher (Umami, über das Modul [Webseiten](../webseiten/index.md)), Leads nach erstem Kontakt, Besucher → Lead, Termine, Kunden, Lead → Kunde; ein Klick öffnet die Leads der Kampagne |
| `/kampagnen/einsendungen` | **Einsendungen**: jede Einsendung mit Kontakt, Organisation, Quelle, Medium, Kampagne, Anzeige, Formular; Filter danach und nach Datum; ein Klick öffnet die Organisation im CRM. `/kampagnen/leads` leitet hierher (seit 26.10.2026) |
| `/kampagnen/formulare` | **Formulare** (nur Admins): je OpnForm-Formular eine Webhook-Adresse zum Kopieren, Zahl und Stand der Einsendungen, Geheimnis, Feldzuordnung, neue Adresse, löschen |
| Liste im CRM | Spalten und Filter „Kampagne“ und „Medium“ (erster Kontakt, `listFields` unter `crm.organizations`, Werte in `Organization.attributes`) |
| Organisationsseite im CRM | Beitrag „Herkunft“ (Platz `crm.organization`): erster Kontakt und jede weitere Einsendung, mit der Person, die schrieb. Darunter **Weg der Organisation** (Erweiterung Umami): jeder Besuch auf den eigenen Seiten mit Quelle, Seiten und Ereignissen, die Anfragen eingereiht; erster und letzter Besuch, Umfang, Quellen, Kampagnen |
| Tabelle | `kampagnen_attributions` (gemeinsam, nur lesen; je Einsendung Organisation und Person `contact_id`, seit 0.4.2 ohne `lead_id`); der Weg je Organisation als Zwischenspeicher `LeadJourney` (eine Stunde, nicht über `/api/db`); Formulare nur über die API, weil ihr Schlüssel in der Adresse steht |
| API | `GET /api/kampagnen/overview?days=&by=campaign\|source`, `GET /api/kampagnen/journey/organisation/{id}[?refresh=true]` (Erweiterung Umami; der Weg gehört seit 26.10.2026 zur Organisation, die Adresse je Lead gibt es seit 0.4.2 nicht mehr), `GET/POST /api/kampagnen/forms`, `PATCH/DELETE …/forms/{id}`, `POST …/forms/{id}/token`; Webhook `POST /api/kampagnen/hook/<schlüssel>` (öffentlich, ohne CSRF, [Core 1.3](../../roadmap/v1-3/index.md#webhooks-für-module)) |

### Was mit einer Einsendung passiert

1. Die Adresse enthält den Schlüssel des Formulars; mit Geheimnis muss `X-Webhook-Signature:
   sha256=…` (HMAC-SHA256 des Rumpfs) passen — so signiert OpnForm.
2. Die Felder kommen aus `data` (Feldname und Wert), bei älteren Fassungen aus `submission`.
   Vorname, Nachname (oder ganzer Name), E-Mail, Telefon, Firma, Position, Nachricht,
   Besucher-Kennung und Seite werden am Feldnamen erkannt; anders benannte Felder ordnet man
   je Formular zu.
3. UTM und Klick-Kennungen kommen aus `meta.attribution` — neuere OpnForm-Fassungen erfassen sie
   selbst, auch von der umgebenden Seite —, sonst aus versteckten Feldern mit denselben Namen.
   `li_fat_id` und die Besucher-Kennung kennt OpnForm nicht; die kommen nur als versteckte Felder.
4. Das CRM legt Organisation und Kontakt an (`organization_from_form()` in `modules/crm/public/`, seit
   [CRM 0.9](../crm/roadmap/v0-9/index.md) ohne Lead): gibt es den Kontakt schon (gleiche E-Mail), bekommt
   seine Organisation eine Notiz. Eine neue Organisation steht auf „Lead“, mit Quelle `utm_source`, sonst
   der Quelle des Formulars, und der Person als Ansprechpartner.
5. Die Herkunft steht als eigene Zeile an der Organisation, mit der Person und allen Feldern der
   Einsendung; die erste setzt Kampagne und Medium an der Organisation (erster Kontakt).

## Offen

- Gibt es einen **Auftragswert** am Lead (für Umsatz und ROAS), oder kommt der aus Rechnungen?
- Sehen alle im Team die Kosten, oder nur Admins?

Was geplant ist: [Roadmap](roadmap/index.md).
