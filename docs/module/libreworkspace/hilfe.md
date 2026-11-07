# So geht’s: Server

Die Anleitung für alle, die in der App **Server** mit Libre Workspace arbeiten: Apps, Zustand,
Aufgaben – und für Administratoren Verwaltung, Sicherungen und Einstellungen. Das „?“ oben rechts
führt von jeder Seite des Servers an die passende Stelle hier.

**Apps**, **Gesundheit** und **Aufgaben** stehen allen offen, die die App sehen. **Einstellungen**
und alles unter **Verwaltung** sehen nur Administratoren.

## Verbinden

Steht noch keine Verbindung, zeigt die App Administratoren das Formular (dasselbe wie bei der
Einrichtung im Schritt **Libre Workspace**):

1. **Adresse der Erweiterung** eintragen – der Dienst von Libre Workspace auf dem Server.
2. Den **Schlüssel** eintragen, erzeugt auf dem Server von Libre Workspace. Ist schon einer
   gespeichert, das Feld leer lassen.
3. Wer will, trägt die **Adresse des Portals** ein – dann führen Bereiche, die die App noch nicht
   selbst kann, ins Portal von Libre Workspace (mit ↗).
4. **Speichern und prüfen.** Der Toast sagt **Verbindung steht** oder **Keine Verbindung**.

Wer bei der Einrichtung **Ohne Libre Workspace** gewählt hat, schaltet die App später unter
**Einstellungen → Module** wieder ein.

## Apps des Servers

Die Seite **Apps** zeigt oben die Auslastung (CPU, Arbeitsspeicher, Speicher), darunter die
installierten Apps mit ihrem Zustand: **in Betrieb**, **eingeschränkt**, **gestoppt**.

- Ein Klick auf den Namen öffnet die App – mit Desktop im Fenster, sonst als Seite.
- **Katalog laden** zeigt, was sich noch installieren lässt (das kann bis zu 20 Sekunden dauern).

Im Fenster einer App:

- **Installieren**, **Aktualisieren**, **Neuaufbauen**, **Deinstallieren** – jeweils mit einer
  Rückfrage. **Deinstallieren** entfernt die App samt ihren Daten; zurück bringt sie nur eine
  Sicherung. Läuft für die App schon eine Aktion, sind die Knöpfe gesperrt.
- Hat der Server zu wenig Arbeitsspeicher oder Platz, sagt die Rückfrage das; wo der Server es
  erlaubt, gibt es **Trotzdem installieren**.
- **Nachts automatisch aktualisieren** ankreuzen, wenn die App sich selbst aktuell halten soll.
- **App löschen** (nur bei einer eigenen App, solange sie nicht installiert ist) entfernt ihre
  Installationsdateien vom Server (**Endgültig löschen**).
- **Container** zeigt bei einer installierten App ihre Container mit Version und Zustand.

Eine **Eigene App** (aus einer `docker-compose.yml` oder einem Git-Repository) legen
Administratoren im **App Center** unter **Verwaltung** an. Dabei wird noch nichts installiert;
das geschieht danach wie bei jeder App mit **Installieren**.

## Gesundheit

**Gesundheit** zeigt, ob der Server und seine Apps laufen. **Aktualisieren** holt den neuen Stand.

- **Server:** Arbeitsspeicher, Swap, jede Platte, Last und Laufzeit; gelb ab 85 %, rot ab 95 %.
  Dazu, ob ein **Neustart nötig** ist und wie viele Updates warten.
- **Apps:** je App ein Punkt; aufgeklappt ihre Teile (Container und Dienste) mit Health-Check und
  Neustarts. Darunter die **Dienste des Systems** und – mit Uptime Kuma – die **Monitore**.
- **Prüfen** an einer App (nur Administratoren, die App fragt vorher nach deiner Anmeldung): je Teil
  ob er läuft, Health-Check, Exit-Code, Neustarts, Abbild, Ports, Platz, ob die Adresse erreichbar
  ist, und die letzten Zeilen Log. **Bericht herunterladen** speichert das als Datei,
  **Prompt kopieren** legt es für eine KI in die Zwischenablage – geschickt wird nichts von selbst.
  Passwörter und Schlüssel sind schon geschwärzt.
- **Ausfälle:** jede Störung einer App mit Beginn und Dauer, dazu die Verfügbarkeit über 24 h, 7, 30
  und 90 Tage. Wie oft geschaut wird, stellen Administratoren unter **Abstand der Blicke** ein.

Nur für Administratoren außerdem **Verlauf** (CPU, Arbeitsspeicher, Last, Platte, Netz über 1 h,
24 h oder 7 Tage – gibt es nur mit Cockpit und PCP auf dem Server), **Platten** (SMART, RAID, LVM),
**Dienste und Timer**, **Updates** (Sicherheitsupdates zuerst) und – mit den Erweiterungen
Protokoll oder Wazuh – **Sicherheit**.

Für das Dashboard gibt es die Widgets **App-Zustand**, **Server-Auslastung**, **Platten** und
**Aufgaben**.

## Aufgaben

Installieren, Aktualisieren und Ähnliches arbeitet Libre Workspace als **Aufgaben** nacheinander
ab.

- Oben rechts neben „Support“ zeigt ein Symbol (nur für Administratoren), ob gerade etwas läuft; ein
  roter Punkt meldet einen Fehler in der letzten Stunde. Ein Klick zeigt die laufenden und letzten,
  **Alle Aufgaben** öffnet die ganze Liste.
- Die Seite **Aufgaben** filtert nach **Alle**, **Offen**, **Läuft**, **Abgeschlossen**,
  **Fehlgeschlagen** und **App-Aufgaben**; das Suchfeld findet eine Aufgabe. Ein Klick auf eine
  Aufgabe zeigt ihr **Protokoll**.
- Abbrechen dürfen nur Administratoren – mit der Rückfrage **Wirklich abbrechen?**

Steht im Store bei den Server-Apps, dass Aufgaben gerade nicht ausgeführt werden, ist der Dienst
von Libre Workspace auf dem Server nicht bereit; der Grund steht dabei.

## Verwaltung

Unter **Verwaltung** (nur Administratoren) in der Seitenleiste: Kacheln und Footer des Desktops,
installierte Apps und App Center, Benutzer und Gruppen, Backups. Was die App noch nicht selbst kann,
öffnet das Portal von Libre Workspace in einem neuen Tab.

### Benutzer und Gruppen

1. **Benutzer anlegen:** **Benutzername** (lässt sich später nicht ändern), **Passwort**, Name und
   **E-Mail**. **Administrator** gibt volle Rechte auf dem Server, **Benutzerverwaltung** nur das
   Verwalten von Benutzern und Gruppen.
2. An einem Benutzer: **Bearbeiten**, **Aktiv** an- oder abschalten, **Neues Passwort** setzen
   (zweimal eingeben, **Setzen**) oder **Löschen**.
3. **Gruppe anlegen** und ihre **Mitglieder** wählen. Eine **Standardgruppe** bekommt jeden neuen
   Benutzer von selbst.

Die Apps (etwa Nextcloud) erfahren die Änderungen von Libre Workspace. Der Benutzer
`Administrator` und Systembenutzer lassen sich nicht löschen oder abschalten.

### Kacheln und Footer

- **Liste an Desktop-Kacheln:** **Kachel hinzufügen** – als **App** (auswählen und installieren)
  oder als **Link**. Eine Kachel lässt sich bearbeiten (Name, Beschreibung, Ziel, Bild) und löschen;
  gehört sie zu einer installierten App, wird sie stattdessen **ausgeblendet**.
- **Footer:** die Werte aus Libre Workspace (Ansprechpartner, Telefon, Erreichbarkeit) mit
  **In den Desktop übernehmen** nach „Support“ in der Kopfzeile holen.

### Sicherungen

Unter **Backups** steht die Sicherung von Libre Workspace: **Ziel**, **Täglich um**,
**Verschlüsselung** und die **Letzten Läufe**.

- **Jetzt sichern** startet eine Sicherung außer der Reihe.
- **Eine Datei zurückholen:**
  1. Unter **Dateien** **Sicherung wählen …** – die App fragt vorher nach deiner Anmeldung.
  2. In die Ordner klicken oder oben nach dem **Dateinamen** suchen.
  3. An der Datei **herunterladen** oder **zurückholen**. Zurückgeholt wird an den alten Ort; liegt
     dort schon etwas, kommt die Kopie daneben („…-wiederhergestellt-Datum“). Dateien der Nextcloud
     erscheinen danach wieder in der Nextcloud.
- **Protokoll:** wer wann eine Sicherung geöffnet, durchsucht, heruntergeladen, zurückgeholt oder
  gestartet hat.

## Terminal und Cockpit

Mit der Erweiterung **Cockpit**: Seite **Terminal** mit einem Punkt, ob Cockpit läuft, und Sprüngen
nach Cockpit (**Terminal öffnen**, Dienste, Logs, Speicher, Verlauf) – immer in einem eigenen Tab.
Cockpit fragt dort nach einem Linux-Konto des Servers; die WebSuite kennt dieses Passwort nicht. In
der Gesundheit führt **In Cockpit öffnen** an die passende Stelle.

## Protokoll

Mit der Erweiterung **Protokoll** (nur Administratoren, mit frischer Anmeldung): wer sich am Server
angemeldet hat (**Anmeldungen**), welche **Befehle** liefen und was in **Sitzungen** mit sudo
geschah – mit **Ansehen** als Text.

1. **Benutzer**, **Zeitraum** und **Art** wählen, **Filtern**.
2. **Als CSV exportieren** speichert die Liste.

Ist die **Weitergabe der Protokolle** an einen anderen Server eingerichtet, zeigt die Gesundheit
unter **Sicherheit**, ob sie läuft; hängt sie, meldet die Glocke das den Administratoren.

## Einstellungen und Erweiterungen

Unter **Server → Einstellungen** (nur Administratoren) schaltest du die Erweiterungen ein und aus
und richtest sie ein:

- **Cockpit:** die **Adresse von Cockpit** (nur `https://`), **Speichern**.
- **Uptime Kuma:** **Adresse** und **API-Schlüssel**, **Speichern und prüfen**; unter
  **Zuordnung zu Apps** jeden Monitor einer App zuordnen.
- **Wazuh:** die Verbindungen zur **Wazuh-API** und zum **Wazuh-Indexer** (Alarme), den
  **Agent dieses Servers**, **Alarme zeigen ab Stufe** und **Melden ab Stufe**.
- **Protokoll:** **Alarm nach Minuten**, wenn die Weitergabe der Protokolle hängt.

Vor dem Speichern fragt die App nach deiner Anmeldung, wenn sie länger zurückliegt.
