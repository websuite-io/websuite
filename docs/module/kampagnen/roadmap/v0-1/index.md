# Kampagnen 0.1 — Kampagne je Lead

**Status:** ✅ fertig (19.10.2026). Braucht Core 1.3 ([Webhooks für Module](../../../../roadmap/v1-3/index.md#webhooks-für-module))
und [CRM 0.5](../../../crm/roadmap/v0-5/index.md).

## Neu in dieser Version

- **Neu:** **Neue App Kampagnen:** die App **Kampagnen** — Formulare aus OpnForm schicken ihre Einsendungen per Webhook, daraus werden Leads im CRM.
- **Neu:** **Herkunft der Leads:** jeder Lead kennt seine Herkunft: Quelle, Medium, Kampagne, Anzeige und Klick-Kennungen, auf der Lead-Seite unter „Herkunft“.
- **Neu:** **Leads je Kampagne:** „Leads je Kampagne“ — alle Einsendungen, gefiltert nach Quelle, Kampagne, Formular und Datum.
- **Neu:** **Formulare verwalten:** Webhook-Adresse kopieren, Geheimnis für signierte Einsendungen, Felder zuordnen.

| Punkt | Status |
|---|---|
| Modul `modules/kampagnen/` (Label `kampagnen`, `depends_on: ["crm"]`, Berechtigungen `public`, `network`) | ✅ (`public` für den Webhook; `network` erst ab 0.2) |
| Herkunft am Lead: `utm_source`, `utm_medium`, `utm_campaign`, `utm_content`, `utm_term`, `fbclid`, `gclid`, `li_fat_id`, Landingpage, Zeitpunkt — eigene Tabelle `kampagnen_attribution` je Lead, angezeigt über einen Beitrag zu `crm.lead` | ✅ |
| Webhook `POST /api/kampagnen/hook/<quelle>` für **OpnForm** (öffentlich, geheimer Schlüssel in der Adresse je Formular): legt Organisation, Kontakt und Lead an oder findet sie über die E-Mail; Zuordnung der Formularfelder je Formular in den Einstellungen, vorbelegt nach Feldnamen (`vorname`, `email`, `firma`, `utm_*` …) | ✅ (Schlüssel je Formular in der Adresse, Signatur von OpnForm) |
| Teil „Kampagnen“ im Plugin **„WebSuite für WordPress“** (es liegt in [Webseiten 0.1](../../../webseiten/roadmap/v0-1/index.md)): UTM und Klick-Kennungen beim ersten Besuch merken (nach Zustimmung), Besucher-Kennung vergeben und an Umami melden, beides an die Adresse jedes eingebetteten OpnForm-iFrames hängen | 🚧 UTM ✅ ([Webseiten 0.1](../../../webseiten/roadmap/v0-1/index.md)); Zustimmung und Besucher-Kennung offen |
| Anleitung: in OpnForm versteckte Felder `utm_source`, `utm_medium`, `utm_campaign`, `utm_content`, `utm_term`, `fbclid`, `gclid`, `li_fat_id`, `besucher` anlegen und den Webhook eintragen | ✅ (Tooltip auf „Formulare“, Modulseite) |
| Filter und Spalten „Quelle“, „Kampagne“ in der Lead-Liste (über einen Platz für Filter, den das CRM anbietet) | ✅ Liste „Leads je Kampagne“; Spalten Quelle, Kampagne, Medium in der Lead-Liste des CRM seit [0.4](../v0-4/index.md) |
| Leads der [Testversion](../../../testversion/index.md) bringen ihr UTM mit | ○ mit der Testversion |

**Braucht vom CRM:** einen Platz `crm.lead` auf der Lead-Seite und einen für zusätzliche
Spalten und Filter der Lead-Liste — ein Punkt in der CRM-Roadmap, wenn es so weit ist.

**Vorher prüfen:** wie der Webhook von OpnForm aussieht (Feldnamen oder -kennungen, Signatur) —
OpnForm ist selbst gehostet und quelloffen, also im Code der eingesetzten Fassung nachsehen und
mit einer Test-Einsendung bestätigen; und ob OpnForms Einbettungs-Skript Parameter der Seite schon selbst
weitergibt (dann entfällt Schritt 3 des Plugins).

**Fertig, wenn** ein Lead aus einem OpnForm-Formular auf der WordPress-Seite mit seiner Kampagne im CRM steht und die Lead-Liste
nach Kampagne filtert.

✅ **Erledigt** (19.10.2026):

- **Geprüft im Code von OpnForm** (`api/app/Integrations/Handlers/`): der Webhook schickt
  `form_id`, `form_title`, `form_slug`, `submission` (alt, nach Feldnamen), `data` (je Feld-Id
  Name, Wert, Typ), `submission_id` und `meta.attribution`; mit Geheimnis
  `X-Webhook-Signature: sha256=<HMAC>`. Seit August 2026 erfasst OpnForm UTM und Klick-Kennungen
  selbst (`SubmissionAttribution`: `utm_*`, `gclid`, `gbraid`, `wbraid`, `dclid`, `fbclid`,
  `ttclid`, `msclkid`) und übernimmt sie bei Einbettung über sein Skript von der umgebenden Seite.
  Das Plugin bleibt für einfache iFrames und für `li_fat_id`.
- Der Core brauchte dafür Webhooks ohne CSRF ([Core 1.3](../../../../roadmap/v1-3/index.md#webhooks-für-module)).
- Modelle `FormHook` (Schlüssel, Geheimnis, Zuordnung, Stand) und `Attribution` (je Einsendung,
  `click_ids` für die übrigen Kennungen, alle Felder der Einsendung). Lesen der Einsendung in
  `opnform.py`, Lead über `modules/crm/public/`.
- Geprüft mit Tests (`backend/test_kampagnen.py`) und mit einer signierten Einsendung gegen den
  laufenden Server; eine Einsendung aus einem echten OpnForm steht noch aus.

