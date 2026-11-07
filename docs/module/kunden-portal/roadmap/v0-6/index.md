# Kunden-Portal 0.6 — das eigene Konto

**Status:** ✅ fertig (Beta, 29.10.2026). Aus dem Plan für [1.0](../v1-0/index.md) gebaut, was ein Kunde
an seinem Konto erwartet, dazu Projektfilter, Hilfe, Leistungstest und axe. Braucht Core
[1.3.8](../../../../roadmap/v1-3-8/index.md) (Messpunkt aus Sicht eines Kontos, axe mit Portal-Zugang,
„?“ auf eine Seite der App) und [Ticket 0.7](../../../tickets/roadmap/v0-7/index.md) (Zufriedenheit).

Die frühere 0.6 (Leistungen im Portal) kam schon mit [0.4.1](../v0-4-1/index.md).

## Neu in dieser Version

- **Neu:** **Benachrichtigungen einstellen:** Ihre Kunden schalten unter „Konto“ selbst ab, welche Mails sie bekommen – neue Antwort, neuer Stand, Frage nach der Zufriedenheit.
- **Geändert:** **Eine Mail beim Erledigen:** Ist die Zufriedenheit an, steht der Link zur Bewertung in der Mail „erledigt“ – Ihre Kunden bekommen eine Mail statt zwei.
- **Neu:** **Anmeldungen und überall abmelden:** Ihre Kunden sehen ihre letzten Anmeldungen mit Zeit, Browser und ungefährer Herkunft und melden andere Geräte ab.
- **Neu:** **E-Mail-Adresse ändern:** Ihre Kunden ändern ihre Adresse selbst – mit Bestätigung an die neue Adresse; die alte erfährt davon, der Kontakt im CRM bleibt verknüpft.
- **Neu:** **Nach Projekt filtern:** Auf der Seite „Anliegen“ wählen Ihre Kunden ein Projekt.
- **Neu:** **Hilfe im Portal:** Das „?“ oben rechts führt Ihre Kunden zu einer kurzen Hilfe – Anmelden, Anliegen, Rechnungen, Konto.
- **Behoben:** **Besser lesbar:** Links im Portal und rote Marken haben genug Kontrast.

### Backend

- **Neu:** **Leistungstest:** `npm run leistung` misst das Portal aus Sicht eines Zugangs, dessen Organisation 5 000 Anliegen hat – alle Punkte unter ihrer Grenze.
- **Neu:** **Barrierefreiheit:** `npm run a11y -- … --user kunde-demo` prüft alle Seiten des Portals; keine schweren Funde.
- **Neu:** **Nach dem Rückspielen:** festgelegt, wie Kunden nach dem Rückspielen einer Sicherung wieder hereinkommen – [Doku](../../index.md#nach-dem-rückspielen-einer-sicherung).

## Punkte

| Punkt | Status |
|---|---|
| Benachrichtigungen je Zugang: `notify_replies`, `notify_status`, `notify_rating` an `PortalAccess`; `/api/portal/profile/notifications`; die Frage nach der Zufriedenheit nur mit `tickets.zufriedenheit` | ✅ |
| Eine Mail beim Erledigen: `register_done_mail_part` (`public/`) – `tickets.zufriedenheit` hängt den Link an die Mail „erledigt“ und schickt die eigene nur noch, wenn der Empfänger die des Portals nicht bekommt (`done_mail_addresses`) und die Frage will (`mail_wanted`) | ✅ |
| Aktivität des Kontos: `PortalLogin` (Zeit, Browser · System, IPv4 ohne letztes Byte bzw. IPv6 /48, Sitzung nur als SHA-256), die letzten 20, höchstens 90 Tage; andere Sitzungen oder eine beenden – frisch angemeldet, gebremst, nur eigene | ✅ |
| E-Mail ändern: `EmailChange` (nur Hash, einmal, 24 Stunden), frisch angemeldet, 3 je Stunde; Link an die neue Adresse, einlösen nur als derselbe Zugang; vergebene Adresse still ohne Mail; danach Benutzername (wenn die alte Adresse), Anmeldelink widerrufen, andere Sitzungen beendet, alte Adresse informiert; zweiter Faktor und Kontakt bleiben | ✅ |
| Projektfilter in der Suche: `?project=` nur für Projekte, die der Zugang sieht; `projects` zur Wahl | ✅ |
| Hilfe: `/kundenportal/hilfe`, `help` in `register()` mit Seiten der App ([Core 1.3.8](../../../../roadmap/v1-3-8/index.md#hilfe-verweis-je-modul)); [So geht’s](../../hilfe.md) fürs Team | ✅ |
| Nach dem Rückspielen: entschieden und beschrieben – neue Einladung ([Doku](../../index.md#nach-dem-rückspielen-einer-sicherung)) | ✅ |
| Leistungstest: `loadchecks.py`, `demo.bulk` (5 000 Anliegen an der Organisation von `kunde-demo`); gemessen am 29.10.2026: Liste 135 ms / 13 Abfragen, offene 99 ms, Suche 23 ms, ein Anliegen 3 ms | ✅ |
| axe für alle Seiten des Portals (`a11y_portal_pages` in `module.json`): 10 Seiten, hell/dunkel, 390/1280 – keine schweren Funde (vorher 18: Kontrast der Links auf grauem Grund, rote Marke) | ✅ |
| Sicherheits-Review der neuen Wege (29.10.2026): ein Fund behoben – die Anmeldungen lasen bei jedem Abruf alle Sitzungen des Servers ohne Bremse (jetzt 30 je 10 Minuten), mit Test | ✅ |

Erledigt: 29.10.2026.
