# So geht’s: Zugänge

Die Anleitung für alle, die Zugangsdaten an Kunden oder Kollegen schicken. Die WebSuite speichert
dabei selbst keine Passwörter – das macht ein Tresor (Vaultwarden). Das „?“ oben rechts führt von
jeder Seite der Zugänge an die passende Stelle hier.

## Zugangsdaten sicher teilen

Statt ein Passwort in eine Mail zu schreiben, schickst du einen Link auf ein **Send** von
Vaultwarden:

1. In **Zugänge → Sicher teilen** **Neues Send** wählen. Vaultwarden öffnet sich in einem Fenster,
   bei seinen Sends.
2. Dort Text oder Datei eintragen. Wer will, stellt ein **Passwort**, ein **Ablaufdatum**, das
   **Löschen** und die **Zahl der Abrufe** ein.
3. Das Send erstellen und den Link an den Empfänger schicken.

Verschlüsselt wird im Browser; der Schlüssel steht im Link hinter dem `#` und erreicht keinen
Server. Ein Passwort für das Send schickst du am besten auf einem anderen Weg (etwa am Telefon).

**Vaultwarden öffnen** öffnet den Tresor in einem neuen Tab – etwa, um ein Send vorzeitig zu
löschen.

Steht dort **Kein Tresor eingeschaltet** oder **Vaultwarden ist noch nicht verbunden**, muss ein
Administrator ihn erst einrichten.

## Einrichten

Unter **Zugänge → Einstellungen** (nur Administratoren):

1. Die Erweiterung **Vaultwarden** einschalten.
2. Unter **Vaultwarden** die Verbindung wählen. Läuft Vaultwarden auf diesem Server (über Libre
   Workspace installiert), steht es oben mit **Verbinden** – die Adresse ist dann schon eingetragen.
   Sonst legt man die Verbindung unter **Einstellungen → Verbindungen** an.
3. Gespeichert wird beim Wählen; die App fragt vorher nach deiner Anmeldung, wenn sie länger
   zurückliegt.

Bleibt das Fenster bei **Neues Send** leer, erlaubt Vaultwarden das Einbetten nicht: in seiner
Umgebung `ALLOWED_IFRAME_ANCESTORS` auf die Adresse der WebSuite setzen. Bis dahin öffnet ein Klick
auf den Titel des Fensters Vaultwarden in einem neuen Tab.
