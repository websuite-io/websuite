# So geht’s: Webseiten

Die Anleitung für alle, die ihre **WordPress-Seiten** in der WebSuite im Blick behalten. Das „?“ oben
rechts führt von jeder Seite der Webseiten an die passende Stelle hier.

## Alle Seiten auf einen Blick

Die Liste zeigt je Seite den **Status** als Punkt – der Tooltip sagt **Läuft**, **Langsam** (über drei
Sekunden), **Fehler** oder **Nicht erreichbar** –, dazu **Antwortzeit**, wie lange das **Zertifikat**
noch gilt, die **WordPress**-Fassung und die Zahl offener **Updates**. Mit Umami kommen **Besucher
heute** und **Besucher 7 Tage** dazu.

Suchen Sie nach Name, Adresse oder Notizen; filtern Sie nach Status, Updates oder Zertifikat und
sortieren Sie wie in jeder Liste. Ein Klick auf eine Zeile öffnet die Seite.

Geprüft wird von selbst: Erreichbarkeit und Zertifikat alle 15 Minuten, Fassungen und Updates einmal
am Tag. Ist eine Seite ausgefallen oder läuft ein Zertifikat in weniger als 14 Tagen ab, meldet die
Liste das beim ersten Öffnen nach der Anmeldung unten rechts.

Für das Dashboard gibt es das Widget **Webseiten**: Zahl der Seiten, mit Problemen, mit Updates und die
Besucher der letzten sieben Tage.

## Eine Seite hinzufügen

1. **Seite hinzufügen.**
2. Die **Adresse** eintragen (mit `https://`), auf Wunsch einen **Name**n und **Notizen**.
3. **Speichern.** Ab jetzt prüft die WebSuite Erreichbarkeit und Zertifikat.

Für Fassungen und Updates braucht es das Plugin – siehe nächster Abschnitt.

## Das Plugin „WebSuite für WordPress“

Erkennt die WebSuite unter der Adresse WordPress, zeigt sie im Fenster der Seite den Kasten
**Plugin „WebSuite für WordPress“** mit einem Punkt für den Stand (**Noch nicht installiert**,
**Wartet, bis das Plugin in WordPress aktiv ist …**, **Plugin aktiv**).

1. **Plugin installieren.** Der Knopf lädt die Datei herunter und öffnet in WordPress „Plugin
   hochladen“.
2. In WordPress die Datei wählen, **Jetzt installieren**, dann **Aktivieren**. Die WebSuite merkt von
   selbst, wenn das Plugin läuft.
3. **Anwendungspasswort anlegen.** Der Knopf öffnet die Seite in WordPress, die ein Passwort für die
   WebSuite erzeugt. Das Konto in WordPress muss Administrator sein.
4. Unter **WordPress (Fassungen und Updates)** eine Verbindung wählen oder neu anlegen: Adresse der
   Seite, Benutzer und das eben erzeugte Anwendungspasswort. Auf der Seite selbst führt **Verbindung
   wählen** im Kasten WordPress dorthin.
5. **Speichern.**

Das Plugin gibt es auch ohne Seite: das Download-Symbol oben in der Liste
(**Plugin „WebSuite für WordPress“ herunterladen**).

In WordPress lassen sich unter **Einstellungen → WebSuite** zwei Teile einzeln schalten: **Status**
(für diese Übersicht) und **Kampagnen** (gibt Kampagne und Besucher-Kennung an die Formulare weiter, für
die [Kampagnen](../kampagnen/hilfe.md)). Kampagnen erst einschalten, wenn das Cookie-Banner der Seite
dafür um Zustimmung bittet.

## Eine Seite im Detail

Ein Klick auf eine Seite in der Liste zeigt:

- **Erreichbarkeit** – Status, Antwortzeit, seit wann ein Problem besteht, und den **Verlauf**: jede
  Prüfung ein Strich, links alt, rechts neu.
- **Zertifikat** – wie lange es noch gilt.
- **WordPress** – Fassung von WordPress und PHP, der **Website-Zustand** (was WordPress unter Werkzeuge →
  Website-Zustand ermittelt hat) und die offenen Updates von WordPress, Plugins und Themes mit alter
  und neuer Fassung.

Oben: **Jetzt prüfen** prüft sofort, statt auf die nächste Runde zu warten; der Stift
(**Seite bearbeiten**) ändert Adresse, Name, Verbindungen und Notizen; der Papierkorb entfernt die Seite
aus der Liste samt Verlauf – die Webseite selbst bleibt, wie sie ist.

**Fehlt die Anmeldung bei WordPress**, steht der Grund am Kasten WordPress: Anwendungspasswörter
abgeschaltet, noch keins angelegt, die Anmeldung kommt nicht an, oder Benutzer bzw. Passwort falsch.

## Besucherzahlen aus Umami

Mit dem Recht **Webseiten: Besucherzahlen sehen** zeigt die Seite unten die **Besucher**:

- **Zeitraum** – letzte 7, 30, 90 oder 365 Tage.
- **Besucher**, **Besuche**, **Seitenaufrufe**, **Absprungrate** und **Verweildauer**, jeweils mit der
  Veränderung zum gleich langen Zeitraum davor.
- **Besucher je Tag** als Diagramm.
- Darunter Gruppen wie Seiten, Quellen, Kanäle, UTM-Kampagnen, Länder und Geräte; **Alle Gruppen zeigen**
  blendet die übrigen ein.
- **In Umami öffnen (Echtzeit)** führt zu Umami selbst.

**Umami verbinden** (mit dem Recht **Webseiten: mit WordPress und Umami verbinden**):

1. Auf der Seite **Umami verbinden** wählen (oder **Seite bearbeiten**).
2. Unter **Umami (Besucher)** die Verbindung wählen oder anlegen – Adresse von Umami und API-Schlüssel.
3. Unter **Website in Umami** die Website wählen – die mit derselben Domain ist schon vorgeschlagen.
4. **Speichern.**

Die Rechte vergibt ein Administrator unter **Einstellungen → Gruppen**.
