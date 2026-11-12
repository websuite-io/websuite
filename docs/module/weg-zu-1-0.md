# Weg zu 1.0

Geplant am 28.10.2026. Viele Apps der WebSuite wirken heute wie Beta: Es gibt sie, sie tun ihre
Hauptsache, aber im Alltag fehlt, was ein fertiges Werkzeug kann — Import, Verlauf, Suche,
Vorlagen, Meldungen, Englisch, Tests der wichtigen Wege. Diese Seite legt fest, **was 1.0 für
ein Modul heißt**, wo jedes Modul steht und **welche zuerst 1.0 werden**. Die Pläne selbst
stehen in der Roadmap jedes Moduls als Version 1.0; was der Core dafür bauen muss, steht in
[Core 1.3.8](../roadmap/v1-3-8/index.md).

## Kriterien für 1.0

Für jedes Modul gleich. Ein Modul wird 1.0, wenn alle Punkte erfüllt sind; was sich messen
lässt, prüft künftig `npm run reife -- <modul>` ([Core 1.3.8](../roadmap/v1-3-8/index.md#reife-prüfung-je-modul)).

**Funktionen**

- [ ] **Der Alltag geht ohne Umweg:** die häufigen Aufgaben seiner Art gehen im Modul, ohne
  Datenbank, ohne Entwickler, ohne ein zweites Werkzeug (Liste im Plan des Moduls).
- [ ] **Daten hinein und heraus:** Übernahme aus dem bisherigen Werkzeug (Import oder Abgleich)
  und Export der eigenen Daten.
- [ ] **Finden:** Suche und Filter in jeder Liste, Treffer in der Suche über alle Module.
- [ ] **Erste Schritte:** ein [Onboarding](../roadmap/v1-3-8/onboarding.md) mit den Schritten, die ein neuer
  Mitarbeiter zuerst tut – anlegen lässt sich üben, ohne zu speichern (Zeile „Onboarding“ in der Reife-Prüfung).
- [ ] **Nachvollziehen:** wer hat was geändert; Gelöschtes kommt zurück, wo Daten wertvoll sind.
- [ ] **Partner statt Nachbau:** Was Frappe/ERPNext, Nextcloud oder Libre Workspace gut können,
  wird angebunden, nicht nachgebaut — die WebSuite ist der Arbeitsplatz davor.
- [ ] **Erweiterungen statt Kernfunktionen:** was nicht jeder Kunde braucht, ist eine
  [Erweiterung](../konzept/erweiterungen.md), mit Test „aus heißt aus“.

**Qualität**

- [ ] **Tests der wichtigen Wege:** jeder Endpunkt mit mindestens einem Test, Rechte (fremdes
  Konto, fremdes Unternehmen, ohne Recht) je Tabelle, die Formulare im Frontend (Vitest).
- [ ] **Sicherheit:** jeder Weg im [Sicherheitsvertrag](../konzept/sicherheit.md), Review mit
  Sicherheits-Review ohne offene Punkte, heikle Wege mit frischer Anmeldung.
- [ ] **Sprachen:** Deutsch und Englisch vollständig, auch Mails und Meldungen des Servers.
- [ ] **Barrierefreiheit:** Tastatur, Labels, Fokus, Kontrast, Status nicht nur als Farbe.
- [ ] **Handy:** jede Seite bei 390 px bedienbar (Bearbeiten großer Dinge darf ab Tablet sein).
- [ ] **Leistung:** Listen bleiben flüssig bei Daten in der Größe eines großen Kunden (im Plan
  des Moduls beziffert).
- [ ] **Sicherung und Rückspielen** mit Daten des Moduls geprüft; Migrationen laufen auf
  PostgreSQL und SQLite von jeder Beta-Fassung aus.
- [ ] **Mehrere Unternehmen:** Daten je Unternehmen getrennt ([Core 1.3.5](../roadmap/v1-3-5/index.md)).
- [ ] **Doku für Nutzer:** „So geht's“ je Modul, erreichbar über „?“ ([Doku 1.0](doku/roadmap/v1-0/index.md)).
- [ ] **Demo:** glaubwürdige Daten in der [Demo](demo/index.md).
- [ ] **`module.json`:** Version 1.0.0, `stage` entfernt oder `release`; „Neu in dieser Version“
  in Worten des Nutzers.

## Wo die Module stehen

Reife: **Alpha** — Hauptsache fehlt noch oder ist nur ein Verweis; **Beta** — Hauptsache geht,
im Alltag fehlt viel; **fast 1.0** — Alltag geht, es fehlen Breite und Qualität. Aufwand: grob
geschätzt bis 1.0, einschließlich der geplanten Zwischenversionen, die 1.0 braucht.

| Modul | Heute | Reife | Aufwand bis 1.0 | Reihenfolge | Wichtigstes, was fehlt | Plan |
|---|---|---|---|---|---|---|
| [Skript](skript/index.md) | v0.13.0 (Beta) | fast 1.0 | Prüfungen am Gerät und Server (+ 0.10 optional) | 1 | Handy am Gerät mit HTTPS (Video, Coach, axe, Tastatur, Demo: ✅ 0.13; PostgreSQL ✅ 29.10.2026) | [1.0](skript/roadmap/v1-0/index.md) |
| [Kunden-Portal](kunden-portal/index.md) | v0.6.0 (Beta) | fast 1.0 | 1½ Tage | 2 | Externes Review durch Dritte, Mails mit Mailpit, drei kleine Punkte aus dem internen Review (Nextcloud-Ordner ✅ 29.10.2026; Review intern und 1 000 Rechnungen im Leistungstest ✅ 30.10.2026) | [1.0](kunden-portal/roadmap/v1-0/index.md) |
| [Desktop](desktop/index.md) | v1.0.0 (Release) | ✅ 1.0 | — | 3 | — (1.0 seit 30.10.2026) | [1.0](desktop/roadmap/v1-0/index.md) |
| [CRM](crm/index.md) | v0.9.0 (Beta) | fast 1.0 | 2–3 Wochen | 4 | Sichtbarkeit je Gruppe, Verlauf und Papierkorb, Leistung, Review (Mail-Verlauf seit Mail 0.1 als `crm.mail`) | [1.0](crm/roadmap/v1-0/index.md) |
| [Ticket](tickets/index.md) | v0.7.0 (Beta) | fast 1.0 | Ausrollen | 5 | nichts mehr für 1.0 - Review ✅ und Leistungstest mit den neuen Wegen ✅ 30.10.2026 (Test gegen Mailserver ✅ 29.10.2026, Fristen neu rechnen im Zeitplan ✅ 30.10.2026; Aufteilen, Massenänderung, reihum, Sprache des Kontakts, Zufriedenheit seit [0.7](tickets/roadmap/v0-7/index.md)); bleibt das Ausrollen als 1.0 | [1.0](tickets/roadmap/v1-0/index.md) |
| [Mail](mail/index.md) | v0.1.0 (Beta) | Beta | 2 Wochen (mit 0.2) | mit CRM und Ticket | OAuth (Google, Microsoft), neue Post sofort, HTML-Ansicht, Vorlagen, Sicherung (zweites Review, Suche über alle Module und Leistungstest mit 20 000 Mails ✅ 30.10.2026) | [0.2](mail/roadmap/v0-2/index.md) |
| [Doku](doku/index.md) | v0.1.0 (Beta) | Beta (klein) | 1½ Wochen | begleitend | Nutzer-Hilfe je Modul, „?“ am Ort — braucht jede 1.0 | [1.0](doku/roadmap/v1-0/index.md) |
| [Dashboard](dashboard/index.md) | v0.4.0 (Beta) | fast 1.0 | ½ Tag (Handtests) | 6 | Handtests: Nextcloud-Widgets am echten Server, Bearbeiten am echten Handy (Vorlagen teilen, Vorgabe je Gruppe, Hilfe, Review seit [0.4](dashboard/roadmap/v0-4/index.md); echte Kennzahl, Verlauf, Aktivität, Messung mit 30 Widgets, Beispiel-Widgets nur in der Demo und Bearbeiten mit dem Finger seit 30.10.2026) | [1.0](dashboard/roadmap/v1-0/index.md) |
| [Projekt](projekte/index.md) | v0.9.0 (Beta) | fast 1.0 | — | 7 | Probe am Server; Entscheidung WebSuite oder ERPNext (Annahme: WebSuite führt) — Aufgaben, Board, Vorlagen seit [0.8](projekte/roadmap/v0-8/index.md), Anhänge, Import, Vorlagen bearbeiten, Meldungen je Konto seit [0.9](projekte/roadmap/v0-9/index.md); Sicherheits-Review 30.10.2026 erledigt | [1.0](projekte/roadmap/v1-0/index.md) |
| [Webseiten](webseiten/index.md) | v0.2.0 (Beta) | Beta | 3 Wochen (mit 0.3) | 8 | Updates anstoßen, Meldung per Mail, Verfügbarkeit | [1.0](webseiten/roadmap/v1-0/index.md) |
| [Automationen](automationen/index.md) | v0.5.0 (Beta) | Beta | 2½ Wochen (nach 0.3, 0.5) | 9 | Fehler melden und wiederholen, Testlauf, Dienstkonto | [1.0](automationen/roadmap/v1-0/index.md) |
| [Leistungen](leistungen/index.md) | v0.1.0 (Beta) | Alpha | 4–5 Wochen (mit 0.2, 0.3) | bewusst Beta | Fristen, Abrechnung über ERPNext | [1.0](leistungen/roadmap/v1-0/index.md) |
| [Kampagnen](kampagnen/index.md) | v0.4.2 (Beta) | Beta | 3½ Wochen (mit 0.2) | bewusst Beta | Kosten der Plattformen — wartet auf deren Zugänge | [1.0](kampagnen/roadmap/v1-0/index.md) |
| [KPI](kpi/index.md) | v0.2.0 (Beta) | Beta | 3 Wochen | bewusst Beta | Vergleich, Export, Bericht per Mail, für Nicht-Administratoren | [1.0](kpi/roadmap/v1-0/index.md) |
| [KI](ki/index.md) | v0.4.0 (Beta) | Beta | 3½ Wochen (nach 0.1–0.4) | bewusst Beta | Grenzen und Verbrauch, Wissen mit Quellen, Datenschutz (Review, Demo-Daten und Leistungstest ✅ 30.10.2026) | [1.0](ki/roadmap/v1-0/index.md) |
| [Buchhaltung](erpnext/index.md) | v0.1.1 (Beta) | Alpha (nur lesend) | 5–6 Wochen (mit 0.2, 0.3, E-Rechnung) | bewusst Beta | Rechnungen schreiben, E-Rechnung | [1.0](erpnext/roadmap/v1-0/index.md) |
| [Frappe](frappe/index.md) | v0.1.0 (Beta) | Alpha | 2½ Wochen (nach 0.2) | bewusst Beta | Instanz installieren, aktualisieren, sichern | [1.0](frappe/roadmap/v1-0/index.md) |
| [Libre Workspace](libreworkspace/index.md) | v0.1.5 (Beta) | Alpha | 8–10 Wochen | bewusst Beta | 0.3, 0.4, 0.7, 0.9; schreibende Wege abnehmen; Englisch | [1.0](libreworkspace/roadmap/v1-0/index.md) |
| [Store](store/index.md) | v0.1.1 (Beta) | Beta | 2 Wochen (nach 0.2, 0.3) | bewusst Beta | Einzel-Updates, Zurückrollen, Englisch | [1.0](store/roadmap/v1-0/index.md) |
| [Zugänge der Kunden](zugaenge/index.md) | v0.1.0 (Beta) | Alpha (nur Verweis) | 4 Wochen (mit 0.2, 0.3) | bewusst Beta | Tresor je Kunde, Protokoll, externes Review | [1.0](zugaenge/roadmap/v1-0/index.md) |
| [Demo](demo/index.md) | v0.1.0 (Beta) | Beta (Werkzeug) | 1½ Wochen | mit den anderen | Fehlende Module, große Daten für Leistungstests | [1.0](demo/roadmap/v1-0/index.md) |

Alle Module unter 1.0 setzen in `module.json` `"stage": "beta"` — Kampagnen, Webseiten,
Buchhaltung und Doku seit 30.10.2026, vorher galten sie ohne Angabe als Release. Desktop setzte es von
0.4 an und ist seit 1.0.0 Release. Geplante Module ohne Code (Zeiterfassung, Angebote, Newsletter, Berichte …)
stehen nicht in der Tabelle. **Mail 0.1**, das CRM und Ticket brauchten, ist seit 28.10.2026 da.

### Stand der Reife-Prüfung

Lauf vom **30.10.2026** mit `npm run reife -- --alle --markdown`
([Core 1.3.8](../roadmap/v1-3-8/index.md#reife-prüfung-je-modul)): ✅ erfüllt, ◐ fehlt etwas, ✗ fehlt das
Wesentliche. „gelb“ und „rot“ zählen ohne die Spalte „Version“ (unter 1.0 immer ◐). Bereit für 1.0 ist
als erstes der Desktop (seit 30.10.2026, 1.0.0). Seit 30.10.2026 ist kein Punkt mehr rot: jedes Modul hat eine
Nutzer-Hilfe („So geht’s“), jeder Endpunkt einen Test, und kein Modul gibt sich mehr ohne `stage` als Release aus.
Zwölf Module haben nur noch den offenen Plan für 1.0 gelb (Dashboard, Kampagnen, KI, KPI, Kunden-Portal,
Leistungen, Libre Workspace, Mail, Projekt, Skript, Store, Ticket) — Kampagnen, KI, Kunden-Portal und Leistungen
seit 30.10.2026 mit Suche über alle Module und Leistungstest. Rot in der Spalte `stage` hieße: ohne `stage` in `module.json` gilt das Modul als
Release, ist es aber nicht — dort ehrlich `"stage": "beta"` setzen. Neu laufen lassen, wenn ein Modul
einen Punkt seines Plans abschließt.

| Modul | Version | bereit | gelb | rot | module.json | Version | Aktuelle Version | Seite der Version | Nutzer-Hilfe | Sprachen | Tests | Endpunkte mit Test | Sicherheitsvertrag | Sicherung | Demo-Daten | Suche über alle Module | Leistungstest | Erweiterungen „aus heißt aus“ | Plan für 1.0 | stage |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| desktop | 1.0.0 (Release) | ja | 0 | 0 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| dashboard | 0.4.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| kampagnen | 0.4.2 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| ki | 0.4.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| kpi | 0.2.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| kundenportal | 0.6.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| leistungen | 0.1.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| libreworkspace | 0.1.5 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| mail | 0.1.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| projekte | 0.9.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| scripts | 0.13.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| store | 0.2.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| tickets | 0.7.0 (Beta) | nein | 1 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| automationen | 0.5.0 (Beta) | nein | 2 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| demo | 0.1.0 (Beta) | nein | 2 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| erpnext | 0.1.1 (Beta) | nein | 2 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| zugaenge | 0.1.0 (Beta) | nein | 2 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| crm | 0.9.0 (Beta) | nein | 3 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ | ✅ | ✅ | ◐ | ◐ | ✅ |
| doku | 0.1.0 (Beta) | nein | 3 | 0 | ✅ | ◐ | ✅ | ◐ | ✅ | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| frappe | 0.1.0 (Beta) | nein | 3 | 0 | ✅ | ◐ | ✅ | ◐ | ✅ | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ✅ |
| webseiten | 0.2.0 (Beta) | nein | 5 | 0 | ✅ | ◐ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ◐ | ◐ | ◐ | ◐ | ✅ | ◐ | ✅ |

## Reihenfolge

Nach Reife und Nutzen. Die ersten fünf sind die Kandidaten für 1.0; sie brauchen zuerst
[Core 1.3.8](../roadmap/v1-3-8/index.md) (mindestens Reife-Prüfung, Sprachen, Barrierefreiheit)
und die [Doku-App](doku/roadmap/v1-0/index.md) für die Nutzer-Hilfe.

1. **[Skript](skript/roadmap/v1-0/index.md)** — das reifste Modul, seit Monaten im Einsatz,
   100 Tests. Es fehlt der Schritt zum Team (teilen, Lernstand) und Englisch in den Komponenten.
   Etwa 2½ Wochen.
2. **[Kunden-Portal](kunden-portal/roadmap/v1-0/index.md)** — 250 Tests, das sichtbarste Stück
   beim Kunden. Zweiter Faktor, Dokumente, Suche und „Daten mitnehmen“ sind seit 0.5.0 da (28.10.2026);
   Benachrichtigungen, Aktivität des Kontos, Leistung und Hilfe seit 0.6.0 (29.10.2026), das interne Review
   und 1 000 Rechnungen im Leistungstest seit 30.10.2026; es fehlen das externe Review durch Dritte, die
   Mails mit Mailpit und drei kleine Punkte aus dem Review. Etwa 1½ Tage.
3. **[Desktop](desktop/roadmap/v1-0/index.md)** — ✅ 1.0.0 seit 30.10.2026: Fenster je Konto,
   Tastenkürzel, Barrierefreiheit, „Einbetten verboten“ sofort erkennen, Browser-Tests, Review, Demo.
4. **[CRM](crm/roadmap/v1-0/index.md)** — breit, für viele Kunden der Einstieg. Dubletten, Import
   aus Excel, Wiedervorlagen und die breitere Massenänderung sind seit [0.8](crm/roadmap/v0-8/index.md)
   da (28.10.2026), das CRM läuft ohne das Modul Skript; den Mail-Verlauf bringt [Mail 0.1](mail/roadmap/v0-1/index.md)
   (`crm.mail`); es fehlen Sichtbarkeit je Gruppe, Verlauf und Papierkorb, Leistung und Review. Etwa 2–3 Wochen.
5. **[Ticket](tickets/roadmap/v1-0/index.md)** — den Mail-Eingang bringt [Mail 0.1](mail/roadmap/v0-1/index.md)
   (`tickets.mail`), Textbausteine, Warteschlangen, Geschäftszeiten, Zusammenführen und Benachrichtigungen
   [0.6](tickets/roadmap/v0-6/index.md) (28.10.2026), Aufteilen, Massenänderung, Zuteilen reihum, eigene
   Textbausteine, Sprache des Kontakts und Zufriedenheit [0.7](tickets/roadmap/v0-7/index.md) (29.10.2026). Der
   Test gegen einen echten Mailserver läuft seit 29.10.2026, die Fristen rechnet bei vielen Tickets der
   Zeitplan; Sicherheits-Review und Leistungstest mit 100 000 Tickets sind seit 30.10.2026
   erledigt — es bleibt das Ausrollen als 1.0.

Danach **Dashboard**, **Projekt**, **Webseiten**, **Automationen** — Beta mit klarem Weg.

**Bewusst länger Beta:**

- **Leistungen, Buchhaltung, Frappe** — erst mit Fristen und Rechnungen aus ERPNext sinnvoll; sie
  hängen aneinander (Frappe → Buchhaltung 0.3 → Leistungen 0.3).
- **Kampagnen** — die Kosten der Werbeplattformen (0.2) warten auf deren Zugänge.
- **KI, KPI** — gebaut, aber Kosten, Datenschutz und die Fragen der Nutzer brauchen erst
  Erfahrung aus dem Betrieb.
- **Libre Workspace, Store, Zugänge** — Server, Updates und Geheimnisse sind die heikelsten
  Bereiche; dort wird 1.0 erst nach einem Betrieb auf echten Servern ([Core 1.1](../roadmap/v1-1/index.md))
  und externen Reviews vergeben.
- **Demo** — ein Werkzeug für uns; es folgt den anderen.

## Was der Core beiträgt

Zwölf Bausteine, einmal gebaut statt in jedem Modul: Reife-Prüfung, Sprachen und Barrierefreiheit
prüfen, große Daten für Leistungstests, Import aus CSV/Excel und Export, Verlauf und Papierkorb,
Suche über alle Module, Teilen mit Gruppen, zweiter Faktor für Portal-Konten, Dienstkonten,
Aufbewahrungsfristen, Hilfe-Verweis je Modul — [Core 1.3.8](../roadmap/v1-3-8/index.md).
