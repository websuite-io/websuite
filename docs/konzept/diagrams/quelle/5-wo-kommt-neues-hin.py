# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Wo kommt Neues hin", 1240, 760,
            "Acht Fälle, aufsteigend nach Aufwand — von „zehn Minuten\" bis „geht heute nicht\". Je drei Dinge zu tun.")

d.box("fragen", 40, 110, 250, 260, "Womit fängst du an?", [
    "Ist es etwas, das man sieht?",
    "→ A",
    "",
    "Ist es etwas, das gespeichert wird?",
    "→ B · C · E",
    "",
    "Ist es etwas, das man einstellt?",
    "→ D",
    "",
    "Ist es etwas, das der Server tun muss?",
    "→ F",
    "",
    "Ist es ein eigenes Thema?",
    "→ G · H"], "core")

d.box("sortierung", 40, 382, 250, 150, "Die Reihenfolge", [
    "Aufsteigend nach Aufwand — und",
    "zugleich absteigend nach Häufigkeit.",
    "",
    "Wer die ersten drei Fälle kennt,",
    "deckt den Alltag ab. Der Rest kommt",
    "selten und ist dann teuer.",
    "",
    "Kein Fall braucht mehr als drei",
    "Schritte."], "plain")

d.box("reibung", 40, 548, 250, 126, "Was noch reibt", [
    "Es gibt keinen Plugin-Lader (H).",
    "",
    "Erweiterungen haben einen Ordner",
    "und Regeln, aber keinen Lader und",
    "noch keine Erweiterungspunkte.",
    "",
    "Kein Server, kein Betriebsstand."], "luecke")

FAELLE = [
    ("A · Eine neue Seite im bestehenden Modul", [
        "TUN         ① Seite unter dem Pfad des Moduls anlegen",
        "            ② Daten über die eine Datenschicht holen, nie selbst anfragen",
        "            ③ Soll sie in der Leiste stehen: Unterpunkt in der Anmeldung",
        "GESCHENKT   Anmeldewächter, Design, Leiste, Eigentum — ohne eine Zeile",
        "FALLE       Rechenbares gehört nicht in die Seite. Was dort steht, ist",
        "            ungeprüft — eine reine Funktion daneben ist es nicht."], "core"),
    ("B · Ein neues Feld an einer bestehenden Tabelle", [
        "TUN         ① Feld am Modell plus Datenmigration",
        "            ② Spalte in die Tabellenbeschreibung — sonst gibt es sie für",
        "               den Browser nicht, und ein Filter darauf wird abgelehnt",
        "            ③ Sicherungsbeitrag ergänzen, Export und Import",
        "GESCHENKT   Lesen, Schreiben, Filtern, Sortieren, Eigentum",
        "FALLE       ③ wird am häufigsten vergessen, weil alles funktioniert. Es",
        "            fällt erst beim Wiederherstellen auf — der teuerste Schritt."], "core"),
    ("C · Eine neue Tabelle", [
        "TUN         ① Modell erbt die gemeinsame Zeilenform",
        "            ② Tabelle beschreiben und beim Start des Moduls anmelden",
        "            ③ Sicherungsbeitrag mit Reihenfolge",
        "GESCHENKT   Eigentum, voller Zugriff, und die Disziplin „unbekannte",
        "            Tabelle gibt es nicht, unbekannte Spalte wird abgelehnt\"",
        "FALLE       Kein Fremdschlüssel über die Modulgrenze. Was der Browser",
        "            nicht setzen darf, als nur-lesbar kennzeichnen. Selbst begrenzen."], "core"),
    ("D · Eine neue Einstellung", [
        "TUN         ① Entscheiden, wem sie gehört: allen, dem Modul, dem Gerät",
        "            ② Dem Modul: Feld in seine Beschreibung, mit Vorgabe und Rückfall",
        "            ③ Einem Abschnitt zuordnen und im eigenen Reiter zeichnen",
        "GESCHENKT   Entwurf gegen Gespeichert, Punkt an der Lasche, ein Speichern",
        "FALLE       Ohne Rückfall in der Beschreibung kommt bei einem Konto, das",
        "            nie gespeichert hat, undefined an — und rechnet still mit NaN."], "core"),
    ("E · Eine Datei hinauf und hinunter", [
        "TUN         ① Durch das Dateitor: Datei und Angaben in einem Zug",
        "            ② Lesen nur über die besitzprüfende Ansicht, nie über einen Pfad",
        "            ③ Aufräumen beim Löschen mitdenken — auch dann, wenn nicht",
        "               die Datei gelöscht wird, sondern ihr Vorfahr",
        "GESCHENKT   Besitzprüfung; Fremdbesitz antwortet wie Nichtexistenz",
        "FALLE       ③ macht ein post_delete-Signal, das die Datei nach dem",
        "            Commit löscht — für jede neue Datenart mit Dateien eins."], "core"),
    ("F · Ein eigener Endpunkt jenseits des Tabellenwegs", [
        "WANN        Wenn eine Handlung mehrere Zeilen in einer Transaktion ändert,",
        "            Dateien anfasst, oder etwas rechnet, das der Browser nicht darf",
        "TUN         ① Eigene Endpunktgruppe im Modul  ② anmelden",
        "            ③ Selbst bei „deinen Zeilen\" anfangen",
        "GESCHENKT   Anmeldung und Rückfrageprüfung. Nicht geschenkt: das Eigentum",
        "FALLE       Der häufigste Grund dafür ist eine fehlende Spalte in einer",
        "            Tabellenbeschreibung. Erst dort nachsehen."], "core"),
    ("G · Ein zweites eingebautes Modul", [
        "TUN         ① Eigene Server-App, die beim Start ihre Tabellen, Endpunkte",
        "               und ihren Sicherungsbeitrag anmeldet",
        "            ② Anmeldung im Fenster mit eigenem Pfad  ③ Seiten darunter",
        "GESCHENKT   Alles aus der linken Säule von Skizze 4 — und keine einzige",
        "            Plattformdatei muss angefasst werden",
        "PRÜFUNG     Ein Eintrag in product.json schaltet es ein. Die Schichtprüfung",
        "            meldet jeden Import aus dem Kern ins Modul und zwischen Modulen."], "module"),
    ("H · Ein Plugin von aussen", [
        "KURZ        Geht heute nicht.",
        "ES GIBT     Die Türschwelle, vollständig und geprüft: Manifest, Kennungen,",
        "            Fassungen, Archivprüfung vor dem Entpacken",
        "ES FEHLT    Lader, Werkzeugkasten, Pfadtabelle, gemeinsamer Pfad,",
        "            Installationsoberfläche, Ordner",
        "UND DANN    Die Berechtigungsliste ist eine Erklärung, keine Schranke.",
        "            Installieren heisst vertrauen — das ändert keine Prüfung."], "planned"),
]
for i, (titel, zeilen, art) in enumerate(FAELLE):
    spalte, zeile = divmod(i, 4)
    d.box(f"f{i}", 320 + spalte * 460, 110 + zeile * 142, 440, 128,
          titel, zeilen, art)

d.legende(40, 702, waagerecht=True)
d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "5-wo-kommt-neues-hin.drawio.svg"))
