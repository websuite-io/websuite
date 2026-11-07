# So geht’s: Store

Die Anleitung für alle, die im **Store** Module und Server-Apps finden, installieren und aktuell halten.
Das „?“ oben rechts führt von jeder Seite des Store an die passende Stelle hier. Installieren,
Aktualisieren und Entfernen darf nur ein Administrator; alle anderen sehen, was es gibt.

## Etwas finden

Oben im Store wählen Sie die Ansicht:

- **Entdecken** – alles, was es gibt. Ganz oben wechseln die **Empfohlen**-Pakete; mit den Punkten
  wählen Sie eines, **Ansehen** öffnet es.
- **Installiert** – was auf dieser WebSuite schon da ist.
- **Updates** – wofür es eine neuere Fassung gibt; die Zahl daneben sagt, wie viele.

Darunter grenzen **Alle**, **Module** und – wenn der Server Apps anbietet – **Server-Apps** die Liste
ein, dazu die Kategorien. Oder Sie tippen in **Im Store suchen …**.

Auf jeder Karte steht unter dem Namen, woher sie kommt: **In WebSuite enthalten** oder **Community**.
**Beta** neben dem Namen heißt: Diese Fassung ist noch nicht abgeschlossen.

## Ein Modul ansehen

Ein Klick auf die Karte öffnet das Detailblatt: Beschreibung, Bilder, **Neu in …**, Version,
**Herkunft**, was es **Braucht**, seine **Erweiterungen** und die **Rechte** in Worten (etwa „eigene
Tabellen in der Datenbank“ oder „Verbindungen nach außen“). Ist es installiert, führt **Öffnen** hin.

## Module der WebSuite ein- und ausschalten

Module, die **In WebSuite enthalten** sind, installieren Sie nicht – sie liegen schon bereit. Statt
eines Knopfes hat ihre Karte einen **Schalter**: an oder aus, wie unter Einstellungen → Module. Ihre
Updates kommen mit dem Update der WebSuite. Wurde ein solches Modul einmal entfernt, steht dort
**Einrichten**.

Manche Module gehören fest zum Produkt (etwa Dashboard und der Store selbst). Sie haben kein
**Entfernen**; abschalten lassen sie sich unter Einstellungen → Module.

## Installieren

1. Die Karte öffnen und **Installieren** wählen.
2. Der Store zeigt die Schritte der Installation. Der Server startet am Ende neu (etwa eine
   Minute), dann lädt die App von selbst neu.

Es läuft immer nur eine Installation; eine zweite wartet, bis die erste fertig ist. Steht auf der Karte
**gesperrt**, sagt der Grund, was fehlt – etwa „Braucht zuerst: tickets“ oder eine passende Version der
WebSuite.

**Server-Apps** (wenn der Server Apps anbietet) installieren auf dem Server selbst. Der Store zeigt die
Stufen **Warteschlange → Installation → Fertig** mit Balken und dem **Protokoll** zum Aufklappen. Fehlt
dem Server Platz, fragt er nach, ob Sie trotzdem fortfahren. Auch nach dem Neuladen holt der Store wieder
herein, was noch läuft.

## Aktualisieren und Kanal

- In der Ansicht **Updates** oder im Detailblatt **Aktualisieren auf …** wählen.
- **Kanal:** Im Detailblatt eines installierten Community-Moduls stellen Sie ein, welche Fassungen es bekommt –
  **Release**, **Beta** oder **Alpha**, oder **Wie der Server**.
- Unter **Einstellungen → Updates** stehen die Updates der Community-Module ebenfalls; **Alle
  aktualisieren** spielt sie nacheinander ein, eines nach dem anderen.

Ein Modul bekommt Updates nur aus der Quelle, aus der es kam. Ein hochgeladenes Modul aktualisiert sich
nicht von selbst.

## Entfernen

Im Detailblatt **Entfernen** wählen und bestätigen. Der Server startet danach neu. Die Daten des Moduls
bleiben – installieren Sie es wieder, findet es sie vor.

## Paket hochladen

Ein Modul als ZIP-Datei spielen Sie oben im Store mit dem Symbol **Paket hochladen** ein, oder unter
**Store → Einstellungen** mit **Paket hochladen**. Es erscheint danach als Community-Modul mit der
Herkunft „hochgeladen“.

## Community-Quellen

Unter **Store → Einstellungen** (nur Administratoren) legen Sie fest, woher Module kommen, die nicht zur
WebSuite gehören. Hinzufügen, Ändern und Entfernen fragt nach Ihrer Anmeldung.

1. **Quelle hinzufügen** wählen.
2. Die **Art** wählen: **Git-Repository** (ein öffentliches Repository auf Forgejo, Gitea, GitHub oder
   GitLab mit einem Modul; Versionen sind Tags wie v1.2.0) oder **Katalog** (eine katalog.json).
3. Die **Adresse (https://)** und einen **Name (frei)** eintragen.
4. Auf Wunsch **Signatur verlangen** und den **Öffentlichen Schlüssel** eintragen. Nur dann lässt sich
   **Nachts automatisch aktualisieren** einschalten.
5. **Speichern.** Die Quelle wird einmal geladen und nur gespeichert, wenn das klappt.

Mit dem Stift ändern Sie eine Quelle, mit dem Papierkorb entfernen Sie sie. Module aus einer entfernten
Quelle bleiben installiert, bekommen aber keine Updates mehr. Oben im Store lädt **Katalog neu laden**
alle Quellen frisch.
