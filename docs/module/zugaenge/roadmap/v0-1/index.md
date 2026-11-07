# Zugänge der Kunden 0.1 — Sicher teilen

## Neu in dieser Version

- **Neu:** **Sicher teilen:** App „Zugänge“ mit „Sicher teilen“: Zugangsdaten als Send von Vaultwarden schicken – verschlüsselt, mit Passwort, Ablauf und automatischem Löschen.
- **Neu:** **Vaultwarden verbinden:** Vaultwarden als Verbindung; läuft es auf diesem Server, steht es in den Einstellungen mit „Verbinden“ bereit.

**Status:** ✅ fertig (Beta). Gewünscht am 22.10.2026. Braucht Core 1.3 (Verbindungen, Fenster des
Desktops).

Zugangsdaten nicht mehr per Mail oder Chat: ein Klick öffnet die *Sends* von Vaultwarden im
Fenster, dort entsteht der Link (Text oder Datei, Passwort, Ablauf, Löschung, Zahl der Abrufe).
Die WebSuite fasst dabei kein Geheimnis an — sie kennt nur die Adresse von Vaultwarden.

| Punkt | Aufwand | Status |
|---|---|---|
| Modul `zugaenge` (App, Vorgabe nur Administratoren): Seite „Sicher teilen“, ohne Tresor ein Hinweis mit Weg zu den Einstellungen | ½ Tag | ✅ |
| Erweiterung `zugaenge.vaultwarden`: Verbindungsart `vaultwarden` (Adresse, Test über `/api/config`), Einstellungsseite des Moduls mit Auswahl der Verbindung | ½ Tag | ✅ |
| „Neues Send“ öffnet `<vaultwarden>/#/sends` im Fenster (Link-Fenster mit „Zu Sends springen“); ohne Desktop in einem neuen Tab | Stunden | ✅ |
| Test: abgeschaltet läuft nichts mehr (Router, Verbindungsart) | Stunden | ✅ |

✅ **Erledigt** (22.10.2026): Modul `modules/zugaenge/`, Erweiterung
`modules/zugaenge/extensions/vaultwarden/` (Verbindungsart, Einstellungen, „Neues Send“ im
Link-Fenster). Tests: `test_vaultwarden.py` (Verbindung erkennt Vaultwarden, falsche Art
abgelehnt, ohne Freigabe 403, abgeschaltet antworten Router und Verbindungsart nicht).

**Fertig, wenn** ein Administrator Vaultwarden als Verbindung einträgt und aus der WebSuite heraus
im Fenster ein Send erstellt.

## Warum im Fenster und nicht eingebaut

Ein Send ist Ende-zu-Ende-verschlüsselt: verschlüsselt wird im Browser mit den Schlüsseln eines
Vaultwarden-Kontos. Eingebaut müsste die WebSuite ein Konto anmelden und seinen Tresor entsperren
— das ist [heikel](../../../../konzept/sicherheit.md) und kommt erst mit [0.3](../v0-3/index.md),
wenn das Teilen aus CRM und Tickets oft gebraucht wird.
