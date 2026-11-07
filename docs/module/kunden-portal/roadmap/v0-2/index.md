# Kunden-Portal 0.2 — Benachrichtigen

**Status:** ✅ fertig (19.10.2026). Braucht einen eingestellten SMTP-Server (`MODULSTACK_SMTP_*`, wie
„Fehler melden“), [Ticket 0.2](../../../tickets/roadmap/v0-2/index.md) und
[Passwort vergessen aus Core 1.3](../../../../roadmap/v1-3/index.md#passwort-vergessen).

## Neu in dieser Version

- **Neu:** **Mail an Kunden:** Kunden bekommen eine Mail, wenn das Team ihnen antwortet oder ein Anliegen erledigt.
- **Neu:** **Mail an das Team:** Das Team bekommt eine Mail bei neuen Anliegen und Antworten von Kunden.
- **Neu:** **Zugang per Einladung:** Zugänge lassen sich per E-Mail einladen — der Kunde setzt sein Passwort selbst.
- **Neu:** **Passwort vergessen:** „Passwort vergessen?“ auf der Anmeldeseite.

| Punkt | Status |
|---|---|
| [Mail an den Kunden](#mail-an-den-kunden) | ✅ |
| [Mail an das Team](#mail-an-das-team) | ✅ |
| [Einladen statt Passwort abschreiben](#einladen-statt-passwort-abschreiben) | ✅ |
| „Passwort vergessen“ für Portal-Konten (aus dem Core) | ✅ |

## Mail an den Kunden

Wenn das Team **an den Kunden** antwortet oder ein Ticket erledigt: eine Mail an alle aktiven
Zugänge der Organisation mit E-Mail — Nummer, Betreff und ein Link ins Portal, **ohne** den Text
der Antwort (eine Mail ist kein sicherer Ort, und das Portal zeigt ohnehin alles).

Die Tickets wissen nichts vom Portal: sie senden ein Signal `ticket_event_created`
(`modules/tickets/public/`), das Portal hört darauf.

## Mail an das Team

Neues Anliegen oder Antwort eines Kunden: an die zugeteilte Person, sonst an alle Admins mit
E-Mail — mit Text und Link aufs Ticket. Verschickt nach dem Speichern (`on_commit`); eine
kaputte Mail verliert nichts.

## Einladen statt Passwort abschreiben

Beim Anlegen eines Zugangs mit E-Mail: „Einladung senden“ — der Kunde bekommt einen Link und
setzt sein Passwort selbst; niemand sieht es. Ohne SMTP-Server bleibt es beim Start-Passwort.
In der Karte „Einladung erneut senden“.

**Fertig, wenn** ein Kunde von einer Antwort erfährt, ohne ins Portal zu schauen, sein Passwort
selbst setzt und zurücksetzt, und das Team neue Anliegen per Mail bekommt.

✅ **Erledigt** (19.10.2026): `backend/notify.py` hört auf `ticket_event_created`
(`modules/tickets/public/`); Kunden bekommen jede Mail einzeln, ohne den Text der Antwort.
Einladung über `send_password_link(..., invitation=True)` aus dem Core, in der Karte
„Portal-Zugänge“ als Schalter beim Anlegen und als Knopf „Einladung erneut senden“. Ohne
SMTP-Server bleibt alles beim Start-Passwort. Tests: `backend/test_notify.py`.

