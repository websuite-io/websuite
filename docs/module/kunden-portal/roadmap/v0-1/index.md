# Kunden-Portal 0.1 — Tickets für Kunden

**Status:** ✅ fertig (19.10.2026). Braucht [Portal-Konten aus Core 1.3](../../../../roadmap/v1-3/index.md#portal-konten),
[Ticket 0.2](../../../tickets/roadmap/v0-2/index.md) und [CRM 0.1](../../../crm/roadmap/v0-1/index.md).

## Neu in dieser Version

- **Neu:** **Kunden-Portal:** Kunden melden sich an und sehen die Tickets ihrer Organisation, eröffnen neue Anliegen und antworten.
- **Neu:** **Portal-Zugänge:** Auf der Seite einer Organisation im CRM legen Admins Portal-Zugänge an, sperren sie oder vergeben ein neues Passwort.

Kunden melden sich an derselben Adresse an wie das Team, landen aber in einer eigenen, schlichten
Oberfläche unter `/kundenportal`: die Tickets ihrer Organisation, ein neues Ticket, Antworten.

| Punkt | Status |
|---|---|
| [Modul und Zugänge](#modul-und-zugänge) | ✅ |
| [Oberfläche für Kunden](#oberfläche-für-kunden) | ✅ |
| [Sicherheit](#sicherheit) | ✅ |

## Modul und Zugänge

`modules/kundenportal/` (Label `kundenportal`, `depends_on: ["crm", "tickets"]`). Ein
Zugang ist ein Portal-Konto des Core mit der Organisation als Bindung. Angelegt wird er von
einem Admin auf der Seite der Organisation im CRM (Karte „Portal-Zugänge“, ein Beitrag zum
Platz `crm.organization`): Benutzername, E-Mail, ein Start-Passwort, das einmal angezeigt
wird. Sperren und Löschen dort; der Kunde ändert sein Passwort selbst.

## Oberfläche für Kunden

- `/kundenportal`: die Tickets der eigenen Organisation (offene zuerst), Knopf „Neues Anliegen“.
- `/kundenportal/ticket/<id>`: Beschreibung, Status, Verlauf ohne Internes, Antwort schreiben.
- Eigener Rahmen: Logo, Organisation, Helligkeit, Passwort, Abmelden — kein App-Menü, keine
  Einstellungen, keine Fenster. Jede andere Adresse führt nach `/kundenportal`.

## Sicherheit

Die Grenze zieht der Server, nicht die Oberfläche: ein Portal-Konto erreicht nur die Anmeldung
und die Endpunkte, die ein Modul fürs Portal freigibt (`/api/portal/…`), alles andere endet mit
403 — `/api/db`, Einstellungen, Sicherung, MCP, Schlüssel, Doku, Admin. Die Endpunkte des
Portals fragen die Tickets nur über `modules/tickets/public/` und immer mit der Organisation des
Kontos.

**Fertig, wenn** ein Kunde sich anmeldet, nur die Tickets seiner Organisation sieht, ein neues
anlegen und antworten kann, und Tests zeigen, dass er sonst nichts erreicht.

✅ **Erledigt** (19.10.2026):

- Modul `modules/kundenportal/` ohne eigene Tabellen; Adresse `/kundenportal` (Routen eines
  Moduls liegen unter seinem Namen), API `/api/portal` für Kunden und `/api/kundenportal` für
  Admins. Zugänge: Start-Passwort vom Server, einmal angezeigt; Sperren beendet offene Sitzungen.
- Kunden siezt die Oberfläche; vom Team sehen sie nur Vornamen (sonst „Support“), keine
  Zuteilung, Priorität oder Notizen.
- Tests: `modules/kundenportal/backend/test_portal.py` (fremde Organisation, Notizen, Teamseite,
  Sperren) und `core/backend/platform/test_portal.py` (jede Art Adresse).
- **Nicht dabei:** E-Mail an den Kunden bei einer Antwort — siehe Kunden-Portal 0.2.

