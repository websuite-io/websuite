# Kampagnen 0.4 — Weg des Leads

**Status:** ✅ fertig (19.10.2026). Braucht [Kampagnen 0.1 und 0.3](../index.md) und die
Umami-Verbindung aus [Webseiten 0.2](../../../webseiten/roadmap/v0-2/index.md).

## Neu in dieser Version

- **Neu:** **Weg des Leads:** am Lead der **Weg des Leads** – jeder Besuch auf den eigenen Seiten vor und nach der Anfrage, mit Quelle, Seiten und Ereignissen.
- **Neu:** **Besuche auf einen Blick:** Erster und letzter Besuch, wie viele Besuche und Seiten, über welche Quellen und Kampagnen.
- **Neu:** **Kampagne im CRM:** in der Lead-Liste des CRM die Spalten Kampagne und Medium (erster Kontakt), filterbar – auch beim Abtelefonieren.

| Punkt | Status |
|---|---|
| Die Besucher-Kennung aus dem WordPress-Plugin (0.1) ist dieselbe, die Umami per `identify` kennt und die OpnForm im versteckten Feld `besucher` mitschickt — keine E-Mail in Umami | ✅ (Plugin 0.2.0, [Webseiten 0.2](../../../webseiten/roadmap/v0-2/index.md)) |
| Am Lead (Beitrag zu `crm.lead`): Zeitleiste aller Besuche vor der Anfrage — Seiten, Ereignisse, Quelle, erster und letzter Kontakt | ✅ (auch danach; die Anfragen eingereiht) |
| Abgeholt beim Öffnen des Leads und zwischengespeichert, nicht täglich für alle | ✅ (eine Stunde, „neu holen“ von Hand) |

**Vorher prüfen:** Gibt die offizielle Umami-API die Seitenaufrufe einer Sitzung heraus?
Belegt ist das bisher nur über ein Werkzeug von Dritten. Sonst schickt das WordPress-Plugin die Schritte
als eigene Ereignisse mit der Kennung.

**Datenschutz:** Umami arbeitet ohne Cookies. Sobald ein Besuch einer Person zugeordnet wird,
ist das aber personenbezogen — Hinweis in der Datenschutzerklärung der WordPress-Seite nötig, und das Plugin merkt sich Kennung und UTM erst nach Zustimmung.

**Fertig, wenn** am Lead zu sehen ist, über welche Seiten und Kampagnen er gekommen ist.

✅ **Erledigt** (19.10.2026):

- **Geprüft im Code von Umami 3.4:** die offizielle API gibt den Weg heraus —
  `GET /api/websites/{id}/sessions?distinctId=…` findet die Sitzungen der Kennung,
  `GET /api/websites/{id}/sessions/{sid}/activity?distinctId=…` liefert Seitenaufrufe und Ereignisse
  (`urlPath`, `urlQuery`, `referrerDomain`, `eventType`, `eventName`, `visitId`) über alle
  verknüpften Sitzungen. Eigene Ereignisse aus dem Plugin braucht es also nicht.
- `visitor_journey()` in `modules/webseiten/public/` (alle Seiten mit Umami, älteste zuerst, Fehler
  je Seite statt Abbruch); `backend/journey.py` mit Zwischenspeicher `LeadJourney`, Zeitraum ab
  90 Tage vor der ersten Anfrage bis heute.
- Zeitleiste `LeadJourney.svelte` unter „Herkunft“ auf der Lead-Seite; gruppiert nach Besuch
  (`lib/journey.ts`), Quelle aus UTM der Adresse, sonst verweisende Seite.
- Tests: `backend/test_kampagnen.py`, `modules/webseiten/backend/test_webseiten.py`,
  `frontend/lib/journey.test.ts`. Gegen ein echtes Umami noch nicht geprüft.
- **Datenschutz** bleibt Sache der WordPress-Seite: Hinweis in der Datenschutzerklärung, Teil
  „Kampagnen“ im Plugin erst mit Zustimmung im Cookie-Banner (steht so in den Plugin-Einstellungen).

