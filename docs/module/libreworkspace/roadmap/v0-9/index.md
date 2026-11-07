# Libre Workspace 0.9 — Mail und eigenes Konto

**Status:** ○ geplant (20.10.2026). Braucht Core 1.3. Herkunft:
[Abgleich mit dem Portal](../abgleich.md#mail-mail-modul-mail).

## Mail

Nur wenn das Mail-Modul von Libre Workspace installiert ist (`/mail/…`).

| Punkt | Status |
|---|---|
| **Postfächer:** Übersicht je Benutzer, Hauptadresse, Aliase | ○ |
| **Abwesenheitsnotiz** je Postfach: an/aus, Betreff, Text – auch für den Benutzer selbst | ○ |
| **Weiterleitungen:** an/aus, Kopie behalten, Ziele hinzufügen und entfernen | ○ |
| **MTA-Anbindung:** API-Adresse, Schlüssel (verdeckt), Instanz, Domain | ○ |
| **DNS-Einträge** für Mail anzeigen (MX, SPF, DKIM, DMARC) zum Kopieren | ○ |

## Eigenes Konto

Was heute jeder Benutzer im Portal unter `/idm/user_settings` und `/idm/otp_settings` macht.
Ein Konto aus Libre Workspace hat dort sein Passwort und seine zweiten Faktoren; die WebSuite
zeigt sie unter **Einstellungen → Konto** an, statt ins Portal zu schicken.

| Punkt | Status |
|---|---|
| Passwort ändern (Konto in Libre Workspace) | ○ |
| Zweiter Faktor: TOTP anlegen und löschen, Passkeys (WebAuthn) anlegen, umbenennen, löschen | ○ |
| Sprache in Libre Workspace an die der WebSuite angleichen | ○ |

**Fertig, wenn** ein Benutzer seine Abwesenheitsnotiz und seinen zweiten Faktor in der
WebSuite setzt.
