# -*- coding: utf-8 -*-
import os, sys
# Der Generator liegt in core/tools/.
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "..", "core", "tools"))
from zeichnen import Diagram

d = Diagram("Die fünf Schichten", 1120, 1050,
            "Wie die App aufgebaut ist und was wohin gehört. Die Modulgrenze ist eine Seite, keine Höhe.")

LINKS, RECHTS, TRENNER = 40, 620, 582
BREIT = 1080


def band(nid, y, h, nummer, name, zweck, regel):
    d.group(nid, 20, y, BREIT, h, f"{nummer} · {name}")
    d.label(40, y + 38, f"{zweck}   ·   Nie hier: {regel}", 10.5, color="#6b7280")


# --- 1 · Mensch und Gerät ---------------------------------------------------
band("b1", 70, 150, "1", "Mensch und Gerät",
     "Hier sitzt der Benutzer, und hier steht, was nur auf diesem Rechner etwas bedeutet",
     "etwas, das auch woanders gelten muss")
d.box("b1a", 40, 120, 245, 86, "Der Benutzer", [
    "Legt keine Konten an — das macht",
    "der Admin. Es gibt keine Anmeldung",
    "von aussen, keine Selbstregistrierung."], "plain")
d.box("b1b", 305, 120, 245, 86, "Der Browser", [
    "Gibt Mikrofon und Kamera frei —",
    "aber nur über HTTPS. Ohne den",
    "Vorbau aus Band 3 gibt es die",
    "Sprechübung nur auf diesem Rechner."], "plain")
d.box("b1c", 570, 120, 245, 86, "Der Gerätespeicher", [
    "Design · Helligkeit · Akzentfarbe",
    "Welches Mikrofon, welche Kamera",
    "Kein Token, kein Passwort,",
    "kein Skripttext."], "plain")
d.box("b1d", 835, 120, 245, 86, "Die Dritten des Browsers", [
    "Spracherkennung und Vorlesestimmen",
    "gehören nicht uns.",
    "Was dorthin fliesst: Skizze 3."], "fremd")

# --- 2 · Das Fenster --------------------------------------------------------
band("b2", 236, 194, "2", "Das Fenster",
     "Alles, was man sieht; die Schale bleibt, die Mitte wechselt mit dem Modul",
     "eine Entscheidung darüber, wem etwas gehört")
d.divider(TRENNER, 282, 430, "die Modulgrenze", label_unten=True)
d.box("b2a", 40, 286, 245, 86, "Die Schale", [
    "Anmeldung — das einzige Fenster",
    "vor der Sitzung",
    "Seitenleiste und Kopf, gefüllt aus",
    "der Anmeldeliste der Module"], "core")
d.box("b2b", 305, 286, 245, 86, "Was man einstellt", [
    "Übersicht: eine Kachel je Modul",
    "Darstellung · Üben · Geräte ·",
    "Daten · Konto",
    "Design und Helligkeit, sofort sichtbar"], "core")
d.box("b2c", RECHTS, 286, 228, 86, "Skripte", [
    "Liste · Gesprächsbaum ·",
    "Abschnitte",
    "Fassungen und Austausch",
    "mit Word"], "module")
d.box("b2d", 872, 286, 228, 86, "Üben und auswerten", [
    "tippen · sprechen · Kette",
    "Mitschnitt aufnehmen,",
    "abspielen, verwerfen",
    "Vortragsregeln, Fortschritt"], "module")
d.box("b2e", RECHTS, 382, 480, 34, "Video als eigene Seite — fehlt noch", (), "planned")

# --- 3 · Die eine Leitung ---------------------------------------------------
band("b3", 446, 190, "3", "Die eine Leitung",
     "Ein Weg hinein, und nur einer; jede Anfrage trägt dieselbe Sitzung",
     "ein zweiter Weg — kein eigener Kanal, keine Datei an der Prüfung vorbei")
for i, (nid, titel, zeilen) in enumerate([
    ("b3a", "Anmelden", ["Der einzige offene", "Endpunkt"]),
    ("b3b", "Tabellen", ["Lesen, schreiben,", "filtern, sortieren"]),
    ("b3c", "Dateien", ["Datei und Angaben", "dazu in einem Zug"]),
    ("b3d", "Einstellungen", ["Plattform und Modul in", "einem Schreibvorgang"]),
    ("b3e", "Sicherung", ["Alles hinaus, alles", "herein, als ein Paket"]),
]):
    d.box(nid, 40 + i * 212, 496, 192, 62, titel, zeilen, "core")
d.box("b3f", 40, 570, 1040, 44, "Der Vorbau: HTTPS, Proxy, getrennte Betriebseinstellungen — nicht gebaut", [
    "Ohne HTTPS gibt kein Browser Mikrofon oder Kamera frei. Derselbe fehlende Posten ist damit nicht nur ein Sicherheits-, sondern ein Funktionsriegel."],
    "planned")

# --- 4 · Die Plattform ------------------------------------------------------
band("b4", 648, 176, "4", "Die Plattform",
     "Die fünf Dinge, die jedes Modul geschenkt bekommt — und was es selbst mitbringt",
     "links keine Fachlichkeit; das Datentor darf kein einziges Modell kennen")
d.divider(TRENNER, 694, 824)
d.box("b4a", 40, 698, 500, 100, "Was die Plattform leistet", [
    "Wer bist du — Sitzung und Rückfrage; ohne sie ist alles zu",
    "Was gibt es — die Anmeldeliste: Tabellen, Endpunkte, Navigation",
    "Das Datentor — fängt bei „deinen Zeilen\" an, bevor ein Filter zählt",
    "Das Dateitor — Besitz prüfen, dann ausliefern",
    "Der Sicherungsrahmen — Format, Reihenfolge, eine Transaktion"], "core")
d.box("b4b", RECHTS, 698, 480, 100, "Was das Modul mitbringt", [
    "Tabellenbeschreibungen — welche Spalten, welche schreibbar",
    "Eigene Endpunkte — alles, was mehr als eine Zeile anfasst",
    "Sicherungsbeitrag — was hinein, was hinaus, in welcher Folge",
    "Fachregeln — Bewertung, Termine, Hinweisstufen"], "module")
d.edge("b4b", "b4a", "meldet sich an", src_side="l", dst_side="r")

# --- 5 · Der Bestand --------------------------------------------------------
band("b5", 844, 150, "5", "Der Bestand",
     "Wo alles liegt: ein Ort, und jede Zeile hat einen Namen daran",
     "eine Zeile ohne Eigentümer — und keine Datei ohne eine Zeile, die sie kennt")
d.box("b5a", 40, 894, 245, 86, "Eine Datenbank", [
    "Alle Module teilen sie,",
    "getrennt über Namensräume.",
    "Getrennte Datenbanken wären",
    "getrennte Sicherungen."], "data")
d.box("b5b", 305, 894, 245, 86, "Ein Dateiordner", [
    "Nie öffentlich erreichbar.",
    "Aber: beim Löschen eines Skripts",
    "bleiben die Mitschnitte liegen —",
    "die Oberfläche sagt „entfernt\"."], "luecke")
d.box("b5c", 570, 894, 245, 86, "Die Konten", [
    "Nur der Admin legt an.",
    "Keine Selbstregistrierung,",
    "keine Rollen, kein Teilen,",
    "keine Freigaben."], "data")
d.box("b5d", 835, 894, 245, 86, "Eigentum, an jeder Zeile", [
    "Kennung, Eigentümer, Zeitpunkt —",
    "bei jeder fachlichen Zeile.",
    "Wer darauf zugreifen darf:",
    "Skizze 2."], "data")

d.legende(40, 1012, waagerecht=True)
d.write(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                     "1-schichten.drawio.svg"))
