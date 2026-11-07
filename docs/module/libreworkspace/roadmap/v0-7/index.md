# Libre Workspace 0.7 — System

**Status:** ○ geplant (20.10.2026). Braucht Core 1.3 ([Rechte normaler Benutzer](../../../../roadmap/v1-3/rechte.md):
das Modul Server ist nur für Administratoren). Herkunft: [Abgleich mit dem Portal](../abgleich.md#system-unixsystem_configuration-unix).

Unter **Server → Verwaltung → Systemkonfiguration** alles, was heute nur unter
`/unix/system_configuration` und den Einstellungen des Portals steht. Die Erweiterung ruft
dieselben Funktionen auf wie das Portal (`unix.unix_scripts.unix`), Aktionen laufen über die
Warteschlange von Libre Workspace und erscheinen unter Aufgaben.

## Punkte

| Punkt | Status |
|---|---|
| **Updates:** System, Libre Workspace und Module jetzt aktualisieren; automatische Updates je Bereich ein/aus (`set_update_configuration`, `update_module_now`); vorher eine Sicherung anbieten | ○ |
| **Neustart, Herunterfahren, alle Dienste starten/anhalten** – mit Rückfrage, als Aufgabe | ○ |
| **Automatisch herunterfahren:** an/aus, Art, Uhrzeit, Wochentag | ○ |
| **E-Mail des Servers:** SMTP-Server, Port, Benutzer, Absender, Passwort (verdeckt), Verschlüsselung, Vorlage der Willkommens-Mail, Test-Mail | ○ |
| **Sonstiges:** einfaches Dashboard, Benutzerverwaltung in Nextcloud aus, „Passwort vergessen“ aus, 2FA erzwingen, alle Felder beim Anlegen verlangen, weitere Empfänger für Systemmails, Offline- und Überwachungsmails aus, Warnschwellen CPU/RAM/Platte | ○ |
| **KI-Gateway:** Adresse, Hauptschlüssel (verdeckt), Test | ○ |
| **Name** von Libre Workspace, **IP-Adresse**, **Master-Passwort** (altes und neues, erneute Anmeldung) | ○ |
| **Zusätzliche Dienste:** Skripte beim Starten und Anhalten bearbeiten – der Abschnitt der WebSuite (`# >>> WebSuite`) bleibt gesperrt | ○ |
| **Ignorierte Domains** der Erreichbarkeitsprüfung | ○ |
| **Gesundheitswert** mit Einzelheiten; Warnschwellen wirken auf die Status-Punkte | ○ |
| **Daten für den Support** herunterladen | ○ |
| **Desktop von Libre Workspace:** Desktop-Passwort | ○ |
| **Hardware-Prüfung übergehen** beim Installieren einer App („Ich weiß, was ich tue“) | ○ |
| Erneut anmelden vor Master-Passwort, IP-Adresse, Herunterfahren (wie bei den Sicherungen) | ○ |

**Fertig, wenn** ein Administrator Updates, Mail des Servers und Warnschwellen in der WebSuite
einstellt und das Portal dafür nicht mehr öffnet.
