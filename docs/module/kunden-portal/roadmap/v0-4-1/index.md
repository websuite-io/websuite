# Kunden-Portal 0.4.1 — Seitenleiste und Übersicht

**Status:** 🚧 in Arbeit (Beta). Gewünscht am 25.10.2026 nach dem Ausprobieren mit den Demo-Daten:
zwischen Projekten, Anliegen und Rechnungen springen; die Übersicht bleibt kurz, auch wenn ein Kunde
viele Rechnungen hat. Braucht Core 1.3.2 (`sideGroups`).

## Neu in dieser Version

- **Neu:** **Seitenleiste im Portal:** Übersicht, Anliegen, Projekte und Rechnungen je mit eigener Seite; an „Anliegen“ steht, wie viele Neues haben.
- **Neu:** Profilbild: Ihre Kunden laden es unter „Konto“ hoch; das Konto steht im Menü oben rechts.
- **Neu:** Leistungen: Ihre Kunden sehen, was sie gekauft haben – etwa Server, Webseite oder Wartung – mit Preis, Zahlungsart und Laufzeit, und zu jeder Leistung ihre Rechnungen.
- **Geändert:** **Rechnungen bei Leistungen:** Rechnungen stehen bei der Leistung, zu der sie gehören; offene zeigt weiter die Übersicht.
- **Neu:** **Kundenansicht:** An der Organisation im CRM öffnet das Auge das Portal so, wie Ihr Kunde es sieht – nur zum Lesen.
- **Neu:** **Eigene Rechnungsseite:** Auf Wunsch in den Einstellungen des CRM unter „Kunden-Portal“ einschalten, dann steht sie zusätzlich in der Seitenleiste.
- **Geändert:** **Leistungen nach Projekten:** Leistungen sind nach Projekten gruppiert, mit Stand und Fortschritt des Projekts; der eigene Bereich „Projekte“ entfällt.
- **Neu:** Anmeldelink: Ein neuer Zugang bekommt statt eines Passworts einen Link – anklicken, angemeldet. Ein eigenes Passwort legt der Kunde danach selbst fest, bis dahin erinnert ein Hinweis daran.
- **Geändert:** **Nummer unter dem Titel:** Die Nummer eines Anliegens oder Projekts steht klein unter dem Titel statt davor.
- **Geändert:** **Schlankere Übersicht:** Die Übersicht zeigt nur, was gerade zählt – laufende Projekte, offene und überfällige Rechnungen, offene Anliegen, je höchstens drei. „Alle anzeigen“ führt zur ganzen Liste.

| Punkt | Status |
|---|---|
| Layout mit `AppSidebarLayout` (`PortalLayout.svelte`): Übersicht, Anliegen (Zahl der Ungelesenen), dann die Einträge der Erweiterungen (`sideGroups.kundenportal`), unten Konto | ✅ |
| Seite „Anliegen“ (`/kundenportal/anliegen`) mit allen; die Übersicht zeigt offene ohne Nummer | ✅ |
| `kundenportal.projekte`: Seite `/kundenportal/projekte` mit allen, auf der Übersicht nur laufende (`active`) | ✅ |
| `kundenportal.rechnungen`: Seite `/kundenportal/rechnungen` mit allen, auf der Übersicht nur offene und überfällige | ✅ |
| „Projekte“ und „Rechnungen“ stehen nur in der Seitenleiste, wenn es welche gibt (`nav.svelte.ts` je Erweiterung) | ✅ |
| Nummern (Anliegen, Projekte) klein unter dem Titel, nicht im Titel - in Listen hinter dem Datum („– T2“) | ✅ |
| **Leistungen im Portal** (Erweiterung `kundenportal.leistungen`, vorgezogen aus 0.6): was die Organisation gekauft hat - Preis und Zahlungsart, seit/bis, Kündigungsfrist, Stand; auf der Übersicht die laufenden, Seite `/kundenportal/leistungen` mit allen, Eintrag in der Seitenleiste nur mit Leistungen; nur Freigegebenes (`customer_services`) | ✅ |
| **Rechnungen an den Leistungen** (gewünscht am 25.10.2026): keine eigene Seite „Rechnungen“ mehr; die Seite einer Leistung (`/kundenportal/leistungen/<id>`) zeigt ihre Rechnungen (Platz `kundenportal.leistung`), die Übersicht die offenen und überfälligen, die Seite „Leistungen“ unten die noch keiner Leistung zugeordneten („Weitere Rechnungen“, Platz `kundenportal.leistungen.unassigned`) | ✅ |
| **Leistungen nach Projekten gruppiert** (gewünscht am 25.10.2026): je Projekt eine Gruppe - Kopf mit Name, Nummer, Stand und Fortschritt (öffnet die Projektseite), darunter die Leistungen als Kacheln; ohne Projekt zuletzt; der eigene Bereich „Projekte“ entfällt (Seite und Eintrag), die Projektseite bleibt; im Formular der Leistung wählt man das Projekt (Platz `leistungen.service.project`, gefüllt von Projekte) | ✅ |
| Baustein `PortalSection` in `public/` (Überschrift, Nebeninfo, „Alle anzeigen →“) für Modul und Erweiterungen; Plätze bekommen `limit` | ✅ |
| Konto ins Menü oben rechts (`accountHref`), mit Profilbild — für das Portal und die WebSuite ([Core 1.3.2](../../../../roadmap/v1-3-2/index.md#profilbild-und-konto-im-menü)); „Konto“ nicht mehr in der Seitenleiste | ✅ |
| **Anmeldelink** statt Start-Passwort: ein Zugang wird ohne Passwort angelegt, der Link (kopieren oder per Mail) meldet an; „Neuer Anmeldelink“ widerruft den alten; Banner „Kein Passwort hinterlegt“, das erste Passwort ohne altes ([Portal-Konten](../../../../backend/portal-konten.md#anmeldelink)) | ✅ |
| **Einstellungen im CRM** (gewünscht am 25.10.2026): das Portal bleibt ein eigenes Modul, verwaltet wird es unter CRM → Einstellungen → Kunden-Portal (`settingsHref` `/crm/einstellungen?bereich=kundenportal`, Beitrag zu `crm.settings`): Erweiterungen und ihre Einstellungen (Platz `kundenportal.settings`) | ✅ |
| **Eigene Seite Rechnungen** (Schalter, Vorgabe aus; `kundenportal.rechnungen` 0.2.0): `/kundenportal/rechnungen` mit allen Rechnungen und Eintrag in der Seitenleiste nur, wenn eingeschaltet und Rechnungen da sind; gespeichert in `InvoicePortalSettings`, Admin `GET/PUT /api/kundenportal-rechnungen/settings` (nur Sitzung), das Portal liest `GET /api/portal/invoices/settings` | ✅ |
| Name „Anliegen“ prüfen (Vorschlag: „Anfragen“) | ○ |
