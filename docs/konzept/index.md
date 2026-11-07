# Wie modulstack.app gedacht ist

**Stand:** 11. Oktober 2026. Hier steht, **wie die App gedacht ist**
und was man wissen muss, um sie zu erweitern. Welche Datei das tut, steht in der
[Architektur](../architektur.md), im [Frontend](../frontend/index.md) und im
[Backend](../backend/index.md) — in diesen Seiten kommt absichtlich kein einziger
Dateiname vor.

modulstack.app ist eine **Plattform mit genau einem Modul.** Anmeldung, Navigation,
Daten, Dateien, Einstellungen, Sicherung und Design liegen unten; obendrauf sitzt
ein Fachgebiet. Die Plattform kennt ihr Modul nicht — das Modul meldet sich bei
ihr an. **Daraus folgt alles andere**, einschliesslich der Antwort auf die Frage,
wo etwas Neues hingehört.

| Seite | Beantwortet |
|---|---|
| [Die fünf Schichten](schichten.md) | Wie ist die App aufgebaut, und was gehört wohin? |
| [Sicherheit](sicherheit.md) | Welche Mauern gibt es, was verlässt den Rechner, und was trägt heute nicht? |
| [Modul und Plattform](modul-und-plattform.md) | Was bekommt ein Modul geschenkt, was bringt es mit? |
| [Wo kommt Neues hin](neues-bauen.md) | Ich will etwas bauen — was genau muss ich tun? |
| [Funktionen als Erweiterungen](erweiterungen.md) | Wie passe ich ein Modul an den Kunden an, ohne Funktionen zu verlieren? |

!!! note "Die Farben in den Bildern"

    In jedem Bild bedeutet dieselbe Farbe dasselbe: **gefüllt** ist gebaut und geprüft,
    **gestrichelt** ist vorgesehen und nicht gebaut, **rot umrandet** ist gebaut und
    trägt trotzdem nicht, **grau** gehört uns nicht. Damit beantwortet jedes Bild
    nebenbei die Frage, was es schon gibt — und keines kann mehr behaupten, als stimmt.

## Das eine Modul

„Skript üben" ist ein Trainer für Gesprächsskripte: Verkaufs- und Telefongespräche,
die man nicht ablesen, sondern können muss. Ein Skript zerfällt in Abschnitte und
wird als Gesprächsbaum verknüpft — Knoten sind Passagen, Kanten sind die Antworten
der Gegenseite. Geübt wird tippend, sprechend und als wachsende Kette, nach
Terminen, mit Hinweisen, die stufenweise verschwinden. Mitschnitte werden auf fünf
Vortragsregeln hin ausgewertet.

Das ist **Inhalt eines Moduls, nicht Aufbau der Plattform** — deshalb steht es hier
in einem Absatz und bekommt kein Bild. Die Lernmethode mit ihren Begründungen steht
beim Modul, unter [Lernlogik](../module/skript/lernlogik.md).

---

## Was es heute gibt

| Steht und ist geprüft | Steht halb | Gibt es nicht |
|---|---|---|
| Anmeldung über eine Sitzung, die ganze Leitung standardmässig zu | Video: aufnehmen, hochladen und abspielen geht, eine eigene Seite fehlt | Ein Betriebsstand: kein Server, kein Vorbau, kein HTTPS, keine getrennten Einstellungen |
| Eigentum an jeder Zeile, über jedes Modell parametrisiert geprüft — auch beim Einlesen einer Sicherung | | Plugins von aussen: die Türschwelle steht, Lader und Installation fehlen |
| Ein Weg zu den Daten, mit Prüfung vor dem Filter — und mit jeder Zeile geht ihre Datei | | Rollen, Teilen, Teams, Freigaben, Selbstregistrierung |
| Dateien nie über einen öffentlichen Pfad; keine Abfrage ohne Grenze, kein Ändern oder Löschen ohne Filter | | Eine Versuchsbegrenzung bei der Anmeldung |
| Navigation, Übersicht, Einstellungen und Design aus einer Anmeldeliste | | Durchsetzung der Berechtigungen, die ein Plugin erklärt |
| Sicherung und Rückspielung als ein Paket, in einer Transaktion | | Ein Hinweis darauf, wohin eine Netzstimme beim Vorlesen den Skripttext schickt |
| Welche Module laufen, sagt das Produkt; der Build prüft die Schichten | | Erweiterungen: Ordner und Regeln stehen, kein Lader |
