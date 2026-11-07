# Wie modulstack.app gedacht ist

**Stand:** 4. Oktober 2026, Commit `2c6fe4f`. Hier steht, **wie die App gedacht ist**
und was man wissen muss, um sie zu erweitern. Welche Datei das tut, steht in
[`architektur.md`](architektur.md) — in diesem Dokument kommt absichtlich kein
einziger Dateiname vor.

modulstack.app ist eine **Plattform mit genau einem Modul.** Anmeldung, Navigation,
Daten, Dateien, Einstellungen, Sicherung und Design liegen unten; obendrauf sitzt
ein Fachgebiet. Die Plattform kennt ihr Modul nicht — das Modul meldet sich bei
ihr an. **Daraus folgt alles andere**, einschliesslich der Antwort auf die Frage,
wo etwas Neues hingehört.

## Die fünf Bilder

| Bild | Beantwortet |
|---|---|
| [1. Die fünf Schichten](#1-die-fünf-schichten) | Wie ist die App aufgebaut, und was gehört wohin? |
| [2. Wer darf herein](#2-wer-darf-herein) | Welche Mauern gibt es, und welche trägt heute nicht? |
| [3. Was geht hinaus](#3-was-geht-hinaus) | Was verlässt diesen Rechner — und sagt die App es? |
| [4. Modul und Plattform](#4-modul-und-plattform) | Was bekommt ein Modul geschenkt, was bringt es mit? |
| [5. Wo kommt Neues hin](#5-wo-kommt-neues-hin) | Ich will etwas bauen — was genau muss ich tun? |

Dazwischen: [das eine Modul](#das-eine-modul) · [was es heute gibt](#was-es-heute-gibt) ·
[die eine Regel](#die-eine-regel) · [was heute nicht trägt](#was-heute-nicht-trägt) ·
[was bewusst so ist](#was-bewusst-so-ist) · [weiterlesen](#weiterlesen)

In jedem Bild bedeutet dieselbe Farbe dasselbe: **gefüllt** ist gebaut und geprüft,
**gestrichelt** ist vorgesehen und nicht gebaut, **rot umrandet** ist gebaut und
trägt trotzdem nicht, **grau** gehört uns nicht. Damit beantwortet jedes Bild
nebenbei die Frage, was es schon gibt — und keines kann mehr behaupten, als stimmt.

---

## Das eine Modul

„Skript üben" ist ein Trainer für Gesprächsskripte: Verkaufs- und Telefongespräche,
die man nicht ablesen, sondern können muss. Ein Skript zerfällt in Abschnitte und
wird als Gesprächsbaum verknüpft — Knoten sind Passagen, Kanten sind die Antworten
der Gegenseite. Geübt wird tippend, sprechend und als wachsende Kette, nach
Terminen, mit Hinweisen, die stufenweise verschwinden. Mitschnitte werden auf fünf
Vortragsregeln hin ausgewertet.

Das ist **Inhalt eines Moduls, nicht Aufbau der Plattform** — deshalb steht es hier
in einem Absatz und bekommt kein Bild. Die Lernmethode mit ihren Begründungen steht
in [`architektur.md`](architektur.md).

---

## Was es heute gibt

| Steht und ist geprüft | Steht halb | Gibt es nicht |
|---|---|---|
| Anmeldung über eine Sitzung, die ganze Leitung standardmässig zu | Video: aufnehmen, hochladen und abspielen geht, eine eigene Seite fehlt | Ein Betriebsstand: kein Server, kein Vorbau, kein HTTPS, keine getrennten Einstellungen |
| Eigentum an jeder Zeile, über jedes Modell parametrisiert geprüft | Der Sicherungsimport: er schreibt richtig, findet aber falsch wieder | Plugins von aussen: die Türschwelle steht, Lader und Installation fehlen |
| Ein Weg zu den Daten, mit Prüfung vor dem Filter | Das Löschen: Zeilen verschwinden, Dateien bleiben liegen | Rollen, Teilen, Teams, Freigaben, Selbstregistrierung |
| Dateien nie über einen öffentlichen Pfad | Einstellungen eines Moduls: sie wirken, stehen aber im Core | Eine Begrenzung von Abfragen, Änderungen und Löschungen ohne Filter |
| Navigation, Übersicht und Design aus einer Anmeldeliste | | Durchsetzung der Berechtigungen, die ein Plugin erklärt |
| Sicherung und Rückspielung als ein Paket, in einer Transaktion | | Ein Hinweis darauf, wohin die Spracherkennung das Audio schickt |

---

## 1. Die fünf Schichten

![Die fünf Schichten](konzept/1-schichten.drawio.svg)

Fünf Bänder, von dem, was der Benutzer anfasst, bis zu dem, was auf der Platte
liegt. Zwei davon sind senkrecht geteilt — und das ist die wichtigste Aussage des
Bildes: **die Modulgrenze ist eine Seite, keine Höhe.** Eine Modulseite spricht die
Datenschicht direkt an; sie reicht nicht durch die Schale hindurch. Wer die Grenze
als Stockwerk zeichnet, sucht später eine Vermittlungsschicht, die es nicht gibt
und nicht geben soll.

Jedes Band hat einen Zweck und eine Regel. Die Regeln sind der eigentliche Inhalt:

| Band | Hier gehört nie hin |
|---|---|
| **Mensch und Gerät** | Etwas, das auch woanders gelten muss. Ans Konto, wenn der Wert überall dasselbe bedeutet; aufs Gerät, wenn er nur hier etwas benennt. „Dunkel" heisst überall dunkel; die Kennung eines Mikrofons ist auf einem anderen Rechner nicht ungenau, sondern bedeutungslos. |
| **Das Fenster** | Eine Entscheidung darüber, wem etwas gehört. Was hier geprüft wird, ist Bequemlichkeit, nicht Sicherheit — eine ausgegraute Schaltfläche ist eine Höflichkeit, die Mauer steht weiter unten. |
| **Die eine Leitung** | Ein zweiter Weg. Kein Modul mit eigenem Kanal, keine Datei an der Prüfung vorbei, kein Schlüssel im Browser. |
| **Die Plattform** | Links keine Fachlichkeit. Die Datenschicht darf kein einziges Modell kennen, sonst ist sie nicht modulneutral, sondern nur zufällig gerade passend. |
| **Der Bestand** | Keine Zeile ohne Eigentümer — und keine Datei ohne eine Zeile, die sie kennt. Die zweite Hälfte dieser Regel ist heute verletzt. |

Quer durch das dritte Band läuft ein gestrichelter Streifen: der **Vorbau**, den es
noch nicht gibt. Er ist nicht nur ein Sicherheitsposten. Ohne HTTPS gibt kein
Browser Mikrofon oder Kamera frei — derselbe fehlende Posten ist damit der Riegel
vor Video, vor dem Handy und vor allem, was unterwegs funktionieren soll.

---

## Die eine Regel

Es gibt genau **eine** Zugriffsregel, und sie heisst Eigentum. Jede fachliche Zeile
trägt eine Kennung, einen Eigentümer und einen Zeitpunkt. Jede Abfrage fängt bei
„deinen Zeilen" an, **bevor** irgendein Filter angesehen wird. Was der Browser über
Eigentum behauptet, wird beim Lesen übersprungen und beim Schreiben überschrieben:
Fälschen bringt nichts, nicht weil es erkannt wird, sondern weil es ignoriert wird.
Eigentum ist nicht übertragbar.

Diese eine Regel ersetzt die fünfundvierzig Einzelregeln, die dieselbe Anwendung in
ihrer Cloud-Zeit brauchte. Sie ist über jedes Modell parametrisiert geprüft — wer
ein neues Modell anlegt, erbt die Prüfung mit.

---

## 2. Wer darf herein

![Wer darf herein](konzept/2-wer-darf-herein.drawio.svg)

**Vier Grenzen, auf jeder genau eine Prüfung.** Das ist die Botschaft des Bildes:
nicht, wie viele Mauern es gibt, sondern wie wenige Prüfungen nötig sind, weil es
eine Zugriffsregel und keine Rollen gibt.

Von aussen nach innen: die weite Welt, die angemeldete Sitzung, die eigenen Zeilen,
der Serverprozess, die Maschine. Die äusserste Zone ist heute **leer** — kein
Server, kein Netz. Das ist die einzige Mauer, die wirklich trägt, und sie ist
Zufall, nicht Entwurf.

Drei Dinge gehen den Stapel **nicht** entlang, und sie sind der Grund, warum das
Bild mehr ist als fünf Rechtecke:

- **Das Fenster im Browser** steht neben der Sitzung, nicht darunter. Code, der in
  der Seite läuft — eigener wie fremder —, hat denselben Ursprung und damit
  dieselben Rechte. Wer hier ist, ist drin.
- **Die zweite Tür** führt von aussen direkt in den Serverprozess. Der Admin sieht
  alle Zeilen aller Benutzer; das ist keine Lücke, sondern die Definition der Rolle.
  Aber sie umgeht den ganzen Stapel, und sie hat dieselbe Anmeldung und dieselbe
  fehlende Versuchsbegrenzung wie alles andere.
- **Ein roter Pfeil** durchstösst die Grenze zu den eigenen Zeilen, statt sie zu
  passieren: der Sicherungsimport fragt beim Wiederfinden einer Zeile nicht, wem sie
  gehört. Alles andere im Bild geht durch Türen; dieser geht durch die Wand.

---

## 3. Was geht hinaus

![Was geht hinaus](konzept/3-was-geht-hinaus.drawio.svg)

Dieses Bild zeigt als einziges etwas, das **heute, bei jeder Benutzung** wirklich
passiert. Alles im vorigen Bild ist hypothetisch, solange es ein Konto und kein Netz
gibt; hier nicht.

**Das Haus ist auffällig sauber.** Keine einzige fremde Adresse im eigenen
Quelltext, keine Fremdschriften, kein Auslieferungsnetz in der Startseite, keine
Messung, keine Rückmeldung, kein Absturzbericht, kein Netzzugriff im Server — dort
ist nicht einmal ein Werkzeug dafür vorhanden. Kein Schlüssel und kein Skripttext im
Browser-Speicher. Keine Darstellung von fremdem HTML. Das ist selten und gehört
genannt, bevor nebenan steht, was fehlt.

**Und die Fenster stehen offen.** Fünf Abflüsse, alle vom Browser aus, keiner vom
Server:

| Was fliesst | Sagt die App es? |
|---|---|
| Rohaudio der eigenen Stimme, bei jeder Sprechübung | **Nein.** Die Vorgabe der Erkennung heisst „automatisch", und das bedeutet in Chrome: zum Hersteller. Nur die *Alternative* trägt den Satz „verlässt den Rechner nicht" — wer die Vorgabe lässt, liest nie etwas. |
| Skripttext, beim Vorlesen eines Einwands mit einer Netzstimme | **Nein.** |
| Modell und Rechenlaufzeit der lokalen Erkennung, beim ersten Start | **Halb.** Die Zusage gilt fürs Audio und stimmt. Nicht gesagt: der Weg dorthin führt über zwei fremde Hosts, und Selbsthosten ist durch eine Einstellung verbaut. |
| Was eine Adresse im freien Gestaltungs-CSS anfordert | **Nein.** Zweimal eingehängt, einmal vor der Anmeldung. |

Vier von fünf sind **Vorgaben, keine Entscheidungen**. Der teuerste davon ist
zugleich der billigste zu schliessen: entweder ist „lokal" die Vorgabe, oder
„automatisch" trägt den Satz, der heute nur bei der Alternative steht.

---

## Was heute nicht trägt

Sortiert nach **Wirkung heute**, nicht nach Dramatik. Die ausführliche Fassung mit
Aufwand und Reihenfolge steht in [`../todos/TODO-Sicherheit.md`](../todos/TODO-Sicherheit.md).

**Passiert täglich — Abfluss an Dritte.** Die vier Posten aus dem Bild oben. Sie
sind die einzigen, die keinen künftigen Tag abwarten.

**Möglich — Selbstschaden.**

- **Waisen-Dateien.** Eine einzelne Aufnahme zu löschen räumt auf; ein Skript oder
  einen Abschnitt zu löschen lässt die Mitschnitte liegen. Die Oberfläche sagt dabei
  „dauerhaft entfernt". Der Platz ist der kleinere Schaden — der grössere ist, dass
  die App hier etwas Falsches behauptet, und zwar beim Löschen, wo Vertrauen am
  meisten zählt.
- **Keine Begrenzung.** Es gibt kein Standardlimit auf Ergebnismengen, und eine
  Änderung oder Löschung ohne Filter trifft alle eigenen Zeilen einer Tabelle. Die
  Grenze trägt — der Schaden bleibt im eigenen Konto —, aber es ist kein Netz
  dazwischen.
- **Ungeprüfte Sicherungsdateien.** Eine hochgeladene Sicherung wird inhaltlich
  nicht geprüft. Die strengen Archivprüfungen gegen Pfadausbruch, Symlinks und
  ZIP-Bomben sind gebaut — sie hängen nur am anderen Tor.

**Heute unerreichbar — Fremdzugriff am Tag X.**

- **Der Sicherungsimport.** Die einzige Stelle, an der die eine Regel des Hauses
  nicht trägt — und sie wird nicht umgangen, sondern gar nicht gestellt.
- **Der fehlende Betriebsstand.** Ein Posten, nicht sechs: Fehlersuchmodus,
  Schlüssel im Quelltext, keine erlaubten Hostnamen, Cookies ohne
  Verschlüsselungszwang, kein HTTPS.
- **Keine Versuchsbegrenzung**, und die **Beschreibung des Tors ist offen**.

> ### Der Tag X
>
> Diese vier sind heute nicht harmlos, weil sie behoben wären, sondern wegen zweier
> Tatsachen: es gibt genau ein Konto, und es gibt kein Netz. **Beide enden am selben
> Tag** — der Server bringt das Netz, und ein Server ohne zweites Konto hat keinen
> Zweck. Der Sicherungsimport und der Betriebsstand sind deshalb keine zwei Posten
> auf einer Liste, sondern die Voraussetzung dafür, dass dieser Tag kommen darf.

---

## Was bewusst so ist

Entwurfsgrenzen, nicht Mängel. Diese Trennung ist der Zweck des Abschnitts — ohne
sie „behebt" irgendwann jemand den Zuschnitt und hält es für Fortschritt.

- **Keine Rollen, kein Teilen, keine Teams, keine Freigaben.** Eine Regel: Eigentum.
  Das ist kein Ergebnis von Sparsamkeit, sondern von Zuschnitt.
- **Keine Selbstregistrierung.** Konten legt der Admin an.
- **Der Admin sieht alles.** Das ist die Rolle, nicht ein Riss.
- **Ein Plugin bekommt alles.** Sein Servercode läuft mit den Rechten des
  Serverprozesses, sein JavaScript im Fenster läuft mit der vollen Sitzung. Die
  Berechtigungsliste, die ein Plugin erklärt, wird nirgends durchgesetzt — sie ist
  eine Erklärung, keine Schranke. **Ein Plugin zu installieren ist eine
  Vertrauensentscheidung, keine technisch abgesicherte Sandbox.** Wer das ändern
  will, ändert nicht eine Prüfung, sondern den Entwurf.

---

## 4. Modul und Plattform

![Modul und Plattform](konzept/4-modul-und-plattform.drawio.svg)

Fünf Steckplätze. Links hält die Plattform sie, rechts bringt das Modul den Stecker
— und die Richtung ist immer dieselbe: **das Modul meldet sich an, die Plattform
sucht nicht.**

1. **Anmeldung und Navigation.** Das Modul liefert Kennung, Name, Symbol, Pfad,
   Reihenfolge und Unterpunkte. Mehr liest die Navigation nicht — deshalb sieht sie
   auch nicht, ob dahinter eine gebaute Seite oder ein geladenes Bündel sitzt.
2. **Tabellen.** Je Tabelle eine Beschreibung: welche Spalten es gibt, welche nur
   lesbar sind, welche festgesetzt, wie das Eigentum läuft. Dafür gibt es Lesen,
   Schreiben, Filtern und Sortieren mit Eigentumsprüfung, ohne eine Zeile dafür.
3. **Einstellungen.** Eine eigene Zeile je Benutzer und Modul, ein Reiter, Entwurf
   gegen Gespeichert, gemeinsames Speichern in einer Transaktion. **Wackelt:** es
   gibt kein Anmelden von Einstellungen, die Felder des Moduls stehen heute wörtlich
   im Core.
4. **Sicherung.** Das Modul sagt, was hinein soll, welche Dateien dazugehören, wie
   geleert und wie zurückgelesen wird; den Rahmen hält die Plattform. **Wackelt:**
   der Import fragt beim Wiederfinden nicht nach dem Eigentümer.
5. **Aussehen.** Das Modul liefert nichts und erbt alles. Wer nur die benannten
   Farben benutzt, bekommt Design, Helligkeit und Akzentfarbe ohne eine Zeile
   Absprache.

Drei von fünf Steckplätzen tragen vollständig. Dass die beiden anderen **an
Steckplätzen** sitzen und nicht in einem Anhang, ist der Punkt des Bildes.

Dazu drei Regeln an der Grenze: **Module importieren einander nie** — ein Modul, das
von einem anderen erbt, lässt sich nicht mehr deinstallieren. **Keine
Fremdschlüssel über die Grenze** — lose Verweise zeigen beim Deinstallieren ins
Leere, statt zu brechen. **Der Pfad ist das Gelenk** — eingebaut unter eigenem Pfad,
geladen unter gemeinsamem Vorsatz, und die Navigation sieht den Unterschied nicht.

---

## 5. Wo kommt Neues hin

![Wo kommt Neues hin](konzept/5-wo-kommt-neues-hin.drawio.svg)

Acht Fälle, aufsteigend nach Aufwand — und zum Glück zugleich absteigend nach
Häufigkeit. Jeder Fall hat drei Dinge zu tun, eine Zeile „geschenkt" und eine Zeile
„Falle". Wer die ersten drei kennt, deckt den Alltag ab.

Drei davon verdienen hier einen Satz mehr:

**B · Ein neues Feld** ist die häufigste Änderung überhaupt und hat die einzige
*stille* Falle im ganzen Katalog: den Sicherungsbeitrag zu ergänzen. Alle anderen
Fehler fallen beim Ausprobieren auf. Dieser fällt beim Wiederherstellen auf, Monate
später — und dann ist das Feld in jeder vorhandenen Sicherung leer.

**D · Eine neue Einstellung** ist der Fall, bei dem die Theorie heute nicht hält.
Die erste Frage ist klar beantwortbar (gehört der Wert allen, dem Modul oder dem
Gerät?), die Ausführung nicht: man muss heute in den Core schreiben, obwohl die
erste Regel der Modulgrenze das verbietet. Das ist eine **bekannte Schuld, keine
Erlaubnis** — und kein Vorbild für das nächste Mal.

**G · Ein zweites eingebautes Modul** ist der Fall, für den der ganze Umbau gemacht
wurde: es muss **keine einzige Plattformdatei angefasst werden**. Davor liegt
allerdings ein Umzug — siebzehn Dateien mit Fachlichkeit des einen Moduls liegen
noch in den Plattformordnern. Das ist kein Entwurfsfehler, sondern eine Ablage, die
nicht nachgezogen wurde; aber solange sie so liegt, zieht jeder Blick in die
„Plattform" die Skriptfachlichkeit mit, und das zweite Modul erbt den Eindruck, dass
das normal sei.

---

## Weiterlesen

- [`architektur.md`](architektur.md) — wenn du wissen willst, **welche Datei** etwas
  tut: Ordnerschnitt, Startreihenfolge, Datenmodell, die Lernlogik im Einzelnen.
- [`word-import-export.md`](word-import-export.md) — wenn du am Austausch mit Word
  arbeitest.
- [`../todos/`](../todos/README.md) — wenn du wissen willst, **was als nächstes dran
  ist** und warum in dieser Reihenfolge; die Sicherheitsposten von oben stehen in
  [`TODO-Sicherheit.md`](../todos/TODO-Sicherheit.md).
