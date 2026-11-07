# So geht’s: Demo

Die Anleitung für alle, die eine **Demo** der WebSuite vorführen: Beispieldaten anlegen, Zugänge
weitergeben und alles wieder auf Anfang setzen. Das „?“ oben rechts führt von jeder Seite der Demo an
die passende Stelle hier. Die Seiten der Demo sehen nur Administratoren.

## Ist das eine Demo?

Oben auf der **Übersicht** steht unter **Zustand**, ob diese WebSuite eine **Demo-Instanz** ist und
wann die Demo-Daten zuletzt erzeugt wurden. Steht dort **Keine Demo-Instanz**, wird hier nichts angelegt
und nichts gelöscht – eine produktive WebSuite bleibt unberührt. Zur Demo-Instanz macht den Server nur
der Betreiber beim Einrichten, nicht ein Schalter in der App.

Auf einer Demo steht in der Kopfzeile für jeden der Hinweis „Demo – Daten werden nachts
zurückgesetzt“.

## Demo-Daten erzeugen

1. **Übersicht** öffnen.
2. **Demo-Daten erzeugen** wählen.

Jedes eingeschaltete Modul legt seine eigenen Beispieldaten an – Organisationen und Kontakte im CRM,
Tickets mit Verlauf, Projekte, Formulare, Auswertungen, Skripte, Zugänge zum Kunden-Portal und mehr.
Alles ist erfunden; Mail-Adressen enden auf example.org oder example.com.

Darunter steht je Modul ein Punkt: grün, wenn es geklappt hat, rot bei einem Fehler, grau, wenn das
Modul ausgeschaltet ist. Fahren Sie mit der Maus über den Punkt, sehen Sie das Ergebnis.

## Alles zurücksetzen

Nach einer Vorführung:

1. Auf der **Übersicht** **Alles zurücksetzen** wählen.
2. Mit **Zurücksetzen** bestätigen.

Alle Demo-Daten werden gelöscht und neu angelegt; eigene Änderungen gehen verloren. Mit weg sind auch
Konten, die Besucher angelegt haben, und was sie eingestellt oder hochgeladen haben. Ihr eigenes Konto
als Betreiber bleibt. Die App fragt vorher nach Ihrer Anmeldung.

## Demo-Zugänge weitergeben

Unter **Demo-Zugänge** auf der Übersicht stehen Benutzername und Passwort für:

- **Administrator** – sieht und darf in den Modulen alles; nur bewusst weitergeben.
- **Team (eingeschränkt)** – ohne Adminrecht.
- **Kunden-Portal** – drei Zugänge, je einer für ein Demo-Unternehmen.

Das Symbol **Kopieren** legt Benutzername und Passwort in die Zwischenablage. **Neue Passwörter**
erzeugt neue Passwörter und setzt dabei die ganze Demo zurück.

Demo-Konten dürfen alles ansehen, aber nur in den Daten der Module schreiben – keine API-Schlüssel,
keine Module, keine Einstellungen der Unternehmen, kein eigenes Passwort. Hinterlegen Sie auf einer Demo
keine echten Zugangsdaten.

## Einstellungen

Unter **Demo → Einstellungen**:

- **Nachts zurücksetzen** – einmal je Nacht alles zurücksetzen; unter **Stunde** wählen Sie, wann
  (Ortszeit des Servers).
- **Demo-Zugänge auf der Anmeldeseite zeigen** – zeigt die Zugänge für Team und Kunden-Portal jedem, der
  die Anmeldeseite öffnet. Den Administrator zeigt die Anmeldeseite nie. Nur einschalten, wenn die Demo
  öffentlich vorgeführt wird.

Auf einer produktiven WebSuite lässt sich hier nichts einstellen.
